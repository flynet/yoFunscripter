"""Merge selection: the wave filter, tick-rate ordering, the empty script, the modes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yofunscripter.pipeline import funscript_select as sel


def _sidecar(path: Path, waves: int, ticks: int, rate: float = 1.0) -> Path:
    payload = {"metadata": {"waves": waves, "wave_rate": rate},
               "actions": [{"at": i * 100, "pos": 50} for i in range(ticks)]}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.fixture
def clips(tmp_path, monkeypatch):
    """Three sidecars; durations are fixed, so no video is decoded in the test."""
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    for name in ("a", "b", "c"):
        (clips_dir / (name + ".mp4")).write_bytes(b"")
    sidecars = [_sidecar(tmp_path / "a.funscript", 5, 100),
                _sidecar(tmp_path / "b.funscript", 9, 20),
                _sidecar(tmp_path / "c.funscript", 2, 50)]
    monkeypatch.setattr(sel, "video_duration_ms", lambda _clip: 10_000)
    return clips_dir, sidecars


def test_min_waves_filter(clips):
    clips_dir, sidecars = clips
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    kept = [r["name"] for r in rows if r["status"] == "kept"]
    skipped = {r["name"]: r["reason"] for r in rows if r["status"] == "skip"}
    assert kept == ["a", "b"]
    assert "min 3" in skipped["c"]
    assert [r["order"] for r in rows if r["status"] == "kept"] == [1, 2]


def test_min_waves_zero_keeps_everything(clips):
    clips_dir, sidecars = clips
    rows = sel.select(sidecars, 0, 0, sel.SORT_KEEP, clips_dir)
    assert len([r for r in rows if r["status"] == "kept"]) == 3


def test_max_waves(clips):
    clips_dir, sidecars = clips
    rows = sel.select(sidecars, 0, 5, sel.SORT_KEEP, clips_dir)
    assert [r["name"] for r in rows if r["status"] == "kept"] == ["a", "c"]


def test_empty_script_is_skipped(clips, tmp_path):
    clips_dir, sidecars = clips
    empty = _sidecar(tmp_path / "d.funscript", 7, 0)
    (clips_dir / "d.mp4").write_bytes(b"")
    rows = sel.select(sidecars + [empty], 0, 0, sel.SORT_KEEP, clips_dir)
    row = next(r for r in rows if r["name"] == "d")
    assert row["status"] == "skip" and row["reason"] == "empty_script"


def test_order_modes(clips):
    clips_dir, sidecars = clips
    tick = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_TICK_RATE, clips_dir)
            if r["status"] == "kept"]
    asc = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_WAVES_ASC, clips_dir)
           if r["status"] == "kept"]
    desc = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_WAVES_DESC, clips_dir)
            if r["status"] == "kept"]
    keep = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_KEEP, clips_dir)
            if r["status"] == "kept"]
    # tick rate: b = 2.0, c = 5.0, a = 10.0 ticks/s
    assert tick == ["b", "c", "a"]
    assert asc == ["c", "a", "b"]
    assert desc == ["b", "a", "c"]
    assert keep == ["a", "b", "c"]


def test_random_is_reproducible(clips):
    clips_dir, sidecars = clips
    one = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_RANDOM, clips_dir)
           if r["status"] == "kept"]
    two = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_RANDOM, clips_dir)
           if r["status"] == "kept"]
    assert one == two
    assert sorted(one) == ["a", "b", "c"]


def test_unknown_mode_raises(clips):
    clips_dir, sidecars = clips
    with pytest.raises(ValueError):
        sel.select(sidecars, 0, 0, "shuffle", clips_dir)


def parts(tmp_path, monkeypatch, names: dict[str, int], waves: int = 5) -> tuple[Path, list[Path]]:
    """Sidecars of split scenes in a clips folder, durations fixed (no video decoded)."""
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir(exist_ok=True)
    sidecars = []
    for name, ticks in names.items():
        (clips_dir / (name + ".mp4")).write_bytes(b"")
        sidecars.append(_sidecar(tmp_path / (name + ".funscript"), waves, ticks))
    monkeypatch.setattr(sel, "video_duration_ms", lambda _clip: 10_000)
    return clips_dir, sidecars


def test_parts_of_a_scene_stay_together(tmp_path, monkeypatch):
    """`x-s001` is split into three parts, `y-s002` and `z-s003` are whole scenes.

    The parts have the tick rates 10, 2, 6 (the mean 6), `y` is 4 and `z` is 8: the
    tick-rate order of the groups is `y`, `x`, `z`, and inside `x` the parts go `_000`,
    `_001`, `_002` — the cut of a scene is one shot of the movie, and sorting the parts
    by their own density would scatter them through the merged film.
    """
    clips_dir, sidecars = parts(tmp_path, monkeypatch, {
        "x-s001_000": 100, "x-s001_001": 20, "x-s001_002": 60,
        "y-s002": 40, "z-s003": 80})
    kept = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_TICK_RATE, clips_dir)
            if r["status"] == "kept"]
    assert kept == ["y-s002", "x-s001_000", "x-s001_001", "x-s001_002", "z-s003"]


def test_every_mode_keeps_the_parts_adjacent(tmp_path, monkeypatch):
    """Order of the groups changes with the mode; the order inside a group never does."""
    names = {"x-s001_000": 100, "x-s001_001": 20, "x-s001_002": 60,
             "y-s002": 40, "z-s003": 80}
    for mode in sel.SORT_MODES:
        clips_dir, sidecars = parts(tmp_path, monkeypatch, names)
        kept = [r["name"] for r in sel.select(sidecars, 0, 0, mode, clips_dir)
                if r["status"] == "kept"]
        parts_of_x = [n for n in kept if n.startswith("x-s001")]
        assert parts_of_x == ["x-s001_000", "x-s001_001", "x-s001_002"], mode
        assert kept.index("x-s001_002") == kept.index("x-s001_000") + 2, mode


def test_a_whole_scene_is_its_own_group(tmp_path, monkeypatch):
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001": 100, "x-s002": 20})
    assert sel.scene_of("x-s001") == "x-s001"
    assert sel.scene_of("x-s002_003") == "x-s002"
    kept = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_KEEP, clips_dir)
            if r["status"] == "kept"]
    assert kept == ["x-s001", "x-s002"]


def test_a_split_scene_is_measured_as_one_scene(tmp_path, monkeypatch):
    """Three parts of 2 waves each: the scene has 6 waves, so `min 3` keeps all three.

    The per-clip rule dropped every part (2 < 3) and the merged film lost the scene
    entirely. `max_scene_seconds` cuts a long scene into pieces so that it stays in the
    film, so the thresholds look at the scene (the sum of its parts), not at a piece.
    """
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 20, "x-s001_001": 20, "x-s001_002": 20}, 2)
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    assert [r["name"] for r in rows if r["status"] == "kept"] == [
        "x-s001_000", "x-s001_001", "x-s001_002"]
    assert [r["reason"] for r in rows] == ["", "", ""]


def test_a_scene_below_the_threshold_drops_all_its_parts(tmp_path, monkeypatch):
    """Nothing of the scene is in the merge, so there is no hole at a seam."""
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 20, "x-s001_001": 20}, 1)
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    assert [r["name"] for r in rows if r["status"] == "kept"] == []
    assert {r["reason"] for r in rows} == {"waves 2 < min 3"}


def test_max_waves_drops_a_whole_scene(tmp_path, monkeypatch):
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 20, "x-s001_001": 20, "x-s001_002": 20}, 5)
    rows = sel.select(sidecars, 0, 10, sel.SORT_KEEP, clips_dir)
    assert [r["name"] for r in rows if r["status"] == "kept"] == []
    assert {r["reason"] for r in rows} == {"waves 15 > max 10"}


def test_an_empty_part_drops_the_whole_scene(tmp_path, monkeypatch):
    """A part with 0 ticks is a clip without a script: the seam around it has no phase,
    so the scene goes out whole, not with one piece missing."""
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 0, "x-s001_001": 60, "y-s002": 40})
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    kept = [r["name"] for r in rows if r["status"] == "kept"]
    skipped = {r["name"]: r["reason"] for r in rows if r["status"] == "skip"}
    assert kept == ["y-s002"]
    assert skipped["x-s001_000"] == "empty_script"
    assert skipped["x-s001_001"] == "empty_script"


def test_no_scene_is_kept_partially(tmp_path, monkeypatch):
    """Whatever the thresholds: a scene in the merge is in it complete."""
    names = {"x-s001_000": 20, "x-s001_001": 0, "x-s001_002": 60,
             "y-s002": 40, "z-s003_000": 10, "z-s003_001": 10}
    for min_waves, max_waves in ((0, 0), (3, 0), (0, 10), (5, 12), (10, 20)):
        clips_dir, sidecars = parts(tmp_path, monkeypatch, names)
        rows = sel.select(sidecars, min_waves, max_waves, sel.SORT_TICK_RATE, clips_dir)
        for key in ("x-s001", "y-s002", "z-s003"):
            group = [r for r in rows if sel.scene_of(r["name"]) == key]
            assert len({r["status"] for r in group}) == 1, (key, min_waves, max_waves)
