# TODO

State of the project, in the order of what is left.

## Verified (measured, not assumed)

- **Stage 1 (cut scenes)** end to end. Synthetic 3-scene source: clips of 125 frames each
  (forced re-cut: 3 clips, progress 15 s = 15 s, no progress files left in the output
  folder). Real 1080p source `11 (2).mp4`: scenes of 78 / 1706 / 533 frames came out
  exactly as the scene list, `time_base 1/30000`, moov before mdat, min dts 0, checks clean.
  The cut is one ffmpeg process per video with `-/filter_complex <file>`: `split=N`, trim by
  frame numbers, `fps=target_fps`, `scale/pad/setsar` to the target size, AAC audio — the
  clip is normalized once, here (unit-tested; the normalized clips of a real cut have not
  been measured in this app yet). The graph and the progress file live in `work/`, the
  output folder keeps only clips.
- **Stage 2 (funscripts)** end to end on 3 real clips: ticks 297 / 102 / 75, the progress
  meter finished at 2699 frames = the sum of the frames of the clips.
- **Stage 3 (merge)** end to end: 1 real clip (18 s) -> `result.mp4` + `result.funscript`
  with 32 checks `PASS`, 0 fails (payload rules, target format, `time_base 1/30000`,
  monotonic PTS, last tick 18421 = video duration, ticks 75 = 75 - 0 + 0), progress
  18 s = 18 s of source video. The freshness rule was seen working: a clip copied with a
  newer mtime was rejected because its sidecar was older. The merge is now `-c copy` on the
  clips **in place** (the normalization moved to the cut, so the merge encodes and copies
  nothing): the path is unit-tested, and it has not been run against real clips in this app
  — the design and the numbers are measured in `D:\Java\yolo` (concat copy of normalized
  clips, dts of the final = 0, container tail = AAC priming only).
- **Scene lengths (min / max) end to end on a real source.** `1 (25).mp4` (605 s, VFR 59.94 fps)
  with `min_scene_seconds` 3.0 / `max_scene_seconds` 10.0: 11 scenes → 64 clips (5 whole scenes,
  59 parts `name-sNNN_MMM.mp4`), every clip measured: tail 0, start 0, frame count of the window
  exact, nothing shorter than 3 s, longest part 9.9 s. The last part of a split scene used to
  carry the remainder of `Length // k` and came out 10.5 s at the 10 s limit, so the part is
  `ceil(Length / k)` frames (`CUT_VERSION = 4`) and `check_clips` reports a part past the limit.
  Stage 2 on those 64 clips: 59 sidecars written, 5 `empty`
  (`low_amplitude,low_coverage,no_periodicity,weak_detections`), 0 errors, 460 s on the CPU.
  Stage 3 on 59 clips: 32 checks `PASS`, 0 fails, container 581288 ms against the sum of the
  clip video durations 581286 ms (2 ms), last tick 581288 = container, the parts of every scene
  are adjacent in the merged order. The selection thresholds are per scene: the waves of a scene
  are the sum of the waves of its parts, so a scene enters the merge with all its parts or with
  none (the per-clip filter dropped one part and made a hole at the seam).
- **VFR sources: the cut window is measured by pts, and `-ss` lands on the pts of the border.**
  `1 (17).mp4` (741.7 s, avg 24.073 fps, keyframes every 90 frames) with 3.0 / 10: the clip of
  scene 16 came out 91 frames for a 103-frame scene. Two formulas were wrong. The expected frame
  count was `Length * target_fps / avg_fps` = 128, while the `fps` filter writes frames by the
  TIME of the window (the scene runs at 30 fps locally, 3.43 s = 103 frames), so `window_frames`
  counts the window in the pts map (`frame_times`). And `-ss` sought the keyframe at
  `start_time + start0 / fps` = 14.54 s, whose last keyframe (12.829 s) is frame 360, AFTER the
  border frame 348 (pts 12.429 s): `max(0, ...)` clamped the window to the keyframe, so the clip
  started 12 frames late. `plan_chunks` seeks by `times[start0]`, which puts the base at or
  before the border (`CUT_VERSION = 5`). Re-cut: 88 clips (68 parts), every clip measured — tail
  0, start 0, frame count of the window exact (diff 0), longest 9933 ms at the 10 s limit,
  shortest 3100 ms. Stage 2 on 88 clips: 68 sidecars, 20 `empty`, 0 errors, 490 s on the CPU.
  Stage 3 on 56 kept clips: 32 checks `PASS`, 0 fails, container 464955 ms = the sum of the clip
  video durations 464933 + 22 ms (the AAC priming), last tick 464955 = container, the parts of
  every scene are adjacent (`broken {}`).
- **Cancel** in the window (offscreen, Qt only, no CPU work): each card has the square
  (`QPushButton#mediaDanger`) in the top right corner of its title line, it is enabled
  only while a run is going, `_cancel()` with no worker does nothing, and `_cancelled`
  writes `⛔ Merge: stopped by the user` to the console and the status line and unlocks
  the buttons. Cancel kills the registered ffmpeg children and stops the stage at the
  loop boundaries (video, clip, progress hook); the detect pass of stage 1 decodes
  in-process (PySceneDetect), so it is not interruptible — the stage stops right after it.
- 119 unit tests pass (2 s, no ffmpeg, no torch): settings (atomic save, backup,
  clamping, the default theme `neon`), the updater (release parsing, version compare,
  SHA-256, resume of a partial download, `Cancelled` out of the download loop with the
  bytes on disk kept), the language catalogues (same keys, same placeholders, no code words
  in the interface texts, every `tr("key")` of the source present in both languages), the
  `.funscript` pairing rule (paired by name, missing counted, an older file rejected and
  named with the stage that fixes it), the progress meter,
  the cut graph (one split, frame trim, normalization to the target, NVENC session limit,
  one thread per x264 encoder, a part of a split scene inside `max_scene_seconds`), the merge
  selection (filters, five order modes, the scene as the unit of the thresholds — a split scene
  is taken with all its parts or with none, and its parts stay adjacent in the merged order),
  reproducible random), the clip rules the merge refuses (`check_concat_inputs`), the length of
  the merged file against the sum of the clips, the concat list written in the work dir with the
  clips read in place, the cancel token
  (kill of live children, `Cancelled` out of the ffmpeg runner), the packaged layout.
- **The window, checked offscreen** (`tools/smoke_window.py`): the default theme is neon
  (window palette read `#0e0e1a`), the default language is English, every control has a
  tooltip (67 in the window), the folder fields keep `minWidth 220` and the labels the
  floor of their text, the minimum window is `875x548`, the app opens the window maximized
  (the startup calls `showMaximized`) and the window is never clamped (`maximumHeight` is
  the Qt ceiling in both states), the log is closed at start, and the window is rubber in
  height: in a `1280x1000` window the gaps between the cards read 454 px while every card
  keeps its `sizeHint` height, opening the log takes more of the room than a gap (213 px
  of log against 48 px of gap) and keeps the size of the window, closing it gives the room
  back to the gaps and does not shrink the window, and a small window with the log open
  asks for the height of its content (`548` px), the log never under its readable 60 px;
  «Open console» ⇄ «Close console» is one button of the row, the row carries no word
  «Console», «Clear» is on the row only while the log is on screen, the play arrow and the
  square of a stage sit in the top right corner of the title line of a card, the title and
  the hint of a card share one line, every hint is one line of text, «Check for updates»
  and «Help» stand on the row of the settings buttons
  (`Help` opens `github.com/flynet/yoFunscripter/issues`), no button clips its text (29
  buttons measured), the order combo shows the meaning of the order that is chosen, and no
  text of the catalogues says `sidecar`, `tick_rate`, `ffmpeg`, `torch`. The console lines
  of all three stages are in the language of the window.
- **The window** in the real (windows) platform: title `yoFunscripter 1.0.0`, Main/Settings
  tabs, three stage cards with the folder rows, the progress panel with the gradient bar
  and the `60% · 7200 s of 12000 s · ETA · elapsed` line, the console, the merge options,
  the settings page. Cyrillic and Latin both render; the screenshots in `assets/screenshots`
  are the real window (`tools/make_screenshots.py`).
- **The settings page applies the form by the «Save» button** (the pattern of PyDownload):
  measured offscreen with `C:\Users\Home\AppData\Local\Temp\opencode\probe_save.py` (Qt only,
  no CPU work): changing the widgets writes nothing; `Save` writes
  `settings.json` at once, applies the colour scheme immediately (window palette read
  `#fff6e0` for cartoons), prints «Settings are saved: a restart applies the language and
  the theme» when the language differs; `Revert` returns the widgets to the saved values;
  `Reset model` + `Save` writes the empty model path; `Restart` is enabled only when the
  chosen language is not the running one, and `restart_command()` is
  `python -m yofunscripter` in the source tree, the `.exe` in the frozen build.

- **The packaged build**: `build.ps1` ran on this machine. PyInstaller onedir produced
  `dist\yoFunscripter\` (908 MB unpacked) with `_internal` (torch 2.15.0+cpu 373 MB with
  `torch_cpu.dll`, torchvision, ultralytics 8.4.218 with `engine/nn/trackers/cfg/data`,
  cv2, scenedetect 0.7.3, PySide6), the static `ffmpeg.exe` + `ffprobe.exe` of
  `tools\ffmpeg` inside `_internal\bin`, `models\best.pt`, `configs\`, `assets\icon.ico`;
  the .exe file properties read `ProductVersion 1.0.0`, `CompanyName flynet`; Inno Setup
  produced `dist\install\YoFunscripter-Setup-1.0.0.exe` (228 MB) with its `.sha256`, in the
  exact case of the updater contract.
- The shared BtbN build (`D:\ffmpeg\bin`, ffmpeg.exe + `avcodec-*.dll`) starts only next to
  its DLLs: shipped alone it dies on the user machine with `0xC0000135`
  (STATUS_DLL_NOT_FOUND). `build.ps1` runs the shipped binaries with a PATH of Windows
  only, so a shared build stops the build, and `binaries_state()` reports the same code in
  the window.
- The packaged window starts and shows the settings row: `dist\yoFunscripter\yoFunscripter.exe`
  runs 40 s in the offscreen platform, 92 MB of memory, `settings.json` is written to
  `%APPDATA%\YoFunscripter`; on the real (windows) platform the window opens and the Settings
  tab shows the row «Сбросить / Перезапустить / Сохранить» (the captured window is
  `C:\Users\Home\AppData\Local\Temp\opencode\packaged-settings.png`), with the model
  placeholder pointing at `_internal\models\best.pt` of the bundle. The compiled modules of
  the PYZ inside the `.exe` contain `settings_save`, `settings_revert`,
  `settings_restart`, `save_requested`, `restart_requested`, `_apply_settings`,
  `_restart_app`, `restart_command`, `startDetached`, `Сохранить`, `Сбросить`,
  `Перезапустить`, so the frozen build is the code of the source tree.

- **The imports of the frozen build.** `tools/selftest.py` + `tools/selftest.spec` build
  the same packages as `yofunscripter.spec` without Qt and run in the frozen build:
  `torch 2.15.0+cpu` (cuda False), `cv2 5.1.0`, `scenedetect 0.7.3`,
  `ultralytics 8.4.218`, `models/best.pt` loads with 5 classes, `OK`, exit 0. So the
  lazy imports of stage 2 (`import torch`, `from ultralytics import YOLO`) are complete
  in the packaged build.

- **The models of the build: `model_v2.pt` is the default.** `best.pt` is gone; `models/`
  ships `model_v2.pt` (default) and `model_v1.pt`. The name is written once, as
  `MODELS_DIR` + `DEFAULT_MODEL` in `config/constants.py`, and the places that name a model
  are checked against it: `configs/funscript.yaml` (`weights: models/model_v2.pt`), the
  layout defaults (`pipeline/paths.py`, `config/paths.py`), `tools/selftest.py` (loads
  **every** `models/*.pt` and fails the build when `model_v2.pt` is missing), and the
  catalogues: `model_default` and `model_tip` name `model_v2.pt` in EN and RU. The GUI keeps
  one field: **Browse** opens the folder of the build so both models are seen, an empty field
  is the default, **Default model** writes the empty field; a model file that is not on the
  disk stops stage 2 with the message naming the path. `pytest` is 124 passed, and `best.pt`
  is left only in the entries above, which measure the builds of `v1.0.0`-`v1.1.0`.
  `dist\selftest\selftest.exe` prints `model model_v1.pt 5550533 classes 5 optional` and `model
  model_v2.pt 5550533 classes 5 default`, `OK`. `build.ps1 -Cuda` is measured: the CUDA build of
  `1.2.0` is `dist\install\YoFunscripter-Setup-1.2.0.exe` of `1803.9` MB with SHA-256
  `723c1884b90b4acd17370e36ebcc417dcf5d50818b270bcd047c28ea171e015f`, uploaded to the release `v1.2.0`
  with its `.sha256` (`tools\publish_upload.ps1`); `cudart64_12.dll` is in the build, and both models of
  `5 550 533` bytes are in `_internal\models`. **Not measured yet:** the stages inside the packaged app
  and its install on a clean machine.

- **Which model of the build is the stronger one.** Both weights are one architecture: `2 555 512`
  parameters, `5 550 533` bytes, 5 classes, `imgsz 1024`, one `data.yaml`, so the inference costs
  the same in both; `model_v1.pt` is the training run `exp021` of 2026-11-24, `model_v2.pt` is
  `exp023` of 2026-11-26. The record inside the files: `model_v1.pt` precision `0.9046`, recall
  `0.7791`, `mAP50 0.8565`, `mAP50-95 0.5751`; `model_v2.pt` precision `0.8599`, recall `0.8216`,
  `mAP50 0.8608`, `mAP50-95 0.5835` — `model_v2.pt` misses less and is more exact, and it answers
  with more false boxes. On `1133` sampled frames of ten real clips of `D:\Java\yolo\video_source`
  (every 5th frame, `conf 0.20`) the top confidence of `model_v2.pt` is `0.780` against `0.759`, the
  box is steadier from frame to frame (IoU `0.658` against `0.654`), and the count of frames with a
  detection is the same (`1078` against `1080`). Stage 2 of the same ten clips (`189.5` s of video,
  RTX 4060, GPU, force): `model_v2.pt` writes `555` ticks in `117.0` s, `model_v1.pt` `529` ticks in
  `113.5` s — `model_v1.pt` is `3%` faster, because it detects fewer objects (`78` tracks against
  `70`). `model_v2.pt` covers the movement better (its coverage is higher on `7` of the `9` clips
  that wrote ticks), its curve is denser (`2.71` beats/s against `2.58`) and has fewer dead
  stretches (the worst gap between beats is `1667 ms` against `3333 ms`); `model_v1.pt` gives the
  bigger amplitude on `5` clips (`11 (6)-s005`: `143.8 px` against `98.5 px`). The default of the
  build, `model_v2.pt`, is the model that finds more and leaves less silence.

- **The default of the build is `model_v3.pt`.** `models/` ships three weights of
  `5 550 533` bytes: `model_v3.pt` (default), `model_v2.pt`, `model_v1.pt`; `model_v3.pt` is
  the training run `exp024` of 2026-12-03 (`sha256 3d448e6c9cd08a8a465b0b19cfe1591343708d0c3b95d155237e208516736991`),
  `model_v2.pt` is `exp023`, `model_v1.pt` is `exp021`. The three runs have the same args
  (`113` keys of `args.yaml` are identical) and only the data grew: `6181` train images of
  `26.11` are `7863` now, the val set is `1071` images where it was `854`, and the label files
  were rewritten on `03.12`. So the metrics `exp024` printed at its own training
  (`mAP50 0.865`, `mAP50-95 0.5832`, recall `0.811`) are not comparable with `exp023`, and the
  three models were measured on **one** val set of `531` images and `1687` instances
  (`imgsz 1024`, RTX 4060): `model_v1.pt` `P 0.9092 R 0.7616 mAP50 0.8364 mAP50-95 0.5740`;
  `model_v2.pt` `0.8584 0.8055 0.8531 0.5800`; `model_v3.pt` `0.9112 0.8093 0.8680 0.5859` —
  `model_v3.pt` is the best on all four, per class it wins `breasts` (`0.611`), `buttocks`
  (`0.556`), `vulva` (`0.474`) and loses a little on `penis` (`0.539` against `0.547`) and `face`
  (`0.750` against `0.755`). Inference is the same (`4.3` ms per image against `4.2`).

  On `1133` sampled frames of the same ten clips (every 5th frame, `conf 0.20`, `imgsz 640`):
  top confidence `model_v3.pt` `0.745` (`model_v2.pt` `0.781`), the box it steadies
  (`IoU 0.668` against `0.665`), `2.15` detections per frame, and the strong detections
  (`conf >= 0.40`) by class: `face 1571; breasts 331; buttocks 15; vulva 149; penis 377` against
  `face 1610; breasts 270; buttocks 8; vulva 56; penis 398` of `model_v2.pt` — `model_v3.pt`
  finds the rare classes `2.6` times more often. Its one weak clip is `11 (9)-s014`, where its
  top confidence is `0.548` against `0.820` and it detects in `144` frames of `198` against `184`.

  Stage 2 of a **64-clip** bench (`1037.6` s of video, stratified over `11 (5)`-`11 (9)`, clips
  of `5-83` s, RTX 4060, GPU, force): `model_v3.pt` `3198` ticks, mean coverage `0.774`, mean
  gap between beats `323` ms, `688` s, `54` clips written and `10` empty; `model_v2.pt` `3168`,
  `0.764`, `381` ms, `655` s, `56` and `8`; `model_v1.pt` `3215`, `0.766`, `378` ms, `741` s,
  `55` and `9`. `model_v3.pt` has the best mean coverage and the densest tempo, and a gap of
  `1500 ms` or more between beats appears in `12` of its clips against `9` for `model_v2.pt` and
  `7` for `model_v1.pt`: it is stronger on average and less reliable on the hard tail. Its
  chosen track is the moving body part more often: `face 34, vulva 10, penis 5, breasts 3,
  buttocks 3` against `face 41, vulva 6, penis 4, buttocks 3, breasts 2` of `model_v2.pt` and
  `face 45` of `model_v1.pt`. `model_v3.pt` is `1.2%` slower than `model_v2.pt` when the CUDA
  context is warm (`119.7` s against `118.3` s of the same ten clips); the `157.8` s measured
  first was the cold start of the first run in the process, not the model.

  `pytest` is 124 passed: `tests/test_paths.py` guards `configs/funscript.yaml`,
  `tools/selftest.py`, both catalogues and the layout against `DEFAULT_MODEL`, and
  `test_the_models_of_the_build_exist` checks the three weights. The selftest of the frozen build
  (`dist\selftest\selftest.exe`) prints the three weights and marks the default:
  `torch 2.14.1+cu126 cuda available True cuda runtime 12.6`, `device NVIDIA GeForce RTX 4060
  Laptop GPU`, `model model_v1.pt 5550533 classes 5 optional`, `model model_v2.pt 5550533
  classes 5 optional`, `model model_v3.pt 5550533 classes 5 default`,
  `gpu inference ok, detections 0`, `OK`.

- **The release `v1.3.0`.** `build.ps1 -Cuda` writes `src\yofunscripter\_version.py` as `1.3.0`
  from `git describe --tags` and produces `dist\install\YoFunscripter-Setup-1.3.0.exe` of
  `1 896 247 848` bytes (`1808.4` MB) with SHA-256
  `99dfd4cdd4987e35ba703db853f86a5fa7cd58c6caa30ccafefb0020f1cff529`. The tag `v1.3.0` is pushed
  first, `tools\publish_release.ps1` creates the release (id `470235348`) from
  `build\release-notes-1.3.0.md`, and `tools\publish_upload.ps1` answers `201` for
  `YoFunscripter-Setup-1.3.0.exe` (asset `836381294`) and its `.sha256` (asset `836391988`). The
  build is the CUDA one: `cudart64_12.dll` is in `_internal\torch\lib`, the venv has
  `torch 2.14.1+cu126`, and the three weights of `5 550 533` bytes are in `_internal\models`. The
  CI release build is `success`: its CPU installer stays an artifact and its last step finds the
  CUDA installer in the release. The updater chain against the published release, measured
  unauthenticated: `fetch_release()` → `1.3.0` (tag `v1.3.0`, date `2026-12-05`), `is_setup` True,
  `has_installer` True, the asset size `1 896 247 848` equals the local file byte for byte, the
  published `.sha256` is `99dfd4cdd4987e35ba703db853f86a5fa7cd58c6caa30ccafefb0020f1cff529`, the
  digest of the local installer is the same and `verify()` is True,
  `is_newer("1.2.0", "1.3.0")` True, `is_newer("1.3.0", "1.3.0")` False, and the app of `1.3.0`
  asks for nothing: `is_newer("1.3.0", VERSION)` is False. **Not measured:** the stages inside the
  packaged app, its install on a clean machine, and the model field of the packaged settings
  showing `model_v3.pt` in the placeholder.

- **The release `v1.4.0`.** `build.ps1 -Cuda` writes `src\yofunscripter\_version.py` as `1.4.0`
  from `git describe --tags` and produces `dist\install\YoFunscripter-Setup-1.4.0.exe` of
  `1 896 396 796` bytes (`1808.5` MB) with SHA-256
  `eddb4fc3e84a48ce78a734778aa42607883aaeff7991e529629213f0abb3d8a8`. The tag `v1.4.0` is pushed
  first, `tools\publish_release.ps1` creates the release (id `486953709`) from
  `build\release-notes-1.4.0.md`, and `tools\publish_upload.ps1` answers `201` for
  `YoFunscripter-Setup-1.4.0.exe` (asset `897742593`) and its `.sha256` (asset `897756376`). The
  build is the CUDA one: `torch 2.14.1+cu126` and `torchvision 0.29.1+cu126` in the venv. The
  CI release build is `success`: its CPU installer stays an artifact and its last step finds the
  CUDA installer in the release. The updater chain against the published release: `fetch_release()`
  gives `1.4.0` (tag `v1.4.0`), the asset size `1 896 396 796` equals the local file byte for
  byte, the published `.sha256` is `eddb4fc3e84a48ce78a734778aa42607883aaeff7991e529629213f0abb3d8a8`,
  the digest of the local installer is the same and `verify()` is True,
  `is_newer("1.3.0", "1.4.0")` True and `is_newer("1.4.0", "1.4.0")` False. **Not measured:** the
  stages inside the packaged app and its install on a clean machine.

## Left

- **The new cut and merge on real video.** Stage 1 writes normalized clips (target fps,
  size, timescale, AAC), stage 3 concatenates them in place with `-c copy`. The numbers are
  measured in `D:\Java\yolo`; in this app the run must be seen on real sources: a cut with
  `cuda` (NVENC) and a cut with `cpu` (libx264), a merge of several clips (checks PASS, the
  duration of the final = the sum of the clips, the last tick = the duration), and «Cancel»
  pressed in the middle of a cut, of a tracking run and of a concat.

- **One run inside the packaged app.** `dist\` and `dist\install\YoFunscripter-Setup-1.0.0.exe`
  are rebuilt after the «Save» row (228.4 MB, SHA-256
  `7cc86494389a1f21e8ba3e08a0f1c2a1d6af3da03991f06964516813858d733c`). The stage code inside
  the frozen build has not been driven: the selftest proves the imports and the model, the
  ffmpeg calls and the worker threads are the same code the source runs, and the source is
  measured end to end. The install of `YoFunscripter-Setup-1.0.0.exe` on a clean machine has
  not been done.
- **The updater against the repository.** The releases `v1.0.0` and `v1.0.1` exist
  (`https://github.com/flynet/yoFunscripter/releases`) with the assets
  `YoFunscripter-Setup-<version>.exe` and `YoFunscripter-Setup-<version>.exe.sha256`; the
  digest `build.ps1` writes equals GitHub's own digest of the asset, so `verify()` has the
  right expectation. The repository is **public** (the owner flipped it with the API:
  `visibility=public`, measured `private=True` before and `private=False` after), so the app
  needs no token:
  - `releases/latest` answers 200 without a token (measured);
  - `browser_download_url` gives the file without a token. The whole chain against the real
    public release 1.0.1 is measured unauthenticated: `fetch_release` → `1.0.1`,
    `is_newer("1.0.0", "1.0.1")` → True, the installer downloaded byte for byte (239407095
    bytes, 229 chunk reports), the SHA-256 of the release asset matched the file, the command
    is `setup.exe /SILENT /SUPPRESSMSGBOXES /CLOSEAPPLICATIONS /NORESTART` with
    `DETACHED_PROCESS` (the installer was not launched, `Popen` was stubbed);
  - the code that reads a private repository is kept: the token of
    `YOFUNSCRIPTER_GITHUB_TOKEN` (a read-only fine-grained PAT) is sent when the environment
    has one, and the release, the digest and the installer are read through the API address
    of each asset with it (measured against the private release 1.0.1: `browser_download_url`
    answered 404, the API asset address with `Accept: application/octet-stream` gave the
    file);
  - `YOFUNSCRIPTER_UPDATE_API` aims the check at a local fixture
    (`tools/update_fixture.py`) to test the chain end to end without any network. The flow
    inside the window is measured with the fixture as 1.0.3 against the app of 1.0.2: the
    status line becomes `A new release 1.0.3 is available (2026-11-25)`, the window opens
    the dialog itself, the real download thread writes 3145728 bytes with the bar at 100,
    the SHA-256 of the downloaded file equals the published one, and the file lands in the
    app data (`<app data>/yoFunscripter/updates/`), not in a user folder. The installer of
    the fixture is never launched: the fixture file is not an installer.
  - **The dialog has two buttons, «Обновить» and «Закрыть»** (measured offscreen with
    `smoke_update103.py` and a stubbed download): «Обновить» starts the download and, when
    the file lands and the digest matches, starts the installer and the program leaves.
    While the file comes, the same button reads «Отмена» (the red `QPushButton#danger`
    style of the stage cards), «Закрыть» is disabled, the bar and the `N / M MB` line follow
    the real bytes; pressing it stops the download at the next megabyte, the bytes already
    on disk stay, and the next «Обновить» continues from that byte. «Закрыть» during the
    download stops it and the window leaves when the thread ends. The texts in English read
    `Update` and `Close`. Pressing the button of a window that is not running starts the
    download again.
  The CI workflows have run on GitHub: `ci.yml` (Tests) is green on every push, and
  `release.yml` (Release build) ran on the release event of `v1.0.5` and attached its CPU
  installer, which is removed after the local CUDA upload.
- **The CUDA build and release 1.0.2.** `https://github.com/flynet/yoFunscripter/releases/tag/v1.0.2`
  (release id `457813468`) carries `YoFunscripter-Setup-1.0.2.exe` (asset id `790659388`,
  1793830265 bytes, SHA-256
  `72b2209121a35d5e689981f0830c20a5e587d36ecd5ffc6949c5876abf5d650b`) and its `.sha256`
  (asset id `790669130`, 96 bytes); the tag is moved to the commit the build was made from
  (`886e162`). The published chain without a token is measured: `api_url` →
  `releases/latest` of the repository, the release reads `1.0.2`, `is_setup` True, the
  download URL is `browser_download_url`, `is_newer("1.0.1", "1.0.2")` True and
  `is_newer("1.0.2", "1.0.2")` False, the SHA-256 of the release asset equals the digest of
  the file in `dist\install` and `verify()` is True, the sizes are equal byte for byte, the
  chunked reader is exercised on the 96-byte asset, the command is
  `setup.exe /SILENT /SUPPRESSMSGBOXES /CLOSEAPPLICATIONS /NORESTART` with `creationflags`
  `0x8` = `DETACHED_PROCESS`, and `Popen` is stubbed so the installer is never launched. The
  installer 1.0.2 has not been installed and run on a machine (the install and the device
  `cuda` in the settings are for the user).
- **The release 1.0.5.** `https://github.com/flynet/yoFunscripter/releases/tag/v1.0.5`
  (release id `458342774`, notes `build\release-notes-1.0.5.md`) carries
  `YoFunscripter-Setup-1.0.5.exe` (asset id `792279488`, 1710.8 MB, SHA-256
  `ca0a22b34210c1f6fc5f3acf20304b266b1b64dcf86b8dfa9816162fa448653e`) and its `.sha256`
  (asset id `792291898`). The tag `v1.0.5` is pushed first, `build.ps1 -Cuda` writes
  `_version.py` from `git describe --tags` and compiles the installer. `Invoke-RestMethod`
  on the release POST answered 500 and 502, so the release was created by
  `curl.exe --data-binary @body.json` (201); `publish_release.ps1` itself was broken by
  comment lines without `#` before `param` (`MissingArgument`) and is fixed. The CI release
  build attaches its CPU installer with the same name, so the CPU asset is removed after the
  local upload and the release keeps one setup file. The action
  `softprops/action-gh-release@v2` is measured to delete the assets that are already on the
  release (`append_by_default` is `false` by default): the CI run of `v1.0.5` erased the
  CUDA installer and its `.sha256` that had been uploaded first, so the action is set to
  `append_by_default: true` and `publish_upload.ps1` must run after the CI build is
  finished. The watcher that waits for the CI run and deletes its CPU assets is
  `C:\Users\Home\AppData\Local\Temp\opencode\watch_ci.ps1`.
- **The CUDA build.** `build.ps1 -Cuda` was run once and produced a CPU build: `uv pip
  install` without `--reinstall` printed `Audited 2 packages` and changed nothing (the CPU
  wheels already satisfy the requirement), and `uv run pyinstaller` syncs the project, so it
  put the CPU wheels back over the cu126 wheels (the build carried
  `torch-2.15.0+cpu.dist-info`). `build.ps1` now uses `uv pip install --reinstall` and
  `uv run --no-sync`, and stops the build when the venv does not have the cu126 wheels (the
  control caught the first attempt). A probe process of the venv that is still running locks
  `numpy.libs` and the install fails halfway with `os error 5`, so no venv process is left
  open before the CUDA install. After the fix the venv reports `torch 2.14.1+cu126`,
  `torch.version.cuda 12.6`, `cuda.is_available()` True, device `NVIDIA GeForce RTX 4060
  Laptop GPU`, `torchvision 0.29.1+cu126`, and `uv run --no-sync python` reports the same
  `2.14.1+cu126`. `_device` with the real torch is measured: `auto` and `""` → `None`,
  `cpu` → `'cpu'`, `cuda` → `0` (the GPU) with no log line. What is not measured: the CUDA
  libraries that the packaged build carries, the size of the CUDA installer (the limit of a
  GitHub release asset is 2 GiB), and one frame of GPU inference in the frozen build.
  `cuda` in the settings cannot work in a CPU build: ultralytics raised the big `Invalid
  CUDA 'device=0'` error on every clip of the user's 21-clip run, so the device is resolved
  once at the start of stage 2 (`_device`) and the stage falls back to the CPU with one line
  in the log.
- **torchvision in the frozen build.** The CUDA selftest died with `RuntimeError: operator
  `torchvision::nms does not exist``: the PyInstaller hook `hook-torchvision.py` declares the
  hidden import `torchvision._C`, and in torchvision 0.29 the extension is
  `torchvision._C_stable`, so the build carried the `.py` files of torchvision and no
  `.pyd`/`.dll` at all. `collect_all("torchvision")` gives the 9 binaries (`_C_stable.pyd`
  7023616 bytes, `image_stable.pyd`, `nvjpeg64_12.dll`, `cudart64_12.dll`, `jpeg8.dll`,
  `libpng16.dll`, `libwebp.dll`, `libsharpyuv.dll`, `zlib.dll`) and the hidden import
  `torchvision._C_stable`, so torchvision is in the `collect_all` list of both spec files.
  The CUDA selftest then prints `torch 2.14.1+cu126`, `cuda available True`,
  `cuda runtime 12.6`, `device NVIDIA GeForce RTX 4060 Laptop GPU`,
  `gpu inference ok, detections 0`, `cv2 5.1.0`, `scenedetect 0.7.3`, `numpy 2.5.4`,
  `ultralytics 8.4.218`, `model best.pt 5550533 classes 5`, `OK`. The app does not import
  torchvision: after `torch`, `numpy`, `cv2`, `yaml`, `scenedetect`, `ultralytics` and
  `YOLO(best.pt)` the module table has no torchvision, and `ultralytics` has no
  `torchvision` reference, so the defect only broke the selftest.
  The CUDA installer measured 1791039101 bytes (the limit of a GitHub release asset is
  2147483648 bytes), `_internal` 4624 MB with `torch` 4097 MB, of which the CUDA DLLs are
  2390 MB (largest: `cublasLt64_12.dll` 532 MB,
  `cudnn_engines_precompiled64_9.dll` 514 MB, `cusparse64_12.dll` 288 MB,
  `cudnn_adv64_9.dll` 282 MB, `cufft64_11.dll` 277 MB).
  The second CUDA build died in the PyInstaller analysis with
  `FileNotFoundError: 'C:\Users\Home\miniconda3\Library\bin\libcrypto-3-x64.dll'`: the
  machine has `C:\Users\Home\miniconda3` in PATH with no folder behind it (measured
  `Test-Path` False for the folder and for `Library\bin`), and `libcrypto-3-x64.dll` is a
  dependency of `_ssl.pyd`, so PyInstaller resolved the dependency through PATH and stopped.
  The real file is in the uv python install
  (`...cpython-3.12.11-windows-x86_64-none\DLLs`) and not in the venv. `build.ps1` filters
  PATH to the directories that exist before PyInstaller runs.
- **The icon in the running program.** `assets/icon.ico` is built into the .exe and the
  installer, and the window icon is set from the bundle; it has not been seen in the
  taskbar of a running packaged app.
- The pink scheme has not been seen in the running window (neon and cartoons are in
  `assets/screenshots`).
- **The window on the full screen.** The app opens maximized with the log closed, and the
  spread of the gaps is measured offscreen only, not in a real window on a real screen.
  `resize()` of a maximized window takes it off the full screen, so `_balance_console()`
  resizes the window only when it is too small for the open log.

## Small things to keep in mind

- The console panel shows the pipeline lines as the pipeline writes them. The app's own
  lines (stage status, the summary lines of the stages) are English/Russian by the locale;
  the check lines of the vendored `funscript_check.py` and the concat reports are Russian.
  Localizing them means a text map inside the pipeline modules: do it when the console
  becomes a feature that users read, not before.
- Intermediate files stay in `work/` next to the program: scene lists and stats
  (`work/scenes`), segment cache and concat list (`work/concat`), track CSV and reports
  (`work/funscript`), ffmpeg progress files (`work/progress`, deleted by the runner after
  each process). The user folders (`scenes`, `scripts`, `result`) get only the outputs.
  The uninstaller deletes `work/`, the user folders are left alone.
- `run.bat` uses `uv` and `pythonw`; a checkout without uv prints one readable error.
- **No console window of a child process.** The installed program is a windowed PyInstaller
  build, and Windows gives a new console window to every console child it starts, so each
  ffmpeg cut of stage 1 popped a window on the screen. `pipeline/no_window.py` puts
  `CREATE_NO_WINDOW` on every ffmpeg/ffprobe child (measured with a stub of
  `subprocess.Popen`: 7 calls, flags `0x8000000` on every one). Any new child of the pipeline
  must go through `no_window.run` / `no_window.popen`, not through `subprocess` directly.
- Vendored modules keep their Russian comments; the app-facing text and the
  documentation are English.
- The name `YoFunscripter-Setup-<version>.exe` is the contract with the updater
  (`SETUP_PREFIX`): the Inno script writes it in that exact case, `build.ps1` checks the
  file name and writes the `.sha256` with the leaf name.
