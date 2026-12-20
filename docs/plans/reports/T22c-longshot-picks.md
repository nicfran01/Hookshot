# T22c · Longshot's performance changes, picked one at a time (option 1 of the 2026-12-15 blocker)   (2026-12-15)

The user chose option 1 of `BLOCKER-T22c-2026-12-15-longshot-rust.md`: stay on the C pipeline and bring over Longshot's runtime
performance changes one at a time, each measured on the Deck. Branch `task/T22c-longshot-picks`, from
`task/T22c-raiders-sixty-fps` at `073b439c`.

Every claim is **verified** (the command, file or log line named) unless it says **inferred** or **unknown**.

> **Correction (2026-12-19, T22c close-out).** The scripted route does not always play out the same way. The same inputs
> end either at the dock (the player takes damage, the water, a fight), the heavier outcome, or stuck in the fence
> enclosure, the lighter one. Two of the three baseline runs below (`pk-base2`, `pk-base3`) took the dock path. Every
> recorder-thread run took the fence path (`work/t22c/picks/eye/paths_rec.png`).
> - On the same path, the recorder thread's gain is about +1 to +3 fps (`pk-base1`, fence, 53.9, against 54.6-56.8), not
>   +6.8.
> - It is still kept. Longshot measured the same on the Deck, and every recorder run is above the fence baseline.
> - `T22c-sixty-fps.md`, "Close-out", has the path check for every A/B of T22c.

## Short answer

- **Kept: the recorder thread, Raiders' Auto default.** On the T17 route, `RX_VK_RECORDER=thread` gave **54.6 / 56.8 / 56.8
  fps against 53.9 / 47.1 / 46.9** (mean +6.8 fps, +14%). Every recorder-thread run was above every baseline run.
  - p99 21.0-21.5 ms against 22.7-24.9; 1% low 33.2-33.7 against 30.5-31.8.
  - The slowest 10 s window was 516-531 frames against 460-479. The slowest time-log window was 0.894-0.898 against 0.760-0.840.
  - 0 skips, 0 device lost, and the picture the same by eye.
  - It is Longshot's own Deck result (#3157: 9.6-14.3% faster frames in Ocarina). Longshot turned it on through Auto rules that
    don't cherry-pick here, and that don't reach a 3-core process. So the default is a Raiders gate:
    `gpu/vk/raiders_threads.h`, called from `threaded_choice`.
- **Tried and reverted: #2030, the event-driven order watch** (`RX_VK_SYNC_WATCH_EVENT`). 47.8 / 50.1 / 50.3 fps against the
  same baseline: no difference beyond the runs' spread, as Longshot found. It moves the stopped work's replay onto the order
  thread (13.5-14.8 ms held a time, against 2.4-2.9).
- **Left out, with the reason:**
  - **#3494, the readback copy plan:** the Deck has no buffer mirrors ("VRAM mirror of buffer pools off"), and there the function
    returns early 63 times in 64.
  - **#3493, the occlusion list:** it applies only with the render thread on, which the Deck doesn't run.
  - **The per-draw fast-path series** (#2899 to #3048, #3328): 11 commits, each of which conflicts alone (below). That is a port,
    not a pick.
- **The held-60 check still fails** on the best runs: window 531 of 590 frames, time-log 0.898 of 0.98. p99 under 25 ms passes in
  every recorder-thread run.

## The build and the runs

- **The build:** one Deck build for the A/B (`804eb8e7`: T22c's tip, plus #2030 picked). It used the acceptance's build command
  (`scripts/deck/sync.sh`, then `scripts/deck/build.sh --no-sync A64_HOT_FUNCS=... A64_HOT_CHUNK=1 RX_PGO=...`), exit 0.
  `vk_replay.cpp`'s md5 was the same on both machines (`3a598497…`), and `longshot_vk.so` was built at 20:50 with the switch in it.
- **The runs:** `work/t22c/picks/route.sh`, session 4's wrapper. Each is the route command plus `RX_VK_OCC_LOG=1
  RX_VK_LOG_READBACK_RANGES=1 RX_VK_LOG_SETTLE=1`, 330 s, from a fresh copy of the seed save (`--user-from`).
- **The order:** base, watch, rec; then watch, rec, base, rec, base, watch.
- **The modes:**
  - baseline = `RX_VK_SYNC_WATCH_EVENT=0` (the watch as before);
  - watch = the switch unset (#2030 on);
  - rec = `RX_VK_SYNC_WATCH_EVENT=0 RX_VK_RECORDER=thread`.
- **Each run's mode was checked in its log.** Every run's start line says "Threaded rendering: Auto: off (3 cores of 6 logical
  processors; ...)". The rec runs log the recorder's packet lines, and the watch runs log the watch's sleep line.
- **The real save:** `save.dat` md5 `6030255b7a97b10397ffb41148fad20c` before and after each run (`work/t22d/saves.txt`).

| Run | Mode | Mean fps | 1% low | p50 | p95 | p99 | Slowest 10 s window | Slowest time-log | ub (median) | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|---|
| `pk-base1` | baseline | 53.9 | 31.8 | 18.36 | 21.28 | 22.72 | 479 | 0.840 | 2,223 | 0 / 0 |
| `pk-base2` | baseline | 47.1 | 30.5 | 21.11 | 23.21 | 24.75 | 460 | 0.761 | 2,213 | 0 / 0 |
| `pk-base3` | baseline | 46.9 | 30.8 | 21.19 | 23.42 | 24.88 | 461 | 0.760 | 2,205 | 0 / 0 |
| `pk-watch1` | #2030 on | 47.8 | 27.5 | 20.79 | 22.77 | 24.62 | 464 | 0.765 | 2,201 | 0 / 0 |
| `pk-watch2` | #2030 on | 50.1 | 29.4 | 19.88 | 21.59 | 23.31 | 466 | 0.809 | 2,222 | 0 / 0 |
| `pk-watch3` | #2030 on | 50.3 | 32.7 | 19.75 | 21.52 | 22.93 | 465 | 0.825 | 2,222 | 0 / 0 |
| `pk-rec1` | recorder thread | 54.6 | 33.7 | 18.20 | 20.08 | 21.51 | 516 | 0.894 | 2,221 | 0 / 0 |
| `pk-rec2` | recorder thread | 56.8 | 33.2 | 17.47 | 19.74 | 21.00 | 530 | 0.898 | 2,222 | 0 / 0 |
| `pk-rec3` | recorder thread | 56.8 | 33.6 | 17.46 | 19.79 | 21.12 | 531 | 0.895 | 2,222 | 0 / 0 |
| `pk-default1` | the final build, no switch (Auto: the recorder thread) | 56.7 | 33.0 | 17.48 | 19.67 | 21.12 | 530 | 0.895 | 2,221 | 0 / 0 |
| `pk-default2` | the final build, no switch | 56.4 | 31.4 | 17.60 | 19.78 | 21.08 | 532 | 0.891 | 2,221 | 0 / 0 |

The columns are as session 3 and 4 measured them: `work/t22d/held60.sh` and `work/t22c/s3/summ.py`
(`work/t22c/picks/held60.txt`, `summ.txt`). Every run is at the high ub level (2,201-2,223).

**The order lock** (`RX_VK_LOG_SETTLE=1`'s last `sync_order_mu` lines, `work/t22c/picks/ordermu.txt`; slot 1 the Presentation
Thread, slot 2 the order thread):

| Mode | Presentation Thread's wait a present | Order thread's hold, each and a present |
|---|---|---|
| baseline | 5.95-8.58 ms | 2.45-2.88 ms; 6.2-8.9 ms |
| #2030 on | 12.81-13.89 ms | 13.47-14.76 ms; 13.3-14.6 ms |
| recorder thread | 2.65-4.09 ms | 1.09-1.85 ms; 2.8-4.3 ms |

- **#2030's watch:** it slept 14,660 times with nothing stopped, 15,403 times until a deadline or a kick, and 6,475 for a
  millisecond. It looked 14,235 times and was kicked 30,065 times in a run (`pk-watch1`'s last line).
- **What that does:** it looks less often, and each look replays more under the lock. The Presentation Thread then waits for
  that, and replays less itself (its holds fall from 1.5-1.7 ms to 0.33-0.36 ms). The frame comes out the same
  (**inferred** from the two lines).
- **The recorder thread** halves the Presentation Thread's wait for the lock. What it takes off the replay is the Vulkan
  recording and the submits (`RX_VK_RECORDER_PARTS`).

**The picture:** six evenly spaced route shots of `pk-base2`, `pk-rec2` and `pk-rec3` side by side
(`work/t22c/picks/eye/base2_rec2.png`; game pictures, not in git). The HUD, ink, water, geometry and ship look as the baseline
does, with no missing or corrupt surfaces. The route's place differs from run to run, as the input script's times meet a
faster or slower game (**inferred**). No `VK_ERROR`, fatal or strike line in any run. Not repeated this session: the gear menu
by pixels, the beach tutorial's health, the pop-in count (session 4's checks).

## The default: `gpu/vk/raiders_threads.h`

- **Why it needs a rule of its own:**
  - Longshot's own changes are Auto rules. #3157 (`1c8c2634`) runs the recorder thread from 4 cores without mirrors, and #3159
    (`f5c97a60`) at any core count.
  - They sit on its menu moved to Rust (`game/mods/developer/mod.toml`): the pick conflicted in the switch table, three docs
    files, `tests/test_threaded_rendering.py` and a deleted-here `mod.toml`.
  - Even #3157's constant would not reach the Deck's 3-core process: `without_mirrors` is asked only once Auto picked both
    threads, at 4 cores.
- **The rule:** for a game that isn't Ocarina (`vk_game_oot`), Auto's "fewer cores" answer becomes the recorder thread alone.
  So does `without_mirrors`' "off" below its 6-core tier (a Deck held to 4 cores). The render thread stays off.
- **What stays as it was:** the row's On and Off, an unsafe run (the capture off, `RX_VK_LOW_SPEC`, a dump, a benchmark),
  Ocarina, and `RX_VK_RECORDER` set (it overrides the row).
- **The checks:**
  - `tests/test_raiders_threads.py` (new) compiles the rule against the real `threaded_rendering.h`: every row value,
    0-16 cores, safe or not, both games. It also runs `threaded_choice` cut from `vk_menu.cpp` in 10 cases, start line
    included.
  - `tests/test_threaded_rendering.py`'s choice fixture gets the rule's text (`(raiders)`-marked). Ocarina's cases and the
    45 broken copies pass unchanged.
  - The switch table's `RX_VK_RECORDER` row says Raiders' default.
- **The final build on the Deck** (`cc4a5426`; `vk_menu.cpp` and `vk_replay.cpp` md5 the same on both machines,
  `longshot_vk.so` built at 21:52, the acceptance's build command, exit 0):
  - **The start line,** with no switch set: "Threaded rendering: Auto: the recorder thread only (3 cores of 6 logical
    processors; the render thread off: (raiders) Raiders runs the recorder thread alone below Auto's tier)".
  - **The route:** `pk-default1` and `-2`, 56.7 and 56.4 fps, as the A/B's recorder-thread runs (table above).
- **The gear menu by pixels** (`pk-gear-rec`, the default, against `pk-gear-off`, `RX_VK_RECORDER=off`, which logs no
  recorder line; `work/t22d/gearcmp.py` from present 6,000, `work/t22c/picks/gearcmp.txt`):
  - each recorder shot against its nearest off shot: mean difference 1.61-2.48, 2.60-4.03% of pixels off by more than 32;
  - the off run's own consecutive shots: 2.56-3.37 and 4.07-5.37%.
  - The same within the menu's own motion.
- **T13's beach check** (`pk-beach-rec`, the default, as session 3's `c60-rl-beach-on`, `work/t22c/picks/other.sh`):
  - **Health:** 100/100 at presents 8,520, 14,400 and 21,120 at the reticle step (`work/t22c/picks/eye/beach_rec.png`).
  - **The occlusion log:** 5,166 reports, 56.4% of them 0, 0 left visible, written 1.0 recordings after the report, the same
    as session 3's.
- **Not run:** the pop-in count (session 4's `pop.sh`).
- **0 skips, 0 device lost and the real save unchanged** in all 14 Deck runs of this session.

## The per-draw series: why it is a port

- **The series:** Longshot's replay-thread cuts from 1-4 Dec, each behind its own switch.
  - `05fe90f6` #2920 (descriptor memos), `018dd2ef` #2899 (UBO delta), `4e762a4b` #3001 (`RX_VK_TEX_BTREE_GET_FAST`),
    `54877b1a` #2997 (`RX_VK_WB_CPU_WORDS_FAST`), `d6329189` #2991 (`RX_VK_PIPE_FAST`), `7efa6701` #2976;
  - `1ce8f589` #2952 (`RX_VK_DESC_SPAN_FAST`), `b40214d2` #2968 (`RX_VK_RECORDER_FAST`), `2eb2f9f1` #2949 (`RX_VK_CMD_FAST`),
    `7cd35e4b` #3048 (`RX_VK_DRAW_OVERHEAD_LEAN`), `cf6ce98f` #3328.
- **Each conflicts alone** on this branch (a scratch worktree, each picked on the branch's tip and aborted). The conflicts are
  in `vk_draw.cpp` (8 of 11), `vk_main.cpp`, `vk_replay.cpp`, `vk_memory.cpp`, `switches.def` and `tests/test_hos_ab.py`
  (8 of 11).
- **Why it matters for Raiders:** T22d found the post-sync slowdown grows with the draws a frame. The recorder thread's gain
  says the replay thread's CPU time per frame matters on the Deck. So this series is the next candidate (**inferred**).
- **What it needs:** a planned task. Longshot's later PGO profile (`9ffe8fc8`, +6% in Ocarina's CPU-bound Market) was recorded
  on that code and has no counterpart here.

## The Mac suite

- **With #2030 picked** (`work/t22c/picks/suite.log`): `925 passed, 64 failed, 23 skipped in 1307 s`.
  - Against session 4's names, one new failure: `tests/test_game_gates.py`. It compared `MKWVK_API_VERSION` with
    `longshot/main`'s, which this session's fetch moved to `c3c6161d` (109, against the merged 45).
  - Fixed in `27cb4b55`: the check reads the merge base (`8aa5ab87`).
  - `test_sync_watch_event.py` passed.
- **On the final code** (`cc4a5426`, `work/t22c/picks/suite2.log`): `926 passed, 63 failed, 23 skipped in 1345 s (linux, 4 at
  once)`.
  - The failures are the same 63 names as session 4's, none new and none gone.
  - `pass tests/test_raiders_threads.py` (new), `test_threaded_rendering.py`, `test_game_gates.py`, `test_switch_table.py`.
  - No `<name> 2|3.<ext>` copies before either run.

## State left behind

- **Branch** `task/T22c-longshot-picks`, on `073b439c`:
  - `804eb8e7` #2030 picked, then reverted (`cc4a5426`);
  - `27cb4b55` the game gates' test;
  - `e91cb7d5` the recorder-thread default;
  - this report.
  - Nothing pushed.
- **The Deck:** the final build (the default), and the runs `pk-*` in `~/raiders/work/runs/`.
- **Not in git** (`work/t22c/picks/`): `route.sh`, `other.sh`, `sheet.py`, the build and run outputs, `summ.txt`,
  `held60.txt`, `ordermu.txt`, `gearcmp.txt`, the suite logs, `eye/` (game pictures).

## Next

The per-draw series above, as its own planned task, is the remaining lead from Longshot's runtime. The planning session decides
it and whether it comes before T22c's step 5. With the recorder thread, the route's best is 56.8 fps: the held-60 check still
needs about 3-4 fps more (slowest window 531 of 590, time-log 0.898 of 0.98).
