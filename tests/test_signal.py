"""Signal of a clip where nothing is tracked: no track rows, and no crash.

A scene of half a second is cut as a clip of 19 frames, the model finds no object,
`track.csv` is empty, and `max(int(r["frame"]) for r in rows)` on the empty list killed
the clip with `max() iterable argument is empty` (замер: 11 клипов `1 (1)-s171 ...`
`1 (16)-s017` без сайдкара, стадия 2 их отклоняла). Теперь клип проходит гейты
(`low_amplitude, low_coverage, no_periodicity, weak_detections`) и стадия 2 пишет
пустой сайдкар, а склейка его не берёт.
"""

from __future__ import annotations

from pathlib import Path

from yofunscripter.pipeline.funscript_common import load_config
from yofunscripter.pipeline.funscript_signal import signal_artifacts


def cfg(tmp_path: Path) -> dict:
    """`funscript.yaml`, with the artifacts of the clip in the test folder."""
    return dict(load_config(), out_dir=str(tmp_path / "artifacts"))


def test_a_clip_without_tracks_is_a_gated_clip_not_a_crash(tmp_path):
    c = cfg(tmp_path)
    clip = tmp_path / "1 (1)-s171.mp4"
    clip.write_bytes(b"x")
    fusion = signal_artifacts(c, clip, [], 633, 1000.0 / 30)
    # 633 мс по 33.3 мс/кадр = 19 кадров, и трекеров нет вовсе
    assert fusion["n_frames"] == 19
    assert fusion["tracks"] == []
    assert fusion["dominant_track"] is None and fusion["dominant_class"] is None
    assert fusion["segment"] is None
    assert not fusion["ok"]
    assert set(fusion["gates"]) == {"low_amplitude", "low_coverage",
                                    "no_periodicity", "weak_detections"}
    assert fusion["extrema"] == 0 and fusion["strong_extrema"] == 0
    assert (tmp_path / "artifacts" / "1 (1)-s171" / "signal.csv").exists()


def test_signal_rows_cover_every_frame_of_a_short_clip(tmp_path):
    """`signal.csv` is written for all 19 frames, so the viewer shows the whole clip."""
    c = cfg(tmp_path)
    clip = tmp_path / "short.mp4"
    clip.write_bytes(b"x")
    fusion = signal_artifacts(c, clip, [], 633, 1000.0 / 30)
    text = (tmp_path / "artifacts" / "short" / "signal.csv").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line]
    assert len(lines) == 20                      # header + 19 frames
    assert lines[1].split(",")[0] == "0"
    assert lines[-1].split(",")[0] == "18"
    assert fusion["coverage"] == 0.0 and fusion["amplitude_px"] == 0.0
