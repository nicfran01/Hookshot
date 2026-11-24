# T22b · Raiders' fixed-step loop: the update once per 60th of wall time, then the frame cap

**Milestone:** M7 · **Depends on:** T22a's findings (`reports/BLOCKER-T22a-2026-11-20.md`, option A) · **Machine:** Mac
(the lifted C, the patch, tests) driving the Deck; the user at the Deck for the play check, Gaming Mode and the TDP

## Context
- **Raiders steps a fixed 1/60 s each frame** (verified, T22a's blocker, sections 1-3):
  - the same per-frame clock reads at 55 and 15 fps, with no catch-up loop;
  - the module system's update gets `[1/60, 1.0]` every frame;
  - writing `[2/60, 2.0]` doubles the module clock but not the player's walk.
- **So below 60 the game slows down** (verified): game speed is fps ÷ 60. That is 0.70-0.98× at 42-58 fps and
  0.39-0.44× at 23-26 fps.
- **The only way to keep wall-clock speed is to run the game's update more than once for some presents** (T22a's
  mechanism c). This task is a time-boxed spike of that. If it works, it then does what was left of T22a: the cap,
  power and Gate 2.
- **sead's framework frame is `f_831d7600`** (verified; slot `+0xe0` of the vtable at `0x84bf6640`).
  - It calls four virtual stages on the framework (`x19`), each through `A64_ICALL`:

    | Return address | Slot | Function |
    |---|---|---|
    | `0x831d7770` | `+0xf0` | `f_831d7e20` |
    | `0x831d7780` | `+0x70` | `f_831d9460` |
    | `0x831d7790` | `+0x120` | `f_831d7850` |
    | `0x831d77a0` | `+0xe8` | `f_831d7ac0` |

  - Then it reads the clock (`0x831d77a4`, `0x831d77c4`), stores the frame's ticks in `+240`, and calls the vsync
    wait (`+0x110`, `f_831d8460`).
- **The `+0xf0` stage contains the update** (verified, `probebt`): the module-system updates are reached from
  `0x831d7ea0` in `f_831d7e20`, through sead's task tree (`0x831daa6c`, `0x831daa88`). Whether `+0xf0` is *only* the
  update, and what the other three stages do, is **unknown**.
- **Other facts:**
  - `f_831d7850` (`+0x120`) is on T22's critical path.
  - `f_831d7f20` is the Presentation Thread's own frame function. It is not called from `f_831d7600`.
- **The vsync wait** (`f_831d8460`) waits on the display's vsync event until `interval × 0.99 / 60 s` has passed since
  `+248`. It counts nothing.
- **The game manager is `[0x84e344e0]`.** Its `+880` is a state: the module clock does not advance while it is 2
  (**inferred**: paused or loading).
- **No runtime cap below 60 exists** (verified): `HOS_FPS_MAX` takes 61-240 (`host/nn_vi.c` `fps_max`). And
  `HOS_FRAME_SLEEP_MS` adds to the frame time, so `=33` gives about 20 fps, not 30 (T22a, `tick40`, `probe30`). A
  true cap is needed to test this task.
- **T22a's probe** is in `work/t22a/raiders_time_probe.c` and `work/t22a/raiders_time_probe.patch` (outside git). It
  captures the framework at `0x831d77a4` and the module system at `0x83dcb3c8`, from `GetSystemTick`. It logs the
  module clock against wall time every 300 presents (`HOS_RAIDERS_TIME_LOG=1`). That log is this task's speed meter.
- **T17's 3 s walk is too long at full frame rate** (inferred, T22a): the player reaches the dock's railing. Use the
  1 s walk, `100:LUP/1000`.

## Read first
- `CLAUDE.md`; `docs/plans/reports/BLOCKER-T22a-2026-11-20.md` (all of it); `docs/plans/tasks/T22a-raiders-realtime-step.md`
  (steps 4-7, now this task's); `docs/plans/reports/T22-performance.md` sections 2 and 6 (CPU a frame, the distribution).
- `work/t22a/raiders_time_probe.c` and its patch.
- In `work/sa/gen` (read on the Mac, never committed): `f_831d7600`, the four stage functions above, `f_831d8460`,
  `f_831d7e20` down to the task tree, and `f_83dcaac0`.
- `nx2/oot_patches.py` `STEP_SITES` / `patch_frame_seconds` / `apply`: how a lift patch edits the generated C by text,
  checks it applied once, and is tested. `games/raiders/patches.py` (`edit_c`, empty now) is where Raiders' goes.
- `host/nn_vi.c`: `realtime_step` (the carry and clamps of Ocarina's step), `fps_max`, `hos_vi_native_acquire`,
  `hos_vi_native_presented`, `next_frame_at`.
- `nx2/split_hot.py` and T22's hot list: whether `f_831d7600` is in `code_hot.c` on the Deck. The patch must find it
  in either place.
- `docs/design.md` §4 (game hooks gated on the build id, never by address coincidence).

## Scope
1. **The stages.** What each of the four stages does, and whether the update (`+0xf0`) can run twice before one draw
   with nothing else changed. Use addresses and evidence; an unknown is a research step.
2. **The loop.** For each frame, run the update stage `n` times, where `n` is the 60ths of wall time since the last
   update (with the remainder carried), clamped to 1-4. Run the other stages once. Gate it on Raiders' build id.
3. **A true frame cap.** `HOS_FPS_CAP=<30..59>` for the runtime's pacing, so the loop can be tested at 30, 40 and 45.
4. **The checks:**
   - speed (the module clock and the 1 s walk);
   - side effects (physics, ink, timers, audio, input, a cutscene);
   - CPU cost.
5. **If it works:** the cap from T22's distribution, gamescope's settings, fps at 15 W and 10 W, and the Gate 2
   verdict (T22a's steps 5-7).
6. **If it does not:** a blocker report with what broke and why, and Gate 2 recorded as "30 held at fps ÷ 60 speed".

## Non-goals
- Performance work on the replay (T22's leads: a separate task).
- Changing the step size: the game keeps its own 1/60. No interpolation of draws between updates.
- Ocarina's step (`realtime_step`), beyond not breaking it.
- Above 60: a cap past 60 stays Ocarina's mechanism. For Raiders, `n` is at least 1, and the game's own vsync wait
  holds 60.

## Steps
1. **The stages (research, Mac).**
   - Read the four stage functions and what they call. Name each one: update, draw recording, GPU sync, present,
     other. Record addresses and fields only.
   - Answer these questions:
     - Does `+0xf0` read input? Does it advance anything a draw stage reads once per frame, such as double-buffered
       draw lists or a frame index that `+0x120` swaps?
     - Do the module-system workers synchronise on a per-frame barrier that a second update would cross early?
     - Does the game manager's state 2 (`+880`) mean a loading screen, where extra updates are harmless but useless?
   - **Stop point:** if the update and the draw cannot be separated at the stage level (for example, `+0xf0` also
     records the frame's GPU commands), stop. Write a blocker report with what joins them. Do not patch deeper
     inside the stages in this task.
2. **The experiment (one switch, no maths).**
   - Patch `f_831d7600`'s `+0xf0` call (the `A64_ICALL` whose return address is `0x831d7770`) in
     `games/raiders/patches.py` `edit_c`. Ask a host function how many times to make the call: `raiders_step_updates()`
     in `host/raiders_time.c`.
   - Use the same text-edit style as `nx2/oot_patches.py`:
     - the exact site text;
     - a check that it matched once;
     - `required` behaviour when the build is Raiders';
     - the hot-list file as well as `code_*.c`.
   - Start with a switch, `HOS_RAIDERS_UPDATES=2`, that calls it exactly twice every frame at full speed. Expected:
     - the module clock runs at 2× wall time;
     - the 1 s walk goes about twice as far;
     - nothing crashes, hangs or flickers.
   - Run the T17 hub route for 150 s with screenshots, and compare against a run without the switch. Look for:
     - doubled or missing draws;
     - UI timers;
     - ink;
     - `device lost` in the log.
   - **Stop point:** a crash, a hang, a GPU reset, or a broken picture that a stage choice cannot fix. Write a blocker
     report.
3. **The loop.**
   - Replace the switch with the real count, made in `host/raiders_time.c`:
     - `n = floor(carry + elapsed × 60)`, with the remainder carried, clamped to 1-4;
     - the carry reset after a frame over 250 ms (a load), as `realtime_step` does;
     - on by default for Raiders' build; `HOS_RAIDERS_FIXED_STEP=0` turns it off.
   - Measure `elapsed` with the host's clock at the patched site, not from the framework's `+240` (that is the last
     frame's).
   - Keep T22a's probe log (`HOS_RAIDERS_TIME_LOG=1`) and add the updates per present to it. Drop the research-only
     `HOS_RAIDERS_STEP_TEST`.
   - `tests/test_raiders_time.py` checks two things:
     - the arithmetic: 60, 45, 40, 30 and 20 fps sequences give 1, 1.33, 1.5, 2 and 3 updates on average, with no
       drift over 10,000 frames, the clamp, and the reset;
     - the gate: the build-id string equals `games/raiders/game.py`'s pinned build.
4. **`HOS_FPS_CAP`.**
   - In `host/nn_vi.c`: pace the native window's acquire and present to `1/cap` (30-59). Leave the vsync thread at
     60, because the game's own wait looks for 60ths. Only Raiders gets a default; Ocarina is unchanged.
   - It needs a test, in `tests/test_raiders_time.py` or its own, cut from the source as the other `nn_vi.c` tests do.
5. **The checks.**
   - **Speed:**
     - the module clock against wall time must be 0.95-1.05 in every gameplay window, uncapped and at caps 30, 40
       and 45;
     - the 1 s walk's landmark at the walk's end must be within 10% between uncapped and the 30 cap.
   - **Stopwatch:** three animations and one cutscene, against the uncapped run.
   - **CPU:** `HOS_THREAD_TIMES=10` at a 30 cap, against T22's 7.1-7.4 ms (main) and 31-33 ms (workers) a frame. Does
     the 30 cap still hold for 95% of frames once each present carries two updates?
   - **Side effects (the user):** at 30 and 40, in a level and the hub. Look at physics, ink spread, timers, sound
     against the picture, and input (a press shorter than a frame is not lost).
6. **The cap.**
   - From the step-5 distribution, choose the highest of 60, 45, 40 or 30 that holds 95% of frames.
   - Gamescope's per-game frame limit (refresh 40 Hz for a 40 cap) is the user's setting. Prepare the exact steps.
   - Record the settings for T24's launch, and whether `HOS_FPS_CAP` is also needed (Desktop Mode).
7. **Power.** fps and the frame-time distribution at 15 W and 10 W TDP (the user sets the TDP), on the acceptance
   route with the cap.
8. **Gate 2.** The verdict against M7's frame-rate clause at normal game speed, or "not met", with what was tried.

## Files to touch
- **New `host/raiders_time.c`** (from T22a's probe):
  - the framework and module capture;
  - `raiders_step_updates()`;
  - the time log;
  - gated on Raiders' build id.
- **`host/hos_thread.c`:** one call into it from `GetSystemTick`, marked `(raiders)`.
- **`host/nn_vi.c`:** one call from the present path and `HOS_FPS_CAP`, marked `(raiders)`.
- **`games/raiders/patches.py`:** `edit_c`, the `+0xf0` loop. `supported()` says whether the build requires it.
- **`games/raiders/game.py`:** a `TIME_HOOKS` record (the return addresses and the patch site), and its line in
  `tests/test_game_config.py` `FIELDS`.
- **Tests:**
  - new `tests/test_raiders_time.py` (the arithmetic, the gate, the cap's pacing);
  - new `tests/test_raiders_patches.py` (the edit applies once to a fixture of the site, refuses a changed site, and
    is idempotent).
- **`docs/development.md`:** `HOS_RAIDERS_FIXED_STEP`, `HOS_RAIDERS_UPDATES`, `HOS_RAIDERS_TIME_LOG`, `HOS_FPS_CAP`.
- **`games/raiders/deck_env.txt`:** the cap, only if one is chosen in step 6.
- **`docs/plans/reports/T22b-fixed-step.md`**, or `BLOCKER-T22b-<date>.md` at a stop point.

## Acceptance criteria
```bash
# game-free
.venv/bin/python -I -B tests/run_all.py raiders_time raiders_patches game_config
# the build, with T22's switches
scripts/deck/build.sh A64_HOT_FUNCS=/home/deck/raiders/work/hot_funcs.txt A64_HOT_CHUNK=1 RX_PGO=/home/deck/raiders/work/raiders_pieces.prof
# speed: the 1 s walk, uncapped and at a 30 cap, same save
W='30:ZL+ZR/500,35:ZL+ZR/500,40:ZL+ZR/500,100:LUP/1000'
scripts/deck/run.sh fs-speed60 120 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$W" HOS_HANDHELD=1 RX_VK_CAPTURE_THREADS=4 HOS_RAIDERS_TIME_LOG=1 RX_VK_SHOT_EVERY=30 RX_VK_FRAME_LOG=frames.csv && scripts/deck/fetch.sh fs-speed60
scripts/deck/run.sh fs-speed30 120 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$W" HOS_HANDHELD=1 RX_VK_CAPTURE_THREADS=4 HOS_RAIDERS_TIME_LOG=1 RX_VK_SHOT_EVERY=30 RX_VK_FRAME_LOG=frames.csv HOS_FPS_CAP=30 && scripts/deck/fetch.sh fs-speed30
grep -o '([0-9.]* of wall time, [0-9.]* fps)' work/runs/fs-speed30/hookshot_log.txt | tail -10
#   every gameplay window 0.95-1.05 of wall time; the landmark at the walk's end within 10% between the two runs
# the cap, on the T17 route, with the loop on
scripts/deck/run.sh cap-final 330 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 RX_VK_CAPTURE_THREADS=4 RX_VK_FRAME_LOG=frames.csv HOS_THREAD_TIMES=10 <cap switches> && scripts/deck/fetch.sh cap-final
awk -F, -v cap=<cap ms> 'NR>1{n++; if($3>cap)o++} END{printf "%.1f%% of %d frames over %.1f ms\n", 100*o/n, n, cap}' work/runs/cap-final/frames.csv
#   <= 5% over the cap's frame time
grep -ci "device lost" work/runs/cap-final/hookshot_log.txt   # 0
```
- **User check:** at the chosen cap in Gaming Mode, game speed looks normal in the hub and a level (walking, ink,
  animations, a cutscene), sound stays in step, and quick presses register.
- **At a stop point**, the criteria above are replaced by the blocker report. They are not weakened.

## Report
`docs/plans/reports/T22b-fixed-step.md`:
- the four stages: addresses, what each does, and the evidence;
- the patch site and how the loop is gated;
- the speed checks before and after (module clock ÷ wall, the walk, the stopwatch);
- CPU a frame with two updates per present;
- the side effects seen;
- the cap and gamescope's settings;
- fps at 15 W and 10 W;
- the Gate 2 statement.

## Change log
- 2026-11-20: first version, from T22a's blocker (`reports/BLOCKER-T22a-2026-11-20.md`, option A). T22a's steps 3(c)
  and 4-7 move here.
- 2026-11-23: **ended at step 2's stop point** (`reports/BLOCKER-T22b-2026-11-23.md`). The loop kept the module clock at
  0.998-1.004 of wall time, but after any frame with two updates the game records about 53 uniform-buffer updates a frame
  instead of about 1,334, and the 3D world draws black for the rest of the run. The update stage records GPU commands,
  so update and draw cannot be separated at the stage level. By the user's choice (option B, "B now, then C"),
  **`22f152b`** commits what works: `HOS_FPS_CAP=<30-59>` (a true cap; a switch, not a Deck default, because it slows
  the game to cap ÷ 60) and `HOS_RAIDERS_TIME_LOG=1` (the module clock against wall time), with their tests. The loop is
  not in git; it stays in `work/t22b/t22b_fixed_step.patch` for option A (the calc/draw pairing inside the stages),
  which is parked. Steps 3-5 are not done. Steps 6-8 (gamescope's settings, 15 W and 10 W, the Gate 2 verdict) move to
  **T22c** (option C: hold 60 fps), against M7's revised frame-rate clause (`05-roadmap.md`). The acceptance criteria
  above are replaced by the blocker report, as written; they are not marked met.
