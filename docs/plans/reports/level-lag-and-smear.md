# Lag and black patches in a level; smearing when the camera moves   (2026-11-17)

Side task of T21 (problems the user saw in `t21-play`). Branch `task/level-lag-and-smear` (from `main` 4167c6f), not
pushed. Runs on the Deck: `lag-ab`, `lag-ab2` (Gaming Mode, the shortcut, a copy of the user's save via `--user-from`;
logs, frame logs and screenshots in `work/runs/` only).

**Short answer.**
- **A. The lag is fixed** (verified, `lag-ab2`, the same level in one session):
  - fix on: **40-55 fps**, "user uniform buffers" **1.3-2.2 ms** a frame;
  - the old code (`RX_VK_UB_INDEX_OFF_FILE`), two 60 s windows: **7.7-11.4 fps**, **51-98 ms** a frame.
- **The cause was not texture eviction.** It was the replay's lookup of inline uniform updates (`UPDATE_UB`): every
  uniform buffer binding and every handle read walked all the updates still in flight (4,100-5,000 a frame, 8,000-10,000
  in flight in this level), so a frame cost draws × updates.
- **The fix:** `gpu/vk/ub_index.h`. `UbShadow` keeps, per byte, the newest in-flight update's value, so a lookup costs
  its range's bytes. `UbIndex` (by 256-byte granule) remains for a parallel worker's window of positions.
- **A first version (`UbIndex` alone) was slower than the walk in the level** (verified, `lag-ab`): 147-163 ms against
  104-109 ms. Thousands of small updates pile on the same buffers, and each overlay still visited and sorted all of them.
  The game-free test now reproduces that pile.
- **A2, black patches: not settled.**
  - Texture eviction is unlikely to cause them (verified, reading the code and the log; below).
  - The best lead is a dispatch that runs with **no compute program bound** (code key 0, grid 8×10×1). It is left
    out once a frame in parts of the level (verified, `t21-play` and `lag-ab2`).
  - The user sees "patches on the ground". None was found in the screenshots read.
- **A3, budget: do not raise it.** The level is over the Deck's memory target even with the fix (verified,
  `mem_report lag-ab2`): peak footprint **12,728 MB** against 11,921 MB.
- **B, trails behind moving objects:** still seen at 40-55 fps, so low frame rate is not the cause.
  - None of our temporal upscalers runs (verified).
  - The cause is **unknown**; see "What is left".

## A1. Why descriptor time grew

### What the `t21-play` log shows (verified, its frame statistics, 273 windows of 120 presents)

| | early levels | the slow level (presents 30,600-34,800) |
|---|---|---|
| draws a frame | 1,000-1,300 | 1,000-1,400 |
| descriptor builds a frame (draws − "kept their neighbour's descriptors") | ~90 % of draws | ~90 % of draws |
| descriptors, ms a frame | 6-13 | 70-123 |
| per build | 9-14 µs | 66-123 µs |
| texture lookups (inside descriptors), ms | 0.1-0.3 | 0.25-1.2 |
| ub updates a frame | ~1,100 | 4,100-5,000 |

- The number of builds does not change, but each build costs ~8× more. Eviction does not force more builds.
- The cost per build follows the inline uniform updates a frame. The correlation over the 273 windows is **0.956**.
- The slowdown starts at present ~30,600, while 43-857 textures were retired per window and 0.1 textures were made a
  frame. The heavy eviction churn comes later (present 32,400: 9,004 retired) and adds little, 88 → 93 µs a build.
- `texture_destroy_generation` does invalidate the per-handle view cache (`texture_view_of`) and descriptor reuse
  (`vk_draw.cpp`). But the misses go through `texture_get`, timed as "texture lookups", which stayed at 0.25-1.2 ms.

### The mechanism (verified, `RX_VK_PROF_FINE=1` in `lag-ab`; the code, `vk_replay.cpp`)

- `a frame (fine)`, old code, slow level: `user uniform buffers 104-163 ms`. Everything else in the build is under
  3 ms: textures 0.9-2.6, storage buffers 0.2-0.3, banks 0.03.
- About 2.8 uniform buffer calls a draw, so ~3,500 a frame at **~30-45 µs each**.
- Each call runs `ub_overlay` (and handle reads run `ub_read`). Both:
  - walked `ub_updates[first, lim)`, every update still in flight (`ub_try_gap`, the overlap scan, the overlay loop);
  - and the gap and copy caches that skip the walk are keyed on `ub_list_epoch`, which every new update bumps, so they
    rarely hit in serial replay.
- In flight in the level: 8,000-10,000 updates (the new `vk: uniform updates in flight` line), against ~900-2,000 in
  the hub.

### The fix and its measurements

| Run | What | fps | user uniform buffers, ms a frame | Source |
|---|---|---|---|---|
| `lag-ab` | `UbIndex` alone (first commit) | 5.3-6.1 | 140-163 | verified, log |
| `lag-ab` | the walk, same session | 7.4-7.6 | 104-109 | verified |
| `lag-ab2` | `UbShadow` (byte map) | 40-55 | 1.3-2.2 | verified |
| `lag-ab2` | the walk, two windows | 7.7-11.4 | 51-98 | verified |

- `lag-ab2` replay time afterwards: submit 11.0 ms, draw 6.6, descriptors 2.7 (verified).
- Game-free (`tests/test_ub_index.py`, on the Mac):
  - 20,000 updates in flight, a lookup elsewhere: 18.5 µs walking, 0.007 µs indexed;
  - 10,000 16-byte updates piled on one 1 KB buffer, an overlay: **31.7 µs walking, 173 µs by `UbIndex`, 0.20 µs by
    `UbShadow`**. This is the level's pattern and explains `lag-ab` (inferred);
  - random lists, windows, pops and truncations: same answers and bytes as the walk.
- Correctness on the Deck: `RX_VK_UB_INDEX_CHECK=1` (both paths, differences logged) was **not** run in a level
  (it costs the walk's time). Picture: no difference noticed by the user or in the screenshots read.

### Switches added
- `RX_VK_UB_INDEX=0`: the walks, as before. `RX_VK_UB_INDEX_OFF_FILE=<path>`: the walks while that file exists (A/B in
  one session). `RX_VK_UB_INDEX_CHECK=1`: both, the first 20 differences logged.
- Frame statistics line: `vk: uniform updates in flight: N now, M at most; lookups by …, K differences from the walk`.

## A2. Black patches

- **Eviction:** the 23 `evicted, made again … uploaded from the game's memory` lines are textures the CPU uploaded
  (`!tex->gpu_written`, `vk_texture.cpp`); they come back with the right texels. Textures the GPU drew are kept or
  written back before eviction (its log line, printed once in 50, appears twice in `t21-play`). So eviction is **unlikely** to cause black patches
  (inferred from the code and counts).
- **The left-out dispatch** (verified):
  - `t21-play`: `skips a frame by vk_draw.cpp line: 7858: 1.0` from present 30,600 to 33,120, the slow level only.
  - The new log line (commit `feat(vk): name the compute programs …`) names it in `lag-ab` and `lag-ab2`:
    `dispatches of compute code 0000000000000000 left out: no program for it; grid 8x10x1`.
  - So the game dispatches with no compute program known to the replay.
  - `lag-ab2`: 41 windows with 1 skip a frame, 231 with none.
  - Whether its output is the black patches is **unknown**.
- **`cffdbb02c4dfbd39`** (left out by default, `task/gpu-hang-level-load`): left out in every level since 115 s of
  `t21-play`, while the patches were reported in one. It is not ruled out.
- **Screenshots:** two bursts at the user's call (`lag-ab2`, presents 10,091-10,165 "trails", 10,436-10,486 "black").
  The near-black areas there (1-2 % of the view) are the boss's mouth and the empty health bar (verified by eye).
  No ground patch was in those frames.

## A3. Memory in the level (verified, `mem_report`)

| Run | Peak footprint | Guest (RssShmem) | Own GTT − shared | Texture cache peak / budget | Min MemAvailable | System swap peak |
|---|---|---|---|---|---|---|
| T20 `mem-final` (hub) | 7,383 MB | 4,505 MB | 888 MB | 1,065 / 2,560 | 6,611 MB | 1,119 MB |
| `lag-ab` (level, 6 fps) | **12,364 MB** | 6,182 MB | 4,083 MB | 2,710 / 2,560 | 186 MB | 8,723 MB |
| `lag-ab2` (level, fix) | **12,728 MB** | 6,381 MB | 3,786 MB | 2,503 / 2,560 | 627 MB | 3,443 MB |

- **Decision: keep the 2,560 MB texture budget.** Raising it would add to a footprint already 808 MB over target.
- Lowering it (`RX_VK_VRAM_MB=2048` or `1536`) could save at most ~500-1,000 MB of the 2.5 GB of textures. In
  `lag-ab2`, 1,589 MB of them are textures the GPU drew, which the eviction keeps (6400×6400 targets, 78-156 MB each).
  Whether that meets the target, and at what cost in churn and picture, is **unknown**: it needs level runs (What is
  left). T20's hub-only measurement did not cover this.
- The guest's own memory grows by ~1.9 GB in the level. That part is the game's, not the replay's.

## B. Trails behind moving objects

User's answers: handheld (the only mode played); in levels; "trails behind objects"; comes and goes; still seen at
40-55 fps after the fix.
- **No temporal upscaler of ours runs** (verified):
  - `t21-play` and `lag-ab*` log no DLSS, FSR 4, TAAU or FSR 3.1 work, only `fsr3: AMD FSR 3.1 can run on this GPU`;
  - `RX_VK_TAAU_KEYS` defaults to Ocarina's `fd029a317a9a4b94`.
  So the trails come from the game's own passes as we replay them.
- **Not frame rate alone** (verified by the user at 40-55 fps).
- **Candidates, not yet tested** (inferred):
  1. Draws left out while their pipelines compile (`RX_VK_PIPE_SKIP`): 7,275 in `t21-play`; they come and go with
     first visits.
  2. The game's own temporal pass reading another frame's constants or a stale motion or history target (T17a's "as
     submitted" class).
  3. The dispatch with no program (A2), if it feeds the history.
- A timed 10 s burst (`lag-ab2`, presents 26,100-27,407) caught a camera turn at a ramp, with no clear trail seen by eye.

## What is left

1. **B:** a run with `RX_VK_PIPE_SKIP=0` (wait for pipelines), then frame-to-frame differences of a burst while the
   user pans across moving enemies. If the trails stay, find the game's temporal pass (`RX_VK_PASS_TRACE_AT`) and check
   its history and motion inputs.
2. **A2:** why a dispatch has no compute program bound (code 0): which NVN call binds it (`HOS_TRACE`, the
   recording around it). Then whether its output is the ground patches.
3. **A3:** level runs at `RX_VK_VRAM_MB=2048` and `1536`, measuring footprint, churn and picture. The level is over
   the 12.5 GB target with the defaults.
4. **The fix:** a level run with `RX_VK_UB_INDEX_CHECK=1` (expect 0 differences), and the parallel replay
   (`RX_VK_PARALLEL`), where `UbIndex` answers the workers.
5. Upstream: the fix is generic (Hookshot's replay); a candidate for an upstream PR.

## Commands

| Command | Output (abridged) | |
|---|---|---|
| `.venv/bin/python -I -B tests/test_ub_index.py --cxx c++` | `10000 updates piled on one 1 KB buffer: an overlay 31.7 us walking, 173.1 us by the index, 0.20 us by the bytes`, `PASS` | met |
| `tests/test_ub_gap.py`, `test_ub_threads.py`, `test_ub_word_index.py`, `test_ub_memo.py`, `test_texture_handle_banks.py`, `test_mesh_fallback.py` | `PASS` / `ok` each | met |
| `.venv/bin/python -I -B tests/run_all.py` | `303 passed, 10 failed, 42 skipped`. The failures are the baseline's (`mac-test-baseline.md`), except `test_lifter_harness_posix.py`, which fails in a fresh worktree in `third_party/a64-kit` (as `gpu-hang-level-load.md` found), a file this branch does not touch | met (inferred: unrelated) |
| `scripts/deck/build.sh` (3 builds) | `linked …/hookshot: 451 MB` | met |
| `scripts/deck/mem_report.sh lag-ab` / `lag-ab2` | tables above | met |

The Deck build was T21 `d92e3b8` + the gyro fix + `task/gpu-hang-level-load` + this branch, cherry-picked in a
detached worktree. The user's real save stayed `6030255b…` (verified before and after). The runs used a copy:
`~/raiders/work/lag_user_seed`.
