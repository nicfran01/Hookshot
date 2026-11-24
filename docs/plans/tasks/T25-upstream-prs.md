# T25 · Prepare generic fixes for upstream (Longshot, Hookshot's continuation)

**Milestone:** M8 (and ad hoc earlier) · **Depends on:** the task that produced each fix; T22d (the Longshot sync) ·
**Machine:** Mac

## Context
The user chose to send generic fixes upstream. **Upstream is now Longshot** (`https://git.magicbean.dev/MagicBeanDev/Longshot`,
the remote `longshot`): GitHub's `NotRexed/Hookshot` is gone (404, 2026-11-23; `03-architecture.md` §1, §6). Its rules
(verified, `git show longshot/main:CONTRIBUTING.md` at `90fae88c`; re-read them at the tip T22d pinned):
- no game files or anything made from them; only code licensable under the GPL;
- pull requests only from a branch on the contributor's own fork **on Longshot's Forgejo**, one topic each; the
  maintainers review them. The user's GitHub fork cannot open them: the user needs an account and a fork on
  `git.magicbean.dev` (`05-roadmap.md` open question 7);
- a change the game runs is tested in the game before its PR opens, and a fix comes with a game-free test that fails
  on `main`; a performance change shows a measured gain against `main`;
- the full list and how each is checked: `docs/dev/standards.md`; the steps from issue to merge:
  `docs/dev/developing.md` "From claim to merge"; the PR description is checked by `scripts/check_pr_description.py`.

Longshot's game is Ocarina, which the user does not have, and its maintainers cannot test Raiders. So a fix the game
runs needs the maintainers' agreement, in an issue first, to a test on another game plus the game-free test; a fix that
the game does not run (tooling, tests, docs, the builder) does not. This task can be run more than once: at M8 for the
rest, and ad hoc when a task finds a generic fix.

## Read first
- `CLAUDE.md` (constraint 7: the user opens PRs); `docs/plans/03-architecture.md` §6
- Longshot's `CONTRIBUTING.md` in full (after T22d it is the tree's own; before, `git show longshot/main:CONTRIBUTING.md`),
  especially "The rule with no exceptions", "The other non-negotiables", "Before you open an issue or a pull request",
  "Licensing"; `docs/dev/standards.md`; `docs/dev/developing.md` "From claim to merge". (Hookshot's
  `docs/versioning.md` is not in Longshot's tree: find where it says how commits are written.)
- `docs/plans/reports/BLOCKER-T22c-2026-11-23.md` (candidate 13) and `T22c-sixty-fps.md`, `T22d-longshot-sync.md`
- The reports that flagged upstream candidates: `T05-ingest.md`, `T04-game-config.md`, `T07-game-gates.md`,
  `T10-offline.md`, `T11-nvn2.md`, `T14-geometry.md`, `T21-shader-caches.md`

## Candidates (as known at planning time; the reports are authoritative)

| # | Fix | Files | Generic because |
|---|---|---|---|
| 1 | `Pack/ZsDic.pack.zs` optional | `nx2/shader_census.py`, `nx2/prompt_assets.py`, `gpu/vk/vk_game_font.h` | Any game without zstd dictionaries; a romfs mod that removes it |
| 2 | `*.part` and dotfiles ignored by romfs checks | `nx2/make_game.py` or the new check | Robustness |
| 3 | Per-game config module replacing hardcoded build id, languages, names | `nx2/game.py`, `games/`, `nx2/make_game.py`, `nx2/lift.py` | The maintainer has three ports from one pipeline; ask in an issue first whether they want it |
| 4 | Guards on game-specific entry points | `host/hos_main.c`, `gpu/vk/vk_menu.cpp`, `gpu/vk/vk_shader.cpp` | Only with #3 |
| 5 | Offline answers for `nn::ldn`, `nn::nfp`, `nn::friends`, `nn::swkbd` | `host/nn_offline.c` | Any game linking them |
| 6 | NVN2 procs added | `host/nvn_native.c` | Any NVN 21.4.x/22.x game |
| 7 | Geometry-stage support | `gpu/vk/vk_shader.cpp`, Eden front end | Any game with geometry shaders |
| 8 | Draw-time pipeline compile counter in the status line | `gpu/vk/vk_draw.cpp` | Diagnostics |
| 9 | Linux path for the lifter's differential tests (T08a) | `nx2/test_leaf.py`, `nx2/test_insn.py` | Their harnesses use `windows.h`, `VirtualAlloc` and SEH, so the lifter cannot be checked on Linux. The vendored `third_party/a64-kit/tests/insn_test.py` is not edited; say in the PR that a fix there belongs to a64-kit |
| 10 | Built-in font stand-in for `nn::pl::GetBuiltInFontData` (Ounce, Nx) and `RequestLoadNxFont` (T09a) | `host/nn_pl_font.c`, `nx2/host_font.py`, `nx2/build.py`, `third_party/fonts/PROVENANCE.md`, `tests/test_nn_pl_font.py` | Any Switch 2 SDK game that draws its UI with system fonts: no game check, the layout is the SDK's own (`T09a-font.md`) |
| 11 | Source check that the runtime opens no network connection outside a reasoned allowlist (T10) | `tests/test_no_network.py` | Any merge into the runtime; offer it with the finding that the update offer (`host/hos_update.c`) runs in every built folder (`T10-offline.md` A1) |
| 12 | `nn::prepo` offline answers: `GetOverSaveFrequencyLimitEvent` returns a real, never-signalled event, not null (T10) | `host/nn_offline.c`, `tests/test_nn_offline.py` | Any SDK 21/22 game that asks for it; the answer follows the SDK's own implementation |
| 13 | `tests/test_collect_wide.py` builds on macOS: `#undef memcpy` before the fixture's own `#define memcpy` (`<string.h>` already defines it as a macro there, so `-Werror` fails) (T22c) | `tests/test_collect_wide.py` (Longshot's, from `316f9319`) | Any contributor on a Mac; game-free, so the in-game test rule does not apply |

Candidates 1-12 were listed against Hookshot. Step 1 checks each against `longshot/main`: Longshot may have fixed it,
removed the code, or (for 3 and 4, the per-game layer) be a single-game project that does not want it.

## Scope
For each candidate that still applies:
1. A branch `upstream/<short-name>` cut from `longshot/main` (not from `main`), containing only that fix,
   with the `(raiders)` markers removed and no reference to Raiders' data.
2. Tests that run without any dump.
3. A PR description file `docs/plans/reports/upstream/<short-name>.md` in Longshot's format (it passes
   `scripts/check_pr_description.py`).

## Non-goals
- Opening PRs, pushing branches, making the Forgejo account or fork, or commenting on upstream issues: the user does
  these. Longshot's agent tooling (`forge.py`, the test farm, CI sign-ups) is not used by a session.
- Upstreaming anything Raiders-specific (`games/raiders/`, Deck scripts, the plan).
- Splitting hairs: if a fix cannot be justified without Raiders, list it as "kept in the fork" with the
  reason.

## Steps
1. `git fetch longshot`. For each candidate: `git switch -c upstream/<name> longshot/main`, re-apply the fix
   by hand or `git cherry-pick -n` and trim. Check Longshot has not already fixed it, removed the code or replaced the
   file (`git log longshot/main --oneline -- <files> | head`; Longshot renamed `hookshot` to `longshot` and moved
   `docs/development.md` to `gpu/vk/switches.def` and `docs/dev/`). For a fix the game runs, write the issue first
   (step 5's form) asking whether a test on another game is acceptable.
2. Run `python -I -B tests/run_all.py` on the branch.
3. Description: first sentence = why (for #1: "A game folder without `Pack/ZsDic.pack.zs` stops the shader
   census with FileNotFoundError; games of this engine exist without zstd dictionaries"). Then what changed,
   how it was tested (game-free test names; "run on a second Switch 2 title" stated without naming files or
   contents beyond what is needed), and risks. No screenshots from the game unless the change is visual and
   the user supplies and approves them.
4. Commit subject and trailer per Longshot's convention (as `docs/dev/` states it; its changelog tool `cliff.toml`
   reads the subjects).
5. For #3, write an issue text first (`docs/plans/reports/upstream/game-config-issue.md`) describing the
   proposal in ten lines and asking whether a PR is welcome. Do not prepare the big PR until the user
   reports the answer.
6. Give the user, per branch, the steps to publish it: add their Forgejo fork as a remote (push only to it), push the
   branch there, and open the pull request against `MagicBeanDev/Longshot` `main` on `git.magicbean.dev`.

## Acceptance criteria
```bash
git branch --list 'upstream/*'
for b in $(git branch --list 'upstream/*' --format='%(refname:short)'); do
  git diff --stat longshot/main...$b | tail -1
  git diff longshot/main...$b | grep -ciE "raiders|0400380020056000|abb30e2f"      # 0 for every branch
done
ls docs/plans/reports/upstream/
```
Each branch passes `python -I -B tests/run_all.py` (show the summary line per branch).

## Report
`docs/plans/reports/upstream/README.md`: a table of candidates (branch, state: ready / kept in fork /
already upstream / waiting for the maintainer's answer), and the commands for the user.

## Change log
- 2026-11-23 (`reports/BLOCKER-T22c-2026-11-23.md`): upstream is Longshot, not GitHub's Hookshot (gone). Branches are cut
  from `longshot/main`; PRs go from the user's fork on Longshot's Forgejo; Longshot's rules (a change the game runs is
  tested in its game, a performance change shows a measured gain) are added; candidate 13 (T22c's macOS test fix).
