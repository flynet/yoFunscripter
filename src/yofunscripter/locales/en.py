"""English catalog of the interface texts."""

TEXTS = {
    "app_title": "yoFunscripter",
    "tab_main": "Main",
    "tab_settings": "Settings",

    # The three stages of the window: the title and one short line of what it does. The
    # full explanation is the tooltip of the card, so the line stays one line.
    "stage_scenes": "Cut scenes",
    "stage_scenes_hint": "cuts a movie into clips of one format",
    "stage_scripts": "Generate funscripts",
    "stage_scripts_hint": "writes a .funscript track for every clip",
    "stage_merge": "Merge",
    "stage_merge_hint": "joins the chosen clips into one movie and one track",

    "label_source_videos": "Source videos",
    "label_scenes_out": "Scenes folder",
    "label_clips": "Clips folder",
    "label_scripts": "Funscript files folder",
    "label_result_dir": "Result folder",
    "browse": "Browse…",
    "open_folder": "Open",
    "start": "Start",
    "cancel": "Cancel",
    "running": "Running…",

    # Tooltips: every line of the window explains itself, no jargon.
    "stage_scenes_tip": "Stage 1. The movie is cut into scenes here, and every scene is "
                        "written in one format. Clips are not reformatted later.",
    "stage_scripts_tip": "Stage 2. YOLO follows the movement in a clip and writes the "
                        ".funscript file — the movement track of the device. One file per "
                        "clip, the file name = the clip name.",
    "stage_merge_tip": "Stage 3. The clips are stacked into one movie and the tracks are "
                       "joined into one. Nothing is re-encoded, so the clips must come from "
                       "one cut, and the .funscript files must be newer than the clips.",
    "label_source_videos_tip": "The folder of the movies the scenes are cut from. It must be "
                               "picked — there is no default.",
    "label_scenes_out_tip": "Where the cut clips are written. Default: ./scenes next to the program.",
    "label_clips_tip": "The folder where the cut clips live. Stages 2 and 3 read clips from here.",
    "label_scripts_tip": "The folder where the .funscript files live — one per clip, with the "
                         "same name as the clip (clip input-s002.mp4 → track input-s002.funscript).",
    "label_result_dir_tip": "Where the merged movie and its track are written. Default: ./result.",
    "browse_tip": "Pick a folder in the file manager.",
    "open_folder_tip": "Open this folder in the file manager; an empty folder is created.",
    "start_tip": "Start this stage.",
    "cancel_tip": "Stop the stage that is running.",
    "statistics": "Statistics",
    "statistics_tip": "Summary of the clips in the merge folders: how many waves and waves "
                      "per second each clip has, so «Min waves», «Max waves» and «Min waves "
                      "per second» can be set from real numbers.",
    "stats_title": "Clip statistics",
    "stats_total": "Clips with tracks: {total} · empty tracks: {empty}",
    "stats_empty": "No clips with fresh .funscript files in the merge folders.",
    "stats_waves": "Clips by number of waves",
    "stats_rate": "Waves per second: {lo} to {hi}, median {median}",
    "stats_waves_col": "Waves",
    "stats_rate_col": "Waves/s",
    "stats_clips_col": "Clips",
    "stats_hint": "«Min waves», «Max waves» and «Min waves per second» drop clips by these "
                  "numbers; empty tracks are always dropped.",

    "min_scene_seconds": "Min clip, s",
    "max_scene_seconds": "Max clip, s",
    "min_scene_seconds_tip": "A scene shorter than this is not cut: a 3-second clip is not "
                             "worth a track. 0 = cut every scene.",
    "max_scene_seconds_tip": "A scene longer than this is split into clips of the same "
                             "length (names `video-s014_000.mp4`, `video-s014_001.mp4`). "
                             "The parts are cut inside the program, so every clip ends "
                             "exactly with its video, and the merged movie ends with its "
                             "track. 0 = one clip per scene.",

    "min_waves": "Min waves",
    "max_waves": "Max waves",
    "min_wave_rate": "Min waves per second",
    "sort_mode": "Order of clips",
    "result_name": "Result name",
    "pattern_clips": "Clip pattern",
    "min_waves_tip": "A wave is one full cycle of the device (0 → 100 → 0). Clips with fewer "
                     "waves do not go into the merge. Counted for every cut clip on its own. "
                     "0 = take every clip.",
    "min_wave_rate_tip": "Density of the movement of a clip: waves per second (the waves "
                         "of the clip / its length). Clips with a lower density do not go "
                         "into the merge. The number of waves grows with the length of the "
                         "clip, so «Min waves» lets a long nearly static clip through and "
                         "drops a short active one; this threshold cuts calm clips whatever "
                         "their length. 0 = take every clip.",
    "max_waves_tip": "Clips with more waves than this do not go into the merge. "
                     "0 = no upper limit.",
    "sort_mode_tip": "Order of the clips in the merged movie. Every cut clip is a scene of "
                     "the merge and is ordered on its own. Each mode has its own tooltip.",
    "result_name_tip": "Names of the finished files: {name}.mp4 and {name}.funscript.",
    "pattern_clips_tip": "Which files count as clips, for example *.mp4.",
    "sort_tick_rate": "By ticks per second (ascending)",
    "sort_waves_asc": "By waves per second (ascending)",
    "sort_waves_desc": "By waves per second (descending)",
    "sort_keep": "Keep the order of names",
    "sort_random": "Random order",
    "sort_tick_rate_tip": "Density of movement (ticks per second), from calm clips to active ones.",
    "sort_waves_asc_tip": "Density of movement (waves per second), from calm clips to active ones.",
    "sort_waves_desc_tip": "Density of movement (waves per second), from active clips to calm ones.",
    "sort_keep_tip": "Order of the file names: input-s001, input-s002, …",
    "sort_random_tip": "Shuffled; every run gives a different order.",

    # Settings tab.
    "language": "Language",
    "theme": "Color scheme",
    "theme_neon": "Neon",
    "theme_cartoons": "Cartoons",
    "theme_pink": "Pink",
    "jobs": "Stage 1: movies at once",
    "threads": "Stage 2: threads",
    "device": "Device for YOLO",
    "device_auto": "Auto (if GPU)",
    "device_cpu": "CPU",
    "device_cuda": "CUDA",
    "model": "YOLO model",
    "model_default": "Default: {model}",
    "model_reset": "Default model",
    "model_bundled": "the bundled model {model}",
    "force": "Do it again (recompute finished files)",
    "no_check": "Skip the checks of the result",
    "apply": "Apply",
    "jobs_tip": "How many movies are cut into scenes at the same time. 1 = one after "
                "another: steadier and less load; more = faster, but more memory and disk.",
    "threads_tip": "How many CPU cores one track computation gets. 1 = less load, the same "
                   "result on any machine.",
    "device_tip": "Where YOLO computes the movement track. Auto = GPU when there is one; "
                  "CPU = only the processor; CUDA = require the GPU.",
    "model_tip": "The YOLO weights file (.pt) used for the track. An empty field = {bundled}; "
                 "«Default model» returns it, «Browse» opens the folder of the build, where "
                 "model_v3.pt, model_v2.pt and model_v1.pt live. Changing the model does not "
                 "make a finished .funscript stale: recompute it with «Do it again».",
    "force_tip": "Finished files are ignored: the scenes are cut again and the .funscript "
                 "files are recomputed. Needed when the clips changed.",
    "no_check_tip": "The merged movie and track are not checked after writing. The check "
                     "catches a track that is out of sync with the video, so keep it on.",
    "settings_save_tip": "Write the values to the settings file. Nothing is applied until the "
                         "button is pressed.",
    "settings_revert_tip": "Return the values that are saved in the settings.",
    "settings_restart_tip": "Start a new copy of the program: the language is applied at start.",
    "language_tip": "Language of the interface, applied after a restart.",
    "theme_tip": "Color scheme of the window, applied right after «Save».",

    # The progress bar: percent of the real work, ETA, elapsed.
    "progress_idle": "Idle",
    "progress_units": "units",
    "unit_seconds": "s of video",
    "unit_frames": "frames",
    "eta": "{pct}% · {done} / {total} · ETA {eta} · elapsed {elapsed}",
    "progress_tip": "Percent of the real work of the stage: seconds of video at the cut, "
                    "frames at the track, seconds at the merge. The estimate comes from the "
                    "speed of this run, not from a guess.",

    # The block of the log: one button of its state, no word «Console» on the row.
    "console_open": "Open console",
    "console_open_tip": "Show the log of the runs.",
    "console_close": "Close console",
    "console_close_tip": "Hide the log; the lines stay in it and the next run adds them.",
    "clear": "Clear",
    "clear_tip": "Remove the lines from the screen; the files of the run are not touched.",
    "console_tip": "Every line of a stage is written here: what was computed, what was "
                   "skipped and why.",

    # The settings row: the commands of the page.
    "help": "Help",
    "help_tip": "Open the questions about the program on GitHub: how a stage works, "
                "what an error means.",

    # One line of the stage in the console.
    "stage_start": "▶ {stage}: {source} → {out}",
    "stage_done": "✔ {stage}: done in {elapsed} → {out}",
    "stage_failed": "✖ {stage}: {reason}",
    "stage_cancelled": "⛔ {stage}: stopped by the user",

    # Messages of the window.
    "pick_source_first": "Pick the folder of the source videos first.",
    "no_videos": "No videos in {dir} ({pattern}): pick the source folder in the first card.",
    "no_clips": "No clips in {dir} ({pattern}): run stage 1 first.",
    "merge_no_clips": "No clips in {dir} ({pattern}): run stage 1 first.",
    "merge_no_scripts": "No track can be used: {clips} clips, {missing} .funscript files "
                        "missing in {dir}, {stale} older than the clip. Compute the tracks in "
                        "stage 2 (the .funscript files must be newer than the clips).",
    "merge_none_selected": "Nothing is selected: {clips} clips, «Min waves» = {min_waves}. "
                            "Lower the threshold, or take clips without waves (0).",
    "merge_format": "{count} clips do not fit a merge without re-encoding. The clips must be "
                    "cut in one format — cut them again in stage 1 (if stage 1 says «skipped», "
                    "enable «Do it again»): {list}",
    "merge_locked": "{path} is locked by another process (player): close it and run again.",
    "merge_selected": "Selected {kept} of {rows} clips (min waves {min_waves}, "
                      "min waves per s {min_rate}, order {sort}): {names}",
    "merge_summary": "{name}: {ticks} ticks, {final_ms} ms, {rate} ticks/s, waves {waves} "
                     "({wave_rate} waves/s), {elapsed} s → {out}",
    "scripts_missing": "{clip}: no .funscript file in {dir}",
    "scripts_stale": "{clip}: the .funscript file ({when}) is older than the clip "
                     "({clip_when}) — recompute the track in stage 2",
    "model_missing": "Model {path} not found: pick the model in the settings.",

    # The bundled ffmpeg/ffprobe: PATH is never used, cutting is impossible without them.
    "binaries_ok": "Video program: {version} (bundled).",
    "binaries_broken": "The bundled video program does not start: {detail}. "
                       "Reinstall the program: cutting is impossible without it.",

    # The console lines of the stages, in the language of the window.
    "status_cut": "cut",
    "status_single": "no clips",
    "status_skip": "skipped",
    "status_error": "error",
    "cut_cpu": "Cutting runs on the processor.",
    "cut_gpu": "Cutting runs on the video card.",
    "nvenc_limit": "The video card cannot take {scenes} scenes at once (limit {limit}): "
                   "this clip is cut by the processor.",
    "nvenc_fail": "The video card refused ({text}): this clip is cut by the processor.",
    "cut_chunk_fail": "chunk {tag}: {text}",
    "cmd_too_long": "The command of {chars} characters does not fit in Windows (limit "
                     "{limit}): the video program cannot start. The scenes are cut in "
                     "chunks, so this is a bug of the chunk plan.",
    "stage1_video": "[{done}/{total}] {name}: {status}, {scenes} scenes, {files} files, "
                    "detect {detect} s, cut {cut} s{reason}",
    "stage1_collisions": "{count} videos in {dir} share one name: rename them so every clip "
                         "has its own name: {list}",
    "stage1_summary": "Videos {videos}: cut {cut}, no clips {single}, skipped {skipped}, "
                      "errors {errors}, files {files}, {elapsed} s → {out}",
    "stage1_no_clips": "Nothing was written to {out}: {errors} of {videos} videos gave an "
                       "error, the clips are not in the folder.",
    "stage2_start": "Clips {clips}, to compute {todo}, model {name} ({version})",
    "stage2_skip": "[{i}/{total}] {name}: skipped — the .funscript file is current",
    "stage2_clip": "[{i}/{total}] {name}: {ticks} ticks, {elapsed} s{reason}",
    "stage2_error": "[{i}/{total}] {name}: error — {reason}",
    "stage2_summary": "Clips {clips}: written {done}, no movement {empty}, skipped {skipped}, "
                      "errors {errors}, {elapsed} s → {out}",
    "cuda_missing": "This build has no CUDA: the generation runs on the processor.",
    "check_summary": "Checks: {passed} of {total} passed.",
    "check_fail_line": "Check failed: {line}",
    "one_stage": "A stage is already running: wait for it to finish.",
    "pick_folder": "Choose the folder",
    "settings_save": "Save",
    "settings_revert": "Revert",
    "settings_restart": "Restart",
    "settings_saved": "Settings are saved.",
    "restart_needed": "Settings are saved: a restart applies the language and the theme.",

    # Check for updates.
    "check_updates": "Check for updates",
    "check_updates_tip": "Look at the releases of the repository: a new version is "
                         "downloaded from GitHub and installed by its own installer.",
    "checking": "Checking…",
    "up_to_date": "Current version {version} is the latest release.",
    "new_version": "A new release {version} is available ({date}).",
    "update_ready_to": "{file} is not downloaded yet.",
    "update_now": "Update",
    "downloading": "Downloading {file}…",
    "update_stopping": "Stopping the download…",
    "installing": "Starting the installer {file}…",
    "update_stopped": "{file}: the download is stopped by the user.",
    "update_failed": "Update check failed: {reason}",
    "no_release": "The repository has no release yet.",
    "updates_title": "Updates",
    "close": "Close",
    "cancel": "Cancel",
    "sha_mismatch": "The downloaded file does not match the published SHA-256.",
    "notes": "Release notes",
}
