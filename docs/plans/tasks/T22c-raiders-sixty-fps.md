# T22c · Hold 60 fps on the Deck: the replay's CPU cost, the level problem, power and the Gate 2 verdict

**Milestone:** M7 · **Depends on:** T22 (the profile and the build switches), T22b (option B: `HOS_FPS_CAP`,
`HOS_RAIDERS_TIME_LOG`, commit `22f152b`), **T22d (the Longshot sync) for steps 2-7** · **Machine:** Mac (editing,
tests) driving the Deck; the user at the Deck for the TDP, Gaming Mode and the play check · **Size:** more than one
session (see "Sessions and stop rule")

## Context
- **Raiders steps a fixed 1/60 s a frame, so its speed is fps ÷ 60** (verified, `reports/BLOCKER-T22a-2026-11-20.md`
  sections 1-3). A fixed-step loop keeps the speed but breaks the picture: the update stage records GPU commands
  (`reports/BLOCKER-T22b-2026-11-23.md` section 3). The user chose "B now, then C": B (a true cap and the time log) is
  committed. **This task is C: make 60 hold, so the game runs at its own speed with its own picture.**
- **Step 1 is done** (session 1, 2026-11-23, `reports/BLOCKER-T22c-2026-11-23.md` sections 1-2, verified there):
  - **the baseline** (`c60-base1`-`3`, this branch, T22's PGO build): 54.1-54.4 fps, 1% low 43.0-44.2, p95
    20.80-21.18 ms, p99 22.62-23.24 ms, speed 0.848-0.859 (slowest window), all three at the middle level (1,276-1,359
    ub), 0 skipped frames, 0 device lost;
  - **the floor** (the gear menu held open, `gear_menu.txt` without its B): 59.9 fps, speed 0.992-1.005, CPU and GPU
    work under 12 ms, and still **p95 20.5-21.0 ms**, headless or windowed, mailbox or FIFO. Presents land on a steady
    60 Hz grid with about ±2 ms of jitter (lag-1 −0.29 to −0.47, pair sums around 33.4 ms; the jitter is **inferred**
    to be the work between the pacing point and the present). It is not the host's pacing (`HOS_NO_PACING=1`: p95
    20.5 ms) and not the swapchain;
  - so **"p95 under 16.7 ms" cannot be met even when 60 is held.** The planning session replaced it with the held-60
    check below (option 1 of the blocker report). p95 stays in every report as a number, not as the criterion.
- **Lead 1 was measured early** (blocker report, "Lead 1 early"): Longshot's `316f9319` (`collect_in` 256 marks a
  step) cut the collection by 42% in an interleaved A/B (0.151 to 0.088 ms a submit, about 0.32 ms a frame) and gave
  no frame gain (median 54.4 against 54.1 fps, p95 20.87 against 20.95 ms; the spread of identical runs is about
  ±0.5 fps, ±0.2 ms p95, **inferred**). It was **reverted** under step 4's rule; the patch is outside git
  (`work/t22c/collect_wide_316f9319.patch`) and T22d's merge brings the change back. By its own timer the whole
  collection is 0.6-0.75 ms a frame, against T22's 14.3% of the Presentation Thread's self time in `collect_in`. Why
  the two disagree is **unknown** (step 2).
- **Upstream moved.** GitHub `NotRexed/Hookshot` is gone; its continuation is Longshot, 1,251 commits ahead of our
  merge base, with fixes for several of this task's leads and a rewritten replay (blocker report, section 4 and
  "Longshot, looked at"). **T22d merges it before steps 2-7**, so the leads are measured on the code upstream now has,
  not written twice.
- **Where the time went** (T22, verified, `reports/T22-performance.md` section 2, on the pre-sync code; step 2 re-measures
  it after T22d):
  - the main thread is blocked in 79.1% of instants; in those, 41.9% of running game code is `f_831d7f20`, the
    Presentation Thread's frame, whose callees reach `nvnQueueSubmitCommands`;
  - 95.8% of the Presentation Thread's running samples are inside `n_nvnQueueSubmitCommands`; it uses 83-86% of a core;
  - a frame's submit is about 16 ms of CPU (draws 11.9 ms, descriptors 5.75 ms, command recording 4.0 ms, overlapping);
  - **the GPU takes 11.8 ms a frame**, so it is not the limit at 60 yet (**inferred**: 4.9 ms to spare).
- **The level problem.** Identical builds and switches settle at 874-2,181 uniform-buffer updates a frame (the
  `vk: … ub updates` line), and fps follows it: the low level runs 3-6 fps faster (T22 section 1). **It shows in the
  gear menu too**, a still scene: the same build, input and save gave 401 draws and 1,198 ub in `c60-floor2`, 518 draws
  and 2,017 ub in `c60-floor3` (579 overlays against 345) (verified, blocker report section 3). "ub updates" counts the
  game's own `nvnCommandBufferUpdateUniformBuffer` commands (T22b section 3), so the level is in what the game records
  (**inferred**). Why a run settles where it does is **unknown**.
- **Pixel diffs on the route do not work as a picture check:** two runs with the same settings differ in a median of
  50.6% of pixels at the same present, because the route reaches each place at a slightly different present (verified,
  blocker report, "Lead 1 early", `work/t22c/shotdiff.py`). Pictures are compared in a still scene (the gear menu) or
  by eye at matched places.
- **What the Deck offers** (verified, `vulkaninfo`, blocker report sections 2-3): `VK_KHR_push_descriptor` (rev 2),
  `VK_EXT_descriptor_buffer` (rev 1), `VK_EXT_present_timing`, `VK_KHR_present_id`, `VK_KHR_present_wait`.

## The held-60 check (Gate 2's measure)
Decided 2026-11-23 from the blocker report's option 1, with the bars set from session 1's runs. A run **holds 60**
when, from 90 s:
1. **every complete 10 s window of `RX_VK_FRAME_LOG` has 590 frames or more** (59.0 fps; windows by the log's `time_s`,
   the last partial window left out);
2. **every `HOS_RAIDERS_TIME_LOG` window from the 20th is at 0.98 of wall time or more** (the same bar as 1: 59.0 ÷ 60 =
   0.983; the game within 2% of its own speed);
3. **p99 of frame times is under 25 ms** (at most 1% of frames late by more than the floor's own jitter).

Gate 2's "held" is the check passed in each of three runs of the T17 route. Reported beside it, not judged: mean fps,
1% low, p50, p95, p99, the share over 16.7 and 33.4 ms, the ub level.
- **The bars, measured** (verified at planning time: the acceptance's own lines below, run on session 1's
  `work/runs/c60-*`):

  | Runs | Slowest 10 s window | Slowest time-log window | p99 | Check |
  |---|---|---|---|---|
  | the floor: `c60-floor2`, `-floor3`, `-win-mbox`, `-win-fifo` | 594-598 frames | 0.992-0.997 | 22.35-22.65 ms | passes |
  | the baseline: `c60-base1`-`3` | 513-523 frames | 0.848-0.859 | 22.62-23.24 ms | fails lines 1-2 |

  The report's proposal (59.5 fps, 0.99) was too tight: `c60-win-fifo`, a held 60, has a 594-frame window, and the
  floor's slowest time-log window is 0.992. Lines 1-2 are what separate the two; line 3 catches single late frames that
  a window's count hides.
- **Why this check:** it measures what "held" means for Raiders (every window at 60, the game at its own speed) with the
  logs that exist, headless.
- **Not chosen:** a display-time frame log (option 2) needs new code in `gpu/vk/vk_main.cpp`, and whether the extensions
  work on the game's surface and under gamescope is **unknown**; it stays an open item. Pacing each present to its slot
  (option 3) adds up to about 4 ms of latency for nothing a display would show (**inferred**), and the frame log would
  then measure the host's own sleep.
- **The work target does not change:** the route runs at 54.1-54.4 fps, so the frame's work still has to fit in 16.7 ms.

## Read first
- `CLAUDE.md`; `docs/plans/reports/BLOCKER-T22c-2026-11-23.md` (all of it); `docs/plans/reports/T22d-longshot-sync.md`
  (the names, tools and baseline after the sync); `docs/plans/reports/T22-performance.md` sections 2 and 7;
  `docs/plans/reports/BLOCKER-T22b-2026-11-23.md` sections 3-5.
- The developer docs and profiling tools **as T22d leaves them**: Longshot replaced `docs/development.md` with
  `gpu/vk/switches.def` and `docs/dev/`, and `scripts/crit.py`, `vkprof.py`, `prof.py`, `hotlist.py`, `framelog.py`
  with `scripts/perf.py` (`threads`, `renderer`, `stacks`, `hotlist`) and `scripts/flash.py` (`068fb8eb`); our
  `--regions` check is `scripts/raiders_framelog.py`. T22d's report names the equivalent of each command below.
- The replay's threads, costs and descriptor writers on the synced code (Longshot's render thread, `a3565ac5`;
  `fbd42024`, `99e95fd5`); `host/rx_backend.c` `collect_in` (with `316f9319` and, if merged, `8859673e`).
- `host/raiders_time.c` and `host/nn_vi.c` `fps_cap`, `frame_period` (T22b's cap and time log).
- `work/t22c/` on the Mac (`stats.py`, `bins.py`, `seq.py`, `shotdiff.py`): session 1's measuring scripts.

## Scope
1. **The held-60 check** on the synced build (step 1's floor and baseline are done; T22d re-baselines the route).
2. **The level problem:** why runs settle at different levels, whether the levels draw the same picture, and, if a
   cause is found, a fix that settles every run at the cheaper level with the same picture.
3. **The replay's CPU cost on the Presentation Thread**, on the synced code: descriptors, the driver's share, the render
   thread, `collect_in` only if step 2 shows it is still large. One lead at a time, measured, kept or reverted.
4. **The goal: the held-60 check passed on the T17 route**, uncapped, in each of three runs, with the game's picture.
5. **The rest of T22b's steps 6-8:** gamescope's settings for T24, fps at 15 W and 10 W, and the Gate 2 verdict against
   M7's frame-rate clause.

## Non-goals
- Changing Raiders' step, or a fixed-step loop (T22b's option A, parked: `work/t22b/t22b_fixed_step.patch`).
- Lowering the picture: resolution, LOD, skipped programs, skipped draws (`RX_VK_SKIP_CODE`, `RX_VK_PIPE_SKIP`), shadow
  or post-processing cuts. Accuracy first: a change that alters the picture is not kept.
- Frame generation, interpolation, or a cap below 60 as a default (`HOS_FPS_CAP` stays a switch).
- Pacing presents to their slots, or a display-time frame log (open items).
- GPU optimisation, unless step 2's profile shows the GPU is the limit once the CPU work fits (then a blocker report).
- Rewriting the replay or the lifter. The upstream merge itself (T22d). Committing the performance files (they stay in
  `~/raiders/work`).

## Sessions and stop rule
- **Session 1 (done, 2026-11-23):** step 1 (baseline, floor) and lead 1 early (`316f9319`, reverted). It ended in the
  blocker report; the criterion is now the held-60 check.
- **Then T22d** (its own task): the Longshot sync, with a new route baseline on the synced build.
- **Session 2:** steps 2-3 on the synced build. **Sessions 3-5:** one lead each from step 4, in the order given,
  skipping a lead that step 2 shows is no longer large. **Last session:** steps 5-7.
- Each session ends with a commit and a dated section appended to the report (what was tried, the runs, kept or
  reverted), so the next session starts from the report alone.
- **Stop:** when the held-60 check passes, go to step 5. If after the leads (or three sessions of step 4) it still fails,
  stop step 4: write the best result, what each lead gave, and the remaining options in the report, then do steps 6-7
  with the verdict "60 not held". That is a result, not a blocker. A blocker report (handoff guide §5) is for a check that
  the floor fails, or a lead that needs work outside "Files to touch".

## Steps
1. **Baseline and the pacing floor — done** (session 1; blocker report sections 1-2). T22d confirms the held-60 check on
   those runs and takes the new route baseline (`sync-base1`-`3`) on the synced build. Step 4 compares against T22d's
   baseline, not session 1's.
2. **Where the time goes now (Deck, synced build).** One profiled run (`HOS_PROFILE=10`, `HOS_SAMPLE_ALL`,
   `RX_VK_PASS_TIMING=1`), as T22 step 1, read with `scripts/perf.py threads` and `scripts/perf.py renderer` (once
   `crit.py` and `vkprof.py`; T22d's report). Note its ub level and compare the shares with T22's section 2.
   - **First, `collect_in`'s two figures.** T22's profile gave it 14.3% of the thread's self time; its own timer gives
     0.6-0.75 ms a frame (4-5%). Check how the sampler names an address with no symbol of its own (the nearest symbol
     before it), list what lies between `collect_in` and the next symbol, and give the share each measure gives on this
     build. Only if `collect_in` is still over 5% of a frame by its timer does it get a lead (Longshot's `8859673e`,
     vector loads, if T22d did not take it: at most about 0.5 ms a frame, **inferred**).
   - **The driver's 21%:** find whether the Deck has Mesa's debug symbols (or `perf` can name RADV's functions). If it
     does, list the driver's top entry points by self time. If not, record that as **unknown** and use the call counts
     instead (draws, barriers, submits, descriptor writes a frame).
3. **The level problem (research, at most one session's half). Start in the gear menu**, a still scene where both levels
   appear with the same build, input and save.
   - **On the Mac first, no build:** compare `c60-floor2` (1,198 ub) and `c60-floor3` (2,017 ub) screenshots at the same
     presents (`shots/`, every 600 and 1,200 presents; the menu is still, so a pixel diff works there, unlike the
     route). **Do the two levels draw the same picture?** If the high level draws more (or the low one less), that is a
     correctness finding: record it and stop treating the level as noise.
   - Then on the synced build: gear-menu runs until both levels have appeared (the `ub updates (… overlays)` line from
     the first window), with draws, dispatches, passes and overlays per 120-present line, and shots every 300 presents.
   - Find what decides the level: when in the run it settles (the first window it appears), whether it follows boot
     timing, the first load, the save, or a game state. Candidates (**inferred**, to be tested, not assumed): a game
     choice made from a measured frame time (`calcFps`, `f_811e1280`); a per-run phase of the update/draw pairing T22b
     found; the replay's overlay or mirror counts (579 against 345 overlays in the menu).
   - If a cause is found and a fix keeps the picture, make every run settle at the cheaper level. Otherwise record what
     was ruled out, and from here on compare runs only at matched levels (within 15% ub) or over three runs each.
4. **The leads, one at a time, on the synced build.** For each: the change, then **interleaved A/B runs of the route**
   (off, on, off, on; one build with a switch where the change allows it), at matched levels, against T22d's baseline.
   **Keep a change if its own cost falls (its timer or the profile's share), the mean fps over the pairs does not fall
   by more than the spread of identical runs (about 0.5 fps), the picture is the same, no draw is skipped, and no device
   is lost.** Lead 1 showed that one lead's gain can sit inside the run-to-run spread, so the frame's gain is judged on
   the leads together at step 5. A kept change with no frame gain of its own is not a T25 candidate until that combined
   gain is measured (Longshot takes a performance change only with a measured gain). Revert the rest, and report every
   one.
   1. **Descriptors** (`build_descriptors`, `bind_descriptors`, `texture_view_of`, as the synced code has them; Longshot's
      `fbd42024` and `99e95fd5` arrive with T22d). Ideas (**inferred**): reuse sets whose bindings did not change from
      the last draw or frame; `VK_KHR_push_descriptor` or `VK_EXT_descriptor_buffer` (both on the Deck, verified).
   2. **The driver's share**, from step 2's breakdown: fewer calls into it (state already bound, merged barriers, fewer
      submits).
   3. **The render thread** (Longshot's replacement for `RX_VK_ASYNC=1`, `82886e89`, `a3565ac5`; the old hang's code is
      gone, so it is not chased). Longshot keeps its Auto off on the Deck ("the buffer pools have no mirrors") and
      measured it "the same or worse" there for Ocarina. Raiders is limited by the replay on the presenting thread, so it
      may differ (**inferred**). Force it on, check the picture, measure. If it needs the pools' mirrors, say what that
      costs in memory against T20's budget before trying it.
   4. **`collect_in`**, only if step 2 says so (see step 2).
   - **`HOS_VCORES=0`**: two more runs at matched levels alongside the baseline, in session 2 or 3 (Longshot's
     `1d8e73ac`, zstd's virtual core, arrives with T22d and may change it). Keep it on the same rule, in
     `games/raiders/deck_env.txt`.
5. **The acceptance runs (Deck).** The final build, the T17 route three times (`c60-final1`-`3`) with the held-60 check,
   and one level (as T17c's `flick1`: the user's session or a scripted run, with the same switches). Then T17c's picture
   checks on the final build (the `ui3` route and the region check, as T22d ported it), so a speed change has not brought
   the flicker back.
6. **Gamescope and power (the user at the Deck).**
   - Gaming Mode at 60 Hz, gamescope's frame limit off and at 60: does either change the held-60 check or the
     distribution? Prepare the exact steps; the user sets them. Record the settings for T24's launch, and whether
     `HOS_FPS_CAP` has any use left (Desktop Mode or battery, at cap ÷ 60 speed).
   - The route at 15 W and 10 W TDP (the user sets the TDP): fps, the check's three lines and the speed at each. With
     Longshot's `RX_VK_GPU_CLOCK` (the GPU held at peak), whether its default helps or hurts at each TDP, since CPU and
     GPU share the power limit (**inferred**; T22d measures it at the default TDP).
7. **Gate 2.** The verdict against M7's frame-rate clause (`05-roadmap.md`): "60 held on the T17 route" (the held-60 check
   in each of three runs; and in the level, if it is), or "not held: N fps, so the game runs at N ÷ 60 speed", with the
   speed measured, what was tried, and the options.

## Files to touch
Paths as T22d leaves them.
- `host/rx_backend.c` (`collect_in`), marked `(raiders)`; a generic fix goes on T25's list.
- `gpu/vk/vk_draw.cpp`, `gpu/vk/vk_replay.cpp`, `gpu/vk/vk_memory.cpp` and the render thread's files, marked
  `(raiders)`. A change to `MkwVkHost`/`MkwVkRenderer` in `gpu/vk/vk_api.h` bumps `MKWVK_API_VERSION`.
- Raiders-only research or hooks: new `host/raiders_*.c`, gated on the build id.
- `games/raiders/deck_env.txt`: a switch kept by step 4's rule, with the runs that measured it.
- Tests: a test for every changed function that a test cuts by text (run the whole suite: reshaping a function can break
  a cut), and a new test for any new module or switch. A new switch is documented where Longshot documents switches
  (`gpu/vk/switches.def` or as T22d decided).
- `docs/plans/reports/T22c-sixty-fps.md`, or `BLOCKER-T22c-<date>.md` at a stop point.

## Acceptance criteria
Commands as on the pre-sync tree; T22d's report gives the names after the sync (the log becomes `longshot_log.txt` if
the rename is taken, the region check moves into `scripts/dev.py`), and T22d edits these lines.
```bash
# game-free (against mac-test-baseline.md's failures, as T22d re-baselined them)
.venv/bin/python -I -B tests/run_all.py
# the build, with T22's switches
scripts/deck/build.sh A64_HOT_FUNCS=/home/deck/raiders/work/hot_funcs.txt A64_HOT_CHUNK=1 RX_PGO=/home/deck/raiders/work/raiders_pieces.prof
# the goal: the T17 route, uncapped, the Deck profile, three runs (c60-final1, c60-final2, c60-final3)
for r in c60-final1 c60-final2 c60-final3; do
  scripts/deck/run.sh $r 330 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 RX_VK_CAPTURE_THREADS=4 HOS_RAIDERS_TIME_LOG=1 RX_VK_FRAME_LOG=frames.csv HOS_THREAD_TIMES=10 && scripts/deck/fetch.sh $r
done
# the held-60 check, line 1: the slowest complete 10 s window from 90 s
for r in c60-final1 c60-final2 c60-final3; do
  awk -F, -v r=$r 'NR>1 && $2>=90 {w=int(($2-90)/10); n[w]++; if(w>m)m=w} END{lo=1e9; for(i=0;i<m;i++) if(n[i]+0<lo){lo=n[i]+0; at=90+10*i} printf "%s: slowest 10 s window %d frames (%.1f fps) at %d s, of %d windows\n", r, lo, lo/10, at, m}' work/runs/$r/frames.csv
done
#   590 frames or more in each run
# line 2: the slowest time-log window from the 20th (about 100 s on)
for r in c60-final1 c60-final2 c60-final3; do grep -o '[0-9.]* of wall time' work/runs/$r/longshot_log.txt | tail -n +20 | sort -n | head -1; done
#   0.98 of wall time or more in each run
# line 3, and the numbers reported beside it
for r in c60-final1 c60-final2 c60-final3; do
  awk -F, 'NR>1 && $2>=90 {print $3}' work/runs/$r/frames.csv | sort -n | awk -v r=$r '{a[NR]=$1; s+=$1; if($1>16.7)o++; if($1>33.4)t++} END{printf "%s: %d frames from 90 s, %.1f fps, p50 %.2f, p95 %.2f, p99 %.2f ms, %.1f%% over 16.7 ms, %.2f%% over 33.4 ms\n", r, NR, 1000*NR/s, a[int(NR*0.50)], a[int(NR*0.95)], a[int(NR*0.99)], 100*o/NR, 100*t/NR}'
done
#   p99 under 25 ms in each run (p95 is reported, not judged: a held 60 gives 20.5-21.0 ms)
for r in c60-final1 c60-final2 c60-final3; do grep -o '[0-9]* ub updates' work/runs/$r/longshot_log.txt | tail -n +10 | sort -n | awk '{a[NR]=$1} END{print a[int(NR/2)+1], "ub a frame (median)"}'; done
#   reported for each run, with whether it is the low or the high level
grep -c "skips a frame by vk_draw.cpp line" work/runs/c60-final*/longshot_log.txt   # 0 each
grep -ci "device lost" work/runs/c60-final*/longshot_log.txt                       # 0 each
# the picture: T17c's route and check on the final build
scripts/deck/run.sh ui3c 330 --window --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 HOS_WINDOW_SIZE=1280x720 RX_VK_FRAMELOG=framelog && scripts/deck/fetch.sh ui3c
.venv/bin/python -I scripts/raiders_framelog.py work/runs/ui3c/framelog --regions 60
#   T17c's UI criteria hold: HUD bottom left at most twice the higher control region; no 36+ block event at the water warning or the wipe
```
- **Screenshots:** in the gear menu (still, so comparable by pixels) and by eye at matched places on the route, the final
  build's pictures match T22d's baseline at a matched level: the same world, shadows, lighting and UI.
- **User check:** in Gaming Mode on the final build, the hub and a level look and play at normal speed, with the game's own
  picture (shadows, ink, UI), sound in step, and no new flicker.
- **If the stop rule ends step 4 short of the goal**, the check's lines are reported as measured and Gate 2 is recorded as
  "not held". The criterion is not weakened.

## Open items
- **A display-time frame log** (blocker report option 2): each frame's display time with `VK_KHR_present_wait`/
  `present_id` or `VK_EXT_present_timing`, all listed by the Deck's RADV. It would show what a display sees of the ±2 ms
  jitter. Not part of Gate 2. **Trigger:** the user check in Gaming Mode reports uneven motion at a held 60, or T24 needs
  it for gamescope's settings; then it is a task of its own (`gpu/vk/vk_main.cpp`, a switch and a test), not a step here.
- **The paced-30 scatter** (T22b `cap30-off`, `HOS_FPS_CAP=30`): median 33.30 ms, p5-p95 30.35-36.36 ms, 44.9% of frames
  over 33.4 ms. Session 1's finding (presents on a grid with jitter from the work after the pacing point) is the likely
  explanation (**inferred**, not measured at 30). It matters for `HOS_FPS_CAP`'s users (Desktop Mode, battery) and T24;
  a capped run is judged the same way, with the window line at cap × 10 × 0.983 frames.
- **T22b's option A** (the calc/draw pairing inside the stages, for real time below 60) stays parked. It comes back only
  by the user's decision at Gate 2.

## Report
`docs/plans/reports/T22c-sixty-fps.md`:
- session 1's baseline and floor (from the blocker report, by reference);
- the level problem: what was compared, whether the levels draw the same picture, the cause or what was ruled out;
- the profile on the synced build, against T22's, with `collect_in`'s two figures reconciled and the driver's breakdown if
  symbols were found;
- each lead: the change, its A/B runs (mean, 1% low, p50, p95, p99, ub level, its own timer), kept or reverted, and why;
- the acceptance output (the check's three lines and the reported numbers), with each run's level and speed;
- gamescope's settings for T24; fps, the check and speed at 15 W and 10 W;
- the Gate 2 statement;
- the generic fixes for T25 (Longshot's tracker).

## Change log
- 2026-11-23: first version, from T22b's blocker (`reports/BLOCKER-T22b-2026-11-23.md`, option C, the user's choice "B
  now, then C") and T22's leads (`reports/T22-performance.md` section 7). T22b's steps 6-8 (gamescope, power, Gate 2)
  move here.
- 2026-11-23 (`reports/BLOCKER-T22c-2026-11-23.md`): step 1 found a held 60 already at p95 20.5-21.0 ms (presents on a
  60 Hz grid with ±2 ms jitter), so "p95 under 16.7 ms" is replaced by **the held-60 check** (every 10 s window at 59.0
  fps or more, every time-log window at 0.98 or more, p99 under 25 ms: the report's option 1, its bars of 59.5 fps and
  0.99 loosened because a held-60 floor run has a 594-frame window and the floor clears 0.99 by only 0.002); options 2
  and 3 are not taken (option 2 is an open item). Steps 2-7 now follow **T22d** (the Longshot sync), because the leads
  sit in code Longshot rewrote. Lead 1 (`collect_in`) was measured early and reverted; it comes back with the sync and
  gets more work only if step 2 reconciles its profile share with its timer and finds it large. The old `RX_VK_ASYNC=1`
  lead becomes Longshot's render thread. Step 3 starts in the gear menu. Step 4's keep rule judges a lead by its own cost and
  the frame not getting worse, in interleaved A/B pairs, because one lead's gain can sit inside the run-to-run spread;
  the combined gain is judged at step 5. `host/nn_vi.c` leaves "Files to touch" (the pacing is not the cause).
