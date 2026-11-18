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
  - **10,908 pipelines of 2,287 programs**: earlier play on the Deck, this session's runs, and your two play sessions
    (161 s ending in a GPU hang, then 25 minutes across levels: sections 3a and 3b);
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
- **Your play, 25 minutes** (section 3b), on a build with the level hang worked around:
  - **804 real compiles in play, about 32 a minute**, in bursts at each new level and area (36 ms each on average,
    29 s of driver time). These are first visits. The list now holds them.
  - **The late lag (8-10 fps) was not shaders.** Descriptor work rose to 90-120 ms a frame after the texture cache passed
    its 2,560 MB budget, and textures the GPU drew were evicted and re-made from the game's memory (the black patches,
    **inferred**). That is memory and CPU work (T20/T22), outside T21.
- **For T24:** a new shipped list on an already prepared install is not read until `RX_VK_PREPARE_AGAIN=1` (or a
  removed `hookshot_prepared.bin`). With it, adding your play took 20 s.
- **Steam's setting, measured (section 4):**
  - Pre-caching on or off, and background processing on or off, make no difference to a first run.
  - Pre-caching on moves the game's driver cache into Steam's folder for the shortcut.
  - **Leave it on.** T24's launcher must run `--prepare-shaders` from the shortcut itself.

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
  - RADV does not set the cache-hit bit for its own disk cache (**inferred** from `t21-steam-c3`, section 4). So in a run
    with a warm Mesa cache, some "compiled" lines are fast loads from it, and the logged times tell them apart.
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

### 3a. Your play session, and a second preparation

**The play** (`t21-play-crash1`, Gaming Mode, the shortcut with `t21-play RX_VK_FRAME_LOG=frames.csv`, your own save):
- It was run on the build then on the Deck: this branch at `9e888dd` plus the gyro fix (`task/gyro-settings-mode`
  `0f9c737`), with the prepared caches of `t21-prepped`.
- **It ended at 161 s in a GPU hang loading into a level** (verified, `kernel.txt` in the run's folder):
  - at 18:32:55, `ring gfx_0.0.0 timeout … Process hookshot … thread sead::MainThread`, then a ring reset;
  - a second timeout at 18:33:01 (thread `mkw_vk order`), and the game died.
  - In the 5 s before it: `21 sync waits (4161 ms)`, 3.9 fps.
  - The devcoredump had expired before it could be read, and `RX_VK_HANG_DUMP` is Windows-only. So which program hung is
    **unknown**.
  - That hang is not in T21's scope (T23's area). It has its own session.
- **Its compiles** (600-frame totals, verified):
  - boot and hub: 619 "compiled", but in 481 ms in all (under 1 ms each). Those were loads from Steam's per-shortcut
    Mesa cache, which the creation feedback does not mark as hits (section 4);
  - the level load: about 200 more after the last status line, at about 20 ms each. Those are real first-visit compiles.
- **Its list:** the build folder's list grew from 1,286,748 to 1,505,340 bytes. Merged with every list of this session
  (`nx2/pipeline_states.py --out ~/raiders/work/pipeline_states.bin`): **8,878 pipelines of 2,029 programs**, 239 more
  than before. That matches the level's new pipelines (**inferred**).

**The second preparation** (`t21-prepare2`, clean caches, empty Mesa folder, exit 0, 773,020 kB peak):

| Part | Log line | Time |
|---|---|---|
| State list | `8828 pipelines (8828 shipped), 2013 programs (… 40 with stages not in the seed) … 8673 noted` | 0.4 s |
| Programs | `prepared 21648 shader programs (38102 new, 21 failed …)` | 82.1 s |
| Predicted pipelines | `predicted 7931 pipelines from 6972 notes …: 7931 made` | 60.6 s |
| Precompile | `3060 programs, 6972 graphics and 3015 compute pipelines` | 19.0 s |
| **In all** | | **≈ 162 s** |

### 3b. Your second play session (25 minutes)

`t21-play`, Gaming Mode, your own save, 19:41:51-20:06:52, 34,863 frames in 1,493 s.
- **The build:** this branch `d0ab45c` + the gyro fix + `task/gpu-hang-level-load`, which leaves out program
  `cffdbb02c4dfbd39`'s draws (from 115 s on: "left out by default: it hangs the GPU").
- **No GPU reset and no out-of-memory kill** (verified, `journalctl`). The game ended normally.

**Compiles** (verified, the 1,701 compile lines):
- 804 took 5 ms or more: **real compiles**, 29.2 s of driver time, mean 36.3 ms, 159 over 50 ms. That is about 32 a
  minute over the run.
- They come in bursts at each new level and area. For example 236 between 115 s and 130 s, and 54-93 per 600 frames
  between 147 s and 260 s.
- The other 897 took under 5 ms: loads from Steam's per-shortcut Mesa cache, which the feedback does not mark as hits
  (section 4).
- 9 programs were translated in play.

**The list:** the build folder's list held 6,907 pipelines of 1,481 programs. Merged:
**10,908 pipelines of 2,287 programs** (`~/raiders/work/pipeline_states.bin`, 5.76 MB), 2,030 more than before.

**Re-preparation on the existing caches** (`t21-prepare3`, `RX_VK_PREPARE_AGAIN=1`, the new list shipped):

| Part | Log line | Time |
|---|---|---|
| State list | `17615 pipelines (10852 shipped), 2271 programs (0 translated now …) … 17300 noted` (the shipped list and the folder's own) | 0.6 s |
| Programs | `prepared 21648 shader programs (0 new …)` | 6.8 s |
| Predicted pipelines | `predicted 1831 pipelines from 8860 notes …` | 10.7 s |
| Precompile | `236 programs, 8860 graphics and 198 compute pipelines` | 2.4 s |
| **In all** | | **≈ 20 s** (684,772 kB peak) |

**A finding for T24** (verified by reading `prepare_run`, `vk_draw.cpp`):
- When the translator and the census are unchanged (`PrepareWhy::None`), `prepare_run` returns before
  `state_list_prepare`, so a new shipped list is not read.
- A release that ships a bigger list must therefore run `--prepare-shaders` with `RX_VK_PREPARE_AGAIN=1` (or remove
  `hookshot_prepared.bin`). It then costs about 20 s on a prepared install, against 162 s from nothing.

**The lag and the black patches** (verified figures; the cause is **inferred**; outside T21's scope):

| Time | Event (log line) |
|---|---|
| 873 s | the texture cache passes its budget: `textures 2904 MB (budget 2560 MB), 2579 textures` |
| 940 s on | textures the GPU drew are evicted and made again from the game's memory: `evicted, made again … uploaded from the game's memory` (23 lines, "300 so far" at the end) |
| ~1,062 s on | every frame over 50 ms (8-10 fps). `a frame's replay time`: draw 98.5 ms, descriptors 92.9 ms (2.7 ms at the start, 12-24 ms in levels before). GPU waits stay small (25-76 ms per 5 s) |

- So the frame is CPU-bound in descriptor work once textures churn (**inferred**: each texture gone forces descriptor
  sets to be made again).
- The black patches on the ground are likely GPU-drawn textures, such as ink, made again from the game's memory
  (**inferred**). Whether the left-out program `cffdbb02c4dfbd39` draws them is **unknown**.
- T20 measured the hub at 1.07 GB of textures. This level needs more than the 2.56 GB budget. That is for T20/T22
  (memory budget, CPU time), not T21.

**The cold run after it** (`t21-prepped2`, the hub route, the seed save, its Mesa folder):
- **23 pipelines compiled in play (497 ms)**, 22 of them in boot. 0 in the hub after 90 s. The same as `t21-prepped`.
- Its frame rate is **not comparable**: 7,260 frames in 337 s (21.5 fps), so 2,913 frames over 50 ms.
  - Nothing else ran (verified: no other run, no other game).
  - The Deck was in Gaming Mode then (Steam, gamescope and mangoapp running), and earlier SSH runs were made from Desktop
    Mode (**inferred** cause).
- **Whether the level's first visit is now free of compiles is unknown.** No route reaches a level, and the level hangs
  the GPU until the other session finds why. It is a check for after that fix: load the level from the shortcut and
  grep the compile line.

## 4. Steam's shader pre-caching (step 5)

Three runs from Gaming Mode, with the shortcut started by you:
- shortcut target `steam_launch.sh`, id 3757054675;
- launch options `t21-steam --env ~/raiders/work/t21_steam.env --user-from ~/raiders/work/t17_user_seed`: the T17 route,
  a frame log, and a copy of the seed save;
- before each run, our caches and Steam's folder for the shortcut were moved aside (cold).
*Allow background processing of Vulkan shaders* is a global Steam setting under *Settings → Downloads*, shown only while
pre-caching is on, so there are three combinations, not four.

| | `t21-steam-c1`: pre-caching on, background on | `t21-steam-c2`: on, background off | `t21-steam-c3`: pre-caching off |
|---|---|---|---|
| Steam's folder `shadercache/3757054675/` | made again, **17.9 MB** after the run | made again, **18.0 MB** | **not made** |
| Fossilize | layer on (`ENABLE_VK_LAYER_VALVE_steam_fossilize_1=1`), its dump merged at quit into `fozpipelinesv6/steamapp_pipeline_cache.foz` (10.3 MB) | the same (10.4 MB) | layer not set |
| Mesa cache | `MESA_SHADER_CACHE_DIR` = Steam's folder, single-file, max 5 GB (3.0 MB written) | the same | not set: Mesa's own `~/.cache/mesa_shader_cache` (353 MB before, from earlier Desktop Mode runs; 119 files written) |
| Launch to first frame | 8.1 s | 7.7 s | 7.4 s |
| Pipelines compiled in play (driver time) | 685 (18,329 ms) | 643 (17,058 ms) | 664 (**3,220 ms**) |
| Programs translated in play | 521 | 520 | 528 |
| Draws left out / waits | 16,511 / 439 (6,106 ms) | 17,055 / 381 (5,244 ms) | 12,448 / 349 (789 ms) |
| Frames over 50 ms (run length) | 55 (376 s) | 43 (428 s) | 43 (412 s) |
| Longest frame (in boot) | 2,507 ms | 2,411 ms | 732 ms |

How to read it:
- Every figure is **verified**: `steam_env.txt`, `du`, `find`, the 600-frame totals, `frames.csv`. The first frame is
  the frame log's birth time, against `env.txt`'s.
- **Background processing changed nothing measurable.**
  - c1 and c2 had the same environment (verified, `diff`), the same folder size and the same compiles.
  - No `fossilize_replay` process ran after either run (verified, `pgrep`).
  - Its use is replaying the recording for a *new* driver, which a run on the current one never needs (**inferred**).
  - Whether it rebuilds the shortcut's cache after a Mesa update is **unknown**: not run with a real update.
- **Pre-caching on moves the game's Mesa cache into Steam's folder for the shortcut.** Off, the game uses Mesa's own
  cache, as Desktop Mode and SSH runs do.
- c3 was cold for our caches, but not for Mesa: `~/.cache` held earlier Raiders runs' shaders. So its 664 "compiled"
  took 4.8 ms each on average, against 26-27 ms in c1/c2. This is a cache location effect, not a Steam speed-up.
- **It also answers section 1's open question (inferred):** RADV does not set the creation feedback's cache-hit bit for
  its own disk cache. The pipelines it loaded from there were counted as compiled, and only their time tells them apart.
- **Nothing from Steam's pre-caching reaches the first run** of a non-Steam shortcut. c1 and c2 are `t21-cold` again:
  624 compiles, 71 frames over 50 ms.

**Decision: leave *Shader Pre-caching* on** (Steam's default, and how this Deck is set), **and leave background
processing at its default.**
- Pre-caching is a global setting. Turning it off would take Steam's downloaded caches away from your Steam games and
  buys nothing here.
- **The consequence is for T24's launcher:** with pre-caching on, a game started from the shortcut reads its driver
  cache from `steamapps/shadercache/<shortcut id>/`.
  - A `--prepare-shaders` run started over SSH or from Desktop Mode fills `~/.cache/mesa_shader_cache` instead.
  - So the launcher must run the preparation **inside the shortcut**, as the shortcut's own target, so it inherits
    Steam's `MESA_SHADER_CACHE_DIR`.
  - Our `mkw_vk_pipelines.bin` holds the prepared pipelines either way (**inferred**: RADV's pipeline cache data holds
    the compiled pipelines; `t21-prepped` loaded 18 MB of it and compiled 23).
- `steam_launch.sh` now records Steam's layer, Mesa, RADV and Fossilize variables. It takes `--env <file>` (switch lines
  too long for launch options) and `--user-from <dir>` (a copy of a save folder, as `run.sh`'s). Tests are in
  `tests/test_deck_scripts.py`.

After the runs:
- Steam's original folder for the shortcut (102,076 kB, from T15) is back in place.
- The three runs' folders are in `~/raiders/work/t21_steamcache/{c1,c2}`. c3 made none.
- Our prepared caches are back beside the executable.
- **Pre-caching is still off: turn it back on** in *Settings → Downloads*.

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
4. **Step 4's play lasted 161 s, not 30-60 minutes.** It ended in a GPU hang loading a level (section 3a), and you
   stopped there. The list is built from it, the earlier play on the Deck and this session's runs.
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

## What is left

- **A level's first visit after preparation** is still unmeasured: every level you reached was being met for the first
  time. Load a level you have played, from the shortcut, after `t21-prepare3`, and grep the compile line. The prepared
  set is in place on the Deck.
- **Extending the census** to the archives it misses (T12's deferred item): the 22 boot compiles left after preparation.

## State left behind

- **Branch** `task/T21-shader-and-pipeline-caches`, from `main` at `632e782`.
  - Changed: `gpu/vk/vk_draw.cpp`, `gpu/vk/vk_draw.h`, `gpu/vk/vk_replay.cpp`, `nx2/make_game.py`,
    `games/raiders/game.py`, `scripts/deck/steam_launch.sh`, three tests, and this report.
  - Not pushed.
- **The build folder `~/raiders/work/sa/build/`** has the third preparation's set (section 3b, the 10,908-pipeline list
  shipped), on top of the second's (section 3a): programs, notes,
  our pipeline cache, the shipped list (8,878 pipelines), and `t21-prepped2`'s additions. Its binary is the one the
  gyro session built (this branch plus the gyro fix).
- **Set aside under `~/raiders/work/t21_caches/`:**
  - `before/`: the caches as they were at the start of T21, including the 2.8 GB program cache and the 10,010-record
    play list;
  - `cold-uncounted/`: a first cold run made before the counter covered development builds;
  - `warm/`: the cold and warm runs' caches;
  - `resume/`: the interruption test;
  - `prepared/` → back in place after the Steam runs, then `after-play/`: the set your play ran on;
  - `steam-c1`, `steam-c2`, `steam-c3`: the Steam runs' caches.
  - Steam's runs' own shader folders are in `~/raiders/work/t21_steamcache/{c1,c2}`. Steam's original folder for the
    shortcut is back in place.
  - All are game-derived and stay on the Deck. `before/` is the one to keep if you want the old state back. The others
    are safe to delete.
- **Mesa folders** `~/raiders/work/t21_mesa/{cold,cold-uncounted,prep,resume,prep2}`: safe to delete.
- **The merged lists before your plays** are `~/raiders/work/t21_pipeline_states_before_play.bin` and
  `t21_pipeline_states_before_play2.bin`.
- **Your save.** The acceptance run, written without `--user-from`, played from the real save folder, and the game
  rewrote `save.dat` at 16:19. It is now md5 `5ea39bb3…` (5,554 B). A copy is in
  `~/raiders/work/t21_save_after_cache_warm/`.
  - Its md5 before the run was not recorded (**unknown**). It is not `d9dfb4bb…` (the T17 seed, still in
    `t17_user_seed`), `73ef847d…` (`t17_check1_save`) or `1180f22a…` (`t16_save1`).
  - The run only walked the hub loop, so the progress lost is at most what the game autosaves there (**inferred**).
  - Nothing was restored: you chose to keep it.
  - Your play sessions saved progress: the save is now `6030255b…`. The copies from before them are in
    `~/raiders/work/t21_save_before_play/` (`5ea39bb3…`) and `t21_save_before_play2/` (`b9029565…`).
