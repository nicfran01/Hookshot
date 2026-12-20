# T22c · Hold 60 fps on the Deck

The task's running report. Each session appends a dated section, so the next session starts from this file alone.
Claims are **verified** (a run, log line, command or file:line is named) unless marked **inferred** or **unknown**. Runs
are in `work/runs/<name>/` on the Mac and `~/raiders/work/runs/` on the Deck; helper scripts in `work/t22c/` (session 1)
and `work/t22c/s2/` (session 2). None of that is in git: it is game output.

## Session 1 (2026-11-23): the baseline, the floor, lead 1 early

In `BLOCKER-T22c-2026-11-23.md`, by reference:
- **The baseline**, sections 1-2: `c60-base1`-`3`, 54.1-54.4 fps on the pre-sync build.
- **The floor:** the gear menu at a held 60 still has p95 20.5-21.0 ms. That is why the held-60 check replaced "p95 under 16.7 ms".
- **Lead 1 early:** Longshot's `316f9319`, measured and reverted.

T22d then merged Longshot (`8aa5ab87`) and took the new route baseline. `sync-base1`-`3` ran at 41.9-46.3 fps, 15-25% slower than the pre-sync build, cause unknown (`T22d-longshot-sync.md`, "Step 6: the route").

## Session 2 (2026-11-27): steps 2-3 on the synced build

Build: the Deck's build of T22d's tip, with the acceptance's switches. Its object keys are those of T22d's acceptance
build (hot flags `006be0dfa5`), and the code is unchanged since then: `main` is `29916942`, and only docs and
`scripts/deck/setup.sh` changed after `7758253f`. It was not rebuilt. The Deck: `deck@steamdeck.local`, RADV Mesa
26.2.0-devel.

Every route run is the acceptance's route command, with the extra switches named per run. Every run started from a
fresh copy of the seed save (`--user-from`). The real `save.dat` md5 was `6030255b7a97b10397ffb41148fad20c` before and
after every run of the session (`work/t22d/saves.txt`, **verified**).

### Short answer

- **The synced build is not limited by the replay's CPU work any more.** The Presentation Thread's running time fell
  from 15.3 to 10.1 ms a frame, and the GPU's from 15.6 to 9.5 ms. The frame is now limited by **waits in the game's own
  threads**:
  - the main thread waits on its job workers;
  - the workers wait on GPU readbacks and on the timer under their 20 µs polling sleeps;
  - the main thread also waits in `nvnSyncWait` and `nvn_invalidate`.
  
  So the task's leads 1-4 (descriptors, the driver, the render thread, `collect_in`) are no longer where the frame goes
  (**inferred** from the profiles below).
- **The largest single wait found is one readback.** A 0x3980-byte block, the size Longshot reads late for Ocarina on every
  PC as "the culling camera block", is read about twice a frame. Its reads wait about 6.5 ms a frame in all (verified,
  `RX_VK_LOG_READBACK_RANGES=1`). Reading it late (`RX_VK_READBACK_LATE=3980`) gave 45.4 fps against 41.9-42.6 for the
  default runs at the same level, in one run. Whether that is correct for Raiders is **unknown**.
- **`collect_in`'s two figures are reconciled.** Its timer covers only one of its two callers. All callers together take
  about 1.0 ms a frame on the synced build (4.4%), and the timer gives 0.3 ms (1.4%). It is under the task's 5% bar, so it
  gets **no lead**.
- **The level problem is the occlusion tests.**
  - Each test is 7 uniform updates and one samples-passed report, so the ub level is 7 × the tests a frame: about 306 at
    the high level.
  - The levels draw the same picture: the two pre-sync menu runs match by pixels within the menu's own motion.
  - Every run starts at about 1,091 ub in the hub; some step up to about 2,216 within about 240 presents and stay there.
    On the synced build 9 of 10 runs stepped up.
  - What triggers the step is **unknown**.
- **Nothing in the source was changed.** This session was measurement only.

### The runs

| Run | Build | Switches beyond the route command | Mean fps (from 90 s) | p95 | p99 | Slowest 10 s window | Slowest time-log window | ub (median) | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|
| `c60-prof` | synced | `HOS_PROFILE_EVERY=10 HOS_SAMPLE_ALL=… RX_VK_PASS_TIMING=1 RX_VK_SLOW_LOG=33`, sampler 100-320 s | 45.4 | 28.09 | 30.21 | 424 | 0.705 | 2,197 (high) | 0 / 0 |
| `c60-prof-pre` | pre-sync `hookshot` (T22d's `run_pre.sh`, `--net-check`: 0 failures) | `HOS_PROFILE=10 HOS_SAMPLE_ALL=… RX_VK_PASS_TIMING=1 RX_VK_SLOW_LOG=33`, sampler 100-320 s | 51.0 | 22.86 | 30.10 | 439 | 0.788 | 1,234 (middle) | 0 / 0 |
| `c60-dx-both` | synced | `HOS_RESERVE_CORE=0 HOS_SHORT_SLEEP_TIMER=0` | 42.1 | 29.83 | 31.23 | 398 | 0.648 | 2,211 (high) | 0 / 0 |
| `c60-dx-late` | synced | `RX_VK_READBACK_LATE=newest RX_VK_LOG_READBACK_RANGES=1` | 42.5 | 29.87 | 31.25 | (not kept) | 0.653 | 2,198 (high) | 0 / 0 |
| `c60-dx-3980` | synced | `RX_VK_READBACK_LATE=3980 RX_VK_LOG_READBACK_RANGES=1` | 45.4 | 25.88 | 27.25 | 442 | 0.730 | 2,199 (high) | 0 / 0 |
| `c60-gear1`-`3` | synced | the gear menu held open (150 s, `RX_VK_PASS_TIMING=1 RX_VK_DUMP=6000 RX_VK_DUMP_NOPNG=1`, shots every 300) | 57.4-57.8 (in the menu) | | | | | 2,164 (high) | 0 / 0 each |

- **How the columns were measured** (`work/t22d/held60.sh`, the acceptance's awk lines; **verified**): the "slowest" columns
  are the held-60 check's lines 1-2, and ub is the acceptance's median from the 10th line.
- **Every route run fails the held-60 check**, as `sync-base1`-`3` did. It is reported here, not judged: step 5 judges it.
- **The run-to-run spread on the synced build is larger than session 1 assumed.**
  - At the same high level, the default switches gave 41.9 and 42.2 (`sync-base2`, `-3`), 42.1 (`dx-both`) and 42.5 (`dx-late`).
  - The profiled run `c60-prof` gave 45.4, the same as `dx-3980`.
  - Why the profiling switches speed the synced build up is **unknown**. Its readback waits are the same, 1.2-2.2 ms each
    in both. So `dx-3980`'s gain is not yet shown apart from the spread: it needs step 4's interleaved pairs.

### Step 2: where the time goes on the synced build

**Read with** `scripts/perf.py threads`, and with `work/t22c/s2/thread_prof.py`. The latter applies `perf.py renderer`'s
rule to any thread, which is needed because the replay runs on the guest's Presentation Thread, not on an `mkw_vk` thread.
Both runs were read on the Deck against their own binaries. For the pre-sync binary, the sample file's module names were
rewritten to `longshot` so the reader takes them; the symbols are its own.

**The sampler takes an instant every 12.7-13.8 ms, not every 2 ms:** 17,324 and 15,973 instants over about 220 s
(verified, the files' first and last stamps). So a share of instants is a share of wall time. Milliseconds a frame are that
share × the sampled window's frame time:
- pre-sync: 11,277 frames, 19.5 ms;
- synced: 10,040 frames, 22.0 ms.

**Correction to `perf.py`'s waits.** On this glibc, `perf.py` counts four kinds of samples as running that are waits:
- futex waits under `hos_cv_sleep`;
- the timer sleep under `sleep_away`;
- a lock wait under `present_tagged`;
- the driver's semaphore-wait ioctl.

The thread table below takes the first three out (`thread_prof.py`'s `WAIT_LEAVES`). The libc leaves are named from
`nm -D` of `/usr/lib/libc.so.6`: `syscall+1b`, and the nearest exported names `__lll_lock_wait_private+8c` and
`sem_trywait+72` (**verified**; that the last two are internal futex and timer waits is **inferred** from their callers).

| | T22 (pre-sync, 2026-11-17) | `c60-prof-pre` (pre-sync, today) | `c60-prof` (synced) |
|---|---|---|---|
| Presentation Thread running | 83-86% of a core | 78.0% (15.3 ms a frame) | 46.0% (10.1 ms a frame) |
| Main thread blocked (`perf.py threads`) | 79.1% | 64.7% | 58.6% |
| Main waits in the frame's acquire (`f_831d7850`, the wait for the Presentation Thread) | (not reported) | 36.9% of its blocked instants | 12.7% |
| Main waits in the job dispatcher's `SleepThread` (`f_8339b600`) | | 5.9% | **45.3%** |
| GPU time a frame (median from present 5,400) | 11.8 ms | 15.6 ms | 9.6 ms (peak clock, `RX_VK_GPU_CLOCK`) |
| Draws / passes / barriers / submits a frame (median) | | 1,147 / 80 / 76.5 / 5 | 1,256 / 73 / 77 / 5 |

**Where the synced frame waits** (**verified** from the samples; the milliseconds are **inferred** from the shares):
- **The job dispatcher.** `f_8339b600` hands jobs to the workers through bit masks, then polls them with
  `nn::os::SleepThread` of a few µs (read from the lifted C). Longshot's `host/oot_barrier.c` replaces the same pattern in
  Ocarina ("the 20 us SleepThread of each of their five barrier loops") with a wake.
- **The game's short sleeps go through the timer.** Longshot on Linux puts them on the timer, which "wakes about 0.5 ms
  late" (`host/hos_thread.c`, `sleep_ns`). Pre-sync they yielded. The timer sleep is 31.2% of a module worker's libc
  samples and 32.2% of the main thread's, against 2.6% and 4.7% pre-sync.
- **GPU readbacks on the workers.** `nvn_invalidate` reaches `sync_settle` and `wait_recorded_part`: 6.4% of a worker's
  libc samples. The log (`RX_VK_LOG_READBACK_RANGES=1`, `c60-dx-late`):
  - one 0x3980-byte range: 1,966 reads in about 980 frames, 1,965 of them waited, **6,408 ms in all, about 6.5 ms a frame**;
  - a second 0x3980-byte range: 1,034 reads, 13 ms in all;
  - `readbacks waited for their writer's part` gives 1.2-3.7 ms a wait across the runs.
  
  The pre-sync build waited on the GPU here too (`wait_recorded`, a `vkWaitSemaphores` on the recordings' timeline,
  `git show 72ada26f:gpu/vk/vk_replay.cpp`). How long its waits took is **unknown**: it has no such log line.
- **GPU waits on the main thread.** `nvnSyncWait` reaches `wait_inner`, `wait_recorded` and the driver's wait ioctl, and
  `nvn_invalidate`'s settle sits beside it: about 17% of the main thread's instants. Pre-sync: `nvnSyncWait` was 9.2% of
  its libc samples.

**Ruled out, together:** T22d ruled out the reserved core (`HOS_RESERVE_CORE=0`) and yielding sleeps
(`HOS_SHORT_SLEEP_TIMER=0`) one at a time. Both together, which is the pre-sync behaviour on both counts, gave 42.1 fps at
the high level (`c60-dx-both`): no gain.

**The Presentation Thread's own work** (synced, share of its running samples, `work/t22c/s2/prof_present.txt`; pre-sync
in `prof_pre_present.txt`):

| Inclusive | Synced | Pre-sync |
|---|---|---|
| `run_submit` | 77.7% | 86.9% |
| `replay` | 72.1% | 82.5% |
| `draw` | 44.9% | 61.9% |
| `present_tagged` / `present` | 27.9% (mostly waits) | 4.5% |
| the driver (`libvulkan_radeon.so`) | 23.3% | 18.5% |
| `build_descriptors` | 14.4% | 29.7% |
| `SetThreadAffinityMask` (Longshot's `ReplayPin`, `vk_replay.cpp:2936`, and `submit_q`) | 7.9% | (not there) |
| `collect_in` | 6.4% | 12.1% |

Self time:
- synced: libc 26.8%, the driver 15.4%, `collect_in` 6.4%, `build_descriptors` 4.4%, `replay` 4.2%;
- pre-sync: libc 22.7%, the driver 14.8%, `collect_in` 12.1%, `build_descriptors` 4.0%.

**`collect_in`'s two figures** (step 2's first item, **verified**):
- **The sampler is not misnaming code.** `nm -n` puts `collect_in` at `0x174c7f0`-`0x174c970` in the pre-sync binary and
  `0x18b4db0`-`0x18b5320` in the synced one. The next symbols are `dlss_jitter_pixels` and `env_value_off`: host
  functions with symbols of their own, so no lifted code sits in its range.
- **The timer covers one caller.** Its timer, "a submit's memory work … writes collected" (`vk_replay.cpp:2704-2731`),
  times only `memory_collect_written`. By the samples (`work/t22c/s2/callers_of.py`), that path is 21.8-23.9% of
  `collect_in`'s Presentation Thread samples. 64.5-67.2% come from `capture_make`, via `memory_capture_submit`, which no
  timer covers, and 9-14% from `memory_capture_now`.
- **The figures, a frame:**

  | | All callers, by the samples | The `memory_collect_written` path | Timer (× 5 submits) |
  |---|---|---|---|
  | Pre-sync | 1.84 ms (9.4% of the frame) | about 0.40 ms | 0.65 ms (0.13 a submit) |
  | Synced | 0.65 ms on the Presentation Thread + 0.39 ms on the main thread, 4.4% of the frame | about 0.28 ms | 0.30 ms (1.4%) |

  - T22's 14.3% was a share of the Presentation Thread's samples, all callers. Session 1's 4-5% was the timer's one path.
  - **Under 5% by either measure on the synced build: no `collect_in` lead.** `316f9319` and `8859673e` (the vector
    loads) are both in the tree (`host/rx_backend.c:98`, `:182`).

**The driver's share** (step 2's second item):
- Its functions can't be named (**unknown**). `/usr/lib/libvulkan_radeon.so` is stripped, BuildID
  `3bed30c821dcf3a06aea3b9187f27fa44949eb83`, and the Deck has no `/usr/lib/debug`. `perf` is installed
  (`perf_event_paranoid` 2), but it would name only the exported entry points. Fetching debug symbols from a debuginfod
  server is a download this session didn't ask for.
- Call counts a frame instead: 1,256 draws, 10 dispatches, 73 passes, 77 barriers, 5 submits and 2,187 ub updates (647
  overlays), against 1,147, 10, 80, 76.5, 5, 1,235 (375) pre-sync (medians from present 5,400, `work/t22c/s2/medians.py`).
- The driver is 15.4% of the Presentation Thread's running self time on the synced build, about 1.6 ms a frame
  (**inferred**).

### Step 3: the level problem

**On the Mac first (pre-sync runs, no build):**
- **The data.** `c60-floor2` (401 draws, 1,198 ub) and `c60-floor3` (518 draws, 2,017 ub) have shots at presents 4,800,
  6,000 and 7,200 with the menu open.
- **The comparison** (`work/t22c/shotdiff.py`, `work/t22d/gearcmp.py`, `work/t22c/s2/gridcmp.py`):
  - across the two runs at the same presents: mean difference 1.96-2.88 (0-255), 2.96-4.6% of pixels off by more than 32;
  - each run's own consecutive menu shots: 2.54-3.37 and 4.24-5.38%.
- **Where they differ.** On an 8 × 8 grid, the difference is in the cells of the character's idle animation, a small
  animated icon, and one background leaf's position, the last about 2-21% of its cells. By eye
  (`work/t22c/s2/floor2_vs_floor3_7200.png`), the same menu, character, cards and UI are drawn at both levels.
- **So the two levels draw the same picture.** The extra 117 draws at the high level add nothing visible. Not a correctness
  finding (**verified** by pixels; the leaf is **inferred** to be animation phase).

**What the level is** (synced, `c60-gear1`-`3`, the dumped frame after present 6,000, `work/t22c/s2/ubdump.py`; **verified**):
- **The frame's uniform updates:** 2,164 in all, to 13 destinations in one 64 KB page.
  - Eight destinations take 306-313 updates each (4, 8, 16 and 64 bytes).
  - 1,663 updates (77%) write the same first words that the previous update to that destination wrote.
- **The pattern.** The frame repeats this sequence: 7 updates into one 0x70-byte block (0x10, 4, 8, 0x40, 8, 4, 4 bytes),
  then a samples-passed report (`REPORT_COUNTER type 1`). It has 306 type-1 reports: **the game's occlusion tests**, drawn
  without colour writes (`wm0`) into an 880x880 depth target.
- **So the ub level is about 7 × the occlusion tests a frame.**
  - The pre-sync menu runs fit it: 518 − 401 = 117 more draws, and 2,017 − 1,198 = 819 = 7 × 117 more updates.
  - The pre-sync levels of 874, about 1,250 and about 2,150 would be about 125, 180 and 305 tests (**inferred**).
- **When it is decided** (the per-120-present lines, **verified**):
  - Every synced run is at about 1,091 ub at presents 1,080-1,440, in the hub's first seconds.
  - `sync-base1` then settles at 1,110-1,130.
  - `sync-base2`, `-3` and `c60-gear1`-`3` step up to about 2,216 by present 1,680-1,920, within about 240 presents.
  - The level holds for the rest of the run, the gear menu included (the menu runs: 2,216 in the hub, 2,164 in the menu).
- **How often:** 9 of the 10 synced runs stepped up. Pre-sync, 6 of session 1's 16 runs ended at 1,900 ub or more
  (`cw1`, `cw3`, `floor3`, `nopace`, `double`, `win-fifo`; the blocker report's tables).
- **What triggers the step: unknown.** It happens in the hub's first seconds, after the first load, whether the run goes
  to the route or to the menu. Occlusion results feeding the game's choice of what to test is the obvious candidate
  (**inferred**, not tested). Raiders' counts come from T13's held reports on Longshot's queries (`occ_held`).
- **Ruled out as the whole cause:** the build, the input and the save. `sync-base1` and `sync-base2`-`3` had the same
  build, input script and seed save, and ended at different levels (**verified**).
- **Not tested:**
  - boot pace: no synced menu run stayed low, so there was nothing to compare;
  - the occlusion counts' timing (`RX_VK_OCC_LOG=1` across a stepped and an unstepped run).
- **What it costs:** at the high level the frame makes about 130 more occlusion tests than at the middle level, about 900
  more uniform updates and 270 more overlays. Session 1 measured the low level 3-6 fps faster. Not fixed this session:
  three gear runs and all the synced route runs but one stepped up, so the low level could not be compared in the menu on
  the synced build.
- **From here on, runs are compared at matched levels**, as the task says. Every A/B in step 4 should log
  `RX_VK_OCC_LOG=1`.

### What this means for steps 4-5 (proposals for session 3; the task's order is unchanged until the user says)

Leads 1-4 were chosen for a replay-bound Presentation Thread (T22). On the synced build that thread runs 10.1 ms of a
22 ms frame. So they can't bring the frame to 16.7 ms while the waits above stay (**inferred**). In the order I'd measure
them:

1. **The 0x3980 readback read late** (`RX_VK_READBACK_LATE=3980`): +3 fps in one run, outside the four default runs'
   41.9-42.6 at the same level but equal to `c60-prof`.
   - **Needs:** interleaved A/B pairs, and then the picture. The block decides culling, so a late read could show or hide
     objects for a frame, and Longshot found Ocarina's culling tables unsafe to read late (`readback_late.h`).
   - **Also:** T13's beach check (health 100/100 with the tutorial's reticle), because Raiders' reads are what T13 fixed.
   - **Code:** a default for Raiders would go in `vk_replay.cpp` `readback_late_wanted` (in "Files to touch").
2. **The job dispatcher's polling.** Wake the dispatcher and the workers instead of polling them with the 0.5 ms-late
   timer, as Longshot's `host/oot_barrier.c` does for Ocarina.
   - **Needs:** a new `host/raiders_barrier.c` (in "Files to touch") plus the call sites in the lifted code, which means
     an edit in `games/raiders/patches.py` (`edit_c`). That is not in "Files to touch": **a blocker for the planning
     session** if this lead is wanted.
3. **The readback waits as a whole:** why each waits 1.2-3.7 ms for its writer's part when the GPU is busy only 9.6 ms
   of a 22 ms frame. Nothing measured yet.
4. **`ReplayPin`'s affinity calls:** 7.9% of the Presentation Thread's running samples are `sched_setaffinity` around each
   submit and present, about 0.8 ms a frame (**inferred**). `HOS_RESERVE_CORE=0` turns them off but gave no frame gain
   (`c60-dx-both`, T22d's `diag-noreserve`), so it costs CPU without being on the frame's critical path now.
5. **The task's leads 1-3** (descriptors, the driver's calls, the render thread). `collect_in` (lead 4) is dropped by
   step 2's rule. One more idea for the replay's cost at the high level: 77% of the occlusion tests' uniform updates
   rewrite the value already there. Skipping them in the replay would cut the overlays without changing what the GPU reads
   (**inferred**, not measured).

### The acceptance commands this session

- **Game-free suite:** see "Acceptance output" below.
- **Not run:** the Deck commands (the build, `c60-final1`-`3`, the held-60 lines on them, `ui3c` and its region check).
  They belong to step 5 on the final build, and this session changed no code. The same build already ran the same route
  command in T22d (`sync-base1`-`3`) and in this session (the table above), and fails lines 1-3 of the held-60 check
  there. Running them under the `c60-final*` names now would be overwritten by step 5.

### Acceptance output (session 2)

- **The command:** `LONGSHOT_VULKAN_HEADERS=/opt/homebrew/include LONGSHOT_SPIRV_HEADERS=/opt/homebrew/include
  .venv/bin/python -I -B tests/run_all.py --jobs 4`.
- **The first run:** `1642 passed, 171 failed, 44 skipped in 2042 s` (`work/t22c/s2/suite.log`). **Not comparable with
  the baseline:** the working tree had 2,756 untracked copies of tracked files, which the suite ran and read.
  - **The copies** are named `<name> 2.<ext>` and `<name> 3.<ext>`, 1,028 of them under `tests/`. They are byte-identical
    to the tracked files (a full content comparison, **verified**) and all dated 21:48:48.
  - **Their likely cause** (**inferred**): this session's `git checkout` of the branch's old tip (`72ada26f`, before the
    merge), followed seconds later by the fast-forward to `main`. That removed and re-made about 2,500 files, and the
    repository is in the iCloud-synced Documents folder (`~/Library/Mobile Documents/com~apple~CloudDocs/Documents` is
    `~/Documents`).
  - **The originals' failures:** 87 against the baseline's 62.
  - **The copies cause the extra failures**, by the samples checked:
    - `test_no_network`: `host/control 2.c`;
    - `test_hos_ab`: `host/oot_barrier 2.c`, `3.c`;
    - `test_builtin_spv`: `vk_builtin_spv 2.cpp`;
    - `test_check_third_party`: the copies under `third_party/` change the tree hashes.
- **The copies removed** (the user's choice, 2026-11-27). Each untracked `<name> 2|3.<ext>` file was compared again with
  its tracked original and deleted only when identical: 2,756 removed, 0 kept. `git status` is clean.
- **The suite again** (`work/t22c/s2/suite2.log`): **`925 passed, 62 failed, 23 skipped in 1374 s`**. The 62 failures and
  timeouts are, name for name, T22d's session-4 list (`comm` against `work/t22d/suite_session4.log`'s FAIL and TIMEOUT
  lines: none new, none gone). **Met** (**verified**).
- **A lesson for the next session:** move a task branch to `main` with `git branch -f <branch> main` before checking it
  out, never by checking out an old tip in this folder.

### State left behind

- **Branch:** `task/T22c-raiders-sixty-fps`, fast-forwarded to `main` (`29916942`); one commit, this report. Nothing pushed.
- **The Deck:** unchanged build. The runs are in `~/raiders/work/runs/c60-{prof,prof-pre,dx-both,dx-late,dx-3980,gear1,gear2,gear3}`.
  - The sample files `all.txt` (about 300 MB each) are there and on the Mac. Safe to delete after session 3.
  - `~/raiders/work/t22c/` holds the readers and `premaps/`, symlinks to the pre-sync binaries.
- **Not in git:** `work/t22c/s2/`: the readers (`thread_prof.py`, `libc_callers.py`, `callers_of.py`, `levels.py`,
  `medians.py`, `ubdump.py`, `gridcmp.py`, `sidebyside.py`), the run wrappers (`deckrun_pre.sh`, `prof_go.sh`), and the
  outputs quoted above (`prof_*.txt`, `suite.log`).

## Session 3 (2026-11-28): step 4, the 0x3980-byte readback read late (`RX_VK_READBACK_LATE=3980`)

The lead was chosen by the user, ahead of the task's lead order: the report's "What this means for steps 4-5", item 1.
- **Build:** the Deck's build of T22d's tip (`29916942`), unchanged since session 2: the md5 of `vk_replay.cpp`,
  `readback_late.h`, `vk_memory.cpp`, `vk_draw.cpp` and `hos_thread.c` matched the Mac's, and the binary was dated 26 Nov
  23:51. One build was used for every A/B run, with the switch per run.
- **Runs:** every route run is the acceptance's route command plus `RX_VK_OCC_LOG=1 RX_VK_LOG_READBACK_RANGES=1`, from a
  fresh copy of the seed save (`--user-from`), through `work/t22d/deckrun.sh`.
- **The real save:** its `save.dat` md5 was `6030255b7a97b10397ffb41148fad20c` before and after every run
  (`work/t22d/saves.txt`, **verified**).
- **Helpers:** `work/t22c/s3/`, not in git.

### Short answer

- **Kept, as Raiders' default.**
  - **Speed:** in two interleaved pairs at the same ub level (2,195-2,216, within 1%), the mean went from 41.6 and 41.0
    fps to 45.0 and 45.2 (+3.8). p99 went from 31.97-31.99 ms to 27.66-27.77, and the 1% low from 25.1-25.4 to
    27.3-27.5 (**verified**).
  - **Picture:** the gear menu is the same by pixels, and the route's shots are the same by eye.
  - **Correctness:** the beach tutorial keeps health 100/100 at the reticle step. Over 601 consecutive frames the switch
    shows no pop-in. 0 skips and 0 device lost in every run.
- **The held-60 check still fails** in every run (slowest 10 s window 434-435 frames on, 393-394 off). Step 5 judges it.
- **Session 2's oddity is explained:** `c60-prof` was fast because the **sampler** ran, not because of the other profiling
  switches.
  - Its gain (+3.7-4.2 fps) starts and stops with the sampler's `.go` window (**verified**).
  - It adds to the switch's gain: 49.2-49.4 fps with both.
  - The likely mechanism is CPU idle-state wake-up latency (**inferred**, a test is below).
- **Item 3, why readbacks wait** (measurement only):
  - Most of the readback wait is not the GPU (**verified** on 300 logged waits a run).
  - About 1 read in 6 waits about 10 ms in `invalidate`'s catch-up (`sync_settle_met` → `sync_settle`), for
    `sync_order_mu`.
  - The switch removes only the GPU part (about 1.4 ms of a long wait, and the early waits).

### The A/B runs (the route, 330 s; columns from 90 s)

| Run | Switch | Mean fps | 1% low | p50 | p95 | p99 | Slowest 10 s window | Slowest time-log window | ub (median) | 0x3980 reads: wait a call, read late | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `c60-rl-off1` | off | 41.6 | 25.1 | 22.30 | 30.50 | 31.97 | 394 | 0.643 | 2,198 (high) | 2.23 ms, 0% | 0 / 0 |
| `c60-rl-on1` | `=3980` | 45.0 | 27.3 | 21.55 | 26.13 | 27.77 | 435 | 0.720 | 2,216 (high) | 1.66 ms, 35% | 0 / 0 |
| `c60-rl-off2` | off | 41.0 | 25.4 | 23.44 | 30.48 | 31.99 | 393 | 0.653 | 2,195 (high) | 2.29 ms, 0% | 0 / 0 |
| `c60-rl-on2` | `=3980` | 45.2 | 27.5 | 21.34 | 26.05 | 27.66 | 434 | 0.715 | 2,204 (high) | 1.68 ms, 36% | 0 / 0 |
| `c60-rl-prof-off` | off, + c60-prof's switches | 45.1 | 26.9 | 21.55 | 28.42 | 30.43 | 401 | 0.674 | 2,204 (high) | 1.91 ms, 0% | 0 / 0 |
| `c60-rl-prof-on` | `=3980`, + c60-prof's switches | 49.4 | 29.1 | 20.05 | 24.26 | 26.21 | 472 | 0.782 | 2,216 (high) | 1.36 ms, 35% | 0 / 0 |

**How the columns were measured:**
- The mean, p50, p95, p99, the windows, ub, skips and lost come from `work/t22d/held60.sh`, the acceptance's lines
  (`work/t22c/s3/held60.txt`).
- The 1% low is 1000 ÷ the mean of the slowest 1% of frame times (`work/t22c/s3/summ.py`).
- The 0x3980 column sums the `readback ranges` lines from present 5,400: the waited milliseconds ÷ the calls. "Read
  late" is the share of calls read without their wait: only a read whose write-back is still pending can be.
- **The share over 16.7 ms:** 99.9 and 100.0% off, 99.3 and 99.6% on. Over 33.4 ms: 0.52 and 0.42% off, 0.37 and 0.35%
  on.

**Notes on the pairs:**
- **The pairs agree, so no third pair was run.** Off: 41.6 and 41.0. On: 45.0 and 45.2. The off runs match session 2's
  default runs at this level (41.9-42.6).
- **Occlusion counts (`RX_VK_OCC_LOG=1`'s last line):** 5,226-5,229 reports in every run, 48.3-50.9% of them 0, 0 left
  visible. The same with and without the switch.
- **The readback lines (medians of the 3,000-call lines):**
  - off: 2,966-2,969 of 3,000 reads waited, 2.26-2.33 ms each, 957-965 of them for their writer's part at 2.06-2.07 ms each;
  - on: 2,468-2,476 waited, 2.02-2.04 ms each, 0 for their writer's part;
  - both: about 500 a line looked at the stopped queues first (the "settles").

**What changes with the switch:**
- **Session 2's 1.2-3.7 ms figure** was the "waited for their writer's part" line across runs. Its median here is 2.06 ms
  off and 0 on.
- **About a third of the 0x3980 reads are read late:** 35-36%, those whose write-back is still pending. The rest still
  wait 1.66-1.68 ms a call on average, which is the catch-up below.

### Why the profiling switches made session 2's `c60-prof` fast (asked for this session)

- **The pair:** `c60-rl-prof-off` ran c60-prof's switches (`HOS_PROFILE_EVERY=10 HOS_SAMPLE_ALL=… RX_VK_PASS_TIMING=1
  RX_VK_SLOW_LOG=33`, the sampler's `.go` file from 100 to 320 s by `work/t22c/s2/prof_go.sh`), and so did
  `c60-rl-prof-on`.
- **It reproduces:** 45.1 fps against 41.0-41.6 without them (**verified**).
- **The gain follows the sampler**, in 5 s bins of the frame log (**verified**):
  - `c60-rl-prof-off` runs at 39-42 fps to about 90 s, then 46-48 fps from 95 to 310 s, then 44, 41 and 39 at 315-330 s.
  - The `.go` file was created about 102 s and removed about 325 s after the wrapper started, and the game starts a few
    seconds after the wrapper.
  - `c60-rl-off1` stays at 39-44 over the same bins.
  - Over 100-310 s: off 41.8, switch 45.0, sampler 45.5, both 49.2 fps. **The two gains add up.**
- **What the sampler does** (`host/posix/prof.c`): while `.go` exists, it signals every guest and renderer thread in turn
  with `tgkill` and spins in `sched_yield` until each answers.
- **The Deck's CPU power state** (read from `/sys`, **verified**): `amd-pstate-epp`, governor `powersave`, EPP
  `balance_performance`, `menu` idle governor, idle states POLL, C1 (1 µs), C2 (18 µs) and C3 (350 µs exit latency), all
  enabled.
- **The likely mechanism (inferred, not tested):** a busy sampler keeps cores out of C3 and at a higher clock. The game's
  many short sleeps and GPU waits then wake sooner. Its signals cutting the timer sleeps short is the other candidate.
- **The test needs a system setting, which is the user's to make (CLAUDE.md rule 7).** Two runs of the route with the
  switch default, one with C3 off for the run and one with it on:
  ```bash
  # on the Deck, as root, before the run (until the next reboot or the second command)
  for s in /sys/devices/system/cpu/cpu*/cpuidle/state3/disable; do echo 1 | sudo tee $s; done
  # after the run
  for s in /sys/devices/system/cpu/cpu*/cpuidle/state3/disable; do echo 0 | sudo tee $s; done
  ```
  If C3 off gives the sampler's +4 fps, the frame's waits are being paid in wake-up latency. The fix would then be the
  host's (fewer, longer sleeps; or a wait that does not idle the core), or the launch's (gamescope or SteamOS power
  settings, step 6).

### The picture and correctness, with the switch on

- **The gear menu by pixels** (`c60-rl-gear-off` against `-on`, 150 s, the menu held open; `work/t22d/gearcmp.py` from
  present 6,000; **verified**):
  - Each on shot against its nearest off shot: mean difference 2.15-2.73 (0-255), 3.21-4.19% of pixels off by more than 32.
  - The off run's own consecutive shots, the menu's motion: 2.50-3.37 and 3.99-5.37%.
  - So the two are the same within the menu's own motion. Both runs are at the same level (2,164 ub), at 59.5 and 59.9 fps
    in the menu.
- **The route by eye** (`work/t22c/s2/sidebyside.py`): four off/on pairs at nearest-matching places in the hub and the
  route. The same world, shadows, lighting, ink and UI. The players stand in different places because the runs go at
  different speeds.
- **Pop-in** (`c60-rl-pop-off` and `-on`, 240 s, every present from 8,400 to 9,000 shot; `work/t22c/s3/popcount.py`):
  - **The measure:** a one-frame transient is a 16×16 block where frame *i* differs from both neighbours by more than 24
    while they agree within 12. An object that appears or vanishes for one frame makes one.
  - **Counts:** off 429 frames with such blocks, 9,545 blocks; on 378 frames, 6,803 blocks. The floor is particles, ink
    and effects.
  - **The largest events, by eye** (`work/t22c/s3/triplet.py`): off's largest (758 blocks) is a whole-frame camera shake;
    on's (127) is an explosion effect. Neither is an object popping.
  - **So no pop-in is attributable to the late read** (**verified** for this window; other places **unknown**).
- **T13's beach check** (`c60-rl-beach-on`, the switch on, otherwise as T22d's `occ-beach`: the `t22d_prologue_seed`
  save, A every 2 s from 20 to 300 s, `HOS_NO_MOVIES=1 RX_VK_OCC_LOG=1`, shots every 120, 480 s):
  - **Health:** 100/100 at presents 8,520, 14,400 and 21,120 at the reticle step, in the normal stance. These are the same
    presents and the same picture as `occ-beach` side by side; only the water, mist and idle animation differ
    (**verified** by eye).
  - **The occlusion log:** 5,166 reports, 56.4% of them 0, 0 left visible, written 1.0 recordings after the report
    (`occ-beach`: 5,175, 56.4%).
- **0 skipped frames, 0 device lost** in all 12 runs of the session, `c60-rl-default` below included (**verified**, the acceptance's greps). The real save was unchanged after each of the 12 (`work/t22d/saves.txt`).

### Kept: the default, the test and the switch row

**Step 4's rule** (keep if its own cost falls, the mean does not fall, the picture is the same, no draw is skipped and no
device is lost):
- **Its own cost:** the 0x3980 reads' wait fell from 2.23-2.29 to 1.66-1.68 ms a call, and the writer's-part waits from
  about 960 a line to 0.
- **The mean** rose 3.8 fps.
- **The picture, the skips and the device** are as above.

So the switch is **kept**, as Raiders' default when `RX_VK_READBACK_LATE` is unset:
- **`gpu/vk/vk_replay.cpp` `readback_late_wanted`:** a second branch, marked `(raiders)`. When the game is not Ocarina
  (`vk_game_oot`, the renderer's only game flag; the fork's other game is Raiders), unset gives `default_sizes()` (0x3980)
  and not `newest`. `newest` gained nothing in session 2 (`c60-dx-late`, 42.5 fps). Set, the switch still wins: `=0`
  makes every read wait.
- **`tests/test_readback_late.py`** (it cuts `readback_late_wanted` from the source and runs it):
  - The other-game cases are now Raiders' default: unset, 0x3980 late on any PC and on a handheld; other sizes not;
    `newest` not; `=0`, `=newest` and `=c0` as set.
  - Its text check names the new branch.
  - **Run against the old function** (a copy of the test without that one text check): `FAIL: readback_late_wanted(0x3980,
    newest 0) with RX_VK_READBACK_LATE unset for another game: 0, expected 1`. With the change: `PASS` (**verified**).
- **`gpu/vk/switches.def`:** `RX_VK_READBACK_LATE`'s row now says what Raiders gets unset. `tests/test_switch_table.py`:
  `ok: 815 switches` (**verified**).
- **Not in `games/raiders/deck_env.txt`:** the default is the game's on every PC, not a Deck setting. Whether a desktop
  GPU gains is **unknown** (no other PC here).
- **What the block holds in Raiders is unknown.** Its size matches Ocarina's culling camera block, and that is the only
  link. That a late read is safe for Raiders rests on the checks above, not on knowing what the game does with it
  (**inferred**).
- **A T25 candidate?** Not as is: the change is Raiders' default, not a generic fix.
- **The Deck build of the change:**
  - **The build:** `scripts/deck/sync.sh`, then `scripts/deck/build.sh --no-sync` with the acceptance's flags: exit 0, lift
    207 s, the renderer recompiled, object keys as before (hot flags `006be0dfa5`). The Deck's `vk_replay.cpp` md5 equals
    the Mac's.
  - **The run:** `c60-rl-default`, the route with the switch unset. The log names the default: `readbacks read without
    their wait: the culling camera block (0x3980) by default (newest 0, 1 sizes)`. The line's wording is Ocarina's; for
    Raiders the name is **inferred**, see above.
  - **Its numbers:** 45.7 fps, 1% low 28.1, p50 21.24, p95 25.45, p99 27.25 ms. Slowest 10 s window 440, slowest
    time-log window 0.728. ub 2,208 (high). 36% of the 0x3980 reads read late. 0 skips, 0 device lost (**verified**).

### Item 3: why a readback waits while the GPU is busy only 9.6 ms of a 22 ms frame (measurement only)

**What was run:** `RX_VK_LOG_READBACK_WAITS=1` in the two pop-in runs. It logs the first 300 waits after present 4,000
(about 2.5 s of the hub's route), each with its total and its catch-up (the time before the write-back wait), how many
submissions were pending, and the recordings the GPU still had to finish. The reader is `work/t22c/s3/rbwaits.py`.

| Run | Waits logged | Of 0.5 ms or more | Their time | Of it the catch-up | The write-back wait | Each, median (catch-up, the rest) |
|---|---|---|---|---|---|---|
| `c60-rl-pop-off` | 300 (all 0x3980) | 50 | 554 ms | 484 ms (87%) | 70 ms | 11.00 ms (9.61, 1.40) |
| `c60-rl-pop-on` | 300 (all 0x3980) | 60 | 595 ms | 594 ms (100%) | 1 ms | 9.93 ms (9.91, 0.02) |

**What the waits are** (**verified** for these 300 waits, **inferred** for the rest of the route, whose 3,000-call lines
agree):
- **A few long waits, mostly catch-up.**
  - About 1 read in 6 is a long wait of about 10 ms. That matches the "about 500 of 3,000 looked at the stopped queues
    first" in every line.
  - Almost all of its time is `invalidate`'s catch-up: `sync_settle_met()` → `sync_settle()`, which takes `sync_order_mu`.
  - `sync_settle_met`'s own comment names who holds that mutex: the presenting thread, for the whole replay of its
    submission and for its present.
  - Every long wait had the replay behind (`behind 1`), with a median of 3 submissions pending and 2-3 recordings left
    for the GPU.
- **So the readback waits are mostly the Presentation Thread's replay, not the GPU.**
  - The GPU's own part is the write-back wait: about 1.4 ms of a long wait off and 0 on. On the 3,000-call lines it is
    about 960 early waits of about 2 ms off and 0 on.
  - The switch removes that part only. The catch-up stays: about 500 × 10 ms per 3,000 reads, about 5 ms a frame at
    about 2 reads a frame (**inferred** from the medians).
- **Why the settle runs that often: unknown.** `sync_settle_met` settles only when a queue is stopped at an event wait
  held in guest memory (`ev_wait_in_memory`), or when the CPU signalled an event since the last look
  (`ev_cpu_settled != ev_cpu_signals`). Longshot added that test to stop exactly this wait in Ocarina's Hyrule Field
  ("a job thread blocked there at 24 % of all instants, 3.9 ms a frame"). Which of the two holds for Raiders is not logged.

### The next session's starting point

1. **The readback's settle (item 3 above):** about 5 ms a frame of the job workers' time, waiting for `sync_order_mu`
   while the Presentation Thread replays (**inferred** size).
   - **First, measure:** which of `sync_settle_met`'s two conditions holds, and how long the mutex is held. A counter in
     `vk_replay.cpp` (in "Files to touch") behind `RX_VK_LOG_READBACK_RANGES`, or a new diag switch.
   - **Then the options** (**inferred**):
     - a settle that does not wait for the mutex (`try_lock`, and leave the look to the holder, which looks at the queues
       before it lets go, as the comment says);
     - for Raiders' event waits held in guest memory, the same signal path Longshot gave the stream's events.
   - The picture risk is the one Longshot names (work stopped behind a met wait read before it is recorded). So it needs
     the beach check and the gear menu again.
2. **The CPU idle-state test** above: the user disables C3 for one run.
   - If it gives the sampler's +4 fps, the next lead is the waits' wake-up latency: the host's sleeps (`host/hos_thread.c`
     `sleep_ns`), not in this task's "Files to touch". Then a blocker report.
   - The other route is gamescope and power settings, at step 6.
3. **Item 2 (waking the job barrier)** stays a planning-session decision: `games/raiders/patches.py` is outside "Files to
   touch". Not built.
4. **The held-60 check:** the best run so far is the default build at 45.7 fps. The slowest windows are 434-440 frames
   against 590 needed, and the time-log windows 0.715-0.728 against 0.98. Even with the sampler's gain on top, 49.4 fps,
   the check fails. Steps 5-7 come after the leads, or after three sessions of step 4 (the stop rule). This was the first.

### The acceptance commands this session

- **Game-free suite:** see below.
- **Not run:** the Deck acceptance commands (`c60-final1`-`3` and their held-60 lines, `ui3c` and the region check). They
  belong to step 5 on the final build, and the task's leads are not finished.
  - The Deck build itself was run with the acceptance's build command (above), so the Deck now has this session's code.
  - `c60-rl-default` is the route command on that build, with `RX_VK_OCC_LOG=1 RX_VK_LOG_READBACK_RANGES=1` added.

### Acceptance output (session 3)

- **The command:** `LONGSHOT_VULKAN_HEADERS=/opt/homebrew/include LONGSHOT_SPIRV_HEADERS=/opt/homebrew/include
  .venv/bin/python -I -B tests/run_all.py --jobs 4`, run twice.
- **Before the change** (`work/t22c/s3/suite_pre.log`): `925 passed, 62 failed, 23 skipped in 1317 s (linux, 4 at once)`.
- **With it** (`work/t22c/s3/suite_post.log`): `925 passed, 62 failed, 23 skipped in 1327 s (linux, 4 at once)`.
  - `pass tests/test_readback_late.py`, `pass tests/test_game_gates.py`, `pass tests/test_switch_table.py`.
  - The 62 failures and timeouts are, name for name, `work/t22d/suite_session4.log`'s: `comm` of the sorted FAIL and
    TIMEOUT names, none new and none gone. **Met** (**verified**).
- **The working tree had no `<name> 2|3.<ext>` copies before either run** (the memory note's `git status` check: 0).

### State left behind

- **Branch:** `task/T22c-raiders-sixty-fps`, with two commits on `d7b3f0c4`: the default with its test and switch row,
  then this report. Nothing pushed.
- **The Deck:**
  - **The build:** this session's code (`vk_replay.cpp` md5 as the Mac's), built with the acceptance's flags.
  - **The runs:** `~/raiders/work/runs/c60-rl-*`, 12 of them. `c60-rl-pop-off` and `-on` hold 601 PNGs each, 1.6 GB.
    `c60-rl-prof-off` and `-on` hold sample files (`all.txt`, about 300 MB each). All of them can be deleted once read,
    along with session 2's `all.txt` files.
- **Not in git** (`work/t22c/s3/`):
  - **Run wrappers:** `route.sh`, `other.sh`, `pop.sh`.
  - **Readers:** `summ.py`, `popcount.py`, `triplet.py`, `rbwaits.py`.
  - **Outputs:** `held60.txt`, `prof_summ.txt`, `ab*.out`, the suite logs, the Deck build log, and `eye/`, the
    side-by-side images (game pictures: they stay in `work/`).

## Session 4 (2026-11-30): step 4, the readback's settle (`RX_VK_SETTLE_LATE`, kept)

The lead was chosen by the user: session 3's item 3 ("The next session's starting point", item 1). This is the second
session of step 4; the stop rule allows three.
- **Builds:** the Deck had session 3's build at the start (`vk_replay.cpp` md5 `10f13f44…` on both machines, binary newer than
  the source). Four builds this session, each with the acceptance's build command (`scripts/deck/sync.sh`, then
  `scripts/deck/build.sh --no-sync` with the acceptance's flags), exit 0, the Deck's `vk_replay.cpp` md5 equal to the Mac's
  each time:
  - the counters alone;
  - the counters and the peek (`RX_VK_SETTLE_PEEK`, reverted);
  - the counters and `RX_VK_SETTLE_LATE` off by default (the A/B build);
  - the final one, with `RX_VK_SETTLE_LATE` Raiders' default (`c60-sl-default`).
- **Runs:** every route run is the acceptance's route command plus `RX_VK_OCC_LOG=1 RX_VK_LOG_READBACK_RANGES=1
  RX_VK_LOG_SETTLE=1`, from a fresh copy of the seed save (`--user-from`), through `work/t22d/deckrun.sh`
  (`work/t22c/s4/route.sh`). `HOS_SAMPLE_ALL` was in no run.
- **The real save:** its `save.dat` md5 was `6030255b7a97b10397ffb41148fad20c` before and after each of the session's 17 runs
  (`work/t22d/saves.txt`, **verified**).
- **The CPU idle-state test (C3):** not run. The user did not bring it up this session; the commands are in session 3's
  section.
- **Helpers:** `work/t22c/s4/`, not in git.

### Short answer

- **Measured first** (`c60-s4-measure`, a new diag switch `RX_VK_LOG_SETTLE=1`; **verified**):
  - every readback look at the stopped queues was for the second of `sync_settle_met`'s conditions, a CPU signal since the
    last look (`ev_cpu_settled != ev_cpu_signals`): 5,333 looks from present 5,400, none for a wait on an event in guest
    memory;
  - each look took 8.3 ms, all of it the wait for `sync_order_mu` (8.31 of 8.32 ms): 4.16 ms a present;
  - **not one look let anything on** (0 submissions in 5,333 looks).
- **First fix, reverted: the peek** (`RX_VK_SETTLE_PEEK`). It tested the CPU's latest signal values against the stopped
  waits before taking the mutex. It left out only 29-74 looks a run, because at the readback's moment a signal does meet a
  stopped wait. That work is then let on by whoever holds the mutex before the readback gets it (**inferred**). No gain.
- **Second fix, kept as Raiders' default: `RX_VK_SETTLE_LATE`.** A readback of a range that the late rule reads whoever
  wrote it (Raiders' two 0x3980-byte ranges, session 3) takes no look first.
  - **Speed:** in three interleaved pairs at the same level (2,204-2,221 ub), off 45.7, 45.5, 45.5 fps against on 52.2,
    46.7, 50.1: **+4.1 fps on average**.
  - **p99:** 27.26-27.74 ms off, 23.66-25.07 ms on. The held-60 check's line 3 (p99 under 25 ms) now passes in 2 of the 3 on
    runs (**verified**).
  - **The readback's own cost:** 1.62-1.67 ms a call off, 0.01 ms on; 0 looks on.
  - **Checks:** the gear menu is the same by pixels, the route the same by eye, no pop-in found, the beach health held,
    and 0 skips and 0 device lost in all 17 runs.
- **What it changes:** the readback no longer waits about 8 ms behind the replay before it reads, so it reads earlier in
  the frame and gets older results.
  - The 0x3980 ranges' write-back is 2.47-2.49 frames old when read, against 1.15-1.56 with the look's wait (**verified**,
    the `readback ranges` lines).
  - What Raiders does with these bytes is **unknown**. The picture checks found no effect.
- **The held-60 check still fails:** slowest 10 s window 458-472 frames on (590 needed), time-log 0.760-0.775 (0.98
  needed).
- **The next wait is the order thread.** With the switch on, the Presentation Thread waits 6.1-7.8 ms a present for
  `sync_order_mu`, held by Longshot's order thread (`sync_watch`, "mkw_vk order"), against 3.3-3.6 ms off (**verified**,
  the counters).

### The counters (`RX_VK_LOG_SETTLE=1`, measurement only)

- **What is logged:**
  - `sync_order_mu` became `OrderMutex`, a `std::mutex` that, with the switch on, times each lock by thread: its waits,
    its holds, and the time others waited while that thread held it;
  - `invalidate` notes, before its look, which of `sync_settle_met`'s reasons holds, the look's time and its lock wait,
    and whether `sync_settle` let anything on (`st_resumed` before and after).
- **Where:** in the log every 3000 readbacks, with the readbacks line. A thread's slot is named by the tag of the line
  that first names it.
- **Text-cut tests:** `sync_settle_met`'s text is unchanged. `tests/test_readback_part.py` compiles it, and
  `tests/test_readback_settle.py` checks `else if (sync_settle_met())` in `invalidate`; both pass. Switch off, the lock
  costs one load of a flag. The measuring run's 46.2 fps is within the default's spread.
- **The reader:** `work/t22c/s4/settle.py`, which sums the lines from present 5,400.

**`c60-s4-measure`** (the default build of session 3 plus the counters, from present 5,400, about 10,700 presents):

| Thread | Locks a present | Its waits | Its holds | Others waited behind it |
|---|---|---|---|---|
| Presentation Thread | 5.00 | 2,945, 10.3 ms each, 2.85 ms a present | 2.35 ms each (most 46.7), 11.75 ms a present, 8,722 of 2 ms or more | 2.54 ms a present |
| the order thread (`sync_watch`) | 1.83 (127,000 tries, 107,000 failed) | — | 1.63 ms each (most 24.1), 2.98 ms a present | 4.82 ms a present |
| the main thread | 5.10 | 9,497, 1.32 ms each, 1.17 ms a present | 0.27 ms each | 0 |
| the five module workers (the readbacks) | 0.06-0.09 each | every lock waited, 8.2-8.4 ms each, 0.50-0.78 ms a present each | 0.002 ms each | 0 |

- **"Others waited behind it"** is the mean of the 3000-readback groups. Which waiter waited behind which holder is not
  split (**unknown**). Both the replay and the order thread hold the lock long.
- **The readbacks:** 5,333 looks, all "CPU signal alone", and 21,357 readbacks found queues stopped and took no look (no
  signal since the last look).

### The A/B runs (the route, 330 s; columns from 90 s)

| Run | Switch | Mean fps | 1% low | p50 | p95 | p99 | Slowest 10 s window | Slowest time-log window | ub (median) | 0x3980 wait a call, read late | Looks (from 5,400) | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `c60-s4-measure` | default (counters) | 46.2 | 29.0 | 22.02 | 25.04 | 27.10 | 439 | 0.759 | 2,223 (high) | 1.35 ms, 32% | 5,333, 8.3 ms | 0 / 0 |
| `c60-pk-off1` | off | 45.1 | 27.5 | 21.41 | 25.84 | 27.32 | 436 | 0.723 | 2,204 (high) | 1.66 ms, 37% | 5,498, 9.0 ms | 0 / 0 |
| `c60-pk-on1` | `RX_VK_SETTLE_PEEK=1` | 44.9 | 27.7 | 21.57 | 25.96 | 27.73 | 435 | 0.723 | 2,208 (high) | 1.66 ms, 36% | 5,477, 9.0 ms (74 left out) | 0 / 0 |
| `c60-pk-off2` | off | 48.2 | 29.4 | 20.44 | 25.04 | 26.70 | 448 | 0.754 | 2,223 (high) | 1.21 ms, 30% | 5,444, 8.0 ms | 0 / 0 |
| `c60-pk-on2` | `RX_VK_SETTLE_PEEK=1` | 46.6 | 28.7 | 21.96 | 24.76 | 26.49 | 440 | 0.769 | 2,222 (high) | 1.35 ms, 32% | 5,316, 8.3 ms (29 left out) | 0 / 0 |
| `c60-sl-off1` | off | 45.7 | 27.9 | 21.12 | 25.74 | 27.26 | 440 | 0.730 | 2,213 (high) | 1.62 ms, 36% | 5,423, 8.9 ms | 0 / 0 |
| `c60-sl-on1` | `RX_VK_SETTLE_LATE=1` | 52.2 | 30.5 | 18.94 | 22.28 | 23.66 | 472 | 0.775 | 2,221 (high) | 0.01 ms, 0% | 0 | 0 / 0 |
| `c60-sl-off2` | off | 45.5 | 27.7 | 21.26 | 25.88 | 27.55 | 437 | 0.719 | 2,209 (high) | 1.67 ms, 37% | 5,520, 9.0 ms | 0 / 0 |
| `c60-sl-on2` | `RX_VK_SETTLE_LATE=1` | 46.7 | 28.2 | 21.29 | 23.49 | 25.07 | 458 | 0.760 | 2,206 (high) | 0.01 ms, 0% | 0 | 0 / 0 |
| `c60-sl-off3` | off | 45.5 | 26.4 | 21.24 | 25.82 | 27.74 | 440 | 0.724 | 2,204 (high) | 1.65 ms, 36% | 5,466, 9.0 ms | 0 / 0 |
| `c60-sl-on3` | `RX_VK_SETTLE_LATE=1` | 50.1 | 30.4 | 20.04 | 22.72 | 24.33 | 465 | 0.770 | 2,216 (high) | 0.01 ms, 0% | 0 | 0 / 0 |
| `c60-sl-default` | unset (the final build: on) | 46.7 | 28.9 | 21.27 | 23.48 | 25.09 | 459 | 0.763 | 2,196 (high) | 0.01 ms, 0% | 0 | 0 / 0 |

**How the columns were measured** (**verified**):
- The mean, p50, p95, p99, the windows, ub, skips and lost come from `work/t22d/held60.sh`, the acceptance's lines
  (`work/t22c/s4/held60.txt`).
- The 1% low and the 0x3980 column come from `work/t22c/s3/summ.py`, as in session 3.
- The looks come from `work/t22c/s4/settle.py`.

**The share of frames over 16.7 ms:** off 95.9-100%, `RX_VK_SETTLE_LATE` on 89.6, 100.0 and 94.1%. Over 33.4 ms: 0.34-0.40% off,
0.33-0.36% on.

**Notes:**
- **Every run is at the high level** (2,196-2,223 ub, within 2%).
- **The occlusion counts** (`RX_VK_OCC_LOG=1`'s last line): 5,226-5,229 reports in every run, 48.9-56.1% of them 0, 0 left
  visible.
- **`RX_VK_SETTLE_LATE`'s on runs disagree** (52.2 and 46.7), so a third pair was run (the task's rule). All three on runs
  are above all three off runs of the same pairs.
- **The spread of default runs is larger than session 3 saw:** 45.1-48.2 fps over the six off runs on these builds. The
  48.2 is `c60-pk-off2`.
- **The peek's pairs:** off 45.1 and 48.2 against on 44.9 and 46.6. No gain, and its own cost did not fall (8.3-9.0 ms a look).

### Item 1: why the peek did not work, and why the late rule's ranges need no look

- **The peek** (`RX_VK_SETTLE_PEEK`, reverted; the code is in `work/t22c/s4/measure_and_peek.patch`):
  - **What it did:**
    - `run_submit` noted each stopped wait as its queue stopped, and `update_blocked` took the list again under the mutex;
    - `event_signal_queued` kept the CPU's latest value per event;
    - a readback whose look was for CPU signals alone skipped it when no latest value met a stopped wait.
  - **What it gave:** it skipped 0.5-1.4% of the looks. In the rest a signal did meet a stopped wait, yet the look, once
    it had the mutex 8-9 ms later, let nothing on. So that work had gone on under someone else's hold by then: the
    presenting thread's replay or the order thread (**inferred**).
  - **So the readback was not looking for nothing.** It was waiting, behind the mutex, for the met work to be recorded by
    another thread.
- **The late rule's ranges** (`RX_VK_SETTLE_LATE`, the reasoning in `vk_replay.cpp` above `settle_late_on`):
  - **Why the look is there:** so that stopped work whose wait is met is recorded, and its write-back known, before the
    range is looked up.
  - **For a range the late rule reads whoever wrote it, nothing is waited for either way:**
    - with the look, the new writer is found pending and read late;
    - without it, the older writer is pending and read late, or none is pending and the range is read.
  - **What does change is when the read happens.** The look's wait put it 20-23 ms into the frame. Without it the read
    comes 4.2-4.6 ms in, and the write-back it finds is about one frame older:

    | | Write-back age when read | Read, ms into the frame |
    |---|---|---|
    | look (off) | 1.15-1.56 frames | 19.8-22.9 |
    | no look (on) | 2.47-2.49 frames | 4.2-4.6 |

    (`readback ranges` lines from present 5,400, the age's notes: Longshot's `gf_note_value`; **verified**)
- **The game reads the ranges more often:** 0x3980 reads from present 5,400 rose from about 3.0 to 3.5-4.0 a present
  (30,000 off against 42,000-48,000 on, `summ.py`). Why is **unknown**; the job threads no longer waiting is the obvious
  candidate (**inferred**).
- **Where the frame now waits** (`c60-sl-on*`, `c60-sl-default`; **verified** from the counters):
  - **The Presentation Thread** waits for `sync_order_mu` 7,266-7,366 times, 10.0-11.2 ms each: 6.1-7.8 ms a present,
    against 3.3-3.6 off.
  - **The order thread** takes it 2.6-3.7 times a present (1.6-1.8 off) and holds it 2.2-2.5 ms each. Others waited
    6.1-7.8 ms a present behind it, against 4.6-6.0 off.
  - **The main thread's** waits fell from 1.4 to 0.77-0.79 ms a present.
  - **Why the order thread holds the lock more often now is unknown.** It runs when work is stopped and nobody else lets
    it on (`sync_watch`: every 1 ms, `try_lock`), and the readbacks used to be among those who let it on.

### The picture and correctness, with `RX_VK_SETTLE_LATE` on

This matters more than for session 3's switch: the look exists so that work stopped behind a met wait is not read before
it is recorded.
- **The gear menu by pixels** (`c60-sl-gear-off` against `-on`, 150 s, the menu held open; `work/t22d/gearcmp.py` from present
  6,000; **verified**):
  - each on shot against its nearest off shot: mean difference 1.46-3.24 (0-255), 2.09-4.88% of pixels off by more than 32;
  - the off run's own consecutive shots (the menu's motion): 2.29-3.26 and 3.69-5.19%;
  - so the two are the same within the menu's own motion. Both runs are at 2,164 ub, at 59.9 and 59.6 fps in the menu.
- **The route by eye** (`work/t22c/s2/sidebyside.py`; nearest places by pixels, `gearcmp.py`): four pairs from `c60-sl-off1`
  and `c60-sl-on1` (presents 3,600/3,600, 6,300/5,700, 10,200/7,800, 10,800/8,400). The same world, shadows, lighting,
  ink, water-warning overlay and UI. The players stand in different places, because the runs go at different speeds
  (**verified** by eye).
- **Pop-in** (`c60-sl-pop-off` and `-on`, 240 s, every present from 8,400 to 9,000 shot):
  - **The reader:** `work/t22c/s4/popcount2.py`, session 3's one-frame measure, plus a two-frame one: blocks where frames
    *i* and *i+1* agree, both differ from *i−1* and *i+2*, and those two agree. That is what a cull from results one
    frame too old would make. On session 3's runs it reproduces their one-frame counts exactly; its two-frame floor there
    is 1,831-2,168 blocks.
  - **Counts:**

    | | One-frame: frames | One-frame: blocks | Two-frame: pairs | Two-frame: blocks |
    |---|---|---|---|---|
    | off | 539 | 11,260 | 504 | 2,721 |
    | on | 498 | 9,479 | 450 | 2,518 |

  - **The largest on events, by eye** (`work/t22c/s3/triplet.py`, presents 8,744, 8,750 and 8,752):
    - fast camera motion through ink;
    - the route's water-warning overlay coming on over the whole screen.

    None of them is an object appearing or vanishing. Off's largest (8,592) was not looked at.
  - **So no pop-in is attributable to the switch** (**verified** for this window; elsewhere **unknown**).
- **T13's beach check** (`c60-sl-beach-on`, the switch on, otherwise as `c60-rl-beach-on`: the `t22d_prologue_seed` save,
  A every 2 s from 20 to 300 s, shots every 120, 480 s):
  - **Health:** 100/100 at presents 8,520, 14,400 and 21,120, at the reticle step. The scene at 14,400 is the same as
    `occ-beach`'s (**verified** by eye).
  - **The occlusion log:** 5,166 reports, 56.4% of them 0, 0 left visible, written 1.0 recordings after the report (as
    `occ-beach` and `c60-rl-beach-on`).
- **0 skipped frames and 0 device lost** in all 17 runs (**verified**, the acceptance's greps).

### Kept: the default, the test and the switch rows

**Step 4's rule:**
- **Its own cost fell:** the readbacks' looks went from about 5,450 to 0 from present 5,400, and the 0x3980 wait from
  1.62-1.67 ms a call to 0.01.
- **The mean rose** 4.1 fps over three pairs.
- **The picture, the skips and the device** are as above.

So it is kept:
- **`gpu/vk/vk_replay.cpp`:**
  - `settle_late_on` and `settle_late_skips` (marked `(raiders)`), and a branch in `invalidate` before
    `sync_settle_met`.
  - **Unset:** on when the game is not Ocarina (`vk_game_oot`, read at each call), off for Ocarina, which was not
    measured. `=0` gives the look as before; `=1` turns it on for any game.
  - It applies only to ranges `readback_late_wanted` reads late for any writer, so `RX_VK_READBACK_LATE=0` (no rule) or
    `=newest` brings the look back.
  - The log says it once: `vk: readbacks read late by their size take no look at the stopped queues first
    (RX_VK_SETTLE_LATE: Raiders' default)` (`c60-sl-default`, **verified**).
- **`RX_VK_LOG_SETTLE`** stays as a diagnostic: the `OrderMutex` wrapper and the looks' counters.
- **`tests/test_settle_late.py`** (new):
  - **What it runs:** it cuts `readback_late_wanted`, `settle_late_on`, `settle_late_skips` and `invalidate`'s catch-up
    chain from the source, and runs them with a `sync_settle_met` that counts looks. Nine cases: Raiders and Ocarina;
    `RX_VK_SETTLE_LATE` unset, 0 and 1; `RX_VK_READBACK_LATE` unset, 0, `newest` and a size.
  - **Against the old code** (`git show HEAD:gpu/vk/vk_replay.cpp` in a scratch tree): `FAIL: a readback of a range read
    late whoever wrote it still looks at the stopped queues (4 cases)`. With the change: `PASS` (**verified**).
- **`gpu/vk/switches.def`:** rows for `RX_VK_SETTLE_LATE` (kill: on for Raiders unset) and `RX_VK_LOG_SETTLE` (diag).
  `tests/test_switch_table.py`: `ok: 817 switches` (**verified**).
- **Not in `games/raiders/deck_env.txt`:** like session 3's default, it is the game's default on every PC.
- **A T25 candidate?** Not as is: it rests on Raiders' late rule.
  - The reasoning (a range read late whoever wrote it needs no look) holds for Ocarina's 0x3980 rule too (**inferred**),
    but it moves the read earlier, which Longshot would have to measure on Ocarina.
  - The counters (`RX_VK_LOG_SETTLE`) are a generic diagnostic, and could go upstream.
- **What it costs:** the 0x3980 ranges are read about one frame older. What Raiders keeps in them is **unknown**. The
  checks above are the evidence that the picture is the same, not knowledge of the game (**inferred**).

### The next session's starting point (the third and last session of step 4)

- **Where the held-60 check stands** (best route runs, the final build's default):

  | Line | Measured | Needed |
  |---|---|---|
  | Slowest 10 s window | 458-472 frames | 590 |
  | Slowest time-log window | 0.760-0.775 | 0.98 |
  | p99 | 23.66 and 24.33 ms pass, 25.07 and 25.09 ms fail | under 25 ms |

  The gap is about 8-13 fps.
- **What session 5 should take:**
  1. **The order thread's hold** (`sync_watch`), in `vk_replay.cpp`, in "Files to touch": with this session's change, the
     Presentation Thread waits 6-8 ms a present for `sync_order_mu` behind it.
     - **First, measure** with `RX_VK_LOG_SETTLE=1` plus a split of the order thread's holds: its `schedule` letting work
       on (which replays it under the mutex), against `hold_gpu`'s forced drains. Also why it holds the mutex 2.6-3.7 times
       a present now, against 1.6-1.8.
     - **Then the options** (**inferred**):
       - let the presenting thread replay what the order thread would let on, when its own submit is due within the 1 ms
         tick;
       - or shorten the holds the order thread makes.
     - The picture risk is the stopped work's order (Longshot's black or fogged frames), so it needs the same checks as
       this session.
  2. **The C3 test** (session 3's commands), if the user runs it. If C3 off gives the sampler's +4 fps, the remaining
     waits are paid in wake-up latency, and the fix is the host's sleeps (`host/hos_thread.c`, not in "Files to touch":
     a blocker).
  3. **Waking the job barrier** stays a planning-session decision (`games/raiders/patches.py` is outside "Files to touch").
- **If session 5 does not reach the check,** step 4 stops under the stop rule. The best result is this session's default
  plus whatever session 5 keeps. Steps 5-7 follow with the verdict "60 not held", and the remaining options go to the
  report: the job barrier, the host's sleeps, the order thread.

### The acceptance commands this session

- **Game-free suite:** see below.
- **Not run:** the Deck acceptance commands (`c60-final1`-`3` and their held-60 lines, `ui3c` and the region check). They
  belong to step 5 on the final build, and step 4 has one session left.
  - The Deck build itself was run with the acceptance's build command (above), so the Deck has this session's code.
  - `c60-sl-default` is the route command on that build, with `RX_VK_OCC_LOG=1 RX_VK_LOG_READBACK_RANGES=1
    RX_VK_LOG_SETTLE=1` added.

### Acceptance output (session 4)

- **The command:** `LONGSHOT_VULKAN_HEADERS=/opt/homebrew/include LONGSHOT_SPIRV_HEADERS=/opt/homebrew/include
  .venv/bin/python -I -B tests/run_all.py --jobs 4`, on the final code (`work/t22c/s4/suite.log`).
- **The result:** `925 passed, 63 failed, 23 skipped in 1305 s (linux, 4 at once)`.
  - `pass tests/test_settle_late.py` (new), `pass tests/test_switch_table.py`, `pass tests/test_readback_part.py`,
    `pass tests/test_readback_settle.py`, `pass tests/test_readback_late.py`.
- **The failures by name:** compared with `work/t22d/suite_session4.log`'s FAIL and TIMEOUT names (`comm`), none gone and
  one new: `tests/test_sampler_admission.py` (`make concurrent` and `cache-off concurrent`: `Assertion failed: (creates ==
  1 && live.size() == 1)`).
  - **It is a flaky test, not this change** (**verified**). Alone, on the same tree, it failed in 4 of 8 runs (`1 of 147
    … cases failed`) and passed in the other 4.
  - It reads `gpu/vk/vk_draw.cpp`, `gpu/render/rx_nvn.h`, `gpu/vk/draw_key.h` and its own fixture. This session changed
    none of them (`git diff --stat`: `vk_replay.cpp`, `switches.def`, this report, the new test).
  - It passed in T22d's session-4 log and in session 3's suite logs, by chance (**inferred**).
- **So the baseline's 62 are unchanged, plus one flaky concurrent case.** Met, with that note.
- **The working tree had no `<name> 2|3.<ext>` copies** before the run (the memory note's check: 0).

### State left behind

- **Branch:** `task/T22c-raiders-sixty-fps`, one commit on `0a28c8fd`: the default, the counters, the test, the switch rows
  and this report. Nothing pushed.
- **The Deck:**
  - **The build:** this session's final code (`vk_replay.cpp` md5 as the Mac's), built with the acceptance's flags.
  - **The runs:** `~/raiders/work/runs/c60-s4-measure`, `c60-pk-*`, `c60-sl-*`, 17 of them. `c60-sl-pop-off` and `-on` hold
    601 PNGs each, 1.6 GB. They can be deleted once read, as can session 3's.
- **Not in git** (`work/t22c/s4/`):
  - **Run wrappers:** `route.sh`, `other.sh`, `pop.sh`.
  - **Readers:** `settle.py`, `popcount2.py`.
  - **The peek's patch:** `measure_and_peek.patch` (the counters and `RX_VK_SETTLE_PEEK`, reverted).
  - **Outputs:** `held60.txt`, `ab*.out`, `measure.out`, `default.out`, `suite.log`, the Deck build logs, and `eye/`, the
    side-by-side images (game pictures: they stay in `work/`).

## Close-out (2026-12-15 to 2026-12-19): the remaining leads, step 5 and Gate 2

After session 4 the user chose to pull from Longshot rather than take session 5's planned lead, then to close the task
short of 60. The work in between has reports of its own (summaries below). This section gives the acceptance (step 5),
corrections to earlier A/Bs, the Gate 2 statement and what is left for the user (step 6).

### The work since session 4

- **Longshot's latest moved to a Rust builder that only builds Ocarina**, so there is no plain merge
  (`BLOCKER-T22c-2026-12-15-longshot-rust.md`). Its runtime changes were taken one at a time instead.
- **`T22c-longshot-picks.md`:**
  - the recorder thread became Raiders' Auto default (`gpu/vk/raiders_threads.h`), corrected below to about +1 to +3 fps;
  - #2030's event-driven order watch was tried and reverted.
- **`T22c-perdraw-port.md`:** Longshot's 11-commit per-draw replay series was ported.
  - **Speed:** +4.1 fps on the route (58.1 against 54.0, one build, three pairs, all in the fence enclosure).
  - **Correctness:** 0 mismatches over about 500 M checks with every check mode on.
- **`T22c-order-thread.md`:** the order thread's long hold is the frame's main replay (~9.6 ms after the main thread's
  signal), which the present must wait for anyway.
  - `RX_VK_WATCH_WAKE` was tried and reverted (no gain).
  - The `RX_VK_LOG_SETTLE` counters were added.
- **`T22c-profile.md`:** a profile of that replay.
  - `RX_VK_PIN_SPAN` was kept: one pin a look, +0.5 fps, and the lower p99 in every pair.
  - The recorder on the reserved core's sibling was worse.

### Correction: the route has two outcomes

The scripted T17 route does not always play out the same way. With the same inputs, the player either reaches the
**dock** (takes damage, the water, a fight), or ends **in the fence enclosure** (often against the wooden wall,
spraying ink). The dock is the heavier scene: about 7 fps slower on the picks build (`pk-base1` fence 53.9 against
`pk-base2`, `-3` dock 47.1, 46.9).

**Verified from each run's late screenshots** (`work/t22c/picks/eye/paths_*.png`):

| A/B | Off arm | On arm | Effect |
|---|---|---|---|
| Session 3 (`RX_VK_READBACK_LATE`) | dock | dock | none: +3.8 fps stands |
| Session 4 (`RX_VK_SETTLE_LATE`) | dock | `on2` dock (46.7), `on1` and `on3` ended in the fence (52.2, 50.1) | on the matched path the gain is about +1 fps (46.7 against 45.5-45.7), not +4.1; kept (its own cost fell from 1.6 ms a call to 0.01) |
| The recorder thread (picks) | two of three dock | all fence | about +1 to +3 fps on the matched path, not +6.8; kept |
| The per-draw series, `RX_VK_PIN_SPAN`, `RX_VK_WATCH_WAKE` | fence enclosure | fence enclosure | none: those results stand |

- **Which outcome a run takes is not yet known.** Runs with the late readbacks off took the dock path today (`ui3-late0`,
  `-late0-b`, `pf-pop-late0`). The default build took the fence path, capped at 46 fps too (`ui3-cap46`), so it is not
  the speed alone (**inferred**).
- **An open item, below:** a measure that depends on how a fight goes is a weak one.

### Step 5: the acceptance runs (the final build)

- **The build:** `task/T22c-order-thread` at the pin-span commit. `vk_replay.cpp` md5 `f7a87add…` on both machines.
  `scripts/deck/build.sh` with T22's switches, exit 0. Its renderer source is the branch head's.
- **The runs:** the task's route command, unchanged, through `work/t22d/deckrun.sh` (`work/t22c/picks/accept.sh`).
- **The real save:** `save.dat` md5 `6030255b7a97b10397ffb41148fad20c` before and after every run of the close-out
  (`work/t22d/saves.txt`).

| Run | Line 1: slowest 10 s window | Line 2: slowest time-log window | Line 3: p99 | Mean fps | 1% low | p50 | p95 | Over 16.7 / 33.4 ms | ub (median) | Path | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `c60-final1` | 568 (fails) | 0.961 (fails) | 20.07 ms (passes) | 59.1 | 35.7 | 16.79 | 18.62 | 53.5% / 0.33% | 2,221 (high) | enclosure | 0 / 0 |
| `c60-final2` | 559 (fails) | 0.963 (fails) | 19.88 ms (passes) | 58.7 | 34.1 | 16.90 | 18.59 | 58.7% / 0.34% | 2,221 (high) | fence | 0 / 0 |
| `c60-final3` | 561 (fails) | 0.969 (fails) | 19.94 ms (passes) | 59.0 | 34.1 | 16.81 | 18.60 | 54.6% / 0.33% | 2,221 (high) | fence | 0 / 0 |

- **Every 10 s window from 90 s** (`work/t22c/picks/final_held60.txt`):
  - `final1`: 568 586 595 586 594 594 595 587 596 595 594 592 591 589 594 589 596 591 594 584 591 590 593 592;
  - `final2`: 559 581 592 583 581 586 588 589 591 591 587 586 589 589 590 589 586 586 589 588 589 588 584 598;
  - `final3`: 561 584 593 588 587 587 590 590 592 591 589 588 591 591 591 592 589 591 591 593 593 590 592 599.
- **Reading them:**
  - The slowest window is the first one (90-100 s) in every run.
  - After it, the windows sit at 581-599. 17 of 23 in `final1` and 15 of 23 in `final3` reach 590, and 5 of 23 in `final2`.
- **Against session 1's baseline:** 513-523 frames and 0.848-0.859, and T22d's synced build at 393-398 and 0.66-0.76.

**The picture** (`ui3c`, the task's command, and `gear-final`):
- **T17c's region check** (`scripts/raiders_framelog.py work/runs/ui3c/framelog --regions 60`): HUD bottom left 9.7 per
  1,000, the higher control region (bottom centre) 47.1, and **0 events of 36 or more blocks**. **T17c's criteria hold**
  (9.7 ≤ 94.2).
- **The gear menu** against T22d's `gear-post` (`work/t22d/gearcmp.py` from present 4,200):
  - from present 4,500, the nearest-shot mean difference is 0.89-3.23, against the menu's own motion of 2.28-2.88;
  - at 4,200 the final run had not opened the menu yet (a faster run reaches each present sooner).
  - The same picture.
- **Offline:** `gear-final --net-check`: `24 samples every 5 s, 0 failures`.
- **The rise in one-frame jumps, looked into.** Against T22d's `ui3s`:

  | Region (per 1,000) | `ui3s` | `ui3c` | `ui3c2` |
  |---|---|---|---|
  | Bottom-centre control | 5.6 | 47.1 | 49.3 |
  | World 1-2 blocks | 27.4 | 111.3 | 108.2 |

  - **Turned off one at a time on the final build:**

    | Turned off | Bottom centre | World 1-2 |
    |---|---|---|
    | the late readbacks (`ui3-late0`, `-late0-b`) | 8.0-9.2 | 35.0-36.6 |
    | the per-draw series (`ui3-ser0`) | 7.8 | 35.8 |
    | the recorder thread (`ui3-rec0`) | 67.2 | 120.5 |
    | nothing, capped at 46 fps (`ui3-cap46`) | 43.4 | 99.6 |

  - **What they are:** the framelog's own frames (`work/t22c/picks/fl_region_sheet.py`, 8 samples over the run) show the
    player's ink spray changing shape from frame to frame, close up against a wall.
  - **Where the runs were:** at 100-300 s, every default run is in the fence enclosure spraying the wall, and the runs
    that turned a switch off are on the dock path (`work/t22c/picks/eye/route_times.png`).
  - **The full-frame captures** of one stretch (`pf-pop-def`, `pf-pop-late0`) show no geometry popping. The largest
    events are the ink trail and fast camera turns.
  - **So the counts follow the route's outcome, not a renderer change** (**inferred**: a run cannot be held to one path
    to prove it).

**The user check and the level run** (`t22c-play`, 2026-12-19, Gaming Mode, the shortcut, a copy of `t17_user_play`; hub,
then levels up to level 3):
- **What the user reported:**
  - lag spikes when many enemies spawn, when an enemy is defeated, and when a treasure is collected (middle and end of a
    level);
  - smearing on some objects in levels (ramps, platforms). The user's reading: the effect meant to cover the screen when
    the player steps in enemy ink does not show, and the environment smears instead;
  - level 3 at about 40-45 fps almost throughout.
- **The run's log** (`work/runs/t22c-play`, **verified**):
  - 56,243 frames in 1,040 s, 54.1 fps on average;
  - 600-900 s at 39-48 fps per 30 s, the level-3 stretch;
  - 112 frames over 50 ms, 43 of them over 100 ms;
  - 0 device lost.
  - **41 skipped draws, all at `vk_draw.cpp:14095`:** a compute dispatch skipped because its program was not ready or
    failed (`if (!cp || !cp->ready... || cp->failed) SKIP_HERE()`). Whether that dispatch is the ink-on-screen effect is
    **unknown**; it is the first thing to check.
  - The real save was unchanged (`6030255b…`).
- **Verdict:** the hub and levels play, but the user check does not pass as written: spikes, a missing effect with smearing,
  and level 3 slow. These are carried to a session of their own (the hand-over prompt). The earlier smear and level-lag work
  is `level-lag-and-smear.md` (2026-11-17).
- **Step 6** (gamescope, power) **moved to T24** by the user's decision (T24 step 8).

### The Mac checks

- `.venv/bin/python -I -B tests/run_all.py --jobs 4` on the branch head (`work/t22c/picks/suite6.log`): `938 passed, 63
  failed, 23 skipped in 1350 s`.
- The 63 failures are the baseline's names, as session 4 had them (the T22d list plus the flaky `test_sampler_admission`
  case); none new, none gone.
- No `<name> 2|3.<ext>` copies before the run.

### Gate 2 (step 7)

**60 is not held on the T17 route.**
- **The check:** each of the three runs fails lines 1 and 2 and passes line 3.
  - The slowest 10 s window is 559-568 frames, against 590.
  - The slowest time-log window is 0.961-0.969, against 0.98.
  - p99 is 19.9-20.1 ms.
- **The speed** (`HOS_RAIDERS_TIME_LOG`): the game runs at 0.96-0.97 of its own speed in its slowest windows, and 0.98-0.998
  in most others.
- **The route:** 58.7-59.1 fps from 90 s, on the fence/enclosure outcome. The dock outcome was not measured on this build
  (**unknown**; about 7 fps slower on the picks build).
- **From where the task started:** 41.9-46.3 fps on T22d's synced build (and 54.1-57.7 pre-sync).

**What was tried** (sessions 1-4, then the five reports above):
- **Kept:** the late 0x3980 readback; the settle; the recorder thread; Longshot's per-draw series; one pin a look.
- **Reverted:** `collect_in`'s first lead; the peek; #2030; the wake.
- **Measured:** the order thread's hold is the frame's critical path.

**The options left:**
1. **Per-draw work, a little at a time** (`T22c-profile.md`, "Where the rest is"): `program_for` and `still_valid`,
   `answer_handles`, `gpu_buffer_bind` with `texture_gpu_wrote`, the part's uniform flush. A few percent each.
2. **Recording the frame's three main submissions on two threads.** It needs the replay's state split: a large change, with
   **unknown** cost and risk.
3. **Accept ~59 fps:** the game at 0.96-0.98 of its speed in its slowest stretches, with T24 shipping the build as it is.
4. **T22b's option A** (real time below 60), by the user's decision only.

### Open items added

- **A route that plays out the same way.** The T17 route's outcome (dock or fence) depends on the build and on chance, and
  the two differ by about 7 fps. A measure for later tasks needs either a route without a fight or a check of the path in
  each run (the late screenshots, as here).
- **The dock outcome on the final build** (**unknown**): the next time it appears, its windows and time log belong in this
  report.

### Generic fixes for T25 (Longshot's tracker)

- **`RX_VK_PIN_SPAN`** (one `ReplayPin` a look in `schedule`). Generic, but its gain is small (+0.5 fps, p99 lower in each
  pair). It would need Longshot's own measure first.
- **`tests/test_vk_draw_overhead_lean.py` and `tests/test_push_words_bulk.py`:** off Windows, each names its program after
  its header folder (`tmp/good`), so the link fails (errno 21). Taken here as `<name>.exe` on every OS.

### State left behind

- **Branches, each on the one before it, none pushed:**
  - `task/T22c-raiders-sixty-fps` at `34ef64dc` (session 4);
  - `task/T22c-longshot-picks` (the blocker report, the recorder default, #2030 and its revert);
  - `task/T22c-perdraw-port` (the 11 ports, two test commits, its report);
  - `task/T22c-order-thread` (the counters, the wake and its revert, `RX_VK_PIN_SPAN`, the reports and this section): the
    task's head.
- **The Deck:** the final build. The close-out's runs: `c60-final1`-`3`, `ui3c`, `ui3c2`, `ui3-late0`, `ui3-late0-b`,
  `ui3-rec0`, `ui3-ser0`, `ui3-cap46`, `gear-final`, `pf-pop-def`, `pf-pop-late0` (601 PNGs each) and `op-prof`
  (258 MB `all.txt`). They can be deleted once read.
- **On the Deck for step 6:** `~/raiders/work/t22c/route_env.txt`, the route's switches for a Gaming Mode run through
  `steam_launch.sh --env`.
- **Not in git** (`work/t22c/picks/`): `accept.sh`, `ui3_attr.sh`, `pop2.sh`, `region_tr.py`, `fl_region_sheet.py`,
  `fl_times.py`, `paths_sheet.py`, the outputs, and `eye/` (game pictures).
