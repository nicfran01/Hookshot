# GPU hang while loading a level (`t21-play-crash1`)   (2026-11-17)

Side task of T21, in T23's scope. Branch `task/gpu-hang-level-load` (from `main` 632e782), three commits, not pushed.

**Short answer.**
- **The hanging submission is a draw of program `cffdbb02c4dfbd39`** (stages `0:02ff83a48c3b8aee`,
  `1:6d6b06b5cd3001e9`). This is the hang T13 found and never fixed ("problem 7", `M4-first-frame.md`). Its fragment
  loop does not end on the Deck's GPU, and amdgpu resets the ring after 5 s (verified, `hang1` and `hang4` below).
- **Why it came back now** (verified, `env.txt` of each run): every session run by hand since T13 set
  `RX_VK_SKIP_PROG=cffdbb02c4dfbd39`, `flick1` (T17c's level session) included. The skip was never made a default, and
  the Gaming Mode shortcut (`steam_launch.sh`) does not set it, so `t21-play-crash1` drew the program.
- **Not caused by T21, the gyro fix, Gaming Mode or the in-play pipeline compiles:**
  - The same program hung builds from 2026-11-11 (`M4-first-frame.md`, `play2`) — verified there.
  - `hang1` and `hang4` hung headless over SSH, with no Steam layers — verified.
  - `hang4` compiled 0 pipelines in play and hung all the same — verified.
- **Workaround (commit `fix(vk): Raiders leaves out cffdbb02c4dfbd39 by default`):** Raiders now leaves the program out
  unless `RX_VK_SKIP_PROG` is set. It is gated on the game, so Ocarina keeps its own default, and `RX_VK_SKIP_PROG=-`
  draws it again. Game-free test: `tests/test_raiders_default_skip.py`.
  - With the default (`hang3`) and with the explicit skip (`hang2skip`): into the level and playing, no timeout.
  - Without the skip (`hang1`, `hang4`): hang at the load, 2 of 2.
- **Diagnostic (commits `feat(vk): RX_VK_STALL_SEC …`, `fix(vk): the stall watch …`):** with `RX_VK_CHECKPOINTS=1`, a
  thread now writes the buffer-marker report once no draw has finished for 3 s. In `hang4` it fired at 3.0 s, before
  the kernel's reset. So a hang that ends the process (Gaming Mode) still leaves its report. Test:
  `tests/test_stall_watch.py`.
- **Still open (T23):** why the loop does not end. What the program draws is **unknown**. The levels you accepted in
  T17c were drawn without it.

## Evidence

### The crash (`t21-play-crash1`, Gaming Mode, 18:30-18:33)

All verified from `work/runs/t21-play-crash1/`:
- `env.txt`: `HOS_HANDHELD=1`, `HOS_MOTION_DEBUG=1`, `RX_VK_FRAME_LOG`. There is no `RX_VK_SKIP_PROG` and no
  `RX_VK_CHECKPOINTS`.
- `kernel.txt`: 18:32:55 `ring gfx_0.0.0 timeout … Process hookshot … thread sead::MainThrea`, then
  `Ring gfx_0.0.0 reset succeeded`. At 18:33:01, a second timeout (thread `mkw_vk order`), `Ring gfx_0.0.0 reset
  failed` and a MODE2 GPU reset.
- The log ends with no `vk: FATAL`: the process ended before a call returned the lost device. With no markers, it
  names no program.
- The 6400x6400 textures and the "upload over a drawn image" of `0x10000000000` at the end are not the cause
  (verified): the same textures and the same upload are in `abl0`, `ground1` and `check1`, which did not hang.

### The reproductions

Every run below:
- `scripts/deck/run.sh <name> … --user-from /home/deck/raiders/work/hang_user_seed`: a copy of your current save,
  md5 `b9029565…`, the save the game wrote on that load;
- headless, `HOS_HANDHELD=1`, 1280x720;
- the same route, steered with `HOS_INPUT_LIVE`: title → hub → right to the robot → A (map) → A (the first level) →
  A (raid).

The binary is T21 `d0ab45c` with the gyro fix `0f9c737` and this branch's commits on top (the Deck's tree; see "State
left behind").

| Run | Switches | Result | Evidence (verified) |
|---|---|---|---|
| `hang1` | `RX_VK_CHECKPOINTS=1 RX_VK_STALL_SEC=3` (first watch) | **Hang** at the load | kernel 19:01:57 `ring gfx_0.0.0 timeout … thread sead::MainThrea`, reset succeeded; log `device lost: 4500082 markers set, 62803 reached`; `reached, earlier work unfinished: marker 4497342 … 4497347 (draw of program cffdbb02c4dfbd39, frame 5812)`; `RUNNING after: marker 4497366 (upload of texture 000000104ebec000)`. The watch did not fire (below) |
| `hang2skip` | the same + `RX_VK_SKIP_PROG=cffdbb02c4dfbd39` | **No hang**: in the level, walking and inking, to the 420 s limit | 16,620 frames; 0 `gfx_` timeouts since 19:03; 0 `device lost`; `draws of program cffdbb02c4dfbd39 left out (RX_VK_SKIP_PROG); its code: 0:02ff83a48c3b8aee 1:6d6b06b5cd3001e9` |
| `hang4` | `RX_VK_CHECKPOINTS=1 RX_VK_STALL_SEC=3 RX_VK_SKIP_PROG=-` (fixed watch) | **Hang** at the load | `GPU stall: no draw or dispatch finished for 3.0 s (at 120.9 s of the run); 5 markers reached …`, then `reached, earlier work unfinished: marker 3587266 … 3587271 (draw of program cffdbb02c4dfbd39, frame 4980)`, the same neighbours as `hang1` (`09a96912c9c86dc6`, `f7b81ca8b2040eb2`, the upload of `000000104ebec000`); kernel 19:24:23 timeout, reset succeeded; 0 pipelines compiled in play |
| `hang3` | none beyond the above (the new default) | **No hang**: in the level to the 300 s limit | `draws of program cffdbb02c4dfbd39 left out by default: it hangs the GPU (RX_VK_SKIP_PROG=- runs it)`; 11,159 frames; 0 `gfx_` timeouts since 19:25; last screenshot (by eye) in the level |

- **The real save:** md5 `b9029565…` before and after all runs (verified).
- **The program cache:** it survived the rebuilds: `38121 program keys kept` in `hang1`, the same count as
  `t21-play-crash1` (verified). The stamp does not cover `vk_draw.cpp` (`nx2/build.py`).
  - These runs added 13 keys: 38,134 in `hang2skip`.
- **The devcoredump** was not captured: it needs your sudo, and the markers named the draw without it.

### Why the first stall watch missed `hang1`

- The marker numbers are handed out at recording, on several threads (`RX_VK_PARALLEL`). So they are not the GPU's
  order.
- In `hang1` the stuck draws (4497342-4497347) are numbered below markers that had finished (up to 4497366).
- The first version looked only after the newest finished number, so it found nothing stuck.
- The fix counts progress as any marker newly finished, in any order. A stall is a marker reached but unfinished, with
  no progress for `RX_VK_STALL_SEC`.
- `hang4` shows the fixed version firing.

## Decisions

- **A default skip, not a fix.** The loop's inputs are T13's open next steps:
  - constant buffer 4 word 2832, and the storage count at the first pixel;
  - the SPIR-V exit.
  Reading them needs a GPU read-back at that draw: T23's work.
  Every session you played since T13 already ran without this program, so the default changes nothing you have seen,
  except that the Gaming Mode shortcut no longer hangs.
- **Where the gate is:** `gpu/vk/raiders_skip.h` holds the list (Raiders-only code in a new file), and
  `games/raiders/game.py` `SKIP_PROGRAMS` records it. The test keeps the two the same.
  - In `vk_draw.cpp`, the call sits beside Ocarina's default.
  - `RX_VK_SKIP_PROG` set, to anything, replaces the default, as Ocarina's does. A run that sets
    `RX_VK_SKIP_PROG=<other>` therefore draws `cffdbb02c4dfbd39` again; add it to the list.
- **`RX_VK_STALL_SEC` defaults to 3 s** (amdgpu's gfx `lockup_timeout` on this Deck is 5000 ms, verified
  `/sys/module/amdgpu/parameters/lockup_timeout`). It only runs with `RX_VK_CHECKPOINTS=1` on a device with
  `VK_AMD_buffer_marker`, so nothing changes for a normal run.

## Commands

| Command | Output (abridged) | Criterion |
|---|---|---|
| `.venv/bin/python -I -B tests/test_raiders_default_skip.py --cxx c++` | `policy: all cases`, `PASS: Raiders leaves out cffdbb02c4dfbd39 by default …` | met |
| `.venv/bin/python -I -B tests/test_stall_watch.py --cxx c++` | `policy: all cases`, `PASS: RX_VK_STALL_SEC reports the buffer markers …` | met |
| `tests/test_game_gates.py`, `tests/test_game_config.py`, `tests/test_bc_raw_targets.py` | `OK` each | met |
| `.venv/bin/python -I -B tests/run_all.py` (first commit only) | `302 passed, 10 failed, 42 skipped`. The failures are the baseline's, except `test_lifter_harness_posix.py` | One outside the baseline. It fails in `third_party/a64-kit` (`a64_rtgen.write`) in a fresh worktree, which this branch does not touch (**inferred**: unrelated) |
| `scripts/deck/build.sh` (twice) | `build exit 0`, `build (lift): 224 s` | met |
| `run.sh hang1/hang2skip/hang4/hang3 …` + `fetch.sh` | table above | met |

## What is left

1. **T23:** why the loop in `cffdbb02c4dfbd39` does not end.
   - Read constant buffer 4 word 2832 and the storage count at that draw (`M4-first-frame.md`, problem 7, next steps).
   - Then a real fix, for example a bound on the loop for this program, and drop the default skip.
2. **You:** in Gaming Mode, enter a level from the shortcut. It now runs this build.
   - The default skip applies whether or not the launch options set `RX_VK_SKIP_PROG`.
   - Unless they set it to another program: that replaces the default.
3. **Coordination:** the Deck's binary is now T21 + gyro + this branch.
   - Its program cache gained 13 keys from these runs.
   - Merging this branch into `main` keeps the Gaming Mode shortcut from hanging after the next rebuild from `main`.

## State left behind

- **Branch `task/gpu-hang-level-load`** (from `main`), not pushed:
  - `feat(vk): RX_VK_STALL_SEC …`;
  - `fix(vk): the stall watch counts markers finished in any order`;
  - `fix(vk): Raiders leaves out cffdbb02c4dfbd39 by default …`;
  - `docs: …` (this report).
- **The Deck:**
  - `~/raiders/src` and the standalone build are T21 `d0ab45c` + `0f9c737` + the three code commits, uncommitted
    there.
  - `~/raiders/work/hang_user_seed` (a save copy) and `~/raiders/work/hang_debug_env.txt` are safe to delete.
  - The runs are under `~/raiders/work/runs/hang*`, fetched to `work/runs/hang*`; game output, not committed.
