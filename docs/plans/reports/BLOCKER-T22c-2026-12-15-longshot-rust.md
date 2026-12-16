# Blocker: T22c side question, a second sync with Longshot (the Rust builder)   (2026-12-15)

## What the task asked

The user, before more T22c work: pull Longshot's latest, see whether its changes (reportedly "Rust now") make the game
faster or smaller, test that on the Steam Deck and report. Under the plan that is a merge of `longshot/main` (pinned
first, never rebased), the Mac suite, then a Deck build and A/B run, as T22d did.

## What was found

**The pin.** `git fetch longshot` moved `longshot/main` from `8aa5ab87` (T22d's pin) to
**`c3c6161d6bf2289a1217725e8a3eba40143c9487`** (2026-12-16 00:07 UTC, "feat(macos): a playable macOS build ... (#3976)").
**verified:** `git log --oneline 8aa5ab87..longshot/main | wc -l` = 789; `git diff --stat 8aa5ab87 longshot/main` = 7,126
files, +1,404,110 / -536,321.

**Longshot no longer builds a game the way this fork does.** **verified** for each point:

- The Python lift and build pipeline is gone. `nx2/dump.py`, `lift.py`, `build.py`, `make_game.py`, `chunks.py`,
  `standalone.py`, `shader_census.py`, `prompt_assets.py` are deleted upstream (`git diff -M --name-status 8aa5ab87
  longshot/main`). It was replaced by the Rust builder `longshot-builder` under `builder/crates/` (#2286
  `3072dda4`, "the builder in Rust ... replaces the old one: lift, compile, game files, assets"). The lifter now
  writes **LLVM IR, not C** (`builder/README.md`: crates `mir`, `sem`, `llvm`; `README.md`: "translates ... code to
  LLVM IR").
- The game side and the mod API moved to Rust (#2822 `d984fd70`), under `game/crates/` and `longshot-rs/`.
- The builder supports one game. `builder/crates/game-files/src/title.rs:23` has
  `GAME_ID: u64 = 0x0400_4860_24DE_C000` (Ocarina of Time). `checks.rs` `check_supported_build` refuses any other main
  build id (`unsupported_build`). Our per-game layer (`nx2/game.py`, `games/<id>/game.py`) has no counterpart there.
  `git grep -il 'raiders\|0400380020056000' longshot/main` finds only `gpu/vk/eden/.../lower_to_maxwell.h`, the
  Ampere lowering we already share.
- Our tree builds no Rust at all: there is no `longshot-rs/` and no `cargo` in `nx2/build.py` or `scripts/deck/`
  (`ls`, `grep`).

**Trial merge.** In a throwaway worktree, `git merge --no-commit --no-ff longshot/main` (rename limit 10,000) gave
**68 conflicts: 45 modify/delete, 19 content, 4 file location**. Every `nx2/*.py` we changed is modify/delete. So are
21 of our `tests/*.py` and the Ocarina-gated files `host/oot_*.c`, `hos_wide_ui.c`, `hos_crash_dialog.c`,
`discord_rpc.c` and `gpu/vk/vk_menu.cpp`. Content conflicts: `.gitignore`, `gpu/vk/{perf_report,vk_api.h,vk_draw,
vk_game_font.h,vk_main,vk_memory,vk_replay}.cpp`, `switches.def`, `host/{hos_main,hos_thread,nn_applet,nn_audio,
nn_os_sync,nn_vi,nvdrv}.c`, `scripts/profiling/analyses.py`, and a moved capture test. Git's directory rename
detection wants our new `nx2/game.py`, `host_font.py`, `npdm.py` and `romfs_check.py` under `assets/`. Taking
Longshot's side of the deletions would delete our only way to build Raiders. The worktree was then removed with
`git merge --abort` and `git worktree remove`.

**What Longshot gained in speed and size, and where it lives.** 100 `perf` commits since the pin
(`git log -E --grep='^perf'`), 66 of them `perf(vk)`.

| Change | Where | Could reach Raiders without the Rust builder? |
|---|---|---|
| `LONGSHOT_SLIM` (#3982 `db977e25`): lifted code's page marks, polls and syncs written smaller. Its PR: hot code 22% smaller, **8.6-10.7% less CPU a frame on the Deck** (Ocarina's Market) | Rust lifter, `builder/crates/llvm` | No: it is LLVM IR generation. A C-lift equivalent would be new work (**inferred**) |
| `HOS_NATIVE_SYNC_FAST` (#3750 `199023d8`): nn::os mutex, condvar, event, semaphore and rwlock in Rust, on by default | `game/crates/hos-sync` + `host/nn_os_sync*.{c,h}`, linked through `longshot-rs` | Only by adding a Rust toolchain and `longshot-rs` to our Deck build. `host/nn_os_sync.c` conflicts with our edits |
| `HOS_NATIVE_AUDIO_DSP` (#3753 `e7123c8b`): audio mixing loops in Rust | `game/crates/hos-audio-dsp`, `host/audio_dsp.h` | Same, and `host/nn_audio.c` conflicts |
| 66 `perf(vk)` commits, e.g. #3903 part sizes by outstanding GPU work, #3760 clears as load ops, #3259 2.7 GB less VRAM, #3493 `RX_VK_OCC_LIST`, #3494 `RX_VK_RB_REFRESH_PLAN`, #3487/#3561/#3737 Deck GPU clock adaptive | `gpu/vk/` (C++) | Possibly one by one. Several touch the readback and occlusion paths T22c is tuning; whether they rely on the new lifter or host interfaces is **unknown** |
| Smaller downloads (#3094 `1780f597`): stripped builder, zstd `--rsyncable` | Release packaging | No effect on our Deck build |

So "Rust" is mostly the **build tool** and the mod layer. The runtime is still C (`host/`) and C++ (`gpu/vk/`), with
two hot paths now in Rust. The one big Deck CPU gain Longshot measured is in the new lifter.

**Unknown:** what any of these changes would do for Raiders. Nothing could be measured: upstream `main` cannot build
Raiders, and Ocarina's numbers come from a different game. T22d's lesson applies: its sync cost 15-25% on the route
(41.9-46.3 fps against 54.1-57.7, `T22d-longshot-sync.md`), and T22c is still working to recover it.

## What was tried

- `git fetch longshot` (the only network action; fetch only, the push URL stays `DISABLED`).
- The commit survey and grep above.
- One trial merge in a scratch worktree, aborted and removed. Nothing was merged, built or run on the Deck.

## Options

1. **Stay on the C pipeline and cherry-pick runtime perf from Longshot, one change at a time.** Start with the
   `perf(vk)` commits closest to T22c's frame (readback plan, occlusion list, part sizes, clears as load ops). Give
   each a Deck A/B against T22c's numbers. Cost: about a session per few commits, with conflicts where we edited the
   same files. Risk: low, and each change can be dropped alone. We lose future `git merge longshot/main`, which is
   already lost in practice.
2. **Port Raiders onto Longshot's Rust builder.** That means a per-game layer in `game-files` (`GAME_ID`, build check,
   title), our lift patches as `edits` (mid IR), our `host/raiders_*`, `nn_offline.c` and gates on the new tree,
   cargo and LLVM on the Deck, and `scripts/deck/` rewritten. Cost: a multi-task project, larger than T01-T22d's
   pipeline work (**inferred**). Gains: `LONGSHOT_SLIM`, both Rust hot paths, every `perf(vk)`, and future merges
   become possible again. Risk: high. Correctness work (T17-T21) would be redone on a new lifter, and a mid-port tree
   cannot run the game.
3. **Do nothing now.** Finish T22c on the current tree and revisit Longshot when T22c ends or when Longshot gains
   multi-game support. Cost: none. Risk: the gap keeps growing.

## Recommendation

Option 1, as its own planned task after T22c (or as T22c's next step if the planning session agrees). The cheapest
real test of "is upstream faster for us" is to cherry-pick two or three of the `perf(vk)` commits listed above
and measure them on the T17 route. Option 2 should only be planned on purpose, through the planning session. A
plain `git merge` of `c3c6161d` must not be done: it would delete the pipeline that builds Raiders.

## State left behind

- Branch `task/T22c-raiders-sixty-fps`, unchanged except this report (one docs commit).
- `longshot/main` fetched to `c3c6161d`. No merge, no new branch. The scratch worktree was removed (`git worktree
  list` shows only the main checkout).
- The Deck was not touched.
