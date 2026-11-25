# T26 · Storage cleanup on the Deck and the Mac

**Milestone:** M9 (wrap-up) · **Depends on:** every other task: T24 (the game folder and the AppImage it built), T25,
and any task added after this file was written. **This is the last task.** · **Machine:** Mac + Deck

## Context
Development left a lot of storage behind. Measured 2026-11-24 (planning, read-only `du`/`df`; the session re-measures):

**Deck** (`/home`: 465 G, 295 G used, 171 G free):

| Path | Size | What (verified by name; origin inferred from the task that made it) |
|---|---|---|
| `~/raiders/work/runs/` | 95 G | 224 fetched runs: screenshots, frame logs, time logs |
| `~/raiders/work/t21_caches/`, `t21_mesa/`, `t21_steamcache/` | 9.5 G | T21 cache experiments |
| `~/raiders/work/t12_moved_tmp/`, `t12_precaches/`, `t12_census/`, `t12_mesa_cache/` | 8.8 G | T12 shader census |
| `~/raiders/work/sa/` | 5.2 G | the standalone lift and build (today's game binary is `sa/build/longshot`) |
| `~/raiders/work/objcache/`, `lag_ab/`, `t22_samples/`, the rest of `work/` | ~3.5 G | build cache, A/B runs, profiles, 30+ `t1*_save_*` snapshots |
| `~/raiders/deps/` | 2.8 G | T03's dependencies for the container build |
| `~/raiders/dump/` | 13 G | the Deck's copy of the dump (constraint 2: the user's to delete, see step 6) |
| `~/raiders/src/`, `~/raiders/vk-work/` | 96 M | synced source tree, renderer build |
| Distrobox `raiders-build` + image `ubuntu:22.04` | 1.5 G | T03's build container (`~/.local/share/containers/storage`) |
| `~/.local/share/splatoon-raiders-setup-venv/` | 83 M | dated 2026-11-12; origin **unknown** |
| `~/zig/` | ? | dated 2026-11-12; origin **unknown** (a toolchain for this work?) |
| `~/.cache/hookshot-builder/` | 4 K | upstream builder cache |
| `~/.cache/mesa_shader_cache/`, `~/.local/share/Steam/steamapps/shadercache/3757054675/` | 363 M, 126 M | driver caches: Mesa's is shared with every game; Steam's is the shortcut's. **Keep** |
| `~/.local/share/raiders-recomp/` | 20 K | the user's saves. **Keep** |

`~/Games/raiders` did **not** exist at planning time: the game was played from the dev build
(`scripts/deck/steam_launch.sh` runs `work/sa/image/image.bin` with `--romfs ~/raiders/dump/romfs`). T24 makes the real
game folder; until it exists and plays from Gaming Mode, nothing under `~/raiders` can go.

**Mac** (`/System/Volumes/Data`: 460 G, 94% full, 27 G free):

| Path | Size | What |
|---|---|---|
| `work/runs/` | 92 G | fetched runs (frame logs up to 3.6 G each, 8,138 PNGs ≈ 7.9 G) |
| `work/sa/`, `work/t22/`, `work/raiders_shaders.bin`, `work/image*`, `work/modules`, the rest | ~3 G | lifts, profiles, census, logs |
| `work/t22b/t22b_fixed_step.patch` | small | T22b's parked option A: **our own code, not in git**. Keep (step 3) |
| `refs/Hookshot/` | 34 M | study clone; GitHub's Hookshot is gone, the fork's history has it |
| `.venv/` | 99 M | Python environment for the tools and tests |
| `~/Documents/Fall 2026/raiders-spike/` | 257 M | planning-time spike outside the repo (`patches/`, `results/`, `deck/`); may hold game data |
| a stale git worktree under `/private/tmp/claude-501/…/scratchpad/ls` (detached `8aa5ab87`) | 66 M | left by an earlier session (`git worktree list`) |
| `/Users/nick/Downloads/Splatoon Raiders Switch 2 NSP BASE GAME/` | 13 G | the dump (constraint 2: the user's to delete) |

The goal, in the user's words: anything not in use goes from the Deck, leaving **only what is needed to run the game**;
clean up the Mac too.

## Read first
- `CLAUDE.md` (constraints 1, 2, 5, 7); `docs/plans/04-steam-deck.md` §5 (disk layout: the romfs is **hard-linked**
  into the game folder when both are on one filesystem, `make_game.py:1001`)
- `docs/plans/reports/M8-packaging.md` (T24): the game folder, the AppImage, what an AppImage rebuild reads from
  `~/raiders/work` (T22's hot list and PGO profiles), the Gaming Mode launch options
- `docs/plans/reports/T21-shader-caches.md` (which caches the game uses at start), `T16-saves.md`,
  `deck-environment.md` (T03: what `setup.sh` installed and where)
- `scripts/deck/lib.sh`, `setup.sh`, `steam_launch.sh`; the memory note on save backups (the real save is rewritten by
  runs without `--user-from`)

## Scope
1. A **manifest** of every place this project used storage, on both machines, each line with: path, size, which task
   made it, and a verdict **keep / delete / user's call**, with the reason.
2. Proof that the kept set alone runs the game from Gaming Mode on the Deck.
3. After the user approves the manifest in chat, removal of the **delete** lines; the **user's call** lines are left to
   the user with the exact command for each.
4. Before/after free space on both machines, and how to bring the development setup back if it is ever needed.

**Kept on the Deck** (the default; the session confirms each by evidence, step 2):
- the game folder from T24 (`~/Games/raiders` or wherever T24 put it): `bin/`, the env and options files, its caches;
- the AppImage (rebuilds the game after a fork update; the user may drop it);
- `~/.local/share/raiders-recomp/` (saves) and one dated copy of the current save inside it (`backup-YYYY-MM-DD/`);
- the Steam shortcut, its shader cache, Mesa's cache;
- any file T24's report says the AppImage build reads (hot list, PGO profile), moved to the place that report names;
- the dump copy, unless the user deletes it (step 6).

## Non-goals
- Deleting the dump, on either machine, by the session (constraint 2). The session measures what deleting it would free
  and gives the user the command.
- Touching anything this project did not make: `emudeck`, `ES-DE`, `homebrew`, `lsfg`, `sdgyrodsu` (dated 2024),
  `Projects`, `dot-steam.bak.*`, Heroic, itch.io, other games' caches, Steam's own settings. An item whose origin stays
  unknown is the user's call, never a delete.
- Deleting the git repository, its branches or history, `docs/`, or anything in git. `git gc` is not needed (74 M).
- Deck system settings (SSH, the `deck` password, Desktop/Gaming Mode defaults): the user's (constraint 7). The session
  only lists what T03 changed and the commands to undo it.
- Clearing shared caches (pip's, Homebrew's, Mesa's) beyond naming them.

## Steps
1. **Preconditions.** Every task in `tasks/README.md` is done or closed by the user; the branch for this task is cut from
   `main` with nothing uncommitted. Ask the user in chat to confirm development is over (or which pieces they want kept
   for later, e.g. the Mac's `.venv` and `refs/` for future upstream merges). Record `df -h` on both machines.
2. **What the game really uses (Deck).** Read the shortcut's launch options (Steam's `shortcuts.vdf`, read-only) and
   check they point at the T24 game folder, not at `~/raiders` or `steam_launch.sh`. Then, during a Gaming Mode run the
   user starts, list from SSH what the process holds open:
   ```bash
   p=$(pgrep -x longshot); ls -l /proc/$p/fd /proc/$p/cwd /proc/$p/exe; awk '{print $6}' /proc/$p/maps | sort -u
   ```
   Any path under `~/raiders` there is a blocker for deleting it: fix the launch (or write a blocker report), do not
   delete around it. Check the hard links: `stat -c '%h %i' ~/raiders/dump/romfs/<a file> ~/Games/raiders/<same file>`
   and `du -sh ~/raiders/dump ~/Games/raiders` (one `du`: shared inodes count once). That tells what deleting the dump
   copy would really free (**inferred** at planning: little, if hard-linked).
3. **Save what is ours.** On the Mac, list files under `work/` that are our own code or notes, not game-derived
   (`find work -name '*.patch' -o -name '*.diff' -o -name '*.md'`; at planning: `work/t22b/t22b_fixed_step.patch`).
   Read each; one with no game code or text goes to the user's choice: a branch `parked/<name>` in git, or a folder they
   name outside `work/`. On the Deck, copy the current save (md5 it first) to
   `~/.local/share/raiders-recomp/backup-YYYY-MM-DD/`; the `t1*_save_*` snapshots in `work/` are older states and go.
4. **Manifest.** Measure every candidate from Context again, plus anything new (`du -xh --max-depth=2 ~ | sort -h | tail
   -40` on the Deck; on the Mac `du -sh work/* refs .venv build-linux` and the paths above). Resolve each **unknown**:
   `~/zig` and `splatoon-raiders-setup-venv` (look for them in the reports and `scripts/`; `ls -la --time-style=full-iso`;
   what is inside), exported Distrobox launchers (`~/.local/share/applications/raiders-build-*`, `~/.local/bin`), extra
   test shortcuts in Steam, `/tmp/squashfs-root` from T24's check, `raiders-spike/` (list it; game data there makes it
   a delete). Write the manifest into the report and show it to the user as a table. **Stop and wait for the user's
   approval in chat.** Approval is per batch (Deck work, Deck container, Mac work, Mac other); the user may strike lines.
5. **Remove the approved lines.**
   - Deck (no trash over SSH: `rm` is permanent, so only after the approval): stop anything running from the container
     first; `distrobox stop raiders-build && distrobox rm raiders-build`; `podman rmi docker.io/library/ubuntu:22.04`;
     `podman system df` shows nothing left; then `rm -rf` of the approved paths under `~/raiders` **except
     `~/raiders/dump`**, then the other approved paths. Never a wildcard over `~` or `~/raiders`; one named path each.
   - Mac: move the approved paths to the Trash (Finder, or `trash` if the command exists), not `rm`, so the user can
     still recover them; the user empties the Trash. `git worktree remove --force <stale path>` then `git worktree prune`.
     `work/` itself stays as an empty folder (the tools expect it; it is ignored).
6. **The user's call lines.** Give the user, each in its own block: the size it frees and the exact command, e.g.
   deleting the Deck's dump copy (`rm -rf ~/raiders/dump && rmdir ~/raiders`), the Mac's dump folder, `.venv`/`refs`,
   and the T03 system changes to undo (disable SSH if they enabled it only for this: `sudo systemctl disable --now sshd`;
   the session cannot run it and should say that ending SSH ends this task's access). Warn: without the dump, the game
   cannot be rebuilt after a fork update until the user dumps it again.
7. **Check.** The user plays from Gaming Mode: starts, the save continues, quits to Steam. Then `df -h` on both machines.

## Acceptance criteria
```bash
ssh $DECK_HOST 'distrobox list; podman images; ls ~/raiders 2>&1; du -sh ~/raiders 2>/dev/null; df -h /home | tail -1'
# no raiders-build; no images; ~/raiders holds only dump/ (or is gone, if the user deleted it)
ssh $DECK_HOST 'ls ~/Games/raiders/bin/longshot ~/.local/share/raiders-recomp/save; ls ~/.local/share/raiders-recomp/backup-*'
du -sh work; ls work | wc -l          # Mac: empty or only what the user asked to keep
git worktree list                     # only the main checkout
git status --short                    # nothing but this task's report
```
User check: launch from Gaming Mode, continue the save, quit. This is the M9 exit.

## Report
`docs/plans/reports/T26-storage-cleanup.md`: the manifest (path, size, task, verdict, reason; names and sizes only),
free space before and after on each machine, the user's-call lines and whether the user ran them, where any kept
patch went, and **how to come back**: `scripts/deck/setup.sh`, `sync.sh`, `build.sh --full` and the Mac's `.venv`
command from `CLAUDE.md` rebuild everything deleted here, given the dump.
