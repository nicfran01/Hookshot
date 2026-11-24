# T22c · Hold 60 fps on the Deck: the replay's CPU cost, the level problem, power and the Gate 2 verdict

**Milestone:** M7 · **Depends on:** T22 (the profile and the build switches), T22b (option B: `HOS_FPS_CAP`,
`HOS_RAIDERS_TIME_LOG`, commit `22f152b`) · **Machine:** Mac (editing, tests) driving the Deck; the user at the Deck
for the TDP, Gaming Mode and the play check · **Size:** more than one session (see "Sessions and stop rule")

## Context
- **Raiders steps a fixed 1/60 s a frame, so its speed is fps ÷ 60** (verified, `reports/BLOCKER-T22a-2026-11-20.md`
  sections 1-3). A fixed-step loop keeps the speed but breaks the picture: the update stage records GPU commands
  (`reports/BLOCKER-T22b-2026-11-23.md` section 3). The user chose "B now, then C": B (a true cap and the time log) is
  committed. **This task is C: make 60 hold, so the game runs at its own speed with its own picture.**
- **Where the Deck is now** (verified, `reports/T22-performance.md` section 6, the final build, gameplay from 90 s):

  | Run | Mean fps | 1% low | Median | p95 | p99 | > 16.7 ms | ub a frame |
  |---|---|---|---|---|---|---|---|
  | `perf-final` | 53.0 | 41.7 | 18.68 ms | 21.87 ms | 23.98 ms | 87.0% | 2,107 |
  | `perf-final-hh` | 55.3 | 44.7 | 17.93 ms | 20.45 ms | 22.37 ms | 85.0% | 1,359 |

  So p95 must fall by 3.8-5.2 ms, about 19-24% (**inferred** from the table). At 53-55 fps the game runs at about
  0.9× (T22a: 0.70-0.98 by window).
- **The limit is the replay on the Presentation Thread** (verified, T22 section 2):
  - the main thread is blocked in 79.1% of instants; in those, 41.9% of running game code is `f_831d7f20`, the
    Presentation Thread's frame, whose callees reach `nvnQueueSubmitCommands`;
  - 95.8% of the Presentation Thread's running samples are inside `n_nvnQueueSubmitCommands`; it uses 83-86% of a core;
  - a frame's submit is about 16 ms of CPU (draws 11.9 ms, descriptors 5.75 ms, command recording 4.0 ms, overlapping);
  - **the GPU takes 11.8 ms a frame**, so it is not the limit at 60 yet (**inferred**: 4.9 ms to spare).
- **T22's leads** (section 7), with the Presentation Thread's self time:
  - **the driver, `libvulkan_radeon.so`: 21.1%** (draw and descriptor recording at 1,000-2,000 uniform updates a frame);
  - **`collect_in` (`host/rx_backend.c:72`): 14.3%** — the scan of the soft write watch's dirty-page map (`a64_dirty`)
    over the GPU-visible ranges, 32 and 8 pages at a time while none is marked. Upstream code;
  - **descriptors: 14.2%** together — `build_descriptors` (`gpu/vk/vk_draw.cpp:2750`, 23.3% inclusive, 4.9% self),
    `bind_descriptors`, `texture_view_of` (3.4%);
  - **the level problem** (section 1): identical builds and switches settle at 874-2,181 uniform-buffer updates a frame
    (the `vk: … ub updates` line, `gpu/vk/vk_replay.cpp:2923`), and fps follows it: the low level runs 3-6 fps faster.
    T22b saw 1,166-2,132 at a 30 cap. Why a run settles where it does is **unknown**;
  - **`RX_VK_ASYNC=1`** (the replay on its own thread, `gpu/vk/vk_replay.cpp:1989-1993`, `:3963`) hangs before the
    first frame: `submission 10 … stopped at command buffer 0's wait for event … (has 0)` (`vk_replay.cpp:2074`). The
    signaller is **unknown**;
  - **`HOS_VCORES=0`**: one run, at the low level (917 ub), 57.7 fps; it needs repeats.
- **"ub updates" counts the game's own `nvnCommandBufferUpdateUniformBuffer` commands** (T22b section 3,
  `vk_replay.cpp:1037-1045`). So the level is in what the game records, not only in what the replay does (**inferred**).
  T22b also showed the game's recording can drop to 53 a frame when its update/draw pairing is flipped; whether the
  874-2,181 spread is a milder form of a per-run phase is a hypothesis, **unknown**.
- **Paced frames scatter.** At `HOS_FPS_CAP=30` (T22b `cap30-off`, 7,421 frames from 90 s): median 33.30 ms, p5-p95
  30.35-36.36 ms. If a held 60 scatters the same way (±3 ms), p95 would sit above 16.7 ms even with all the work
  fitting. Whether it does is **unknown** (see "Open items"); step 1 measures it before any change.
- **The game's own wait** (`f_831d8460`) waits on the vsync event until `interval × 0.99 / 60 s` has passed since the
  last frame; uncapped, the host's vsync thread runs at `fps_max()` (60) (T22a section 2; `host/nn_vi.c:114`).

## Read first
- `CLAUDE.md`; `docs/plans/reports/T22-performance.md` (all of it); `docs/plans/reports/BLOCKER-T22b-2026-11-23.md`
  sections 3-5 and "Option B, done"; `docs/plans/reports/BLOCKER-T22a-2026-11-20.md` section 4.
- `docs/design.md` §9-§11 (the replay, its threads, its costs); `docs/development.md` "Time and profiles", "The GPU".
- `scripts/vkprof.py`, `scripts/crit.py`, `scripts/prof.py` docstrings; `host/posix/prof.c` (`HOS_SAMPLE_ALL`).
- `host/rx_backend.c:60-120` (`collect_in`, `host_collect`, the `MkwVkHost` entry at `:174`); `rt/a64.h` `A64_MARK` (who
  writes `a64_dirty`).
- `gpu/vk/vk_draw.cpp` `build_descriptors` (`:2750`) and its callers; `gpu/vk/vk_replay.cpp` `do_submit` (`:2090`),
  `resume_queue`, the event wait (`:2074`), the replay thread (`:3963`), the frame log (`:3072`) and the per-120-present
  line (`:2923`).
- `gpu/vk/vk_memory.cpp:1475-1477` (the capture threads).
- `host/raiders_time.c` and `host/nn_vi.c` `fps_cap`, `frame_period` (T22b's cap and time log).
- Upstream's open performance PRs and issues for the replay (`git log upstream/main -- gpu/vk host/rx_backend.c` since
  the last merge; `reports/upstream-sync.md`): a fix may already exist.

## Scope
1. **The pacing floor at 60** and the paced-30 scatter's cause, as far as they decide whether the goal is measurable.
2. **The level problem:** why runs settle at different levels, whether the levels draw the same picture, and, if a
   cause is found, a fix that settles every run at the cheaper level with the same picture.
3. **The replay's CPU cost on the Presentation Thread:** `collect_in`, descriptors, the driver's share, and
   `RX_VK_ASYNC=1`'s hang. One lead at a time, measured, kept or reverted.
4. **The goal: p95 under 16.7 ms on the T17 route**, uncapped, in each of three runs, with the game's picture and the
   game at its own speed.
5. **The rest of T22b's steps 6-8:** gamescope's settings for T24, fps at 15 W and 10 W, and the Gate 2 verdict against
   M7's revised frame-rate clause.

## Non-goals
- Changing Raiders' step, or a fixed-step loop (T22b's option A, parked: `work/t22b/t22b_fixed_step.patch`).
- Lowering the picture: resolution, LOD, skipped programs, skipped draws (`RX_VK_SKIP_CODE`, `RX_VK_PIPE_SKIP`), shadow
  or post-processing cuts. Accuracy first: a change that alters the picture is not kept.
- Frame generation, interpolation, or a cap below 60 as a default (`HOS_FPS_CAP` stays a switch).
- GPU optimisation, unless step 2's profile shows the GPU is the limit once the CPU work fits (then a blocker report).
- Rewriting the replay or the lifter. Committing the performance files (they stay in `~/raiders/work`).

## Sessions and stop rule
- **Session 1:** steps 1-3 (baseline, floor, level). **Sessions 2-4:** one lead each from step 4, in the order given,
  skipping a lead that step 2 shows is no longer large. **Last session:** steps 5-7.
- Each session ends with a commit and a dated section appended to the report (what was tried, the runs, kept or
  reverted), so the next session starts from the report alone.
- **Stop:** when the goal holds, go to step 5. If after the four leads (or four sessions of step 4) p95 is still at or
  over 16.7 ms, stop step 4: write the best result, what each lead gave, and the remaining options in the report, then
  do steps 6-7 with the verdict "60 not held". That is a result, not a blocker. A blocker report (handoff guide §5) is
  for a goal that cannot be measured (step 1) or a lead that needs work outside "Files to touch".

## Steps
1. **Baseline and the pacing floor (Deck).**
   - Rebuild from this branch with T22's switches (the acceptance's build line). Run the T17 route three times as the
     acceptance does (`c60-base1`-`3`). Record for each: mean, 1% low, p50, p95, p99, share over 16.7 and 33.4 ms (from
     90 s), the ub level (median of the `ub updates` lines after 90 s), and the speed (`HOS_RAIDERS_TIME_LOG`).
   - **The floor:** find a scene the Deck renders well under 16.7 ms (the title screen idle, or a menu; confirm with
     `RX_VK_PASS_TIMING=1` and `HOS_THREAD_TIMES=10` that the frame's CPU and GPU work are under 12 ms) and log its frame
     times for 60 s. Its p95 is the best a held 60 can measure.
   - **If the floor's p95 is 16.7 ms or more**, the goal cannot be met as written: find where the scatter comes from (the
     same question as the paced-30 open item) for at most half a session. If it is the host's pacing and a fix is in
     "Files to touch", fix it and measure again; otherwise stop with a blocker report that proposes the criterion. Do not
     restate the criterion yourself.
2. **Where the time goes now (Deck).** One profiled run (`HOS_PROFILE=10`, `HOS_SAMPLE_ALL`, `RX_VK_PASS_TIMING=1`), as
   T22 step 1, read with `crit.py` and `vkprof.py`. Note its ub level and compare the shares with T22's section 2.
   - For the driver's 21%: find whether the Deck has Mesa's debug symbols (or `perf` can name RADV's functions). If it
     does, list the driver's top entry points by self time. If not, record that as **unknown** and use the call counts
     instead (draws, barriers, submits, descriptor writes a frame).
3. **The level problem (research, at most one session's half).**
   - Compare a low-level and a high-level run of the same build at the same places of the route: draws, dispatches,
     passes, ub updates (the 120-present lines) and screenshots every 300 presents. **Do the two levels draw the same
     picture?** If the high level draws more (or the low one less), that is a correctness finding: record it and stop
     treating the level as noise.
   - Find what decides the level: when in the run it settles (the first window it appears), whether it follows boot
     timing, the first load, the save, or a game state. Candidates (**inferred**, to be tested, not assumed): a game
     choice made from a measured frame time (`calcFps`, `f_811e1280`); a per-run phase of the update/draw pairing T22b
     found; the replay's overlay or mirror counts (`ub updates (… overlays)`).
   - If a cause is found and a fix keeps the picture, make every run settle at the cheaper level. Otherwise record what
     was ruled out, and from here on compare runs only at matched levels (within 15% ub) or over three runs each.
4. **The leads, one at a time.** For each: the change, then three runs of the route (or matched-level pairs), against
   step 1's baseline. **Keep a change only if the median p95 falls and the mean fps does not, the picture is the same,
   no draw is skipped, and no device is lost.** Revert the rest, and report every one.
   1. **`collect_in`** (`host/rx_backend.c`). It scans the dirty-page map over every GPU-visible range each submit. Ideas
      (**inferred**): a coarse summary of `a64_dirty` so clean regions are skipped faster, fewer or narrower ranges, or the
      scan split over the capture threads. A change to the `MkwVkHost` call (`host_collect_in`) bumps
      `MKWVK_API_VERSION`. It is a generic fix: note it for T25.
   2. **Descriptors** (`build_descriptors`, `bind_descriptors`, `texture_view_of`). Ideas (**inferred**): reuse sets whose
      bindings did not change from the last draw or frame; `VK_KHR_push_descriptor` or `VK_EXT_descriptor_buffer`, if the
      Deck's RADV reports them (`vulkaninfo`, verified before use).
   3. **The driver's share**, from step 2's breakdown: fewer calls into it (state already bound, merged barriers, fewer
      submits).
   4. **`RX_VK_ASYNC=1`.** Find the event the wait at `vk_replay.cpp:2074` is stuck on and who should signal it (a
      `HOS_TRACE=1` run to the hang, and the submits before it). Fix it if it is a replay bug, then measure: the replay
      leaves the Presentation Thread, so the game's frame and the replay can overlap (**inferred**). If its gain needs
      another lead first, say so.
   - **`HOS_VCORES=0`**: two more runs at matched levels alongside the baseline, in session 1 or 2. Keep it on the same
     rule, in `games/raiders/deck_env.txt`.
5. **The acceptance runs (Deck).** The final build, the T17 route three times (`c60-final1`-`3`), and one level (as
   T17c's `flick1`: the user's session or a scripted run, with the same switches). Then T17c's picture checks on the
   final build (the `ui3` route and `framelog.py --regions 60`), so a speed change has not brought the flicker back.
6. **Gamescope and power (the user at the Deck).**
   - Gaming Mode at 60 Hz, gamescope's frame limit off and at 60: does either change the distribution? Prepare the exact
     steps; the user sets them. Record the settings for T24's launch, and whether `HOS_FPS_CAP` has any use left
     (Desktop Mode or battery, at cap ÷ 60 speed).
   - The route at 15 W and 10 W TDP (the user sets the TDP): fps, p95 and the speed at each.
7. **Gate 2.** The verdict against M7's frame-rate clause (`05-roadmap.md`): "60 held on the T17 route" (and in the level,
   if it is), or "not held: N fps, so the game runs at N ÷ 60 speed", with the speed measured, what was tried, and the
   options.

## Files to touch
- `host/rx_backend.c` (`collect_in`), marked `(raiders)`; a generic fix goes on T25's list.
- `gpu/vk/vk_draw.cpp`, `gpu/vk/vk_replay.cpp`, `gpu/vk/vk_memory.cpp`, marked `(raiders)`. A change to
  `MkwVkHost`/`MkwVkRenderer` in `gpu/vk/vk_api.h` bumps `MKWVK_API_VERSION`.
- `host/nn_vi.c` (pacing), only if step 1 finds the scatter there.
- Raiders-only research or hooks: new `host/raiders_*.c`, gated on the build id.
- `games/raiders/deck_env.txt`: a switch kept by step 4's rule, with the runs that measured it.
- Tests: a test for every changed function that a test cuts by text (run the whole suite: reshaping a function can break
  a cut), and a new test for any new module or switch. `docs/development.md` for any new switch.
- `docs/plans/reports/T22c-sixty-fps.md`, or `BLOCKER-T22c-<date>.md` at a stop point.

## Acceptance criteria
```bash
# game-free (against mac-test-baseline.md's 9 failures)
.venv/bin/python -I -B tests/run_all.py
# the build, with T22's switches
scripts/deck/build.sh A64_HOT_FUNCS=/home/deck/raiders/work/hot_funcs.txt A64_HOT_CHUNK=1 RX_PGO=/home/deck/raiders/work/raiders_pieces.prof
# the goal: the T17 route, uncapped, the Deck profile, three runs (c60-final1, c60-final2, c60-final3)
for r in c60-final1 c60-final2 c60-final3; do
  scripts/deck/run.sh $r 330 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 RX_VK_CAPTURE_THREADS=4 HOS_RAIDERS_TIME_LOG=1 RX_VK_FRAME_LOG=frames.csv HOS_THREAD_TIMES=10 && scripts/deck/fetch.sh $r
done
for r in c60-final1 c60-final2 c60-final3; do
  awk -F, 'NR>1 && $2>=90 {print $3}' work/runs/$r/frames.csv | sort -n | awk -v r=$r '{a[NR]=$1; s+=$1; if($1>16.7)o++} END{printf "%s: %d frames from 90 s, %.1f fps, p50 %.2f, p95 %.2f, p99 %.2f ms, %.1f%% over 16.7 ms\n", r, NR, 1000*NR/s, a[int(NR*0.50)], a[int(NR*0.95)], a[int(NR*0.99)], 100*o/NR}'
done
#   p95 under 16.7 ms in each of the three runs ("from 90 s" is the frame log's time_s, as T22's section 6: this
#   pipeline gives perf-final-hh's 13,698 frames, 55.3 fps, p95 20.45 ms)
for r in c60-final1 c60-final2 c60-final3; do grep -o '[0-9.]* of wall time' work/runs/$r/hookshot_log.txt | tail -n +20 | sort -n | head -1; done
#   the slowest window after the first load: 0.95 of wall time or more (the windows are 300 presents; from the 20th, about 100 s on)
for r in c60-final1 c60-final2 c60-final3; do grep -o '[0-9]* ub updates' work/runs/$r/hookshot_log.txt | tail -n +10 | sort -n | awk '{a[NR]=$1} END{print a[int(NR/2)+1], "ub a frame (median)"}'; done
#   reported for each run, with whether it is the low or the high level
grep -c "skips a frame by vk_draw.cpp line" work/runs/c60-final*/hookshot_log.txt   # 0 each
grep -ci "device lost" work/runs/c60-final*/hookshot_log.txt                       # 0 each
# the picture: T17c's route and check on the final build
scripts/deck/run.sh ui3c 330 --window --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 HOS_WINDOW_SIZE=1280x720 RX_VK_FRAMELOG=framelog && scripts/deck/fetch.sh ui3c
.venv/bin/python -I scripts/framelog.py work/runs/ui3c/framelog --regions 60
#   T17c's UI criteria hold: HUD bottom left at most twice the higher control region; no 36+ block event at the water warning or the wipe
```
- **Screenshots:** at the same presents (`RX_VK_SHOT_EVERY=300`), the final build's pictures match step 1's baseline at a
  matched level: the same world, shadows, lighting and UI.
- **User check:** in Gaming Mode on the final build, the hub and a level look and play at normal speed, with the game's own
  picture (shadows, ink, UI), sound in step, and no new flicker.
- **If the stop rule ends step 4 short of the goal**, the p95 line is reported as measured and Gate 2 is recorded as "not
  held". The criterion is not weakened.

## Open items
- **The paced-30 scatter** (T22b `cap30-off`, `HOS_FPS_CAP=30`, 7,421 frames from 90 s): median 33.30 ms, p5-p95
  30.35-36.36 ms, 44.9% of frames over 33.4 ms. So "≤ 5% over 33.4 ms" fails at a paced 30 from jitter, not slow frames.
  The source is **unknown**: the cap's sleep in the window's acquire and present against the 60 Hz vsync the game's own
  wait looks for, or the replay. In scope here only as far as step 1 needs it (a held 60 with the same scatter). Otherwise
  it stays open for `HOS_FPS_CAP`'s users (Desktop Mode, battery) and for T24's launch settings.
- **T22b's option A** (the calc/draw pairing inside the stages, for real time below 60) stays parked. It comes back only
  by the user's decision at Gate 2.

## Report
`docs/plans/reports/T22c-sixty-fps.md`:
- the baseline (three runs) and the pacing floor at 60;
- the level problem: what was compared, whether the levels draw the same picture, the cause or what was ruled out;
- the profile now, against T22's, with the driver's breakdown if symbols were found;
- each lead: the change, its runs (mean, 1% low, p50, p95, p99, ub level), kept or reverted, and why;
- the acceptance output, with each run's level and speed;
- gamescope's settings for T24; fps, p95 and speed at 15 W and 10 W;
- the Gate 2 statement;
- the generic fixes for T25.

## Change log
- 2026-11-23: first version, from T22b's blocker (`reports/BLOCKER-T22b-2026-11-23.md`, option C, the user's choice "B
  now, then C") and T22's leads (`reports/T22-performance.md` section 7). T22b's steps 6-8 (gamescope, power, Gate 2)
  move here.
