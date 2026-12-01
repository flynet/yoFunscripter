"""Merge: the clips must already be in the target format, and the concat copies nothing.

Qt-free, no ffmpeg is launched: `run_ffmpeg` is stubbed, so the tests read the command and
the list file the merge writes, and check the clip rules the merge refuses to fix.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from yofunscripter.pipeline import funscript_concat as fc
from yofunscripter.pipeline import merge_stage
from yofunscripter.pipeline import scenedetect_run as sd
from yofunscripter.pipeline.cancel import Cancelled
from yofunscripter.pipeline.merge_stage import CONCAT_WEIGHT, MergeOptions, PROBE_WEIGHT, \
    gui_config, list_clips


def cfg() -> dict:
    """Merge cfg: the targets come from scenes.yaml, as in the app."""
    scenes = sd.load_config()
    fun = fc.load_config()
    out = dict(fun)
    for key in ("target_fps", "target_width", "target_height", "audio", "audio_rate"):
        out[key] = scenes[key]
    out["video_track_timescale"] = scenes["timescale"]
    return out


def info(**kw) -> dict:
    """One clip's `probe` result, in the target format, with one field changed."""
    c = cfg()
    base = {"vcodec": "h264", "width": int(c["target_width"]),
            "height": int(c["target_height"]), "r_fps": float(c["target_fps"]),
            "fps": float(c["target_fps"]), "pix_fmt": "yuv420p",
            "timescale": int(c["video_track_timescale"]),
            "acodec": "aac", "sample_rate": int(c["audio_rate"]), "channels": 2,
            "duration_ms": 1000, "video_ms": 1000, "start_ms": 0,
            "frames": int(c["target_fps"])}
    base.update(kw)
    return base


def pairs(*infos: dict) -> list[tuple[Path, dict]]:
    return [(Path(f"clip-{k}.mp4"), info) for k, info in enumerate(infos, 1)]


def test_matching_clips_are_accepted():
    assert fc.check_concat_inputs(pairs(info(), info()), cfg()) == []


def test_a_clip_that_is_not_normalized_is_refused():
    c = cfg()
    bad = [
        info(vcodec="hevc"),
        info(width=1280, height=720),
        info(r_fps=23.976),
        info(pix_fmt="yuv420p10"),
        info(pix_fmt="yuvj420p"),
        info(timescale=15360),
        info(acodec=None),
        info(acodec="mp3"),
        info(sample_rate=44100),
        info(channels=1),
        info(duration_ms=1030, video_ms=1000),
    ]
    problems = fc.check_concat_inputs(pairs(*bad), c)
    assert len(problems) == len(bad)
    assert any("h264" in p for p in problems)
    assert any("target_fps" in p for p in problems)
    assert any("перережьте" in p for p in problems)


def test_a_video_without_sound_is_only_a_problem_when_the_config_wants_audio():
    c = {**cfg(), "audio": False}
    assert fc.check_concat_inputs(pairs(info(acodec=None)), c) == []


def final_info(monkeypatch, **kw) -> dict:
    """The probe result of the merged file, with one field changed; no video is read."""
    c = cfg()
    base = {"r_fps": float(c["target_fps"]), "fps": float(c["target_fps"]),
            "width": int(c["target_width"]), "height": int(c["target_height"]),
            "pix_fmt": "yuv420p", "vcodec": "h264", "acodec": "aac",
            "sample_rate": int(c["audio_rate"]), "channels": 2,
            "timescale": int(c["video_track_timescale"]),
            "duration_ms": 20_000, "video_ms": 20_000, "frames": 600, "start_ms": 21,
            "audio_ms": 19_978}
    base.update(kw)
    monkeypatch.setattr(fc, "probe", lambda path, cfg: base)
    monkeypatch.setattr(fc, "packets_monotonic", lambda path, cfg: (True, "pts ok"))
    return base


def _final(monkeypatch, segments: int, expected_ms: "int | None") -> list[tuple[bool, str]]:
    return fc.check_final(Path("result.mp4"), cfg(), segments, expected_ms)


def test_the_merged_tail_is_one_aac_frame(monkeypatch):
    """concat copy takes the AAC priming of the first clip (22 ms) and nothing else:
    the old tolerance `25 + 22*(N-1)` accepted 27 ms on every seam of the split clips."""
    tol = math.ceil(1024000 / int(cfg()["audio_rate"]))
    final_info(monkeypatch, duration_ms=20_000 + tol, video_ms=20_000)
    out = _final(monkeypatch, 145, 20_000 + tol)
    tail = [ok for ok, line in out if "прайминг" in line]
    assert tail == [True]
    final_info(monkeypatch, duration_ms=20_027, video_ms=20_000)
    out = _final(monkeypatch, 145, 20_000)
    tail = [ok for ok, line in out if "прайминг" in line]
    assert tail == [False]
    # the same file under the old rule: 25 + 22*144 = 3193 мс = хвост каждого клипа
    assert 27 <= 25 + 22 * 144


def test_the_script_ends_where_the_merged_video_ends(monkeypatch):
    """`expected_ms` = сумма видеодлительностей клипов, допуск один кадр (33 мс)."""
    final_info(monkeypatch)
    out = _final(monkeypatch, 145, 20_000)
    line = [ok for ok, text in out if "сумма клипов" in text]
    assert line == [True]
    out = _final(monkeypatch, 145, 20_030)
    assert [ok for ok, text in out if "сумма клипов" in text] == [True]
    out = _final(monkeypatch, 145, 20_200)
    assert [ok for ok, text in out if "сумма клипов" in text] == [False]
    # the measured drift of the old run: the script of 145 clips 6 618 303 мс, the file
    # 6 626 086 мс, and the old tolerance (15 799 мс) let it through
    final_info(monkeypatch, duration_ms=6_626_086, video_ms=6_626_086)
    out = fc.check_final(Path("result.mp4"), cfg(), 145, 6_618_303)
    assert [ok for ok, text in out if "сумма клипов" in text] == [False]


def test_the_audio_tail_of_a_split_clip_is_refused():
    """`-segment_time 10 -c copy` leaves 27 ms of sound past the last frame of a clip:
    the merge refuses it (замер 878 клипов: 153 с хвостом 27 мс, и финал на 7783 мс
    длиннее скрипта). Допуск = один AAC-кадр, округлённый вверх: 21.33 мс при 48 кГц
    = 22 мс, и клип реза (хвост 0) проходит, 27 мс — нет."""
    c = cfg()
    tol = math.ceil(1024000 / int(c["audio_rate"]))
    assert tol == 22
    assert fc.check_concat_inputs(pairs(info(duration_ms=1000 + tol)), c) == []
    problems = fc.check_concat_inputs(pairs(info(duration_ms=1027, video_ms=1000)), c)
    assert len(problems) == 1 and "27" in problems[0]
    assert fc.check_concat_inputs(pairs(info(start_ms=tol)), c) == []
    problems = fc.check_concat_inputs(pairs(info(start_ms=40)), c)
    assert len(problems) == 1 and "40" in problems[0]


def test_concat_reads_the_clips_in_place(tmp_path: Path, monkeypatch):
    """The clips dir keeps its files, the merge writes only the list and the final mp4."""
    clips_dir = tmp_path / "scenes"
    clips_dir.mkdir()
    clips = [clips_dir / f"v-{i}.mp4" for i in (1, 2)]
    for c in clips:
        c.write_bytes(b"x")
    scratch = tmp_path / "work" / "concat"
    out = tmp_path / "result" / "final.mp4"
    seen: list[list[str]] = []
    monkeypatch.setattr(fc, "run_ffmpeg",
                        lambda cmd, cfg, on_s, prog, token=None: seen.append(cmd))
    lst = fc.concat(clips, out, cfg(), None, scratch)
    assert lst.parent == scratch
    text = lst.read_text(encoding="utf-8")
    assert text == "".join(f"file '{p.as_posix()}'\n" for p in clips)
    cmd = seen[0]
    assert cmd[cmd.index("-c") + 1] == "copy"
    assert cmd[cmd.index("-i") + 1] == str(lst)
    assert cmd[-1] == str(out)
    assert "-fflags" in cmd and "+genpts" in cmd
    assert "-movflags" in cmd and "+faststart" in cmd
    # no segment copies, no temp files: the clips dir is untouched
    assert sorted(p.name for p in clips_dir.iterdir()) == ["v-1.mp4", "v-2.mp4"]
    assert not (scratch / "v-1.mp4").exists()


def test_merge_targets_come_from_the_cut_config(tmp_path: Path):
    """The merge checks the same numbers the cut normalizes to, not its own copy."""
    scenes = sd.load_config()
    opts = MergeOptions(clips_dir=tmp_path / "scenes", scripts_dir=tmp_path / "scripts",
                       out_dir=tmp_path / "result")
    merged = gui_config(fc.load_config(), opts)
    for key in ("target_fps", "target_width", "target_height", "audio", "audio_rate"):
        assert merged[key] == scenes[key]
    assert merged["video_track_timescale"] == scenes["timescale"]
    assert merged["result_dir"] == str(opts.out_dir)
    assert merged["out_dir"] != str(opts.out_dir)      # artifacts live in the work dir


def test_list_clips_ignores_directories(tmp_path: Path):
    opts = MergeOptions(clips_dir=tmp_path, scripts_dir=tmp_path, out_dir=tmp_path)
    (tmp_path / "b.mp4").write_bytes(b"x")
    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "sub.mp4").mkdir()
    assert [p.name for p in list_clips(opts)] == ["a.mp4", "b.mp4"]


def test_progress_weights_sum_to_the_whole_run():
    # the merge is one concat, so the bar is mostly the concat and a little the probes
    assert PROBE_WEIGHT + CONCAT_WEIGHT == 1.0


def test_run_turns_ffmpeg_failure_into_one_line(monkeypatch, tmp_path: Path):
    """`SystemExit` of the vendored code is a `ValueError` the worker shows as a reason."""
    opts = MergeOptions(clips_dir=tmp_path, scripts_dir=tmp_path, out_dir=tmp_path)
    monkeypatch.setattr(merge_stage, "_run",
                        lambda cfg, o, **kw: (_ for _ in ()).throw(SystemExit("ffmpeg code 1")))
    with pytest.raises(ValueError, match="ffmpeg code 1"):
        merge_stage.run({}, opts)


def test_run_does_not_swallow_the_cancel(monkeypatch, tmp_path: Path):
    opts = MergeOptions(clips_dir=tmp_path, scripts_dir=tmp_path, out_dir=tmp_path)
    monkeypatch.setattr(merge_stage, "_run",
                        lambda cfg, o, **kw: (_ for _ in ()).throw(Cancelled()))
    with pytest.raises(Cancelled):
        merge_stage.run({}, opts)
