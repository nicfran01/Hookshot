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
