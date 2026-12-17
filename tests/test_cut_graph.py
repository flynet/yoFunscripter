"""The cut graph: one ffmpeg process per chunk of scenes, frame-accurate trim, one normalization.

Qt-free, no ffmpeg is launched: the tests check the command text (graph, flags, outputs),
which is what the real process runs, and that the chunk commands stay under the Windows
CreateProcess limit.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from yofunscripter.pipeline import scenedetect_run as sd

ROWS = [{"Start Frame": 101, "End Frame": 301, "Length (frames)": 200},
        {"Start Frame": 302, "End Frame": 602, "Length (frames)": 300}]


def cfg() -> dict:
    return sd.load_config()


def test_one_split_one_trim_per_scene():
    c = cfg()
    head, tail = int(c["head_frames"]), int(c["tail_frames"])
    graph = sd.build_graph(ROWS, c, 24.0, True)
    assert graph.startswith("[0:v]split=2[v0][v1]")
    # trim:end_frame is exclusive, so the tail is End Frame - 1 + tail + 1
    for i, r in enumerate(ROWS):
        start = max(0, int(r["Start Frame"]) - 1 - head)
        end = int(r["End Frame"]) - 1 + tail + 1
        assert f"[v{i}]trim=start_frame={start}:end_frame={end}" in graph
        assert f"[v{i}]trim" in graph
    assert "setpts=PTS-STARTPTS" in graph
    assert graph.count("[vo0]") == 1 and graph.count("[vo1]") == 1


def test_graph_normalizes_to_the_target_format():
    c = cfg()
    w, h, fps = int(c["target_width"]), int(c["target_height"]), int(c["target_fps"])
    graph = sd.build_graph(ROWS, c, 24.0, True)
    assert f"fps={fps}" in graph            # source 24 -> target 30
    assert f"scale={w}:{h}:force_original_aspect_ratio=decrease:out_range=tv" in graph
    assert f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2" in graph
    assert "setsar=1" in graph


def test_no_fps_filter_when_source_is_already_the_target():
    c = cfg()
    graph = sd.build_graph(ROWS, c, float(c["target_fps"]), True)
    assert ",fps=" not in graph


def test_audio_trims_in_seconds_from_the_frame_numbers():
    c = cfg()
    fps = 24.0
    graph = sd.build_graph(ROWS, c, fps, True)
    head, tail = int(c["head_frames"]), int(c["tail_frames"])
    assert graph.startswith("[0:v]split=2[v0][v1];[v0]")
    assert "[0:a]asplit=2[a0][a1]" in graph
    start = max(0, 101 - 1 - head)
    end = 301 - 1 + tail + 1
    arate = int(c["audio_rate"])
    # конец окна — граница AAC-кадра: кадр, переходящий конец видео, энкод отдаёт целиком,
    # и контейнер выходит длиннее видеопотока (хвост, склейка отклоняет клип)
    a_end = start / fps + sd.aac_frames((end - start) / fps * arate) * 1024 / arate
    assert a_end < end / fps
    assert f"[a0]atrim=start={start / fps:.6f}:end={a_end:.6f}" in graph
    assert "asetpts=PTS-STARTPTS,apad[ao0]" in graph


def test_aac_window_is_never_longer_than_the_video():
    """Окно 10 с при 30 fps = 480000 семплов = 468.75 AAC-кадра: кадр, который через
    границу, не берётся (замер -segment_time 10 -c copy: 27 мс хвоста)."""
    arate = int(cfg()["audio_rate"])
    for frames, fps in ((300, 30.0), (201, 24.0), (450, 30.0), (150, 30.0), (25, 30.0)):
        samples = frames / fps * arate
        window = sd.aac_frames(samples) * 1024 / arate
        assert window <= frames / fps + 1e-9          # аудио не длиннее видео
        assert samples - window * arate < 1024         # и не короче одного кадра


def test_graph_is_one_line():
    # ffmpeg reads a trailing newline as garbage
    assert "\n" not in sd.build_graph(ROWS, cfg(), 24.0, True)


def test_cut_cmd_is_one_process_with_all_outputs(tmp_path: Path):
    c = cfg()
    graph = tmp_path / "graph.txt"
    outs = [tmp_path / "a-1.mp4", tmp_path / "a-2.mp4"]
    cmd = sd.cut_cmd(c, Path("a.mp4"), ROWS, outs, graph, True, 24.0, "libx264")
    text = graph.read_text(encoding="utf-8")
    assert text.startswith("[0:v]split=2")
    # the flags are global, then one output block per scene
    assert cmd[:cmd.index("-i")] == [c["ffmpeg"], "-y", "-hide_banner", "-loglevel", "error",
                                     "-nostats", "-reinit_filter", "0"]
    assert cmd[cmd.index("-/filter_complex") + 1] == str(graph)
    for i, out in enumerate(outs):
        block = cmd[cmd.index(f"[vo{i}]") + 1: cmd.index(str(out))]
        assert block[:2] == ["-c:v", "libx264"]
        assert f"[ao{i}]" in cmd
        assert f"[ao{i}]" in block                      # one audio stream per clip
        # the audio branch ends with apad, so -shortest cuts at the video end: no AAC tail
        assert block[block.index("-c:a") + 1] == "aac"
        assert "-shortest" in block
        assert "-t" not in block
        assert block[-1] == "+faststart"      # moov is written in the cut, no second pass
    assert cmd[-1] == str(outs[-1])
    assert cmd.count("-map") == 4
    # head/tail are applied by the chunk plan, so the graph trims the local frame numbers:
    # scene 1 = frames 100..300 of the chunk, scene 2 = frames 301..601
    assert "[v0]trim=start_frame=100:end_frame=301" in text
    assert "[v1]trim=start_frame=301:end_frame=602" in text
    assert "atrim=start=4.166667:end=12.529333" in text     # 100/24 .. граница AAC-кадра
    assert "atrim=start=12.541667:end=25.064333" in text    # 301/24 .. граница AAC-кадра
    assert text.count("fps=30") == 2                        # normalized once, in the cut
    nv = sd.cut_cmd(c, Path("a.mp4"), ROWS, outs, graph, True, 24.0, "h264_nvenc")
    assert nv.count("h264_nvenc") == 2 and cmd.count("h264_nvenc") == 0
    assert nv[nv.index("h264_nvenc") + 1] == "-preset"
    assert nv[nv.index("-profile:v") + 1] == c["profile"]
    assert "-crf" not in nv


def test_cut_cmd_without_audio_is_video_only(tmp_path: Path):
    c = cfg()
    outs = [tmp_path / "a-1.mp4"]
    cmd = sd.cut_cmd(c, Path("a.mp4"), ROWS[:1], outs, tmp_path / "g.txt", False, 24.0,
                     "libx264")
    assert "-an" in cmd
    assert "[ao0]" not in cmd


def test_libx264_encoder_threads_come_from_config():
    """x264 threads are the config value: `-threads 0` (auto) is 7x faster than `-threads 1`
    (замер Project2.mp4, 1080p crf 18 veryfast: 15.3 against 107.5 frames/s)."""
    c = cfg()
    args = sd.video_args(c, "libx264")
    assert args[args.index("-threads") + 1] == str(c["encoder_threads"])
    assert args[args.index("-crf") + 1] == str(c["crf"])
    assert args[args.index("-video_track_timescale") + 1] == str(c["timescale"])


def test_nvenc_args_have_no_crf():
    c = cfg()
    args = sd.video_args(c, "h264_nvenc")
    assert "-crf" not in args and "-keyint_min" not in args and "-sc_threshold" not in args
    assert args[args.index("-cq") + 1] == str(c["nvenc_cq"])
    assert args[args.index("-video_track_timescale") + 1] == str(c["timescale"])


def test_nvenc_only_up_to_the_session_limit():
    c = {**cfg(), "vcodec": "h264_nvenc"}
    limit = int(c["nvenc_max_outputs"])
    codec, reason = sd.pick_vcodec(c, limit)
    assert (codec, reason) == ("h264_nvenc", "")
    codec, reason = sd.pick_vcodec(c, limit + 1)
    assert codec == "libx264"
    # the note is in the language of the window: both texts name the numbers
    assert str(limit + 1) in reason and str(limit) in reason
    assert sd.pick_vcodec({**c, "vcodec": "libx264"}, 1) == ("libx264", "")


def big_rows(n: int) -> list[dict]:
    """Scenes of a 2h37m film: n scenes of 200 frames each, contiguous."""
    return [{"Scene Number": i, "Start Frame": i * 200 + 1, "End Frame": i * 200 + 200,
             "Length (frames)": 200} for i in range(1, n + 1)]


def key_list(n: int, fps: float = 30.0, gop: int = 60) -> list[tuple[float, int]]:
    """Keyframe map `keyframe_map` returns: (pts_time, frame number in display order)."""
    return [(i * gop / fps, i * gop) for i in range(n)]


def test_chunk_trim_counts_from_the_seek_keyframe(tmp_path: Path, repo_layout):
    """`-ss` lands on a keyframe <= the scene border, so trim is the distance to the border."""
    c = cfg()
    pts = key_list(1000)                                   # gop 60 at 30 fps = every 2 s
    head, tail = int(c["head_frames"]), int(c["tail_frames"])
    first = sd.plan_chunks(c, Path("v.mp4"), big_rows(1), tmp_path / "out", 30.0,
                           "libx264", True, 0.0, pts)[0]
    # scene 1 border = frame 201 - 1 - head: the last keyframe at or before its pts 6.667 s
    # is 6.0 s = frame 180, so the chunk seeks 6.0 and trims 20 frames
    assert first.seek_s == 6.0 and first.base_frame == 180
    assert first.rows[0]["Start Frame"] - 1 == (201 - 1 - head) - first.base_frame
    assert first.rows[0]["End Frame"] == (400 - 1 + tail) - first.base_frame + 1
    second = sd.plan_chunks(c, Path("v.mp4"), big_rows(2)[1:], tmp_path / "out", 30.0,
                            "libx264", True, 0.0, pts)[0]
    # scene 2 border = frame 400 - head -> pts 13.33 s, keyframe 12.0 s = frame 360
    assert second.seek_s == 12.0 and second.base_frame == 360
    assert second.rows[0]["Start Frame"] - 1 == (401 - 1 - head) - second.base_frame
    assert second.rows[0]["End Frame"] == (600 - 1 + tail) - second.base_frame + 1
    # keyframe map missing (ffprobe failed): the chunk runs from the file head
    assert sd.plan_chunks(c, Path("v.mp4"), big_rows(16), tmp_path / "out", 30.0,
                          "libx264", True, 0.0, [])[0].seek_s is None


def test_chunks_cover_every_scene_exactly_once(tmp_path: Path, repo_layout):
    """Chunks tile the scene list: each clip is encoded by exactly one ffmpeg process."""
    c = cfg()
    rows = big_rows(1623)
    pts = key_list(4800)
    chunks = sd.plan_chunks(c, Path("Project2.mp4"), rows, tmp_path / "Project2", 30.0,
                            "libx264", True, -0.067, pts)
    spans = [(ch.first, ch.last) for ch in chunks]
    assert spans[0][0] == 0 and spans[-1][1] == len(rows) - 1
    for a, b in zip(spans, spans[1:]):
        assert b[0] == a[1] + 1                           # no gap, no overlap
    assert sum(len(ch.rows) for ch in chunks) == len(rows)
    names = [p.name for ch in chunks for p in ch.out_paths]
    assert len(set(names)) == len(rows)
    # every chunk lands on a keyframe at or before its first border, trim = the gap
    for ch in chunks:
        border = int(rows[ch.first]["Start Frame"]) - 1 - int(c["head_frames"])
        assert 0 <= ch.base_frame <= border
        assert int(ch.rows[0]["Start Frame"]) - 1 == border - ch.base_frame


def test_chunk_command_fits_createprocess(tmp_path: Path, repo_layout):
    """A command of 1623 outputs is 330 000 chars: CreateProcess gives WinError 206, 0 files."""
    c = cfg()
    rows = big_rows(1623)
    pts = key_list(4800)
    chunks = sd.plan_chunks(c, Path("Project2.mp4"), rows, tmp_path / "Project2", 30.0,
                            "libx264", True, -0.067, pts)
    assert len(chunks) > 1
    for ch in chunks:
        cmd = sd.cut_cmd(c, Path("Project2.mp4"), ch.rows, ch.out_paths,
                         tmp_path / f"{ch.tag}-graph.txt", True, 30.0, "libx264", ch.seek_s)
        assert len(subprocess.list2cmdline(cmd)) <= sd.CHUNK_CHAR_BUDGET
        assert cmd.count("-/filter_complex") == 1          # one decode per chunk
        assert len(ch.rows) <= int(c["max_outputs"])


def test_nvenc_chunk_stays_under_the_session_limit(tmp_path: Path, repo_layout):
    """GeForce drops NVENC sessions past `nvenc_max_outputs`, so the chunk is smaller."""
    c = {**cfg(), "vcodec": "h264_nvenc"}
    rows = big_rows(1623)
    pts = key_list(4800)
    chunks = sd.plan_chunks(c, Path("Project2.mp4"), rows, tmp_path / "Project2", 30.0,
                            "h264_nvenc", True, -0.067, pts)
    assert all(len(ch.rows) <= int(c["nvenc_max_outputs"]) for ch in chunks)
    assert sum(len(ch.rows) for ch in chunks) == len(rows)


def test_signature_carries_the_cut_version():
    """Clips of an older cutter are recut once without «Do it again»: the signature of the
    cut starts with the cutter version, so a changed clip format cannot be skipped."""
    c = cfg()
    sig = sd.signature(c)
    assert sig.startswith(f"cut={sd.CUT_VERSION}|")
    for key in sd.SIGN_KEYS:
        assert f"{key}=" in sig
    assert sd.signature({**c, "crf": int(c["crf"]) + 1}) != sig


def scene_list(n: int, frames: int) -> list[dict]:
    """n scenes of `frames` frames each, contiguous, as the scene list CSV writes them."""
    return [{"Scene Number": i, "Start Frame": (i - 1) * frames + 1,
             "End Frame": (i - 1) * frames + frames, "Length (frames)": frames}
            for i in range(1, n + 1)]


def test_long_scene_splits_into_equal_parts():
    """13.33 s scene at `max_scene_seconds` 10 -> 2 clips of 200 frames, names with suffix."""
    c = cfg()
    rows = scene_list(1, 400)
    clips = sd.clip_rows(rows, c, 30.0)
    assert [int(r["Length (frames)"]) for r in clips] == [200, 200]
    assert [int(r["Part"]) for r in clips] == [0, 1]
    names = [sd.out_name("v", int(r["Scene Number"]), c, int(r["Part"])) for r in clips]
    assert names == ["v-s001_000.mp4", "v-s001_001.mp4"]


def test_scene_shorter_than_min_is_not_cut():
    c = {**cfg(), "min_scene_seconds": 5.0, "max_scene_seconds": 0}
    rows = [{"Scene Number": 1, "Start Frame": 1, "End Frame": 120, "Length (frames)": 120},
            {"Scene Number": 2, "Start Frame": 121, "End Frame": 420, "Length (frames)": 300}]
    clips = sd.clip_rows(rows, c, 30.0)                      # 4 s + 10 s при 30 fps
    assert [int(r["Length (frames)"]) for r in clips] == [300]
    assert int(clips[0]["Part"]) == -1                       # целая сцена: суффикса нет
    assert sd.out_name("v", int(clips[0]["Scene Number"]), c, -1) == "v-s002.mp4"


def test_split_keeps_every_frame_exactly_once():
    """Parts of a scene tile its frames: the merge offsets are the clip durations, so a
    part shorter than the scene would leave a hole at the seam."""
    c = cfg()
    rows = scene_list(20, 450)                              # 15 s scenes, split into 2
    clips = sd.clip_rows(rows, c, 30.0)
    assert len(clips) == 40
    by_scene: dict[int, list[dict]] = {}
    for r in clips:
        by_scene.setdefault(int(r["Scene Number"]), []).append(r)
    for scene, parts in by_scene.items():
        src = next(r for r in rows if int(r["Scene Number"]) == scene)
        assert sum(int(r["Length (frames)"]) for r in parts) == int(src["Length (frames)"])
        for a, b in zip(parts, parts[1:]):
            assert int(a["End Frame"]) + 1 == int(b["Start Frame"])
        assert int(parts[0]["Start Frame"]) == int(src["Start Frame"])
        assert int(parts[-1]["End Frame"]) == int(src["End Frame"])


def test_no_part_is_longer_than_the_limit():
    """The last part used to carry the remainder of the division: 32055 frames at the VFR
    59.94 fps, `max_scene_seconds` 10, k = 54, floor span 592 -> the last part 631 frames
    = 10.53 s, past the limit (measured on `1 (25).mp4`). `span = ceil(Length/k)` gives
    the remainder to the last part, which is then the shortest of them.
    """
    fps = 60000 / 1001
    c = {**cfg(), "max_scene_seconds": 10.0}
    rows = [{"Scene Number": 1, "Start Frame": 1, "End Frame": 32055,
             "Length (frames)": 32055}]
    clips = sd.clip_rows(rows, c, fps)
    lengths = [int(r["Length (frames)"]) for r in clips]
    assert len(clips) == 54
    assert sum(lengths) == 32055
    assert max(lengths) <= 10.0 * fps


def test_a_part_longer_than_the_limit_is_reported(tmp_path, monkeypatch):
    """Every clip is measured, and a part must stay inside `max_scene_seconds`: 315 frames
    at 30 fps = 10.5 s at the limit 10 s is a problem, 300 frames = 10 s is not."""
    import yofunscripter.pipeline.funscript_concat as fcon

    c = {**cfg(), "max_scene_seconds": 10.0}
    fields = {"fps": 30.0, "pix_fmt": "yuv420p", "timescale": int(c["timescale"]),
              "frames": 315, "start_ms": 0.0, "acodec": c["audio_codec"],
              "sample_rate": int(c["audio_rate"]), "channels": int(c["audio_channels"]),
              "audio_ms": 10480, "video_ms": 10500, "duration_ms": 10500}
    monkeypatch.setattr(fcon, "probe", lambda path, cfg: dict(fields))
    monkeypatch.setattr(sd, "keyframes", lambda cfg, path: [0.0, 2.0, 4.0])
    monkeypatch.setattr(sd, "min_dts", lambda cfg, path: 0.0)
    monkeypatch.setattr(sd, "box_order", lambda path: ["ftyp", "moov", "mdat"])
    clip = tmp_path / "v-s001_000.mp4"
    clip.write_bytes(b"")
    _, problems = sd.check_clips(c, [(clip, 315)], 30)
    assert any("max_scene_seconds" in line for line in problems)
    fields.update(frames=300, video_ms=10_000, audio_ms=9_980, duration_ms=10_000)
    _, problems = sd.check_clips(c, [(clip, 300)], 30)
    assert problems == []


def vfr_times() -> list[float]:
    """The pts map of `1 (17).mp4` (VFR): 270 frames at the avg 24.073 fps, then regions at
    30 fps, keyframes every 90 frames = 3.003 s. The border frame 348 lives at pts 12.429 s."""
    times = [i / 24.073 for i in range(270)]
    times += [9.826478 + (i - 270) / 30.0 for i in range(270, 600)]
    return times


def test_window_frames_count_the_window_by_time():
    """The `fps` filter writes frames by the TIME of the window, so the expected count comes
    from the pts map: the 103-frame window of `1 (17)-s016` is 3.43 s of 30 fps = 103 frames,
    while `Length * target_fps / avg_fps` = 128 frames (measured diff 37, tolerance 2).
    """
    times = vfr_times()
    assert sd.window_frames(times, 348, 103, 30, 24.073) == 103
    # the slow region duplicates frames at the target: 100 frames of 24.07 fps = 4.15 s = 125
    assert sd.window_frames(times, 100, 100, 30, 24.073) == 125
    # window past the end of the file: the last frame lives as long as the one before it
    last = len(times) - 10
    assert sd.window_frames(times, last, 20, 30, 24.073) == round(
        (times[-1] + (times[-1] - times[-2]) - times[last]) * 30)
    # no pts map (ffprobe failed): the avg-fps formula
    assert sd.window_frames([], 0, 100, 30, 24.073) == round(100 * 30 / 24.073)


def test_chunk_seek_is_the_pts_of_the_border_frame(tmp_path, repo_layout):
    """`-ss` must land on a keyframe at or BEFORE the pts of the border frame. On VFR the
    avg-fps time of frame 348 is 14.54 s, and the last keyframe <= that is 12.829 s = frame
    360 = AFTER the border: `max(0, ...)` clamps the window to the keyframe, the clip starts
    12 frames late and comes out 91 frames for a 103-frame scene (measured `1 (17).mp4`).
    """
    c = cfg()
    times = vfr_times()
    keys = [(6.823478, 180), (9.826478, 270), (12.829478, 360), (15.832478, 450)]
    rows = [{"Scene Number": 16, "Start Frame": 349, "End Frame": 451,
             "Length (frames)": 103}]
    ch = sd.plan_chunks(c, Path("v.mp4"), rows, tmp_path, 24.073, "libx264", True, 0.0,
                        keys, times)[0]
    assert ch.seek_s == 9.826478 and ch.base_frame == 270
    assert ch.rows[0]["Start Frame"] - 1 == 348 - 270        # the window starts at the border
    assert ch.rows[0]["End Frame"] - ch.rows[0]["Start Frame"] + 1 == 103
    # without the pts map the avg-fps estimate is used, and the base lands past the border
    old = sd.plan_chunks(c, Path("v.mp4"), rows, tmp_path, 24.073, "libx264", True, 0.0,
                         keys)[0]
    assert old.base_frame == 360 and old.rows[0]["Start Frame"] == 1


def test_parts_get_their_own_chunk_names(tmp_path: Path, repo_layout):
    """plan_chunks writes the suffix: the sidecar of a part is found by the clip name."""
    c = cfg()
    clips = sd.clip_rows(scene_list(20, 450), c, 30.0)
    pts = key_list(400)
    chunks = sd.plan_chunks(c, Path("v.mp4"), clips, tmp_path / "out", 30.0, "libx264",
                            True, 0.0, pts)
    names = [p.name for ch in chunks for p in ch.out_paths]
    assert len(set(names)) == len(clips)
    assert "v-s001_000.mp4" in names and "v-s001_001.mp4" in names
    assert sum(len(ch.rows) for ch in chunks) == len(clips)
    # each chunk stays under the max_outputs limit, so the command fits CreateProcess
    assert all(len(ch.rows) <= int(c["max_outputs"]) for ch in chunks)

def test_no_cuts_gives_one_whole_scene_that_splits_by_max(monkeypatch, tmp_path):
    """detect() with start_in_scene=True turns a cut-free video into one full scene, and
    clip_rows splits it by max_scene_seconds (no min_scenes guard)."""
    import scenedetect
    from scenedetect.common import FrameTimecode
    seen = {}

    def fake_detect(path, detector, **kw):
        seen.update(kw)
        return [(FrameTimecode(0, 25.0), FrameTimecode(500, 25.0))]

    monkeypatch.setattr(scenedetect, "detect", fake_detect)
    c = cfg()
    rows = sd.detect_scenes(tmp_path / "v.mp4", c)
    assert seen.get("start_in_scene") is True
    assert len(rows) == 1 and rows[0]["Start Frame"] == 1 and rows[0]["End Frame"] == 500
    clips = sd.clip_rows(rows, {**c, "min_scene_seconds": 3.0, "max_scene_seconds": 10.0}, 25.0)
    assert len(clips) == 2
    assert all(cl["Length (frames)"] / 25.0 <= 10.0 for cl in clips)
