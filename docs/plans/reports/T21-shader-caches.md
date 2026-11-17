# T21 · Shader preparation and pipeline caches on the Deck   (2026-11-17)

**Short answer.**
- **The caches already remove most of the stutter.** On the T17 hub loop (330 s), compared with cold caches:
  - warm caches cut pipelines compiled in play from **624 to 56**;
  - a preparation from a Raiders state list cuts them to **23**, 22 of them in boot and the title;
  - the next visit (`cache-warm`, the acceptance run) compiles **0**.
- **Frames over 50 ms:**
  - **71** cold, **43** warm, **42** after preparation, **62** on `cache-warm`.
  - About 2 per 600 frames remain in every run, even with no compile, waits or left-out draws. So they have another
    cause (**unknown**: T22).
- **The longest frame** falls from 2,453 ms cold to 351-849 ms. It is always in boot.
- **The Raiders state list** (`~/raiders/work/pipeline_states.bin`):
  - 8,639 pipelines of 2,028 programs, merged from earlier play on the Deck and this session's runs;
  - it stays in `work/`, never in git;
  - `make_game.py` now ships it for Raiders instead of upstream's Ocarina list (a fix, below).
- **Preparation with that list takes 165 s** on the Deck (78 s programs, 67 s predicted pipelines, 20 s precompile),
  at 770 MB peak.
  - It shows progress.
  - Interrupted, it resumes its translations (43 s instead of 78 s).
  - It does not resume the driver's warm-up of compute pipelines. The precompile builds those anyway.
- **On a Mesa update:**
  - the pipeline cache is dropped, and so are the driver's disk cache and Steam's per-shortcut folder for the old UUID;
  - the translations are kept.
  - The rule for T24's launcher is below.
- **Not done, needs you at the Deck:**
  - step 4's 30-60 minutes of your own play, to grow the list;
  - step 5's Steam *Shader Pre-caching* runs.
  - Until then, the Steam recommendation is the plan's default: leave the setting alone.
  - The steps are in *What is left*.

Claims are **verified** (command, file:line or log line named) unless marked **inferred** or **unknown**. Logs, frame
logs and screenshots are in `work/runs/<name>/` on the Mac and `~/raiders/work/runs/<name>/` on the Deck. Nothing of
them is committed. This report has counts, timings, hashes and decisions only.

## Setup

| | |
|---|---|
| Build | This branch, built on the Deck with `scripts/deck/build.sh` (lift + compile, 207 s): `~/raiders/work/sa/build/hookshot` and `hookshot_vk.so` |
| Device | `AMD Custom GPU 0405 (RADV VANGOGH), Vulkan 1.4, driver 0x6801063` (log). `vulkaninfo`: driverVersion 26.1.99 (109056099), driverInfo Mesa 26.2.0-devel (git-5c65d4fc31), **pipelineCacheUUID `c59f1d27-91d6-2c28-ed7a-17d4193a881e`**. Packages: `vulkan-radeon 26.2.0_devel.222147.steamos_26.05.19-1`, `mesa 26.1.2.221562` |
| System | SteamOS 3.9.5 |
| Census | The filtered census from T12, `hookshot_shaders.bin` beside the executable: 21,648 programs. The full census is still killed on the Deck (`M3-shaders.md` class 1) |
| Route | `games/raiders/scripts/area1_loop.txt` (title → hub, then a 12 s cycle from 90 s), headless, muted, 330 s, `RX_VK_FRAME_LOG=frames.csv`. The `t21-*` runs used `--user-from ~/raiders/work/t17_user_seed` (the `d9dfb4bb…` save) |
| Cold | Every cache beside the executable moved aside into `~/raiders/work/t21_caches/<set>/` (moved, not deleted): `hookshot_programs.{bin,idx}`, `hookshot_pipelines.bin` (the notes), `hookshot_pipeline_states.bin`, `hookshot_computes.bin`, `hookshot_prepared.bin`, `mkw_vk_pipelines.bin`. The Mesa cache pointed at an empty folder (`MESA_SHADER_CACHE_DIR=~/raiders/work/t21_mesa/<set>`) |
| Build kind | A development build: no shader preparation at start (`precompile_wanted`, `vk_draw.cpp`: on only with `HOOKSHOT_RELEASE` or `RX_VK_PRECOMPILE=1`). So a release's start-up step is the explicit `--prepare-shaders` run here |

## 1. Instrumentation (step 1)

Upstream logs no line for a graphics pipeline compiled at draw time.
- Left-out draws were only shown as a 120-frame average ("draws left out (not ready)").
- The play cache's compile count is logged only per save (`play file N saved: … compiled`).
- **And that count is never reached in a development build:**
  - `play_cache_begin` returns early while `pcache` is null (`vk_draw.cpp`, `play_cache_begin`).
  - A start that prepares nothing makes `pcache` only after play began.
  - Verified: the first cold run logged no "what play makes goes into play files" line, and `mkw_vk_pipelines.bin` was
    opened from the Presentation Thread in play.
  - So every pipeline in play went through `create_cached`'s path without the play caches.

Added, all `(raiders)`-marked, an upstream candidate (T25):
- **`vk: pipeline compiled in play (<ms>, <n> so far)`**, one line per pipeline the driver compiled in play, up to
  4,000 lines. **This is the draw-time compile line of the acceptance criteria.**
  - With the play caches, it marks step 3 of `create_cached`.
  - Without them, it comes from the pipeline creation feedback (`VkPipelineCreationFeedback`, core in Vulkan 1.3, which
    the renderer requires: `vk_main.cpp:119,161`). The feedback is chained in front of the caller's `pNext` and changes
    nothing of what is made. Its cache-hit bit is counted as a hit, and an invalid feedback as "not known".
  - Whether RADV sets the cache-hit bit for its own disk cache, not only for our pipeline cache, is **unknown**. If it
    does not, some "compiled" lines of a run with a warm Mesa cache are fast loads from it: the logged times tell them apart.
  - It counts nothing before play: `play_begun`, set in `play_cache_begin`.
- **A second `vk: status:` line every 600 frames, with totals since the start:** compiled in play (and the driver's
  time), from the driver's cache, from ours, hits by the feedback, not known, draws left out while not ready, waits.
- Tests:
  - `tests/test_pipeline_play_cache.py` compiles the play-cache block unmodified. It now checks the totals on both
    paths: compiled, hit, asked-only, invalid feedback, no feedback below 1.3, nothing before play, and a save keeps
    them.
  - `test_status_line.py` passes unchanged.

## 2. The runs

| | `t21-cold` | `t21-warm` | `t21-prepped` (after preparation) | `cache-warm` (acceptance) | Steam on / off |
|---|---|---|---|---|---|
| Caches | none; empty Mesa folder | those `t21-cold` wrote, same Mesa folder | none, then `--prepare-shaders` with the state list (section 3); its Mesa folder | those `t21-prepped` left; the system's Mesa cache | **not run** (what is left) |
| Save | seed copy | seed copy | seed copy | **the real save folder** (as the criterion is written; see *State left behind*) | |
| Pipelines compiled in play | **624** (17,565 ms of driver time) | **56** (2,081 ms) | **23** (414 ms) | **0** | |
| … of them from the hub entry on (the 600-frame totals from about 85-92 s) | 173 | 22 | 1 | 0 | |
| From a cache (feedback hits) | 1,462 | 2,127 | 2,145 | 2,035 | |
| Programs translated in play (`vk: in play:`) | 505 | 37 | 15 | 0 | |
| Draws left out while not ready | 16,296 | 4,647 | 3,312 | 3,345 | |
| Waits for a shader or pipeline | 385 (5,487 ms) | 170 (9 ms) | 169 (10 ms) | 168 (14 ms) | |
| Frames over 50 ms (`frames.csv`) | **71** | **43** | **42** | **62** | |
| … boot to hub (0-90 s) / first cycle / later cycles | 36 / 2 / 33 | 24 / 1 / 18 | 33 / 2 / 7 | 34 / 3 / 25 | |
| Longest frame (all in boot) | 2,453 ms | 351 ms | 849 ms | 544 ms | |
| Frames, mean | 11,760, 34.9 fps | 13,560, 40.2 fps | 15,720, 46.6 fps | 9,900, 29.4 fps | |

**How to read it** (all verified from the 600-frame totals, by a script in the session scratchpad that prints counts only):
- **Cold:**
  - The title compiles 372 pipelines in 600 frames, which is what the 2.4 s frame is.
  - The hub entry and first two cycles (85-133 s) compile about 160.
  - From then on, repeated passes over the same ground compile 0-11 per 600 frames.
  - Within one run, the second visit to a place is already nearly free. What costs is each first sight.
- **Warm:** the pipelines left are new states the run met that the cold run did not. The run drifts: falls into the
  water, respawns (**inferred**).
- **After preparation:** the hub entry compiles 1 pipeline, against about 160 cold.
  - The 22 in boot and the title are the programs the census does not hold (`M3-shaders.md` section 5: `Layout`
    archives, the sead primitive drawer, the release agl/gsys archives). Of 8,589 list records, "40 with stages not in
    the seed" (state-list log line).
  - Extending the census (T12's deferred item) is what would close that gap (**inferred**).
- **Frame rates between runs are not comparable.** Each run settles at its own level (T17, memory notes).
  - `cache-warm` ran at 29 fps from a different save, so its 62 slow frames are not a regression of the caches. It
    compiled nothing, and its waits were 14 ms in all.
- **Draws left out after preparation** (3,312) are pipelines taken from a cache on a worker. The draw is left out for
  the frame or two that takes (`RX_VK_PIPE_SKIP` default). That is not a stall, but it is a frame without that draw.
- **About 2 frames over 50 ms per 600** remain in intervals with no compile, wait or left-out draw, in every run. That
  is not a shader cost (**inferred**), and it belongs to T22's frame-time work (**unknown** cause).
- **Compile times** (`t21-cold`, the 624 lines): 28 ms mean, the longest 98.8 ms, 73 over 50 ms. They run on the
  pipeline workers, not the replay thread. A draw waits only when its targets are new this frame.

## 3. The Raiders state list and preparation (step 4)

- **Merged:** `python3 -I nx2/pipeline_states.py --out ~/raiders/work/pipeline_states.bin <three lists>` on the Deck.
  - The earlier play list beside the executable (T13-T20 runs and your sessions): 10,010 records of 2,028 programs.
  - The cold run's: 2,140 records. The warm run's: 2,444.
  - **8,639 pipelines of 2,028 programs** after merging. The two new lists added none.
- **Shipped:** as `hookshot_pipeline_states_shipped.bin` beside the executable, the file a release reads
  (`vk_draw.cpp` `state_list_prepare`).
- **A fix in `make_game.py`:** `ship_state_list` always shipped `assets/pipeline_states.bin.xz`, upstream's tracked
  list, which is Ocarina's. A Raiders game folder would have got another game's 1,261 records of 977 programs (verified: `nx2/pipeline_states.py assets/pipeline_states.bin.xz`).
  - Now a game's config can name its own list: `STATE_LIST` in `games/<id>/game.py`, `("work", <name>)` or
    `("root", <parts>)`.
  - Raiders' is `("work", "pipeline_states.bin")`: the work folder, never git.
  - A game without the setting (Ocarina) keeps upstream's. A missing list ships nothing.
  - Tested in `tests/test_ship_state_list.py` (`test_game_own_list`).
- **Preparation** (`run.sh t21-prepare 3600 --args --prepare-shaders`, clean caches, empty Mesa folder): exit 0, peak
  RSS 770,072 kB.

| Part | Log line | Time |
|---|---|---|
| State list | `8589 pipelines (8589 shipped), 2012 programs (4 translated now, 40 with stages not in the seed), … 8434 noted` | 0.4 s |
| Programs | `prepared 21648 shader programs (38102 new, 21 failed, 3015 compute pipelines …)` | 78.4 s |
| Predicted pipelines | `predicted 7931 pipelines from 6904 notes …: 7931 made` | 66.9 s |
| Precompile | `3060 programs, 6904 graphics and 3015 compute pipelines` | 19.7 s |
| **In all** | | **≈ 165 s** |

The 50 records not read of 8,639 were left out by `state_list_read`'s sanity checks. Which check rejected them is
**unknown**.

The task's target: "a first visit after preparation compiles (almost) nothing".
- **Met in the hub:** 1 compile after 90 s.
- **Not met in boot:** 22 compiles, the census gap above.

## 4. Steam's shader pre-caching (step 5): not run yet

What is known already (**verified** by reading the Deck's files, no setting changed):
- **The Raiders shortcut** (target `steam_launch.sh`, shortcut id 3757054675) has a Steam shader-cache folder,
  `~/.local/share/Steam/steamapps/shadercache/3757054675/`, 100 MB, last written 2026-11-12 (T15's Gaming Mode runs).
- It holds:
  - a Mesa single-file cache under `mesa_shader_cache_sf/c59f1d2791d62c28ed7a17d4193a881e/` (this driver's UUID);
  - `fozpipelinesv6/steamapp_pipeline_cache.foz` (10.6 MB);
  - DXVK, NVIDIA and media folders.
- **So in Gaming Mode Steam:**
  - points the game's Mesa cache at that folder, not `~/.cache/mesa_shader_cache` (**inferred** from the folder);
  - records pipelines through its Fossilize layer for a non-Steam shortcut too (**inferred** from the `.foz` file).
- **Consequence for T24:** a `--prepare-shaders` run over SSH or from Desktop Mode fills `~/.cache/mesa_shader_cache`,
  not the folder Gaming Mode uses.
  - The pipelines it builds are still in our own `mkw_vk_pipelines.bin`, which any launcher reads (**inferred**: RADV's
    pipeline cache data holds the compiled pipelines).
  - The launcher should run the preparation from the shortcut itself, so both caches land where the game reads them.
- `steam_launch.sh` recorded Steam's controller variables only, and its `ENABLE_VK_LAYER_VALVE[A-Z_]*` filter missed
  lower-case layer names. It now also records `ENABLE_VK_LAYER_VALVE*`, `MESA_*`, `RADV_*`, `FOSSILIZE*` and
  `STEAM_FOSSILIZE*` (test updated in `tests/test_deck_scripts.py`).

**Recommendation until measured: leave *Shader Pre-caching* as it is**, and rely on `--prepare-shaders`.
- For a non-Steam shortcut there is nothing to download.
- Our caches already take the play cost from 624 compiles to 0-23.

## 5. Invalidation on a Mesa update (step 6)

What each cache does when the driver changes (**verified** by reading; **not** run with a real driver update):

| Cache | Keyed on | On a new Mesa |
|---|---|---|
| `hookshot_programs.bin` (+ `.idx`): the translated programs, 2.8 GB | translator stamp, depth mode, the GPU's mesh and subgroup properties (`vk_shader.cpp:1067-1085` `disk_stamp`), **not** the driver version | **kept** |
| `mkw_vk_pipelines.bin`: our pipeline cache, 18.5 MB | header vendor, device, `pipelineCacheUUID` (`vk_draw.cpp` `pcache_file_read`) | **dropped** at read, started empty. Play files of another driver are removed (`play_files_merge`) |
| `hookshot_prepared.bin`: the preparation record | the driver's part on `warmed_stamp` = program stamp + UUID + vendor + device + driverVersion (`vk_draw.cpp:7183-7193`) | the translation stands; "the shaders are prepared, but their driver's part was made for another driver …: made again" (`prepare_run`), then the predicted pipelines and the precompile rebuild from the kept programs (**inferred** ≈ 87 s: the 67 s + 20 s parts above) |
| `hookshot_pipelines.bin` (notes), `hookshot_pipeline_states*.bin` | none: hashes and draw state | **kept**, and used by that rebuild |
| Mesa disk cache (`~/.cache/mesa_shader_cache`, or Steam's per-shortcut folder) | Mesa's own build id; Steam's folder is named by the UUID | **misses**; Steam's goes to a new UUID folder (**inferred**) |

A **release** build (`RX_RELEASE=1`) already redoes the driver's part by itself at the first start after an update,
before the title, with its start-up screen (`prepare_with_screen`, `vk_main.cpp`). A **development** build does not
prepare at all, and it would compile in play like `t21-cold` without the translations (**inferred**).

**The rule for T24's launcher:**
1. After every successful `hookshot --prepare-shaders`, write the driver it ran on beside the caches:
   `driverVersion` and `pipelineCacheUUID` (from `vulkaninfo`, present on SteamOS at `/usr/bin/vulkaninfo`), e.g.
   `hookshot_driver.txt`.
2. At each start, if that file is missing or differs from the current driver:
   - run `hookshot --prepare-shaders` before the game, from the shortcut's own environment (section 4), with a visible
     "Preparing shaders" message;
   - then write the file and start the game.
   - It takes ≈ 165 s on a first install and ≈ 87 s after a driver update (**inferred**).
3. Otherwise start the game directly.
4. Prepare **the filtered census** only (T12: the full one is killed by `earlyoom` on the Deck).

## 6. Preparation time and resumability (step 7)

- **Time:** 165 s on the Deck for the filtered census plus the state list (section 3). T12's 77 s was the programs
  alone.
- **Progress:**
  - `--prepare-shaders` prints `@@stage shaders Preparing shaders` and `@@progress <0-1>` lines in three spans (programs
    0-0.7, predicted 0.7-0.9, notes 0.9-1.0: `vk_main.cpp` `started_up`).
  - A release start shows the same on its start-up screen with a time estimate (`prepare_with_screen`).
  - A launcher can show `@@progress` directly.
- **Interrupted and resumed** (`t21-prep-int`: `--prepare-shaders` stopped by `run.sh`'s 40 s limit at progress 0.114,
  then `t21-prep-resume`, clean caches and Mesa folder before the first):
  - **The translations resume.** The killed run's 753 MB of programs were kept. The resume made 32,714 new
    (38,102 from scratch) in **43.1 s** (78.4 s from scratch), then the predicted 7,931 pipelines (66.4 s) and the
    precompile (19.4 s).
    - Total ≈ 40 s + 129 s, against 165 s uninterrupted: no work redone.
  - **The driver's compute warm-up does not resume.** The kill left `hookshot_prepared.bin.warming`. The resume said "the
    last start did not finish the driver's part of the shaders: left out" and warmed 0 compute pipelines (3,015 from
    scratch).
    - By design upstream, a start that died inside the driver's step is taken as a driver crash and that step is not
      tried again for that driver.
    - The precompile then built all 3,015 compute pipelines from the kept programs, so nothing was missing at play
      (verified: `precompile: … 3015 compute pipelines`).
  - **The gap** (for T24, upstream candidate):
    - `timeout`'s SIGTERM is not told apart from a crash: there is no signal handler for `prepare_stop`.
    - A player who closes the launcher or presses the Steam button's *Exit game* during the driver's step loses that
      step for this driver.
    - In a release that costs nothing extra here, because the precompile covers it, but upstream's comment says the step
      exists because compute pipelines built in play stalled for seconds (**inferred** acceptable for Raiders).

## Deviations

1. **No `~/Games/raiders`.**
   - `build.sh --full` has never been run on the Deck (verified: `ls` fails).
   - `run.sh` and `steam_launch.sh` run the standalone build in `~/raiders/work/sa/build/`, and the caches are beside
     that executable.
   - Every step used that folder. A packaged game folder is T24's.
2. **`make_game.py` changed** so Raiders ships its own list (section 3). The task assumed it already did.
3. **The instrumentation also counts pipelines made without the play caches** (section 1). Without it, a development
   build counts nothing.
4. **Steps 4 (your play) and 5 (Steam) are not done.** Both need you at the Deck (*What is left*). The state list was
   made from the earlier play already on the Deck and this session's runs.
5. **The "one area change" of step 2** was not scripted: no input script leaves the hub (all of
   `games/raiders/scripts/` stays in the title and hub). The hub entry from the title is the one place change measured.
   Your play session is where other areas come in.
6. **`docs/pipeline-cache-save-check.md`** is about save failures, not driver keying (as T12 found). The keying is
   `warmed_stamp` and `pcache_file_read` (section 5).

## Acceptance criteria (real output)

| Command | Output |
|---|---|
| `ssh $DECK_HOST 'ls -la ~/Games/raiders/bin/hookshot_programs.bin … \|\| ls -la ~/Games/raiders \| grep -i pipeline'` | `ls: cannot access '/home/deck/Games/raiders': No such file or directory`, exit 1: **not met as written**, Deviation 1 |
| the same files in the folder `run.sh` runs (`~/raiders/work/sa/build/`) | `hookshot_pipeline_states_shipped.bin` 4,561,404 B; `hookshot_pipelines.bin` 188,536,864 B; `hookshot_programs.bin` 2,831,451,587 B |
| `scripts/deck/run.sh cache-warm 330 -- HOS_INPUT_SCRIPT=… RX_VK_FRAME_LOG=frames.csv && scripts/deck/fetch.sh cache-warm` | `stopped at the time limit`, `33 screenshots`, `fetch: …/work/runs/cache-warm (36 files)` |
| `grep -c "vk: pipeline compiled in play" work/runs/cache-warm/hookshot_log.txt` | **`0`**: met (a second visit after preparation) |
| `awk -F, 'NR>1&&$3>50{n++} END{print n+0, "frames over 50 ms"}' work/runs/cache-warm/frames.csv` | `62 frames over 50 ms` (no target in the task; section 2) |
| `git status --porcelain \| grep -ci "pipeline\|\.bin"` | `0` after the commit |
| `.venv/bin/python -I -B tests/test_pipeline_play_cache.py` | `all 9 cases passed` |
| `.venv/bin/python -I -B tests/test_ship_state_list.py` | `OK (skipped=1)` (the AppImage check is Linux-only) |
| `.venv/bin/python -I -B tests/test_deck_scripts.py` | `Ran 11 tests … OK (skipped=1)` |
| `.venv/bin/python -I -B tests/run_all.py` (Mac, `HOOKSHOT_VULKAN_HEADERS`/`HOOKSHOT_SPIRV_HEADERS=/opt/homebrew/include`) | **335 passed, 9 failed, 9 skipped** in 721 s; the 9 failures are exactly `mac-test-baseline.md`'s 9 (8 FAIL and the `test_program_cache_reader` TIMEOUT) |
| `.venv/bin/python -I -B tests/test_status_line.py --cxx clang++`, `test_pipeline_states.py`, `test_pipeline_cache_save.py`, `test_pipeline_notes_open.py` | all pass |

## What is left (needs you at the Deck)

**A. Your play, 30-60 minutes (step 4).**
1. Desktop Mode or Gaming Mode, as you like. Gaming Mode's shortcut records the same list.
2. Play across every area you can reach, from your own save. State recording is on by default.
3. Tell me when you are done. I will then:
   - merge `~/raiders/work/sa/build/hookshot_pipeline_states.bin` into `~/raiders/work/pipeline_states.bin`;
   - set the caches aside, run `--prepare-shaders` and repeat the cold run;
   - update this report.

**B. Steam's setting (step 5).**
- *Allow background processing of Vulkan shaders* is a **global** Steam setting, not a per-shortcut one as the task says.
  - It is under *Settings → Downloads → Shader Pre-Caching*, below *Enable Shader Pre-caching*, and is shown only while
    that is on (**inferred** from Steam's settings layout).
  - Neither setting is in `config.vdf`, `registry.vdf` or `localconfig.vdf` (verified by grep), so its state comes from
    you.
- Three combinations, not four: pre-caching on with background processing on; on with it off; pre-caching off.
  - You said on 2026-11-17 that pre-caching is on.
- **The shortcut** (target `steam_launch.sh`, which runs the standalone build) needs no new target.
  - Its launch options change once, from `gyro_e` to
    `t21-steam --env /home/deck/raiders/work/t21_steam.env --user-from /home/deck/raiders/work/t17_user_seed`.
  - `--env` and `--user-from` are new in `steam_launch.sh`. The file holds the T17 route and a frame log. The run plays
    from a copy of the seed save, never the real one.
- **For each combination:**
  1. Tell me the combination. I set our caches aside, and (with your OK) Steam's folder for the shortcut, and record
     its size.
  2. Launch the shortcut from Gaming Mode and leave the controls alone. The route plays itself.
  3. After about 6 minutes, quit from Steam.
  - I then move the run folder to its combination's name.

Changing Steam's settings is yours to do. I will not edit Steam's files.

## State left behind

- **Branch** `task/T21-shader-and-pipeline-caches`, from `main` at `632e782`.
  - Changed: `gpu/vk/vk_draw.cpp`, `gpu/vk/vk_draw.h`, `gpu/vk/vk_replay.cpp`, `nx2/make_game.py`,
    `games/raiders/game.py`, `scripts/deck/steam_launch.sh`, three tests, and this report.
  - Not pushed.
- **The build folder `~/raiders/work/sa/build/`** has the prepared set: programs, notes, our pipeline cache, the
  shipped list, and `cache-warm`'s additions.
- **Set aside under `~/raiders/work/t21_caches/`:**
  - `before/`: the caches as they were at the start of T21, including the 2.8 GB program cache and the 10,010-record
    play list;
  - `cold-uncounted/`: a first cold run made before the counter covered development builds;
  - `warm/`: the cold and warm runs' caches;
  - `resume/`: the interruption test.
  - All are game-derived and stay on the Deck. `before/` is the one to keep if you want the old state back. The others
    are safe to delete.
- **Mesa folders** `~/raiders/work/t21_mesa/{cold,cold-uncounted,prep,resume}`: safe to delete.
- **Your save.** The acceptance run, written without `--user-from`, played from the real save folder, and the game
  rewrote `save.dat` at 16:19. It is now md5 `5ea39bb3…` (5,554 B). A copy is in
  `~/raiders/work/t21_save_after_cache_warm/`.
  - Its md5 before the run was not recorded (**unknown**). It is not `d9dfb4bb…` (the T17 seed, still in
    `t17_user_seed`), `73ef847d…` (`t17_check1_save`) or `1180f22a…` (`t16_save1`).
  - The run only walked the hub loop, so the progress lost is at most what the game autosaves there (**inferred**).
  - Nothing was restored: that is your call.
