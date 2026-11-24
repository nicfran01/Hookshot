# T22d · Upstream sync with Longshot, Hookshot's continuation

**Milestone:** M7 · **Depends on:** T22c step 1 (done); `main` carrying T22-T22c (the user's merge, step 0) ·
**Machine:** Mac (merge, tests) driving the Deck (build, runs); the user at the Deck for the play check · **Size:**
several sessions, time-boxed (see "Sessions and stop rule")

## Context
- **Upstream moved** (verified, `reports/BLOCKER-T22c-2026-11-23.md` section 4): GitHub `NotRexed/Hookshot` returns 404
  and `git fetch upstream` fails. Its continuation is **Longshot**, `https://git.magicbean.dev/MagicBeanDev/Longshot`
  (a Forgejo, GPL-3.0, "Continuation of Hookshot"), fetched here as the remote `longshot` (`main` only, no tags, push
  URL `DISABLED`). Our merge base `78e1112` is an ancestor of `longshot/main` (`90fae88c` on 2026-11-23), 1,251
  commits behind; 618 of them touch `gpu/vk` or `host/rx_backend.c`.
- **The merge is large** (verified, `git merge-tree`, blocker report "Longshot, looked at"):
  - 40 files and 97 conflict hunks: 30 content conflicts, 8 modify/delete, 2 rename/delete. The most: `host/nn_audio.c`
    14, `gpu/vk/vk_replay.cpp` 14, `gpu/vk/vk_draw.cpp` 12, `nx2/make_game.py` 10, `gpu/vk/vk_memory.cpp` 7,
    `host/hos_main.c` 4;
  - **the rename:** `longshot.exe`, `longshot_log.txt`, `longshot_env.txt`, `longshot_vk`, `LONGSHOT_*`. 32 of the files
    we added since `78e1112` name `hookshot` or `HOOKSHOT` and would merge cleanly, then fail at run time or in tests
    (count verified; the breakage **inferred**);
  - **one game:** no `games/` folder and no `hos_game_is` beyond `hos_game_is_mkw`. Our per-game layer and our 23
    `hos_game_is` gates stay ours;
  - **deleted:** `docs/development.md`, `readme.md`, `.github/workflows/` (none in `longshot/main`, verified), and
    `scripts/crit.py`, `vkprof.py`, `prof.py`, `hotlist.py`, `framelog.py`, folded into `scripts/dev.py` (`068fb8eb`).
    We changed `framelog.py`, `hotlist.py` and `prof.py`; T22c and T17c's checks use `crit.py`, `vkprof.py` and
    `framelog.py --regions`;
  - **the replay rewritten:** `a3565ac5` (94 files) has one render thread, a presenter thread, and parts that end at the
    game's pass ends. Our Raiders fixes in `vk_replay.cpp`, `vk_draw.cpp` and `vk_memory.cpp` (T14-T17c,
    `level-lag-and-smear`, `gpu-hang-level-load`) were made against the old design and have to be re-applied onto it.
- **What it brings for T22c** (from commit messages; only `316f9319` was tested here): `collect_in`'s wide step
  (`316f9319`) and vector loads (`8859673e`); marks only on GPU pages (`35a4a9fc`); the render thread that replaced
  `RX_VK_ASYNC=1`; uniform and descriptor work (`347aa6e8`, `ad220299`, `7d803be6`, `fbd42024`, `99e95fd5`); the Deck's
  GPU held at peak clock, on by default there (`60bf15bd`, `RX_VK_GPU_CLOCK`); zstd giving up its virtual core
  (`1d8e73ac`).
- **Why now, as its own task:** T22c's leads 2-4 sit in the code Longshot rewrote, so writing them on `78e1112` would do
  the work twice; and T25's PRs need a living upstream. It is too large and too risky for the picture to sit inside
  T22c (the blocker report's recommendation, taken by the planning session on 2026-11-23).
- **Things in Longshot that meet this project's hard constraints** (verified file list at `90fae88c`; their content is
  for this task to read):
  - **agent files:** `AGENTS.md` and `.claude/skills/` (`fix-with-test`, `measure`, `prior-work`, `release-benchmark`;
    no settings or hooks). They arrive as upstream files and load into later sessions;
  - **network:** a test farm (`scripts/longshot_bridge.py`, "beanstalk"), forge tooling, CircleCI (`.circleci`,
    `.chunk`), Forgejo workflows (`.forgejo`). Constraint 3 (offline) applies to whatever the built game does;
  - **committed assets:** `assets/profiles/` (hot lists and the renderer's profile), `assets/routes/`, `assets/saves/` —
    Ocarina's, upstream's, not from our dump.

## Read first
- `CLAUDE.md`; `docs/plans/03-architecture.md` §1, §6, §7; `docs/plans/reports/upstream-sync.md`;
  `docs/plans/reports/BLOCKER-T22c-2026-11-23.md` section 4, "Longshot, looked at" and "Lead 1 early".
- From `longshot/main` (`git show longshot/main:<path>`, before merging): `CONTRIBUTING.md`, `AGENTS.md`,
  `docs/dev/developing.md` and `docs/dev/standards.md`, `.claude/skills/*/SKILL.md`, `gpu/vk/switches.def`,
  `scripts/dev.py`'s docstring, `docs/user/steam-deck-playbook.md`.
- Our side: every `(raiders)` mark (`git grep -n '(raiders)'`), the reports of the tasks that made them (T07, T11, T14,
  T17a, T17b, T17c, `level-lag-and-smear.md`, `gpu-hang-level-load.md`, T18, T19, T22b), and `tests/test_no_network.py`
  (T10).

## Scope
1. Merge `longshot/main` (pinned at the session's first fetch) into the fork, resolving every conflict.
2. Carry Longshot's rename into our files, scripts and `CLAUDE.md`; port our uses of the deleted docs and scripts.
3. Re-apply our Raiders fixes onto the new replay, one at a time, each with its test; keep the Ocarina gates and add new
   ones for Ocarina-only code Longshot added.
4. Keep the hard constraints: offline, nothing from the dump in git, every licence and credit.
5. Prove the synced build: game-free suite, Deck build, the picture (T17a-T17c's criteria), sound, movies, saves, and a
   new route baseline for T22c with the held-60 check.

## Non-goals
- T22c's leads (descriptors, the driver, the render thread forced on): T22c does them on the synced build. Only defaults
  Longshot changed for the Deck are measured here (step 6).
- Renaming user-visible names beyond what Longshot renamed (T24). Sending anything to Longshot (T25; the user acts).
- Taking Longshot's committed Ocarina assets as Raiders' (Raiders' hot list, profile, routes and saves stay in `work/`;
  `05-roadmap.md` open question 3).

## Sessions and stop rule
- **Session 1:** steps 0-3: the merge committed with "upstream wins" resolutions and our lookups, gates and names
  re-applied, building on the Mac's checks (Raiders' replay fixes may be missing at this point). **Sessions 2-3:** step 4,
  one Raiders fix at a time, each its own commit. **Session 4:** steps 5-7 (Deck).
- The work stays on `task/T22d-longshot-sync` until the acceptance passes; `main` keeps the pre-sync code meanwhile.
- **Stop with a blocker report** (handoff guide §5) if: after session 3 the picture checks fail with no cause found; a
  Longshot feature cannot be kept offline (constraint 3); or the merge needs a change to the dump or the lifter's output
  format. The fallback to propose is the blocker report's option 2: stay on `78e1112`, cherry-pick what applies alone
  (`316f9319`; `60bf15bd`'s code, docs aside), use Longshot as a reference, and run T22c on the pre-sync code.

## Steps
0. **Before the session (the user).** Merge `task/T22c-raiders-sixty-fps` into `main` (at planning time a fast-forward:
   `git merge-base main task/T22c-raiders-sixty-fps` is `main`'s tip `632a579`, verified). Then the session branches
   `task/T22d-longshot-sync` from `main`, runs `git fetch longshot`, and records the tip it pins (it does not chase newer
   commits mid-task: Longshot added 1,251 commits in 13 days).
1. **Pre-sync references.**
   - **Inventory** (Mac): `git diff --stat 78e1112 HEAD -- host gpu nx2 scripts tests`, and every `(raiders)` mark in a
     shared file with the task that made it and the test or check that covers it. This table is step 4's checklist.
   - **The picture** (Deck, pre-sync build): the `ui3` route with `RX_VK_FRAMELOG` and `framelog.py --regions 60` (T17c),
     and the gear menu (`gear_menu.txt` without its B) with shots every 300 presents, as references for step 6.
   - **Performance:** T22c's `c60-base1`-`3` are the pre-sync baseline (same code; no new runs). The held-60 check is
     calibrated on them already (T22c, "The held-60 check").
   - **Offline:** `tests/test_no_network.py` passes, and a run shows no non-loopback socket (T10 Part A's check).
2. **Read Longshot before merging** (Mac, `git show` and `git grep` on `longshot/main` only). Record in the report:
   - **network:** every place the runtime, the builder or the launcher opens a connection (sockets, HTTP, update checks,
     the test farm, crash or telemetry upload, Discord). Each must be off for Raiders; extend `tests/test_no_network.py`
     to the new paths;
   - **Ocarina-only behaviour that runs for any game:** readback rules on Ocarina's addresses (the 0x3980 camera block),
     game defaults, patches, menu probes. Each gets a `hos_game_is("oot")` gate (or the Python layer's equivalent);
   - **Deck defaults:** `RX_VK_GPU_CLOCK` (on), the render thread's Auto (off on the Deck), anything else
     `device_policy.h` changes for a Deck;
   - **agent files:** what `AGENTS.md` and the four skills tell a session to do. They stay as upstream files; where one
     asks for an outward-facing action (posting to the forge, the test farm, CI sign-ups) or contradicts `CLAUDE.md`,
     `CLAUDE.md` wins: add a line saying so to `CLAUDE.md`;
   - **tooling:** what the suite and the Deck build now need (`requirements.txt`, `mise.toml`, `scripts/linux/deps.sh`).
3. **The merge (Mac).** `git merge --no-ff longshot/main` (never a rebase). Resolve by `03-architecture.md` §6: upstream
   wins in shared files; re-apply our game-config lookup or gate, marked `(raiders)`. Known cases:
   - **the rename:** names Longshot renamed follow it, and so do ours made on the same pattern (`HOOKSHOT_GAME` becomes
     `LONGSHOT_GAME`; the 32 added files; `scripts/deck/`; `games/raiders/deck_env.txt`'s destination
     `longshot_env.txt`). `git grep -nE 'hookshot|HOOKSHOT'` afterwards: every remaining hit has a reason in the report
     (credits and history keep the old name);
   - **deleted docs:** our `docs/development.md` rows (`HOS_FPS_CAP`, `HOS_RAIDERS_TIME_LOG` and the rest we added) go
     where Longshot's tests want switches listed (`gpu/vk/switches.def` or `docs/dev/`; find the test that checks it).
     The fork's section of `readme.md` moves to the top of `README.md`, credits kept (constraint 4);
   - **deleted scripts:** for each of our changes to `framelog.py`, `hotlist.py`, `prof.py`, and each use of `crit.py`,
     `vkprof.py`, `framelog.py` in the plan's pending tasks: the `scripts/dev.py` equivalent, or our version kept as a
     new `scripts/raiders_<name>.py` when `dev.py` lacks the feature. T17c's `--regions 60` check must give the same
     numbers on step 1's `ui3` framelog;
   - **workflows:** Longshot has no `.github/workflows/`. Keep `source-regressions.yml` as the fork's own file only if
     it runs Longshot's suite unchanged; drop the rest. No workflow in the fork may publish a release;
   - **the replay, `nn_audio.c`, `make_game.py`, `hos_main.c`:** take Longshot's side, then re-apply our changes in step 4
     (the replay) or here (the rest, where they are lookups and gates);
   - **`vk_api.h`:** Longshot's `MKWVK_API_VERSION`, bumped again if our fields are re-added;
   - **gates:** `git grep -c 'hos_game_is'` over `host gpu nx2` is at least the pre-sync 23.
   Commit the merge once the Mac suite runs (failures listed, not yet fixed).
4. **Our Raiders fixes onto the new replay (Mac, then Deck).** From step 1's inventory, one at a time: port the fix (or
   drop it with the reason, when Longshot solved the same problem: show it with the fix's test or a run), run its test,
   commit. Order: what the boot needs first (T11's procs, T14), then the picture (T17a, T17b, T17c, `level-lag-and-smear`,
   `gpu-hang-level-load`), then T18-T22b.
5. **Game-free checks and build.** The full Mac suite; a new `docs/plans/reports/mac-test-baseline.md` section for the
   synced tree (the suite's size changes; each failure explained). On the Deck: `scripts/deck/setup.sh` if
   `deps.sh` changed, then the full build (a relift: about 45 minutes, T08).
6. **The synced build on the Deck.**
   - **Boot and play:** the title screen; the T17 route three times (`sync-base1`-`3`, the command of T22c's acceptance)
     with T22c's held-60 check and its reported numbers, the ub level, 0 skipped frames, 0 device lost. This is T22c's
     new baseline.
   - **The picture:** the `ui3` route and the region check (T17c's criteria); the gear menu against step 1's shots (still,
     so by pixels); the ground after the gear menu (T17b); the HUD and brightness (T17a).
   - **`RX_VK_GPU_CLOCK`:** two interleaved pairs (default, `=0`) on the route at matched levels. CPU and GPU share the
     Deck's power limit, so holding the GPU at peak may slow the CPU-bound replay (**inferred**). Keep Longshot's default
     for Raiders only if it is not slower by T22c's step 4 rule; otherwise set it off in `games/raiders/deck_env.txt`.
   - **Offline:** a run shows no non-loopback socket; `tests/test_no_network.py` passes.
   - **Saves:** every run from a copy of the seed save; the real `save.dat` md5 is the same before and after.
   - **The user at the Deck:** the hub and a level look as before, sound plays in step, a `Gadget_*` movie plays (T19),
     save and continue works.
7. **Plan text and the log.**
   - `CLAUDE.md`: the remote and merge command, the new names (`longshot_log.txt`, `longshot_env.txt`), the debug-switch
     table's source (`switches.def`), and `CLAUDE.md`-wins for upstream's agent files.
   - The pending tasks' commands (T22c, T23, T24, T25): the new file and script names only, each edit listed in the
     report. Anything more than a name goes to the planning session.
   - `docs/plans/reports/upstream-sync.md`: one line (date, the pinned `longshot/main` commit, the conflicted files).

## Files to touch
- Everything the merge touches; our ports marked `(raiders)`.
- `tests/`: every test the rename or the new shapes break; `tests/test_no_network.py` extended.
- `scripts/deck/*`, `games/raiders/deck_env.txt`, `README.md`'s fork section, `CLAUDE.md`.
- New `scripts/raiders_<name>.py` only where `dev.py` lacks a feature we use.
- Plan text: the pending tasks' commands (names only), `docs/plans/reports/upstream-sync.md`,
  `docs/plans/reports/mac-test-baseline.md`.
- `docs/plans/reports/T22d-longshot-sync.md`, or `BLOCKER-T22d-<date>.md` at a stop point.

## Acceptance criteria
```bash
git merge-base --is-ancestor <pinned longshot commit> HEAD && echo "sync ok"
git merge-base --is-ancestor 78e1112 HEAD && echo "history ok"
.venv/bin/python -I -B tests/run_all.py            # every failure explained in mac-test-baseline.md's synced section
git grep -c 'hos_game_is' -- host gpu nx2 | awk -F: '{s+=$NF} END{print s}'   # 23 or more
git grep -nE 'hookshot|HOOKSHOT' -- host gpu nx2 scripts tests games CLAUDE.md | wc -l   # each hit explained in the report
git ls-files | grep -Ec '^(work|refs|\.venv)/'   # 0
scripts/deck/build.sh A64_HOT_FUNCS=/home/deck/raiders/work/hot_funcs.txt A64_HOT_CHUNK=1 RX_PGO=/home/deck/raiders/work/raiders_pieces.prof
# sync-base1..3: T22c's route command and its held-60 check lines, with the synced log name
# ui3s: T17c's route and region check, with the synced script
```
- The route: 0 skipped frames and 0 device lost in each run; the check's lines and the reported numbers recorded (they
  are T22c's baseline, not a pass or fail here).
- The picture: T17a-T17c's criteria hold; the gear menu matches step 1's shots.
- Offline: no non-loopback socket in a run.
- **User check:** the hub and a level look and play as before the sync, with sound, a movie, and save and continue.

## Report
`docs/plans/reports/T22d-longshot-sync.md`:
- the pinned commit, the conflicts and how each was resolved (upstream's side, ours re-applied, or a new file);
- the inventory of Raiders fixes, each ported, dropped (with the reason) or still open;
- the network places found and how each is kept off; the Ocarina-only code newly gated;
- the names and tools after the sync: the equivalent of every command in the pending tasks;
- the Mac suite, the build, the route baseline with the held-60 check's lines, the picture checks, `RX_VK_GPU_CLOCK`'s
  A/B, the user check;
- what Longshot's agent files ask for and where `CLAUDE.md` overrides them.

## Change log
- 2026-11-23: new task, from `reports/BLOCKER-T22c-2026-11-23.md` (section 4, "Longshot, looked at", option 1). It runs
  between T22c's step 1 and its steps 2-7.
