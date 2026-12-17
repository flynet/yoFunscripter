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


def clips_of(tmp_path, monkeypatch, spec: dict[str, tuple[int, int, int]]) -> tuple[Path, list[Path]]:
    """name -> (waves, ticks, duration_ms); the durations are fixed (no video decoded)."""
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir(exist_ok=True)
    sidecars = []
    for name, (waves, ticks, ms) in spec.items():
        (clips_dir / (name + ".mp4")).write_bytes(b"")
        sidecars.append(_sidecar(tmp_path / (name + ".funscript"), waves, ticks))
    monkeypatch.setattr(sel, "video_duration_ms", lambda clip: spec[clip.stem][2])
    return clips_dir, sidecars


def test_cut_clips_are_evaluated_one_by_one(tmp_path, monkeypatch):
    """Every cut clip is a scene of the merge: no summing of parts of one source file.

    `x-s001_000/001/002` have tick rates 10, 2, 6, `y-s002` is 4, `z-s003` is 8: each
    clip stands in the order where its own density belongs, parts of one source are not
    kept together.
    """
    clips_dir, sidecars = parts(tmp_path, monkeypatch, {
        "x-s001_000": 100, "x-s001_001": 20, "x-s001_002": 60,
        "y-s002": 40, "z-s003": 80})
    kept = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_TICK_RATE, clips_dir)
            if r["status"] == "kept"]
    assert kept == ["x-s001_001", "y-s002", "x-s001_002", "z-s003", "x-s001_000"]


def test_min_waves_is_per_clip_not_per_source_file(tmp_path, monkeypatch):
    """Three parts of 2 waves each: with `min 3` every part is below the limit and skipped."""
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 20, "x-s001_001": 20, "x-s001_002": 20}, 2)
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    assert [r["name"] for r in rows if r["status"] == "kept"] == []
    assert {r["reason"] for r in rows} == {"waves 2 < min 3"}
    rows = sel.select(sidecars, 0, 0, sel.SORT_KEEP, clips_dir)
    assert len([r for r in rows if r["status"] == "kept"]) == 3


def test_a_part_below_the_threshold_does_not_drop_its_siblings(tmp_path, monkeypatch):
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 20, "x-s001_001": 60}, 5)
    sidecars[0] = _sidecar(tmp_path / "x-s001_000.funscript", 1, 20)
    sidecars[1] = _sidecar(tmp_path / "x-s001_001.funscript", 5, 60)
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    kept = [r["name"] for r in rows if r["status"] == "kept"]
    skipped = {r["name"]: r["reason"] for r in rows if r["status"] == "skip"}
    assert kept == ["x-s001_001"]
    assert skipped == {"x-s001_000": "waves 1 < min 3"}


def test_max_waves_is_per_clip(tmp_path, monkeypatch):
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 20, "x-s001_001": 20, "x-s001_002": 20}, 5)
    sidecars[1] = _sidecar(tmp_path / "x-s001_001.funscript", 15, 20)
    rows = sel.select(sidecars, 0, 10, sel.SORT_KEEP, clips_dir)
    kept = [r["name"] for r in rows if r["status"] == "kept"]
    skipped = {r["name"]: r["reason"] for r in rows if r["status"] == "skip"}
    assert kept == ["x-s001_000", "x-s001_002"]
    assert skipped == {"x-s001_001": "waves 15 > max 10"}


def test_an_empty_part_drops_only_itself(tmp_path, monkeypatch):
    clips_dir, sidecars = parts(tmp_path, monkeypatch,
                                {"x-s001_000": 0, "x-s001_001": 60, "y-s002": 40})
    rows = sel.select(sidecars, 3, 0, sel.SORT_KEEP, clips_dir)
    kept = [r["name"] for r in rows if r["status"] == "kept"]
    skipped = {r["name"]: r["reason"] for r in rows if r["status"] == "skip"}
    assert kept == ["x-s001_001", "y-s002"]
    assert skipped == {"x-s001_000": "empty_script"}


def test_waves_asc_orders_by_waves_per_second(tmp_path, monkeypatch):
    """Equal wave counts and unequal lengths: the count landed the fast clip among the calm.

    8 waves over 3 s is 2.7 waves/s, as active as the fastest clip of a merge; 8 waves over
    10 s is 0.8 waves/s. Sorted by the number of waves the three clips had one key, the key
    tie was broken by the file name, so the frenetic clip appeared in the middle of the calm
    ones and the film slowed down again after it.
    """
    clips_dir, sidecars = clips_of(tmp_path, monkeypatch, {
        "calm-s001": (8, 30, 10_000),
        "fast-s002": (8, 80, 3_000),
        "mid-s003": (8, 12, 6_000)})
    asc = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_WAVES_ASC, clips_dir)
           if r["status"] == "kept"]
    desc = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_WAVES_DESC, clips_dir)
            if r["status"] == "kept"]
    assert asc == ["calm-s001", "mid-s003", "fast-s002"]
    assert desc == ["fast-s002", "mid-s003", "calm-s001"]


def test_every_clip_is_ordered_by_its_own_density(tmp_path, monkeypatch):
    """Tick rate per clip: `x-s001_000` is 100 ticks / 2 s = 50, `x-s001_001` is 20 / 10 s = 2,
    `y-s002` is 80 / 8 s = 10: each clip lands where its own density belongs."""
    clips_dir, sidecars = clips_of(tmp_path, monkeypatch, {
        "x-s001_000": (5, 100, 2_000),
        "x-s001_001": (5, 20, 10_000),
        "y-s002": (8, 80, 8_000)})
    kept = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_TICK_RATE, clips_dir)
            if r["status"] == "kept"]
    assert kept == ["x-s001_001", "y-s002", "x-s001_000"]


def test_waves_density_orders_clips_independently(tmp_path, monkeypatch):
    clips_dir, sidecars = clips_of(tmp_path, monkeypatch, {
        "x-s001_000": (10, 30, 10_000),   # 1.0 waves/s
        "x-s001_001": (2, 10, 10_000),    # 0.2 waves/s
        "y-s002": (6, 40, 10_000)})       # 0.6 waves/s
    asc = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_WAVES_ASC, clips_dir)
           if r["status"] == "kept"]
    desc = [r["name"] for r in sel.select(sidecars, 0, 0, sel.SORT_WAVES_DESC, clips_dir)
            if r["status"] == "kept"]
    assert asc == ["x-s001_001", "y-s002", "x-s001_000"]
    assert desc == ["x-s001_000", "y-s002", "x-s001_001"]


def test_min_wave_rate_drops_a_long_calm_scene(tmp_path, monkeypatch):
    """The number of waves grows with the length, so `min_waves` keeps a nearly static scene.

    `long-s001` is 30 s with 20 waves (0.67 waves/s), `short-s002` is 4 s with 7 waves
    (1.75 waves/s). `min_waves = 15` keeps the long calm scene and drops the short active
    one, because it counts waves, not their density. The density threshold does the
    opposite: it cuts the calm scene whatever its length.
    """
    clips_dir, sidecars = clips_of(tmp_path, monkeypatch, {
        "long-s001": (20, 40, 30_000),
        "short-s002": (7, 14, 4_000)})
    by_count = [r for r in sel.select(sidecars, 15, 0, sel.SORT_KEEP, clips_dir)]
    assert [r["name"] for r in by_count if r["status"] == "kept"] == ["long-s001"]
    by_rate = sel.select(sidecars, 0, 0, sel.SORT_KEEP, clips_dir, 1.5)
    assert [r["name"] for r in by_rate if r["status"] == "kept"] == ["short-s002"]
    assert next(r for r in by_rate if r["status"] == "skip")["reason"] == "waves per s 0.67 < min 1.5"


def test_wave_summary_distribution_and_rate_ranges():
    """The statistics window: waves ascending by count, waves/s in half-wave ranges."""
    rows = [
        {"waves": 12, "ticks": 27, "duration_ms": 9_767},   # 1.23 waves/s
        {"waves": 7, "ticks": 17, "duration_ms": 9_767},    # 0.72 waves/s
        {"waves": 26, "ticks": 50, "duration_ms": 9_767},   # 2.66 waves/s
        {"waves": 12, "ticks": 30, "duration_ms": 10_000},  # 1.20 waves/s
        {"waves": 0, "ticks": 0, "duration_ms": 9_767},     # empty track: always skipped
    ]
    summary = sel.wave_summary(rows)
    assert (summary["total"], summary["empty"]) == (5, 1)
    assert summary["waves"] == [(7, 1), (12, 2), (26, 1)]
    assert summary["rates"] == [(0.5, 1.0, 1), (1.0, 1.5, 2), (1.5, 2.0, 0),
                                (2.0, 2.5, 0), (2.5, 3.0, 1)]
    assert summary["rate_min"] == pytest.approx(7 * 1000 / 9_767)
    assert summary["rate_max"] == pytest.approx(26 * 1000 / 9_767)
    assert summary["rate_median"] == pytest.approx((12 * 1000 / 10_000 + 12 * 1000 / 9_767) / 2)
    assert sel.wave_summary([{"waves": 0, "ticks": 0, "duration_ms": 1000}])["rate_min"] is None
