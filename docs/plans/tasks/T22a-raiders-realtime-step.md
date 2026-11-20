# T22a · Raiders' game speed below 60 fps: a real-time step, then the frame cap

**Milestone:** M7 · **Depends on:** T22 (the frame-time distribution after the hot list and PGO) · **Machine:** Mac
(analysis of the lifted code) driving the Deck; the user at the Deck for the speed check and the Gaming Mode settings

## Context
- **Raiders' game time follows frames** (verified in T17, `docs/plans/reports/M5-gameplay.md` step 4):
  - the same 3 s walk from the same save (`speed_a`/`speed_b`) went visibly less far at 10.9 fps than at 18.8 fps;
  - the game presents with interval 1 in every run (`vi: … (interval 1)`), so it asks for every refresh and takes one
    60th of game time a frame (inferred).
- **Hookshot's "Game speed = Real time" is Ocarina's** (verified, `BLOCKER-T22-2026-11-17.md` item 1):
  - `realtime_step` (`host/nn_vi.c`) returns unless `hos_gfx_module` is set;
  - that is set only at Ocarina's clock read `0x8348c770` (`host/hos_thread.c`, `GetSystemTick`). T22 gates it on the
    game id.
- **So any cap below 60 slows the game** (inferred): 30 fps about half speed, 40 two thirds, 45 three quarters.
  - 60 is not held on the Deck today: levels at 40-55 fps after the uniform-update fix (`level-lag-and-smear.md`).
- **The cap itself has no setting below 60** in the runtime (verified):
  - the Insert menu's "Game frame rate cap" (`gpu/vk/vk_menu.cpp` `tx_fps_cap`) offers 60, 90, 120, 144, 165 and 240;
  - `HOS_FPS_MAX` (`host/nn_vi.c` `fps_max`) takes 61-240.
  - A cap below 60 comes from gamescope's limiter, or from a new runtime switch (this task).
- **The engine is sead** (verified: thread names `sead::MainThread` in `HOS_THREAD_TIMES`, `M5-gameplay.md`). How sead
  advances game time in Raiders is **unknown**. It may be:
  - a fixed step a frame;
  - a step scaled by a frame-rate ratio (a "delta frame");
  - a count of vsyncs since the last frame.
- Step 6 of T22 (the cap, the pacing settings, fps at 15 W and 10 W, the Gate 2 verdict) moved here, because it needs
  this first.

## Read first
- `CLAUDE.md`; `docs/plans/reports/BLOCKER-T22-2026-11-17.md`; `docs/plans/reports/T22-performance.md` (the frame-time
  distribution after T22); `docs/plans/reports/M5-gameplay.md` step 4 (the speed check and its route).
- `host/nn_vi.c`:
  - `realtime_step` and its comments: how Ocarina's step was found and fed;
  - `fps_max`, `hos_vi_native_interval`, the present pacing (`next_frame_at`, `present_interval`);
  - `HOS_FRAME_SLEEP_MS`.
- `host/hos_thread.c` `GetSystemTick` (`HOS_TICK_LOG`: the callers of the clock by return address, every 5 s).
- `docs/design.md` §4 (the MKW frame-pacer hooks "gated on MKW's build id … never by address coincidence").
- `games/raiders/game.py` (where a Raiders address list belongs) and `nx2/game.py`.

## Scope
1. Find how Raiders advances game time each frame, with addresses and evidence. Research first: an unknown here is a
   research step, not an assumption.
2. A real-time step for Raiders, gated on its build id, that keeps game time at wall-clock speed from 60 down to 30
   fps, or a clear finding that one cannot be made safely, with the reason.
3. The frame cap that T22's distribution and the step allow (60, 45, 40 or 30), and the gamescope pacing settings for
   it.
4. The Gate 2 verdict (M7's frame-rate clause).

## Non-goals
- Performance work (T22). Frame generation. Raising the game's cap above 60.
- Changing Ocarina's step, beyond the game gate T22 adds.

## Steps
1. **The clock readers.**
   - Run the T17 route (`games/raiders/scripts/area1_loop.txt`, `--user-from ~/raiders/work/t17_user_seed`) with
     `HOS_TICK_LOG=1`, at normal speed and with `HOS_FRAME_SLEEP_MS=40`.
   - List the return addresses whose call count follows the frame count. These are the per-frame readers.
   - Also trace the vsync and present path once (`HOS_TRACE=1`, a short run): `nn::vi` vsync event waits,
     `nvnQueuePresentTexture` / window present, and the present interval the game sets.
2. **The frame loop.**
   - In the lifted C (`work/sa/gen`, read on the Mac, never committed), follow the per-frame readers to sead's frame
     loop.
   - Find what the game does with the time between frames: does it compute a delta, then clamp it or throw it away?
   - Find the fields that hold the frame rate, the vsync wait count or a delta-frame factor. Record their addresses and
     offsets only.
3. **The experiment.**
   - Choose one of three mechanisms, by what step 2 found:
     - **(a) a delta factor exists:** write it each present from the frame's real time, as Ocarina's
       `realtime_step` does, clamped to the game's own range;
     - **(b) the game counts vsyncs:** let its vsync count or event follow wall-clock 60ths while presents are slower;
     - **(c) only a fixed step exists:** run the game's update more than once per present (a fixed-step loop). This
       is a larger change. Record it as an option with its cost before trying it.
   - Check it with T17's speed check: the same 3 s walk at uncapped speed and at `HOS_FRAME_SLEEP_MS=` 17 / 25 / 33.
     The distance covered must match within 10%.
   - Also time three animations and one cutscene with a stopwatch against the uncapped run.
4. **Side effects.** Physics, ink spread, timers, audio sync and input at 30 and 40 fps: the T17 route, and the user
   playing a level.
5. **The cap.**
   - From T22's distribution, choose the highest of 60, 45, 40 or 30 that holds for 95% of frames.
   - Set it in gamescope: the per-game frame-rate limit, with refresh 40 Hz for a 40 cap.
   - If a runtime cap is needed (for Desktop Mode, or for pacing), add `HOS_FPS_CAP=<30..60>` in `host/nn_vi.c`,
     gated so that Ocarina keeps its behaviour, with a test.
   - Record the gamescope settings for T24's launch.
6. **Power.** fps and frame-time distribution at 15 W and at 10 W TDP, on the acceptance route with the cap.
7. **Gate 2.** The verdict against M7's frame-rate clause, or "not met", with what was tried and the options.

## Files to touch
- **New `host/raiders_time.c`** (the step, gated on Raiders' build id) and its addresses in `games/raiders/game.py`, if
  the step is made.
- **`host/nn_vi.c`:** only a call into the new file from the present path, and `HOS_FPS_CAP` if needed. Edits marked
  `(raiders)`.
- **A game-free test**, `tests/test_raiders_time.py`: the step's arithmetic and its gate, cut from the source as other
  tests do.
- **`docs/development.md`:** the new switches.
- **`docs/plans/reports/T22a-game-speed.md`.**

## Acceptance criteria
```bash
# speed: the same walk at three frame rates, same save
scripts/deck/run.sh speed60 150 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="<T17's speed walk>" && scripts/deck/fetch.sh speed60
scripts/deck/run.sh speed30 150 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="<T17's speed walk>" HOS_FRAME_SLEEP_MS=33 && scripts/deck/fetch.sh speed30
#   distance (screen size of the same landmark at the walk's end) within 10% between the two
# the cap, on the T17 route, with the step on
scripts/deck/run.sh cap-final 330 --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" RX_VK_FRAME_LOG=frames.csv <cap switches> && scripts/deck/fetch.sh cap-final
awk -F, -v cap=<cap ms> 'NR>1{n++; if($3>cap)o++} END{printf "%.1f%% of %d frames over %.1f ms\n", 100*o/n, n, cap}' work/runs/cap-final/frames.csv
#   <= 5% over the cap's frame time
.venv/bin/python -I -B tests/run_all.py raiders_time
```
- **User check:** at the chosen cap in Gaming Mode, game speed looks normal in the hub and a level (walking, ink,
  animations, a cutscene), and sound stays in step.

## Report
`docs/plans/reports/T22a-game-speed.md`:
- how Raiders keeps time: addresses, field offsets and the evidence;
- the mechanism chosen and why;
- the speed checks before and after;
- the side effects seen;
- the cap and gamescope's settings;
- fps at 15 W and 10 W;
- the Gate 2 statement.

## Change log
- 2026-11-17: first version, split from T22 step 6 (`reports/BLOCKER-T22-2026-11-17.md`, option A).
- 2026-11-20: ended at step 3 (`reports/BLOCKER-T22a-2026-11-20.md`): Raiders steps a fixed 1/60 s a frame. The
  fixed-step loop (mechanism c) and steps 4-7 moved to T22b.
