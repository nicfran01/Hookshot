# T22 · CPU performance on the Deck: threads, hot list, PGO   (2026-11-19)

**Short answer.**
- **The Deck already holds 30 fps on the T17 loop.** Every gameplay run measured has **0.3-0.4% of frames over
  33.4 ms**, against the criterion's 5%. **60 fps is not held:** 65-100% of frames take longer than 16.7 ms. Runs
  average 50-58 fps, with a 1% low of 40-45 fps. The acceptance run on the final build (hot list,
  link order, PGO): **0.7% of 17,340 frames over 33.4 ms**, boot included (section 6).
- **The limit is the replay, on one thread.** While the game's main thread waits (79% of sampled instants), the
  Presentation Thread is running its frame function, and 96% of that thread's running time is
  `nvnQueueSubmitCommands` → the Vulkan replay. A frame's replay takes about 16 ms of CPU. The GPU takes 11.8 ms a
  frame. The game's own threads are not the limit.
- **Threads:** only `RX_VK_CAPTURE_THREADS=4` is kept (four capture copy helpers in place of the Deck's default of
  two). In three runs it gave 54.7-56.8 fps and a 1% low of 43.6-45.2, against 50.6-56.2 and 40.3-43.4 for the
  default. It is now in `games/raiders/deck_env.txt`. `RX_VK_ASYNC=1` hangs before the first frame.
- **The hot list (776 functions) and link order (2,775 functions) gave no measurable gain.** The game's CPU time a
  frame did not change, and fps stayed inside the run-to-run spread. That is expected, because the replay (C++ in
  `hookshot_vk.so`, already at `-O2`) is the limit, not lifted code (**inferred**).
- **PGO (now possible on Linux through a new runtime, `host/posix/pgo_posix.c`) gave no fps gain either.** Profile
  from 305 s of play: `~/raiders/work/raiders_pieces.prof`, 1,382 records. The worker threads' CPU time fell by
  about 5% (30.1 against 31.4-32.6 ms a frame). The main thread and fps did not change.
- **The frame cap moved to T22a** (`BLOCKER-T22-2026-11-17.md`, option A). Raiders' game time follows frames, so
  any cap below 60 slows the game.

Claims are **verified** (a command, file:line or log line is named) unless marked **inferred** or **unknown**. Logs,
frame logs and samples stay in `work/runs/t22-*` and `work/t22/` on the Mac, and in `~/raiders/work` on the Deck,
never in git.

## 1 · Method

- **Route and save:** the T17 hub loop (`games/raiders/scripts/area1_loop.txt`), 330 s, with a fresh copy of the
  seed save every run (`run.sh --user-from ~/raiders/work/t17_user_seed`). The real save folder was not used. Its
  `save.dat` md5 was `6030255b7a97b10397ffb41148fad20c` before the runs and the same after the last one (**verified**,
  `md5sum` on the Deck).
- **Profile:** handheld (`HOS_HANDHELD=1`, the shipped Deck profile), `RX_VK_FRAME_LOG=frames.csv`,
  `HOS_THREAD_TIMES=10`.
- **Frames counted:** from 90 s, to leave out boot and the first load. A typical run has 12,500-14,300 such frames.
- **The level problem.** Runs of the same build settle at different amounts of replay work: the median uniform
  buffer updates a frame (from the `vk: … ub updates` lines) range from 874 to 2,181 for identical builds and
  switches, and fps follows it. So:
  - one run is not a measurement;
  - a switch counts only if it wins over several runs, or over a run at a similar level.
  - Why a run settles where it does is **unknown**. It is the same "each run settles at its own level" seen since
    T16.

## 2 · Where the time goes (step 1)

`t22-prof`: the route with `HOS_PROFILE=10 RX_VK_PASS_TIMING=1 RX_VK_SLOW_LOG=33` and the all-thread sampler
(`HOS_SAMPLE_ALL`) from 100 s to 320 s. It gives 17,591 instants. Sampling costs about 4-6 fps (49.5 fps).

The Linux sampler works (`host/posix/prof.c`). Two fixes were needed to read its output:
- **`scripts/prof.py` `elf_name`:** demangled names in an anonymous namespace read as `mkwvk::`, which cut every
  function there into one. They now read as `mkwvk::{anon}::<name>`.
- **The `.go` file:** a background `touch` in an SSH session on the Deck dies with that session. So the Mac times
  the `.go` file.

**Running share by thread** (`scripts/crit.py`, share of instants each thread is on a CPU):

| Thread | Share |
|---|---|
| Presentation Thread | 47.3% |
| sead::MainThread | 20.9% |
| ModuleSystemWorker1-5 | 7.3-12.8% each |
| BaseProcExecutor0-5 | 3.9-10.1% each |
| mkw_vk_order | 1.8% |
| AudioFrameworkThread | 1.7% |

**Critical path** (`crit.py`):
- The main thread is blocked in 79.1% of instants.
- In those instants, 41.9% of running game code is `f_831d7f20`, the Presentation Thread's frame function. Its
  callees reach `nvnQueueSubmitCommands`.
- With no game thread running (20.7% of instants), the Presentation Thread is in `f_831d7f20` in 70.3% of them.

**The Presentation Thread** (`scripts/vkprof.py`, 10,533 running samples):

| Inclusive | Function |
|---|---|
| 95.8% | `n_nvnQueueSubmitCommands` |
| 80.4% | `mkwvk::{anon}::replay` |
| 63.6% | `mkwvk::draw` |
| 23.3% | `mkwvk::{anon}::build_descriptors` |
| 21.1% | `libvulkan_radeon.so` (the driver) |
| 14.3% | `collect_in` (`host/rx_backend.c`) |
| 12.0% | `mkwvk::capture_make` |

| Self | Function |
|---|---|
| 21.1% | `libvulkan_radeon.so` |
| 14.3% | `collect_in` |
| 4.9% | `mkwvk::{anon}::build_descriptors` |
| 3.4% | `mkwvk::{anon}::texture_view_of` |
| 3.4% | `mkwvk::{anon}::dw` |
| 3.3% | `mkwvk::{anon}::texture_answer` |
| 3.3% | `mkwvk::{anon}::replay` |

**Pass timing** (`RX_VK_PASS_TIMING=1`):
- A frame's submit is about 16 ms of CPU: draws 11.9 ms, descriptors 5.75 ms, command recording 4.0 ms (these
  overlap).
- GPU time is 11.8 ms a frame (the median of 148 ten-second windows).
- The Presentation Thread uses 83-86% of a core (`HOS_THREAD_TIMES`).

**Game CPU a frame** (`HOS_THREAD_TIMES`, the sum over the run divided by frames):
- the main thread: 7.1-7.4 ms;
- all workers: 31-33 ms, spread over seven-plus threads.

On four cores and eight threads, that leaves the main thread waiting on the replay, not the reverse. The GPU, at
11.8 ms against a 17-20 ms frame, is not the limit (**inferred** from the two times).

## 3 · Thread experiments (step 2)

Each is one named run of the same route, with one variable changed from the default. All runs except the
`RX_VK_CAPTURE_THREADS=0` row have `RX_VK_CAPTURE_THREADS=4`, and that row's comparison is with the default.

| Run | Change | Frames | Mean fps | 1% low | > 33.4 ms | > 16.7 ms | ub a frame |
|---|---|---|---|---|---|---|---|
| `t22-base` | none (capture threads 2) | 13,863 | 56.2 | 43.0 | 0.4% | 77.8% | 1,380 |
| `t22-base2` | none | 12,610 | 50.6 | 40.3 | 0.3% | 97.9% | 2,106 |
| `t22-base3` | none | 13,350 | 53.9 | 43.4 | 0.3% | 87.1% | 1,150 |
| `t22-base4` | none | 13,403 | 53.9 | 43.0 | 0.3% | 87.0% | 1,171 |
| `t22-cores4` | `HOS_CORES=4` | 12,855 | 52.1 | 42.4 | 0.3% | 99.7% | 2,073 |
| `t22-reserve0` | `HOS_RESERVE_CORE=0` | 13,204 | 53.2 | 42.7 | 0.3% | 86.2% | 2,101 |
| `t22-vcores0` | `HOS_VCORES=0` | 14,336 | 57.7 | 45.0 | 0.3% | 64.6% | 917 |
| `t22-async1` | `RX_VK_ASYNC=1` | 0 | hang | | | | |
| `t22-capthr0` | `RX_VK_CAPTURE_THREADS=0` | 12,762 | 51.5 | 41.8 | 0.4% | 94.5% | 2,105 |
| `t22-capthr4` | `RX_VK_CAPTURE_THREADS=4` | 14,117 | 56.8 | 43.9 | 0.3% | 65.2% | 2,099 |
| `t22-capthr4b` | `RX_VK_CAPTURE_THREADS=4` | 13,980 | 56.4 | 45.2 | 0.3% | 76.3% | 874 |
| `t22-capthr4c` | `RX_VK_CAPTURE_THREADS=4` | 13,579 | 54.7 | 43.6 | 0.3% | 84.4% | 1,171 |

Decisions (the rule: keep a change only if the 1% low rises and the mean does not fall):
- **`RX_VK_CAPTURE_THREADS=4`: kept.**
  - The default on the Deck is 2. The replay starts 4 only with 12 or more hardware threads, and the Deck has 8
    (`gpu/vk/vk_memory.cpp:1475-1477`, **verified**).
  - At similar levels it wins:
    - `capthr4` 56.8 / 43.9 at 2,099 ub, against `base2` 50.6 / 40.3 at 2,106 and `capthr0` 51.5 / 41.8 at 2,105;
    - `capthr4c` 54.7 / 43.6 at 1,171, against `base4` 53.9 / 43.0 at 1,171.
  - Added to `games/raiders/deck_env.txt`.
- **`HOS_CORES=4`, `HOS_RESERVE_CORE=0`:** not kept. At their level (2,073-2,101 ub) they are 1.5-2.6 fps above
  `base2` and below `capthr4`. The gain is within the spread (**inferred**).
- **`HOS_VCORES=0`:** not kept. Its run settled at 917 ub, the low level, where the default also reaches 56-57 fps
  (`capthr4b`). One run cannot separate the switch from the level (**unknown**). It is a candidate to repeat in
  T22a.
- **`RX_VK_ASYNC=1`:** not kept. No frame was presented. The log stops at `submission 10 … stopped at command
  buffer 0's wait for event … (has 0)`: a wait on an event that the async path never signals (**verified**, the
  log; the cause is **unknown**). No device lost.

## 4 · Hot list and link order (step 3)

- **The hot list:** `scripts/hotlist.py work/t22/t22-prof_all.txt … 0.85 1500` selected **776 functions** (85% of
  lifted-code samples, at most 1,500).
  - `hotlist.py` added upstream's Zstd decoder list for any game. It is now added only for Ocarina (the game from
    `HOOKSHOT_GAME`, `OOT_EXEFS` or the dump; `tests/test_hotorder.py`).
- **The link order:** upstream has no script for `hot_order.txt` (`grep -rn hot_order scripts nx2` finds only the
  reader at `nx2/build.py`). The new `scripts/hotorder.py` writes one from the same samples.
  - Each sample counts once for its innermost function in the executable and once for its innermost lifted
    function.
  - The functions are ordered by count.
  - Result: **2,775 functions**, lifted and runtime.
  - Tested by `tests/test_hotorder.py`.
- **The build:** `scripts/deck/build.sh A64_HOT_FUNCS=/home/deck/raiders/work/hot_funcs.txt A64_HOT_CHUNK=1`.
  - Before, `build.sh` passed no build switches into the container, and never ran `nx2/split_hot.py`. It now takes
    `A64_HOT_FUNCS`, `A64_HOT_CHUNK`, `RX_PGO`, `RX_HOT_OPT` and `RX_NO_ORDER` (each checked, others refused). With
    `A64_HOT_CHUNK` it splits `code_hot.c` between the lift and the build (`tests/test_deck_scripts.py`).
  - **2,470 s in all:** lift 180 s, split 1 s, compile and link 38 min 08 s.
  - 776 of 776 functions were found and put in 8 pieces. Each piece took 127-600 s at `-O2`.
  - Peak RSS was 5.30 GB for the lift and 1.71 GB for the compile and link (GNU `time`'s largest process, **verified**,
    `work/t22_build_hot.log`), with `--jobs 4`.
  - For comparison, a rebuild without the hot list took 195 s, almost all of it the lift, because the objects were
    cached (`work/t22_build_base.log`).
- **The order is in effect:** `f_831d7f20`, `f_83221440` and `f_83220f20` sit together at `0x1731100`-`0x174f960`
  in the linked binary (**verified**, `nm`).
- **Result:** no gain.

| Run | Mean fps | 1% low | > 33.4 ms | > 16.7 ms | ub a frame | Main thread a frame | Workers a frame |
|---|---|---|---|---|---|---|---|
| `t22-hot1` | 55.4 | 43.4 | 0.3% | 76.8% | 2,181 | 7.24-7.74 ms | about 32 ms |
| `t22-hot2` | 50.5 | 40.4 | 0.3% | 97.0% | 2,039 | | |
| default (capture 4) | 54.7-56.8 | 43.6-45.2 | 0.3% | 65-84% | 874-2,099 | 7.09-7.35 ms | 31.4-32.6 ms |

- The game's CPU time a frame did not fall, and fps is inside the spread (`hot2` is below every capture-4 default
  run).
- This fits section 2. Lifted code is not the critical path: the replay is C++ in `hookshot_vk.so`, already at
  `-O2` and outside the hot list (**inferred**).
- The files stay on the Deck (`~/raiders/work/hot_funcs.txt`, `hot_order.txt`) as `PERF_FILES` names them. Shipping
  them costs nothing, and they help if the game's own threads become the limit later.

## 5 · PGO (step 4)

- **The runtime.** Upstream's `RX_PGO=gen` works only on Windows: `host/pgo_rt.c` writes COFF sections. So
  `build.py` left it out on Linux, and an instrumented Linux build had no way to clear or write its counters
  mid-run. The new `host/posix/pgo_posix.c` uses compiler-rt's own profile runtime instead:
  - It reads `HOS_PGO` from the environment, or from a `HOS_PGO=` line in the run's env file.
  - A thread checks every 500 ms. If `<path>.reset` exists, it clears the counters. If `<path>.dump` exists, it
    writes them to `<path>`, deletes `.dump` and logs `pgo: counters written to <path> (ok)`.
  - At exit it writes to `<path>.exit`, so a training profile is never overwritten.
  - `tests/test_pgo_posix.py` builds it with the counters, resets, dumps and reads the result back with
    `llvm-profdata`.
- **The instrumented build:** the hot list, 8 pieces, `-O1 -fprofile-instr-generate`. It took 848 s (the rest of
  the code was cached). The binary has the three runtime symbols (**verified**, `nm`).
- **Training (`t22-pgo-train`):** 430 s on the T17 route extended to 413 s, from the seed save, handheld. Counters
  were cleared at 95 s (after loading) and written at 400 s, so the profile covers 305 s of play (**verified**,
  `pgo: counters written to …/raiders.profraw (ok)`). The instrumented game ran at 29.9 fps, against about 55
  for `-O2`.
- **The profile:** `llvm-profdata merge` (LLVM 23, `~/raiders/deps/emsdk/upstream/bin`).
  - It has 1,382 records (functions) and 408,788 blocks.
  - 605 of the records are static helpers. Their names already carry their piece (`code_hot_<n>.c:`), because the
    instrumented build was split the same way. So `nx2/pgo_pieces.py` wrote them unchanged ("1382 records, 0
    helpers for 8 pieces") into `~/raiders/work/raiders_pieces.prof` (3.4 MB, the `PERF_FILES` name).
- **The `RX_PGO` build:** `build.sh … RX_PGO=/home/deck/raiders/work/raiders_pieces.prof`.
  - 771 s in all: lift 179 s, compile and link 9 min 52 s, of which the 8 hot pieces took 129-586 s.
  - The hot-flag fingerprint changed (`9ab9eea29d` to `d59a3c7547`) and the lifted-code fingerprint did not
    (`de039633e5`), so the profile is in the hot pieces' flags (**verified**, the build logs' `object keys:` line).
    clang printed no profile-mismatch warnings.
- `make_game.py` now takes the profile's name from the game config (`perf_files()`,
  `tests/test_make_game_perf_files.py`).

| Run | Build | ub a frame | Mean fps | 1% low | > 33.4 ms | > 16.7 ms | Main a frame | Workers a frame | Presentation a frame |
|---|---|---|---|---|---|---|---|---|---|
| `t22-pgo1` | hot + PGO | 1,148 | 55.5 | 44.4 | 0.4% | 84.2% | 7.25 ms | 30.06 ms | 15.26 ms |
| `t22-pgo2` | hot + PGO | 2,102 | 50.8 | 42.1 | 0.3% | 97.2% | 7.51 ms | 30.15 ms | 16.99 ms |
| `t22-hot1` | hot | 2,181 | 55.4 | 43.4 | 0.3% | 76.8% | 7.24 ms | 31.91 ms | 15.26 ms |
| `t22-hot2` | hot | 2,039 | 50.5 | 40.4 | 0.3% | 97.0% | 7.74 ms | 32.10 ms | 16.94 ms |
| `t22-capthr4c` | default | 1,171 | 54.7 | 43.6 | 0.3% | 84.4% | 7.35 ms | 31.62 ms | 15.58 ms |
| `t22-capthr4` | default | 2,099 | 56.8 | 43.9 | 0.3% | 65.2% | 7.27 ms | 32.57 ms | 14.61 ms |

(All runs use capture threads 4 and handheld mode. CPU a frame comes from `HOS_THREAD_TIMES`: the 22 ten-second
windows after boot, divided by frames.)

- **Gain: none in fps.** At the low level, `pgo1` is 0.8 fps and 0.8 fps (1% low) above `capthr4c`. At the high
  level, `pgo2` is 6 fps below `capthr4`. Both differences are inside the spread between identical builds (`hot1`
  and `hot2` differ by 5 fps).
- **The worker threads' CPU time fell by about 5%:** 30.1 ms a frame in both PGO runs, against 31.4-32.6 ms in
  every earlier run. The main thread did not change. This is the part PGO can reach: it optimises lifted code, and
  the workers run mostly lifted code (**inferred**). The frame rate does not follow, because the Presentation
  Thread (15-17 ms a frame) is the limit.
- **Kept:** the profile, as `PERF_FILES` names it. It costs nothing at run time.

## 6 · Final distribution against 60 and 30 (step 6, for T22a)

The final build has the hot list, the link order and the PGO profile. It ran on the acceptance route from the
seed save (`--user-from`) twice:
- **`perf-final`:** the switches exactly as the acceptance command gives them. That means no Deck profile: no
  `HOS_HANDHELD`, and capture threads at the default of 2.
- **`perf-final-hh`:** the same, plus the Deck profile's two switches (`HOS_HANDHELD=1 RX_VK_CAPTURE_THREADS=4`).

**The acceptance commands' output (verified):**
```
  776 /home/deck/raiders/work/hot_funcs.txt
 2775 /home/deck/raiders/work/hot_order.txt
-rw-r--r-- 1 deck deck 3402824 Nov 19 22:56 /home/deck/raiders/work/raiders_pieces.prof
perf-final:     0.7% of 17340 frames over 33.4 ms        (the criterion: at most 5%)
perf-final-hh:  0.7% of 18180 frames over 33.4 ms
tests/run_all.py make_game pgo hot: 9 passed, 1 failed (test_hookshot_launch.py: the Mac /var symlink, in mac-test-baseline.md)
git status --porcelain | grep -ci "hot_funcs\|hot_order\|\.prof": 0
```
The awk counts the whole run, boot included. In boot and the first load, 69 and 81 frames are over 33.4 ms.

**From 90 s** (gameplay only):

| Run | Frames | Mean fps | 1% low | Median | p95 | p99 | p99.9 | Longest | > 16.7 ms (60) | > 33.4 ms (30) | > 50 ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `perf-final` | 13,097 | 53.0 | 41.7 | 18.68 ms | 21.87 ms | 23.98 ms | 53.0 ms | 80.8 ms | 87.0% | 0.3% | 18 |
| `perf-final-hh` | 13,698 | 55.3 | 44.7 | 17.93 ms | 20.45 ms | 22.37 ms | 50.2 ms | 55.5 ms | 85.0% | 0.3% | 17 |

- The levels were 2,107 and 1,359 uniform updates a frame. No device was lost in either run (**verified**, the logs).
- **For T22a:**
  - A 30 fps cap would hold. 99.7% of gameplay frames are under 33.4 ms, and p99 is 22-24 ms, so a 33.3 ms
    budget has 9-11 ms to spare at p99.
  - A 60 cap would not hold: 85-87% of frames are over 16.7 ms.
  - Between them, 40 fps (25 ms) would hold at p99 but with almost no spare. 45 fps (22.2 ms) is at about p95
    (**inferred** from the percentiles).
  - The frames over 50 ms (about 1 in 750) are the ones T21 left unexplained (**unknown**).

## 7 · Leads (step 7)

Step 7 applies below a stable 30 fps. The result is above it (0.3-0.4% of frames over 33.4 ms). These leads are
for 60 fps and for T22a's power runs:
- **The driver: 21.1%** of the Presentation Thread's own time is in `libvulkan_radeon.so`. That is draw and
  descriptor recording at about 1,000-2,000 uniform updates and their draws a frame. Fewer, larger submits or
  descriptor buffers would cut it (**inferred**).
- **`collect_in` (`host/rx_backend.c`): 14.3%** self. It is the collection of the frame's written memory for the
  replay. It is upstream code. An upstream PR is the right place for it.
- **`build_descriptors` + `bind_descriptors` + `texture_view_of`: 14.2%** together.
- **The level problem** (section 1): why a run settles at 874 or 2,181 uniform updates a frame is unknown. At the
  low level, the same build runs 3-6 fps faster.
- **`RX_VK_ASYNC=1`** would move recording off the Presentation Thread, but it hangs (section 3).
- **`HOS_VCORES=0`** needs repeats (section 3).
- Top lifted functions on the critical path (`crit.py`, while the main thread waits): `f_831d7f20` (the
  Presentation Thread's frame), `f_831d7850`, `f_83980160`, `f_83e0ece0`, `f_8365c5c0`.

## 8 · Changes

| File | Change |
|---|---|
| `host/posix/pgo_posix.c` (new) | `RX_PGO=gen` on Linux: compiler-rt's profile runtime, driven by `HOS_PGO`'s `.reset` and `.dump` files. Upstream's `host/pgo_rt.c` is Windows-only. |
| `nx2/build.py` | `(raiders)`: on Linux, `pgo_posix.c` in place of `pgo_rt.c` for `RX_PGO=gen` |
| `nx2/make_game.py` | `perf_files()`: the game config's `PERF_FILES` names in place of `hookshot_pieces.prof` |
| `host/hos_thread.c` | `(raiders)`: Ocarina's `0x8348c770` real-time hook gated on the game id |
| `scripts/hotorder.py` (new) | Link order from sampler output |
| `scripts/hotlist.py` | `(raiders)`: upstream's Zstd decoder list for Ocarina only |
| `scripts/prof.py` | `(raiders)`: `elf_name`, anonymous-namespace names |
| `scripts/deck/build.sh` | Checked build switches into the container; `split_hot.py` with `A64_HOT_CHUNK` |
| `games/raiders/deck_env.txt` | `RX_VK_CAPTURE_THREADS=4` |
| tests | `test_pgo_posix.py`, `test_hotorder.py`, `test_make_game_perf_files.py` (new); `test_deck_scripts.py`, `test_prof_symbols.py` |

## 9 · Deviations

- **Option A** (`BLOCKER-T22-2026-11-17.md`): step 6 (the cap, gamescope pacing, 15 W and 10 W, Gate 2) moved to
  the new task T22a.
- **The acceptance run uses `--user-from`.** This follows the task's change log. The real save is not touched.
- **Handheld:** the experiments ran with the shipped Deck profile (`HOS_HANDHELD=1`). The acceptance run is
  reported both as written (`perf-final`) and with the profile's switches (`perf-final-hh`, section 6).
- **Linux-only tests:** `test_prof_symbols.py` fails on the Mac, as in the baseline. It and `test_pgo_posix.py`,
  `test_hotorder.py` and `test_deck_scripts.py` pass in the Deck's build container. The Deck's copies of the changed
  files were checked by md5 against the Mac's.
- **The Deck suspended** during the PGO build (00:26:41, `suspend requested from client … dbus-send`) and the SSH
  session dropped. The build kept running and linked at 00:29:38. The Deck was then unreachable until you woke it
(resume logged 2026-11-19 22:48), so the training run waited. I did not change the Deck's power settings, because they are yours.
- **Builds:** without the hot list, a rebuild was 195 s (objects cached). With the hot list it was 2,470 s (all of
  the game code recompiled: the hot functions leave `code_*.c`, **inferred**). The instrumented build was 848 s and the
  PGO rebuild 771 s (only the 8 hot pieces).
