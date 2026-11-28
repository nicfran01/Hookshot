# T22d · Upstream sync with Longshot: sessions 1, 2 and 4 (steps 0-7)   (2026-11-24, 2026-11-26/27)

The fork now merges from Longshot, Hookshot's continuation. This report covers the task's **session 1** (steps 0-3: the merge
committed with Longshot's side in shared files and our lookups, gates and names re-applied), **session 2** (step 4: our
Raiders fixes onto the new replay, one commit each; "Step 4" below) and **session 4** (steps 5-7: the Mac suite, the Deck
build, the route, picture, offline and save checks, the open points, the plan text, the user check; "Session 4" below).

**Short answer (session 4).** The synced build builds, boots, plays the T17 route with 0 skipped frames and 0 device lost, keeps
the picture (gear menu by pixels, `ui3s`'s region check, the HUD and ground by eye), stays offline and leaves the save alone.
The beach tutorial keeps health at 100/100 on Longshot's occlusion queries. The user's check passed: the hub and a level look
as before, sound in step, a `Gadget_*` movie, save and continue. **But it is 15-25% slower on the route: 41.9-46.3 fps against
the pre-sync build's 54.1-57.7** (57.7 from the pre-sync binary on the same Deck the same day), noticeable in play, and the
extra cost grows with the draws a frame (about 3 ms at 1,000). 14 A/B runs did not find why ("The route is slower", below).
T22c starts from that.

Every claim is **verified** (the command, file or log line named) unless it says **inferred** or **unknown**.

## The pin

- `git fetch longshot` on 2026-11-23 moved `longshot/main` from `90fae88c` (the blocker report's) to
  **`8aa5ab876d7cc3d5a19850f3cf7f29b2172c1863`** (2026-11-24 03:26 UTC, "fix(release): .tooling-rev at Tooling#32 ..."), 1,252
  commits after `78e1112` (`git rev-list --count`). The task did not chase newer commits after that.
- The dry run at the new pin (`git merge-tree --write-tree HEAD 8aa5ab87`) gave the same 40 files as the blocker report: 30
  content, 8 modify/delete, 2 rename/delete.
- Branch `task/T22d-longshot-sync` from `main` at `72ada26f`, where `main` already equalled `task/T22c-raiders-sixty-fps`
  (step 0 was done).

## Step 1: pre-sync references

| Reference | Command | Result |
|---|---|---|
| Inventory | `git diff --stat 78e1112 HEAD -- host gpu nx2 scripts tests` | 109 files, +9,710 / -173. 55 upstream files modified, 73 files added (outside `docs/plans`, `spikes`, `CLAUDE.md`). Each modified file's diff kept in `work/t22d/ours/` (our own source, no game data) |
| `ui3-pre` (picture) | `scripts/deck/run.sh ui3-pre 330 --window --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 HOS_WINDOW_SIZE=1280x720 RX_VK_FRAMELOG=framelog` | `stopped at the time limit`, 55 screenshots, 0 `skips a frame`, 0 `device lost` |
| `ui3-pre` regions | `scripts/framelog.py work/runs/ui3-pre/framelog --regions 60` (the pre-sync script) | 13,834 eligible triplets; HUD bottom left 71 (5.1 per 1,000), counter 33 (2.4), bottom centre 112 (8.1), middle 87 (6.3); 36+ block events 0; world 1-2 36.1, 3-8 7.7, 9-35 2.4, 36-144 0.0 per 1,000. T17c's UI criterion holds (5.1 ≤ 2 × 8.1) |
| `gear-pre` (gear menu, still) | `run.sh gear-pre 120 --window --net-check --user-from ... -- HOS_INPUT_SCRIPT="30:ZL+ZR/500,35:ZL+ZR/500,40:ZL+ZR/500,80:PLUS" HOS_HANDHELD=1 HOS_WINDOW_SIZE=1280x720 RX_VK_SHOT_EVERY=300` | 19 shots, 0 skipped frames, 0 device lost. The run ended normally on the Deck, but `run.sh` exited non-zero (fixed below); fetched with `fetch.sh` afterwards |
| Offline | the same run's `net.txt` | `# net-check: 24 samples every 5 s, 0 failures` (no non-loopback socket) |
| Performance | none run | T22c's `c60-base1`-`3` are the pre-sync baseline, as the task says |
| Save | `md5sum ~/.local/share/raiders-recomp/save/*/save.dat` before and after | `6030255b7a97b10397ffb41148fad20c` both times |

Both runs and their framelog and shots stay in `work/runs/` (game output, never committed).

## Step 2: Longshot, read before merging

### Network: every place that opens a connection, and how each is kept off for Raiders

| Place | What | For Raiders |
|---|---|---|
| `host/hos_update.c` (our allowlisted update check) | gone from Longshot | nothing to keep off; the two allowlist entries are removed, and `HOOKSHOT_NO_UPDATE_CHECK=1` is dropped from `scripts/deck/run.sh` and `steam_launch.sh` |
| `host/control.c` | the control bridge: an AF_UNIX socket in a private folder, opened only when `HOS_CONTROL` names a path | local IPC, opt-in: allowed in `tests/test_no_network.py` with that reason |
| `host/hos_crash_dialog.c` | the crash window. "Report automatically" posts the report to Longshot's `/telemetry/crash` with the system's curl when the player presses Send; "Report manually" opens Longshot's issue form in the browser | **gated**: `hos_crash_watch_start` returns for any game but Ocarina before it spawns anything. A crash stays in `bug-reports/` |
| `gpu/vk/perf_curl.cpp`, `perf_report.cpp` | performance statistics: posted by the game with curl once Longshot's launcher ticks `send=1` and stamps `perf_reports=` | **gated**: `perf_report_init` returns false for another game; `nx2/make_game.py` writes no `crash_reports=`/`perf_reports=` address into a game folder whose config says `UPSTREAM_REPORTS = False` (Raiders) |
| `host/discord_rpc.c` | Discord status (local IPC) | the existing gate re-applied (`hos_game_is("oot")` before `HOS_DISCORD`) |
| Python: `nx2/perf_report.py` (the launcher's sender), `scripts/longshot_bridge.py` (the Test Farm), `scripts/devtools/update.py`, `scripts/helpers.py`, `scripts/tools.py`, `scripts/check_pr_description.py` | developer and launcher tools; none is run by the game or by `scripts/deck/` | not used by this project's runs (**inferred** from `scripts/deck/*.sh`, which call only `nx2/lift.py`, `nx2/build.py`, `nx2/make_game.py`) |
| The Insert menu's Bug report, the pipeline-list page | write a local file whose text names Longshot's issue page; the pipeline page can open a browser on the player's click | no connection of the game's own; recorded, not gated |

`tests/test_no_network.py` was extended (see step 3). Its old pattern missed both curl uploads, because they name curl by
path (`"/usr/bin/curl"`, `L"\\curl.exe"`) and not as a command line.

### Ocarina-only code that runs for any game

Longshot is one game, so it adds code at Ocarina's fixed addresses without a gate. Each item below was checked by its callers
(`work/t22d/oot_callers.py`: callers in `host/`/`gpu/` against the calls `nx2/oot_patches.py` inserts).

| Code | Why it reaches Raiders | Gate |
|---|---|---|
| `host/hos_main.c`: 20 `hos_oot_*` entry points (11 new: trace_save, cct_speed, stats, state, current_map, destination, teleport_ask/result/cancel, age_ask, player_seen(_ns), opening) | the control bridge, the input movies and the Discord activity call several | `if (!hos_game_is("oot")) return[ 0];` first, each |
| `host/oot_menu.c`: the Linux builds' `hos_oot_menu_focus`, `hos_oot_menu_tick` (guest reads at Ocarina's vtables), `hos_oot_menu_sprint_active` | the Deck builds the Linux variants, which had no guard | guarded |
| `host/oot_autoload.c` `hos_oot_autoload_input` (the Skip title row) | `nn_hid.c` calls it every frame: it would press A every few seconds until Ocarina's player appeared | guarded, and its two helpers |
| `host/oot_sprint.c` `hos_sprint_input` | `nn_hid.c` filters the buttons through it every frame | returns the buttons unchanged for another game |
| `host/hos_wide_ui.c` `hos_wide_ui_tick` | `rx_backend.c` calls it each present (its panes are noted only by Ocarina's patched C, so inert: a second wall) | guarded |
| `host/nn_os_sync.c`: `c->x[30] == 0x834a3084` and `== 0x81207a6c` in the SDK's message-queue and event waits | any game's waits | gated on the game before the address compare |
| `host/hos_thread.c` `0x8348c770` in `GetSystemTick` | any game's clock reads | our T22 gate re-applied |
| `gpu/vk/vk_replay.cpp` `readback_late_wanted`: the 0x3980 culling-camera block late on every PC, and `newest` on a handheld | rests on how Ocarina reads its results; Raiders' occlusion reads (T13/T17) need their wait | default only for Ocarina; `RX_VK_READBACK_LATE` set still works for any game |
| `gpu/vk/menu/sim_turf.cpp` tick | every 250 ms it reads Ocarina's manager at `0x84e42540` and may edit guest resources | returns for another game |
| `scripts/profiling/analyses.py` hot list (`perf.py hotlist`) | appends Ocarina's zstd decoder addresses for any game (our T22 fix, re-applied in the new tool) | gated on the game (`tests/test_hotorder.py`) |
| `nx2/make_game.py`: `assets/profiles/` hot list and renderer profile, `assets/pipeline_states/` | made from Ocarina's play | `SHIPPED_PROFILES = False` and `STATE_LIST` in `games/raiders/game.py`; the checkout's own `work/` lists still used |
| `nx2/lift.py`, `nx2/chunks.py`: `oot_patches` at import, `oot_fov`, `oot_shadow`, `oot_shadow_fit`; the text edits now run on every lift | the patches and their address lists for any game | the per-game layer extended (step 3) |
| Left as upstream wrote them | the rest of Longshot's `host/oot_*.c` (high fps, heap retry, voice, shadows, fov, barrier, text size, OCB hold, damaged-file stand-ins by Ocarina's file names), `grass_distance.h` (a shader hash) | reached only from Ocarina's patched C, which Raiders' lift never inserts (`games/raiders/patches.py`), or keyed by Ocarina's names: inert (**inferred** from the callers) |

### Deck defaults Longshot changed (`gpu/vk/device_policy.h`)

| Default | On the Deck | Raiders |
|---|---|---|
| `RX_VK_GPU_CLOCK` (`gpu_clock_peak`) | on (amd + Deck APU) | kept for now; step 6 measures it (two interleaved pairs) |
| `readback_late_newest` | on (handheld) | off for Raiders by the game gate above |
| render thread Auto | off (`auto_render_third` only at 4 CPUs or fewer) | unchanged |
| `acquire_ahead`, `RX_VK_READBACK_EARLY` (pools without mirrors) | on | generic replay behaviour: kept, measured in step 6 |
| `QueryMemoryInfo` "used" now counts the heap and mapped pages (`host/hos_mem.c`) | any game | generic Horizon behaviour; T20's memory figures are to be re-checked in step 6 (**unknown** effect on Raiders) |

### Agent files and where `CLAUDE.md` overrides them

- `AGENTS.md` asks a session to: read Tooling's `AGENTS.md` (a clone of `MagicBeanDev/Tooling`, `mise run setup`); suggest
  installing the `magicbean` Claude Code plugin; run builds and runs through `dev.py queue`; open pull requests with
  `forge.py pr create --tested-in-game` and mark them ready; post claims and results to the team chat; ask the Test Farm.
- The skills: `prior-work` (search Longshot's forge and team chat before work), `fix-with-test` (a failing test first, then the
  fix), `measure` (`dev.py ab` interleaved runs), `release-benchmark` (release AppImages, 1080p and 4K).
- `CLAUDE.md` now says it wins: every outward-facing step (Tooling's setup and `forge.py`, the chat, the Test Farm, CI or
  plugin sign-ups, opening or readying a pull request) is prepared for the user instead. The code rules that agree with ours
  (a game-free test, tests read sources by text, `python -I`) still apply.

### Tooling

- `requirements.txt`: the same pins (lz4 4.4.5, numpy 2.5.4, capstone 5.0.9, unicorn 2.1.4, zstandard 0.25.0) plus
  `-r nx2/prompt_requirements.txt` (build-time only).
- `scripts/linux/deps.sh`: 193 lines changed (`git diff --stat 78e1112 8aa5ab87`), among them no Tk in the AppImage's
  Python, SDL2 only for the tools part, and a sysroot. Whether the Deck needs `scripts/deck/setup.sh` again is for step 5
  (**unknown**).
- `mise.toml` (new): Longshot's task runner. Not used here.

## Step 3: the merge

`git merge --no-ff --no-commit 8aa5ab87`: 40 conflicts, all resolved (`git diff --name-only --diff-filter=U` empty, no
markers). Rule: Longshot's side in shared files, then our lookups, gates and names re-applied, each marked `(raiders)`; our
Raiders fixes inside the replay and the other runtime files wait for step 4.

### The conflicts and how each was resolved

| File | Resolution |
|---|---|
| `.github/workflows/linux-appimage.yml`, `windows-builder.yml`, `release.yml.disabled`, `vulkan-dlss.yml.disabled` | removed: Longshot has no `.github/workflows/`. `source-regressions.yml`, which we never changed, went with the merge: whether it would run Longshot's suite unchanged on GitHub's runners cannot be checked without a push (its steps pin Hookshot-era dependencies), so the fork keeps no workflow. None can publish a release |
| `docs/development.md` | removed; our rows went to `gpu/vk/switches.def` (below) |
| `readme.md` | removed; the fork's section is now at the top of Longshot's `README.md` (credits below it unchanged) |
| `scripts/framelog.py` | removed; ours kept as `scripts/raiders_framelog.py` |
| `scripts/hotlist.py`, `scripts/prof.py` | removed; see the tools below |
| `tests/parallel_rb_refresh_test.cpp` | removed (Longshot's); our T17a lines go with T17a in step 4 |
| `.gitignore` | Longshot's, with our three lines (`refs/`, `.venv/`, `.DS_Store`) |
| `host/discord_rpc.c`, `host/hos.h`, `host/nn_applet.c` | Longshot's; the Discord gate, the title lookup and `hos_handheld_profile` re-applied |
| `host/hos_main.c` | Longshot's whole; re-applied `hos_game_is`, `hos_game_window_title`, `hos_game_data_dir_name` (fallbacks now `Longshot`, `longshot`), the per-game saves folder and the Ocarina-only move (T16), the 16 KB env-file lines (T16), and 20 entry gates |
| `host/hos_thread.c`, `host/nvn_native.c` | Longshot's whole; the `0x8348c770` gate (T22) and the `NVN_DEVICE_INFO` lookup (T11) re-applied. T19's TLS slots, T22b's clock hook and T17b's pool log: step 4 |
| `host/nn_audio.c`, `host/hos_sdl.c`, `host/posix/win32_posix.c` (T18), `host/nn_vi.c` (T22b), `host/nn_video.c` (T19) | Longshot's whole; ours (fixes only, no lookups) in step 4 |
| `gpu/vk/vk_replay.cpp`, `vk_draw.cpp`, `vk_draw.h`, `vk_memory.cpp` | Longshot's whole; re-applied T07's default-skip gate (`vk_draw.cpp`); new readback gate (`vk_replay.cpp`). T14-T17c, T21, `level-lag-and-smear`, `gpu-hang-level-load`: step 4 |
| `gpu/vk/vk_api.h`, `vk_menu.cpp` | Longshot's; `HOS_OPT_GAME_OOT = 4089`, `cheats_on`, `row_shown` (also hides Longshot's transition-autosave row), `menu_option_set` re-applied. `MKWVK_API_VERSION` stays Longshot's 45 (an option id, no field) |
| `gpu/vk/vk_shader.cpp` | Longshot's; our `oot_visual` gate dropped: Longshot removed `oot_visual` (`GONE(RX_VK_OOT_VISUAL, ...)`) |
| `nx2/lift.py`, `nx2/chunks.py`, `nx2/standalone.py` | resolved block by block, then the per-game layer re-fitted to Longshot's lift (below) |
| `nx2/build.py` | Longshot's; the font stand-in (`host_font.write`) re-applied. Our T22 `pgo_posix.c` line dropped: Longshot's `host/pgo_rt.c` now handles ELF (its own comment); to confirm with an `RX_PGO=gen` Deck build before T22 data is remade |
| `nx2/make_game.py` | Longshot's whole; re-applied: the version check through the game (three places), the romfs floor, `PERF_FILES` and the profile, the state list, the languages, `--profile deck` writing `longshot_env.txt`, `games/` in the lift key. New: `SHIPPED_PROFILES`, `UPSTREAM_REPORTS`, `LONGSHOT_GAME` in the lift key, and `games/*.py` hashed by the key's walk (Longshot's walk follows import statements, and `games/` is loaded by path) |
| `nx2/prompt_assets.py` | Longshot's; the optional `ZsDic.pack.zs` (T05) and the missing-font exit re-applied |
| `nx2/test_leaf.py` | both sides: Longshot's timing lines, then our POSIX harness's `#ifdef _WIN32` |
| `tests/test_env_file.py` | Longshot's; T16's long-line checks re-added (passes) |
| `tests/pipeline_play_cache_test.cpp`, `test_pipeline_play_cache.py` (T21), `test_present_trace.py` (T22b) | Longshot's; ours with their fixes in step 4 |

The block-by-block helper first dropped our `#ifdef _WIN32` in `nx2/test_leaf.py`, where both sides were needed. After that,
every block resolved that way was re-read against both sides.

### The per-game layer on Longshot's lift

- `games/<id>/patches.py` now answers `install(L, img, main_build)`, `supported`, `touches(text)`, `mentioned_addresses()`,
  and `TEXT_EDITS`. Ocarina's runs `oot_wide`, `oot_fov`, `oot_shadow`, `oot_shadow_fit`, `oot_jitter` in Longshot's order;
  Raiders' does nothing.
- `nx2/game.py use(cfg)` sets `LONGSHOT_GAME` so the lift's worker processes see the same game; `game.touches` and
  `game.mentioned_addresses` are what Longshot's lift registers at import (`fastfp.set_patched`, `local_regs.install`).
- `chunks.edit_c(..., patches=)`: Ocarina's text edits (`patch_file`, `report`, `output_size_file`, `check_output_size`) only
  with `TEXT_EDITS`; the page-mark groups for every game.
- `LIFT_PATCHES` must be `games.<id>.patches`: a module path built at run time (`+ ".py"`) made Longshot's lift key hash every
  lift module whole (`PY_MADE`), so a comment edit would have re-lifted.

### The rename

- Ours follow Longshot: `HOOKSHOT_GAME` → `LONGSHOT_GAME`; `hookshot_env.txt`, `hookshot_log.txt`, `hookshot_vk.so`,
  `hookshot` (the executable, its process name), `hookshot-guest`, `.hookshot_*`, `HOOKSHOT_JOBS`, `HOOKSHOT_FFMPEG`,
  `HOOKSHOT_SDL2`, `HOOKSHOT_KEEP_BUILD_FILES`, `HOOKSHOT_VULKAN_HEADERS`, `HOOKSHOT_SPIRV_HEADERS` → the `longshot` names
  (each checked in Longshot's own code first). 87 lines by script (`work/t22d/rename_ours.py`, only lines not in
  `longshot/main`), the rest by hand. `games/oot/game.py`: `TITLE = "Longshot"`, `DATA_DIR = "longshot"`, `EXE = "longshot"`;
  Raiders' `EXE = "longshot"` until T24.
- Our title array is now `hos_game_cfg_title`: Longshot added a function `hos_game_title()` (the window's title from
  `longshot_title.txt`), which falls back to ours.
- `git grep -nE 'hookshot|HOOKSHOT' -- host gpu nx2 scripts tests games CLAUDE.md`: **81** hits.
  - 80 are lines of `longshot/main` itself: `scripts/longshot_saves.py` (16) and `tests/test_longshot_saves.py` (36), which
    import Hookshot saves; `(hookshot)` provenance marks in `host/mods.c` (4), `cheats.c`, `restbl.c`/`.h`, `zs.c`,
    `hos_mem.c`, `hos_main.c`, `nn_vi.c`, `rx_backend.c`, `gpu/vk/vk_menu.cpp` (2), `vk_memory.cpp`, `nx2/exefs_patches.py`,
    `image.py`, `fastfp.py`, `make_game.py` (2), `standalone.py`; Ocarina's item, the hookshot (`host/audio_source.h`);
    the job queue's process names (`scripts/devtools/jobqueue.py`); `tests/test_setup_tool_merge.py` (2),
    `test_exe_icon.py`, `test_mods_sizes.py`, `test_handle_table_arrays.py`. History and credits keep the old name.
  - 1 is ours: `gpu/vk/ub_index.h`'s `(hookshot)` header, part of `level-lag-and-smear`, which step 4 ports or drops.

### Switches (`gpu/vk/switches.def`)

Rows added for ours that the tree reads now: `HOS_BUILTIN_FONT`, `HOS_POOL_LOG`, `HOS_RAIDERS_TIME_LOG`, `RX_VK_OCC_LAG`,
`RX_VK_OCC_REAL`. `HOS_FPS_CAP` gets its row with T22b's port (its read is not in the tree now).
`tests/test_switch_table.py`: `ok: 808 switches ..., 144 removed, 816 names read`.

### The tools after the sync (for the pending tasks' commands)

| Before | After |
|---|---|
| `scripts/framelog.py <log> --regions <s> [--span A-B]` | `scripts/raiders_framelog.py` (the same arguments). On `ui3-pre`'s framelog its output is byte for byte the old script's (`diff`: same) |
| `scripts/framelog.py <log> [out.png]` (flashes alone) | `scripts/flash.py framelog <log>` (Longshot's), or `raiders_framelog.py` |
| `scripts/crit.py <samples>` | `scripts/perf.py threads <samples>` |
| `scripts/vkprof.py <samples>` | `scripts/perf.py renderer <samples>` |
| `scripts/prof.py <stacks>` | `scripts/perf.py stacks <stacks>`; our T22 `elf_name` fix is in Longshot already (`scripts/profiling/symbols.py` keeps the whole demangled name) |
| `scripts/hotlist.py <samples> <out>` | `scripts/perf.py hotlist <samples> <out>` (our Ocarina gate re-applied) |
| `scripts/hotorder.py` | kept (ours); it now reads symbols through `scripts/profiling/symbols.py` |
| `hookshot_log.txt`, `hookshot_env.txt` | `longshot_log.txt`, `longshot_env.txt` (`longshot_env.txt` takes no paths; `HOS_ENV_FILE` takes anything) |

The pending tasks' text (T22c, T23, T24, T25) is step 7's and is not edited yet. `CLAUDE.md` is: the remote and the merge
command, the new names, `switches.def`, and the agent-file rule.

### Other changes in this step

- `scripts/deck/run.sh --net-check`: `grep -c ' FAIL '` exits 1 when it counts 0, which made a clean run end with an error
  (seen in `gear-pre`); `|| true` added.
- Tests updated for the new shapes (ours unless said): `test_game_gates.py` (29 guarded entry points, the new gates),
  `test_lift_game_patches.py` (the new interface), `test_game_config.py`, `test_save_paths.py` (the shim knows Longshot's
  helpers), `test_nvn_device_info.py`, `test_make_game_perf_files.py` (plus the shipped-profile rule), `test_ship_state_list.py`
  (Longshot's file, our test), `test_hotorder.py`, `test_framelog_regions.py`, `test_deck_scripts.py`, `test_no_network.py`
  (two gate checks, the curl-by-path pattern; it fails with the crash gate removed: checked), and Longshot's
  `test_lift_cache.py` (`nx2/game.py`'s path loads, with the games' files required in the key).
- `third_party/fonts/PROVENANCE.md` keeps our note; `scripts/check_third_party.py`: `third_party: 17 parts as their notes say`.

## Step 4 checklist: our Raiders fixes against the new tree

Session 1's table, as session 2 left it. "Ported": re-applied onto Longshot's code, its test passing on the Mac. "Dropped":
Longshot solved the same problem, shown by its code and its own test. Commits are on `task/T22d-longshot-sync`.

| Fix | Where it was | Now | Commit |
|---|---|---|---|
| T04-T07 per-game layer, lookups, gates | `nx2/`, `host/`, `gpu/vk/` | **ported** (step 3) | `a1f5316b` |
| T11 NVN device info | `nvn_native.c` | **ported** (step 3) | `a1f5316b` |
| T13/T17 occlusion counts | `gpu/vk/vk_occlusion.cpp` (ours) | **ported onto Longshot's queries**; our collector removed | `f118f907` |
| T14 geometry | none | **nothing to port**: T14 was skipped with no code (`99aeeae5`, `T14-geometry.md`); session 1's "open" was wrong | — |
| T15 handheld Npad style | `nn_hid.c`, `nn_applet.c` | **ported** (step 3) | `a1f5316b` |
| T16 saves folder, env lines | `hos_main.c` | **ported** (step 3) | `a1f5316b` |
| T09a built-in font stand-in | `build.py`, `host/nn_pl_font.c` | **ported** (step 3) | `a1f5316b` |
| T17 headless frame log | `vk_replay.cpp` | **dropped**: Longshot's `60a4b84c`; our test kept on its names | `a3a03401` |
| T17a UI: copies as submitted | `vk_draw.cpp`, `vk_memory.cpp`, `vk_internal.h` | uniform half **onto Longshot's snapshot**, storage half **ported** | `ae8f362c` |
| T17b missing ground: every pool | `vk_memory.cpp` | **ported** (the fix; the pool logs not) | `73cf4c51` |
| T17c world flicker: met-wait capture | `vk_replay.cpp` | **dropped**: Longshot's `999102a6` | `91c24bc9` |
| `level-lag-and-smear` (ub index) | `vk_replay.cpp`, `gpu/vk/ub_index.h` | **ported** | `afac2e9c` |
| `gpu-hang-level-load`: Raiders' default skip | `vk_draw.cpp`, `raiders_skip.h` | **ported** | `21d6d096` |
| `gpu-hang-level-load`: the stall watch | `vk_draw.cpp`, `stall_watch_policy.h` | **ported** | `f88589db` |
| T18 audio | `nn_audio.c` | **ported** (the fixes; the output diagnostics not) | `ad844839`, `a9c76a4f` |
| T19 movies: TLS slots, `SDK_LIFTED` | `hos_thread.c`; `standalone.py` | **ported** (`SDK_LIFTED` in step 3; the video log not) | `97f11a33` |
| T20 Deck profile | `make_game.py` | **ported** (step 3) | `a1f5316b` |
| T21 pipeline counts, state list | `vk_draw.cpp`, `vk_draw.h`, `vk_replay.cpp`; `make_game.py` | the list **ported** (step 3); the counts **dropped** (a diagnostic; Longshot's program census counts play's pipelines) | — |
| T22 PGO on Linux, hot list gate, perf files | `host/posix/pgo_posix.c`, `hotlist.py`, `make_game.py` | gate and files **ported** (step 3); PGO **dropped** for Longshot's `pgo_rt.c`, `run.sh` adapted | `a6a73afc` |
| T22b frame cap, Raiders' time log | `nn_vi.c`, `hos_thread.c`, `host/raiders_time.c` | **ported** | `d0ed8391` |

## Step 4: the ports (session 2)

Order as the task gives it: what the boot needs (T11, T14), then the picture (T13's occlusion counts with it, T17-T17c,
`level-lag-and-smear`, `gpu-hang-level-load`), then T18-T22b. Each commit's message has the details; what matters for
session 4 is below.

### The ten step-4 tests (`mac-test-baseline.md`'s synced section)

| Test | Fix | Result (`.venv/bin/python -I -B tests/<test>.py`, with the `RUN_ALL_ARGS` the suite passes) |
|---|---|---|
| `test_as_submitted` | T17a | PASS (rewritten for the new shapes) |
| `test_pool_list_all` | T17b | PASS (unchanged) |
| `test_frame_log_offscreen` | T17 | PASS (on Longshot's names) |
| `test_audio_effects` | T18 | PASS (aux and splitter cases removed: Longshot's `audio_aux_test.c`, `audio_biquad_test.c`) |
| `test_movie_tls_slots` | T19 | PASS (harness gains the exclusive lock, `hos_game_is`, `hos_guest_range`) |
| `test_pgo_posix` | T22 | **removed** with `host/posix/pgo_posix.c` |
| `test_raiders_time` | T22b | PASS |
| `test_raiders_default_skip` | `gpu-hang-level-load` | PASS (unchanged) |
| `test_stall_watch` | `gpu-hang-level-load` | PASS (unchanged) |
| `test_ub_index` | `level-lag-and-smear` | PASS (unchanged) |

New: `tests/test_raiders_occ_held.py` (T13 on Longshot's ring). Longshot tests edited for our ports, each `(raiders)`:
`test_vk_occlusion_queries.py` (an `occ_held` stub in its fixture), `test_pacing_policy.py` (its present cut starts at
`frame_period()`), `test_present_trace.py` (two stand-ins), `test_deck_scripts.py` (the PGO variables). Each passes, and so
does every other test that reads the files these ports changed (`test_ub_*`, `test_audio_*`, `test_met_wait_capture`,
`test_ub_snapshot_default`, `test_ub_snapshot_gpu_writes`, `test_device_policy`, `test_game_gates`, `test_switch_table`,
`test_no_network`) but five that fail on plain Longshot on this Mac too (`test_crash_record`, `test_dev_packs`,
`test_pipeline_tour`, `test_profile_report_names`, `test_tracy_funcs`; the synced section's list).

### Where a port is not what it was

- **T13's occlusion counts.** Longshot counts samples-passed reports with occlusion queries of its own (`RX_VK_OCC_QUERIES`),
  so our collector (`vk_occlusion.{h,cpp}`) is gone. Its rule fits Ocarina, not Raiders' reader (**inferred** from the code
  and `M4-first-frame.md` session 5, which found that the reader waits for the timestamp word and then takes the count):
  Longshot writes "visible" (4096) with its timestamp at the replay and the count over it later, and leaves runs with colour
  draws at 4096. `occ_held` (`RX_VK_OCC_REAL`, on for a game other than Ocarina) leaves a counted report's words to
  `occ_collect`, which writes the count, then the timestamp; a query never begun counts 0; runs with colour draws are
  counted. Ours had a collector thread; Longshot collects as each recording begins. **Unknown** until a Deck run: whether that
  is soon enough for the ColPaint thread's wait (session 4: the beach tutorial's health, 100/100 in `occ1`; `RX_VK_OCC_LOG=1`
  gives the lag in recordings). `RX_VK_OCC_LAG` is `GONE`.
- **T17a's uniform copies are Longshot's snapshot.** Longshot has `RX_VK_UB_SNAPSHOT` with its own guard for ranges the GPU
  writes in flight (`memory_gpu_written`), on by default on Intel only: "Other GPUs with no mirror (AMD APUs...) keep the
  default off until it is measured there" (its comment). T17a measured it on the Deck, so `vk_main.cpp` turns it on for a
  game other than Ocarina without mirrors, after the policy's switches, unless `RX_VK_UB_SNAPSHOT` was set
  (`as_submitted::uniform_default_on`; the switch is not read outside `device_policy_env`, which `test_device_policy` holds).
  The storage half is ours, on Longshot's guard instead of our never-cleared page bitmap, and needs the snapshot on (it feeds
  the guard). **Unknown** until session 4's `ui3s`: whether the region check matches T17a/T17c's numbers on the new guard.
- **T18 on Longshot's audio.** Longshot added aux with real send and return buffers, splitter destination biquads and an effect
  order; ours of those are dropped. Re-applied: the released mix's object cleared (gameplay silent without it), delay and
  the biquad filter effect (in Longshot's order), `RemoveI3dl2Reverb`, the device answers, and three "removable" answers
  (T13's problem 9).
- **T19.** Longshot's `AllocateTlsSlot` gained a core-cache alias at Ocarina's `0x84e9f7ac`. Rewriting the function, it is now
  looked for only for Ocarina (an Ocarina gate that step 3 missed; `hos_game_is` count 49 -> 51 with T22b's).
- **T22 PGO.** Longshot's `pgo_rt.c` reads the ELF sections and keeps the `HOS_PGO` contract, but looks for `HOS_PGO` (and
  `RX_VK_PGO_FILE`) in a constructor, before the env file is read; `scripts/deck/run.sh` now also puts those two in the game's
  environment. **Unknown** until an `RX_PGO=gen` Deck build: that the profile it writes is one `llvm-profdata` reads.
- **T22b.** Longshot has a frame rate cap menu row that moves the vsync thread with it; `HOS_FPS_CAP` keeps vsync at 60, as
  Raiders' wait needs. **Unknown**: what the menu row does to Raiders (not looked at; T22c or T23).

### Not ported (diagnostics)

T13's `RX_VK_WATCH_RANGE` storage-binding lines and its readback hash in `vk_replay.cpp` (Longshot has its own watch range on
buffer copies); `a660f114`'s names of the compute programs left out; T17b's `RX_VK_POOL_LOG` (renderer) and the
`nvn_native.c` half of `HOS_POOL_LOG` (the `nvdrv.c` half is in); T18's SDL device line, underrun counts and 60 s latency
line; T19's `HOS_VIDEO_LOG` lifecycle counts; T21's "pipeline compiled in play" lines and totals (no pending task reads
them; Longshot's program census counts play's pipelines, but only with the census on and only with the play caches).
Each is in the git history (`git show 72ada26f:<path>`) if a later task needs it.

### The full Mac suite after step 4

`LONGSHOT_VULKAN_HEADERS=/opt/homebrew/include LONGSHOT_SPIRV_HEADERS=/opt/homebrew/include .venv/bin/python -I -B
tests/run_all.py --jobs 4`: `923 passed, 64 failed, 23 skipped in 1319 s` (`work/t22d/suite_step4.log`). Against session 1's
`915 passed, 72 failed`: the ten step-4 tests left the failures; 62 failures are the plain-Longshot ones; two were new and are
fixed: `test_env_on` (three ported switches read the old way: `RX_VK_AS_SUBMITTED_LOG`, `RX_VK_UB_INDEX_CHECK` as
set-means-on, `HOS_FPS_CAP` with `atoi`) and `test_capture_pool_refresh` (Longshot's fixture cut `refresh_pool_ranges_locked`
alone, which now calls T17b's `host_pool_list`). Expected after them: 62 failures, all plain Longshot's (**inferred**: the two
pass alone; no second full run).

### Compile checks

- **Mac:** `clang -fsyntax-only` of `host/nn_audio.c` and `host/nn_vi.c` (with `work/sa/gen` for `a64_suyu.h`): no errors,
  the same as before the ports. The renderer cannot be checked on the Mac (no VMA headers here).
- **Deck, in the `raiders-build` container, on a copy of `HEAD` in `/tmp` (removed after):** `clang++ -fsyntax-only` with
  `build.py`'s renderer flags and the Deck's CPM headers: `vk_replay.cpp`, `vk_draw.cpp`, `vk_main.cpp`, `vk_memory.cpp` no
  errors; `nn_audio.c`, `nn_vi.c`, `raiders_time.c` no errors; `hos_thread.c` 4 errors, all `no member named 'poll' in
  'struct GuestContext'` at Longshot's lines 1749 and 1939: `poll` is added by `nx2/rtgen.py` at lift time and the Deck's
  `work/sa/gen/a64_suyu.h` is from 2026-11-10, before the merge (`grep -c poll` there: 0). Session 4's relift regenerates it.
  `~/raiders/src` and the Deck's build were not touched. Nothing was linked or run.

## Session 4: steps 5-7 (2026-11-26)

Runs on the Deck (`deck@steamdeck.local`, SteamOS 3.9.5, kernel 7.2.7-valve2, RADV Mesa 26.2.0-devel) from the build of
`7758253f` (step 4's tip; the only later code change is `8f10dc08`, `scripts/deck/setup.sh`). Every run: `scripts/deck/run.sh`
through `work/t22d/deckrun.sh` (the real `save.dat`'s md5 before and after, then `fetch.sh`), headless unless it says
`--window`, from a fresh copy of a seed save (`--user-from`). Runs, logs and helper scripts stay in `work/runs/` and
`work/t22d/` (game output: never committed).

### Step 5: the Mac suite and the Deck build

- **The Mac suite** (`LONGSHOT_*_HEADERS=/opt/homebrew/include .venv/bin/python -I -B tests/run_all.py --jobs 4`):
  **925 passed, 62 failed, 23 skipped in 1,290 s** (`work/t22d/suite_session4.log`). The 62 are session 1's plain-Longshot
  list, name for name (`comm` against session 2's log leaves `test_env_on` and `test_capture_pool_refresh`, both passing now).
  Written into `mac-test-baseline.md`'s synced section.
- **`scripts/deck/setup.sh`: not run, not needed.** Every part `deps.sh` makes is at the version the Deck's `~/raiders/deps`
  marks (LLVM 23.1.5, FFmpeg 9.0.2 with dav1d 1.5.4, SDL 2.32.10, the headers `v1.4.345`/`vulkan-sdk-1.4.341.0`/`v3.3.0`,
  appimagetool 1.9.1, runtime 20251108); `requirements.txt` and `nx2/prompt_requirements.txt` changed in comments only, and the
  Deck's Python has every pin (`pip list`). `deps.sh` now builds the toolchain parts only with `tools` and drops Tk; neither
  matters to `scripts/deck/build.sh`, which uses no sysroot (`LONGSHOT_SYSROOT` unset: the container is Ubuntu 22.04 itself).
  All 41 packages of Longshot's "System packages" step are in the `raiders-build` container (`dpkg -s` each), libstdc++ 13
  among them (**verified**).
- **`setup.sh` was broken by the merge** and is fixed (`8f10dc08`): its `--inside` step read the package list from
  `.github/workflows/linux-appimage.yml`, which the merge removed. It now reads the same step from Longshot's
  `.forgejo/workflows/build-linux.yml` (the same awk: 34 lines, `bash -n` clean; `test_deck_scripts` passes). Running it would
  add the toolchain PPA's key to the container; the user runs it when a part changes.
- **The build**, the acceptance's command (`scripts/deck/build.sh A64_HOT_FUNCS=… A64_HOT_CHUNK=1 RX_PGO=…/raiders_pieces.prof`):
  exit 0, **2,093 s** (lift and the rest 3 min 11 s, compile 1,891 s, 0 failed), `longshot` 566 MB, `longshot_vk.so` 17 MB.
  `object keys: … hot flags 006be0dfa5, lifted code fed89a3b2b (84 files)` (`~/raiders/work/build.log`). No profile warning
  in the log; the renderer's flags have `-Wno-everything`, so a stale profile would not say so (**unknown** how much of
  `raiders_pieces.prof`, trained on the pre-sync lift, still applies).
- **A new Ocarina-only input to the lift** (not gated): Longshot gives register locals (`nx2/guest_locals.py`) only to the
  functions `nx2/ran_funcs.txt` names, 77,725 entries of *Ocarina's* play. The lift logged `locals: 243732 functions no play
  session ran kept in the context`: Raiders' functions get locals only where their address happens to be in Ocarina's list
  (13,572 of 257,304). A function left out is lifted as before the sync (the module's docstring), so this costs Raiders the
  speed-up, not correctness (**inferred**). Not changed here: a Raiders list (Longshot's `scripts/coverage/cover.py` on our
  play), or `A64_LOCAL_FUNCS=all` with its compile time, is a T22c lead and a relift.

### Step 6: the route (`sync-base1`-`3`, T22c's new baseline)

T22c's route command (its acceptance) with the synced log name, and its held-60 check's lines (`work/t22d/held60.sh`, the
task's awk lines unchanged). Measured from 90 s.

| Run | Slowest 10 s window | Slowest time-log window (20th on) | Frames | Mean fps | p50 | p95 | p99 | > 16.7 ms | > 33.4 ms | ub a frame | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `sync-base1` | 393 (39.3 fps) at 100 s | 0.759 | 11,460 | 46.3 | 21.15 | 27.55 | 29.80 | 79.0% | 0.60% | 1,130 (middle) | 0 / 0 |
| `sync-base2` | 397 (39.7 fps) at 190 s | 0.660 | 10,392 | 41.9 | 21.94 | 30.22 | 31.73 | 99.8% | 0.63% | 2,204 (high) | 0 / 0 |
| `sync-base3` | 398 (39.8 fps) at 90 s | 0.697 | 10,477 | 42.2 | 23.00 | 29.42 | 31.07 | 99.8% | 0.42% | 2,223 (high) | 0 / 0 |
| `pre-recheck` (the pre-sync `hookshot`, same day) | 550 (55.0 fps) at 90 s | 0.925 | 14,240 | 57.7 | 17.03 | 19.75 | 22.07 | 64.7% | 0.37% | 876 (low) | 0 / 0 |

- The held-60 check fails in each synced run (590 frames, 0.98, p99 < 25 ms), as it did on the pre-sync build (T22c's
  `c60-base1`-`3`: 513-550 frames, 0.848-0.859); it is reported, not judged here. Save md5 `6030255b…` before and after each.
- **The route is slower.** Pre-sync on the same route: `c60-base1`-`3` 54.1-54.4 fps at 1,276-1,359 ub (2026-11-23); T22's
  runs at the high level with 4 capture helpers, 54.7-56.8 fps at 2,099-2,181 ub; and `pre-recheck` today, 57.7 fps at 876 ub
  (the pre-sync binary `~/raiders/work/sa/build/hookshot`, run from a scratch copy of `run.sh`, `HOOKSHOT_NO_UPDATE_CHECK=1`,
  `--net-check`: 0 failures). So the Deck has not changed, and at matched levels the synced build is 8-14 fps (15-25%)
  slower (**verified**, the runs above).
- **What it looks like:** the game's threads are idle more, not busier. `HOS_THREAD_TIMES` in play: Presentation Thread
  42-47% of a core (pre-sync 82-86%), `sead::MainThread` 23-27% (38-41%), the game's workers likewise lower. The GPU is busy
  8.7-8.9 ms of a ~24 ms frame (`RX_VK_PASS_TIMING=1`), and the replay waits 3.3-3.8 ms a frame on GPU timelines. Present
  intervals split in two (about half at 15.5-17.8 ms and half at 22-30 ms, against pre-sync's cluster at 15.5-22). Long
  virtual-core waits (≥ 50 ms, loading threads) are new: 20-32 a run against 0.
- **What it is not** (one 200 s run each on the route, at the high level, 2,188-2,223 ub; the defaults' run is 41.1 fps):

  | Run | Switch | Mean fps | p95 |
  |---|---|---|---|
  | `diag-timing` | (defaults; `RX_VK_PASS_TIMING=1 RX_VK_OCC_LOG=1`) | 41.1 | 30.43 |
  | `diag-occfixed` | `RX_VK_OCC_REAL=0` (our held occlusion counts off) | 41.2 | 30.73 |
  | `diag-ubsnapoff` | `RX_VK_UB_SNAPSHOT=0` (T17a's snapshot default off) | 40.9 | 30.88 |
  | `diag-nopace` | `HOS_NO_PACING=1` | 42.7 | 29.66 |
  | `diag-vsyncyield` | `HOS_VSYNC_YIELD=1` (the old vsync ticker) | 41.1 | 30.55 |
  | `diag-noreserve` | `HOS_RESERVE_CORE=0` (Longshot keeps CPUs 6-7 from the game: `reserved core mask (fallback): 0xc0`, new) | 41.7 | 29.89 |
  | `diag-novcores` | `HOS_VCORES=0` | 43.0 | 29.65 |
  | `diag-sleepyield` | `HOS_SHORT_SLEEP_TIMER=0` | 41.1 | 30.70 |
  | `diag-osyield` | `HOS_OS_YIELD=1` | 42.5 | 29.91 |

  Also not: cold caches (the synced build's caches are in `sa/build/cache/` and warm from the second run: `555 program keys
  kept`, 0 programs translated, 101 ms of pipelines), the switches not reaching the game (`vk: switches set (10): …
  RX_VK_CAPTURE_THREADS=4 …`; the policy line's "capture helpers 2" is the policy's default, `vk_memory.cpp` reads the switch),
  and our late-readback gate (the pre-sync code had no late readbacks at all).
- **Cause: unknown.** Left to T22c (its step 2's profile, `HOS_PROFILE` and `scripts/perf.py threads`, on this build), with
  these leads: Longshot's lifted code (locals on Ocarina's list; `-DA64_POLLING -DA64_WRITE_TRACK -DA64_MARK_BITMAP` on the
  code objects), its virtual-core and wait changes taken together, and a PGO profile trained on the pre-sync lift.

### Step 6: `RX_VK_GPU_CLOCK` (two interleaved pairs, the route command)

| Run | `RX_VK_GPU_CLOCK` | Slowest window | Time log | Mean fps | p95 | p99 | > 33.4 ms | ub |
|---|---|---|---|---|---|---|---|---|
| `clk-off1` | 0 | 358 | 0.612 | 37.3 | 33.36 | 35.05 | 4.81% | 2,223 |
| `clk-on1` | peak (the default) | 388 | 0.646 | 40.7 | 30.78 | 32.50 | 0.59% | 2,197 |
| `clk-off2` | 0 | 365 | 0.609 | 37.9 | 34.02 | 35.95 | 7.24% | 2,196 |
| `clk-on2` | peak | 418 | 0.692 | 43.8 | 29.25 | 30.78 | 0.37% | 2,222 |

All four at the high level, 0 skips, 0 device lost. Peak is 3.4-5.9 fps faster in both pairs and far fewer frames go over
33.4 ms: **Longshot's default is kept for Raiders** (nothing written to `games/raiders/deck_env.txt`). The log line:
`vk: GPU clock: amdgpu's peak power state held while the game runs (… the power level auto -> profile_peak)`. That the
synced build gains from the GPU's clock while its GPU is busy a third of the frame says the frame waits on GPU results in
series with the CPU (**inferred**), part of the slowdown above.

### Step 6: the picture

- **`ui3s`** (T17c's route and check, windowed 1280x720, `RX_VK_FRAMELOG`): `stopped at the time limit`, 0 skips, 0 device
  lost, 13,360 frames logged, 0 missing. `scripts/raiders_framelog.py work/runs/ui3s/framelog --regions 60`: 10,702 eligible
  triplets; HUD bottom left 68 (6.4 per 1,000), counter 29 (2.7), bottom centre 60 (5.6), middle 48 (4.5); world 1-2 27.4,
  3-8 7.9, 9-35 1.2, 36-144 0.2 per 1,000. **T17c's UI criterion holds** (6.4 ≤ 2 × 5.6). `ui3-pre` for comparison: 5.1, 2.4,
  8.1, 6.3; world 36.1, 7.7, 2.4, 0.0.
- **Three 36+ block events** (darker, 40-44 blocks, at 118.9, 178.9 and 250.8 s; `ui3-pre` had none). Each is the camera
  inside a rock face for one frame between a frame against the wall and one pulled back out to the player
  (`work/t22d/ui3s_events/grid.png`): a camera move, not a flash of the picture. None is at the water warning or the wipe
  (T17c's criterion). Why the camera meets that wall now and not in `ui3-pre`: the input script is in wall time and the synced
  game runs at 0.66-0.76 of it, so the route goes elsewhere (**inferred**).
- **The gear menu against `gear-pre`** (the same command, `gear-post`, `--net-check`): the menu is open from present 4,200 in
  both. Each `gear-post` shot against its nearest `gear-pre` shot: mean difference **0.36-0.57** (0-255), 0.35-0.71% of pixels
  off by more than 32, brightness 98.7-98.8 against 98.7-98.8. `gear-pre`'s own consecutive menu shots differ by 2.30-3.45 (the
  character's idle motion). **The gear menu matches** (`work/t22d/gearcmp.py`).
- **The ground, HUD and brightness** (T17a, T17b): `ui3s`'s shots against `ui3-pre`'s at four places on the route
  (`work/t22d/ui3_compare.png`), by eye: the same world, ground, ink, shadows, HUD and brightness, the game's low-health border
  in the water in both.

### Step 6: offline and saves

- `gear-post --net-check`: `# net-check: 24 samples every 5 s, 0 failures` (no non-loopback socket). `tests/test_no_network.py`
  passes in the suite. Every synced run logs `crash window: off for this game (offline: no report leaves the PC)`.
- The real save `~/.local/share/raiders-recomp/save/5a3c9e1f0b7d24680000000000000001/save.dat`: md5
  `6030255b7a97b10397ffb41148fad20c` before and after **every** run of this session so far (`work/t22d/saves.txt`, 22 runs).

### Session 2's open points

- **T13's occlusion counts on Longshot's queries: closed.** `occ-beach` (480 s, a fresh copy of the tutorial save
  `t13s3_save_prologue`, A every 2 s from 20 to 300 s, `HOS_NO_MOVIES=1 RX_VK_OCC_LOG=1`) reaches the beach tutorial's reticle
  step ("line up the reticle") at about present 7,680 and stays there to present 21,120. Health **100/100** at presents 8,520,
  14,400 and 21,120 (`work/t22d/beach_health.png`), the normal stance; pre-T13 it fell to 61/100 by present 7,080. The log:
  `5175 reports written (2918 of them 0, 56.4%), 0 left visible …; written 1.0 recordings after the report; 3 waiting`.
  Collecting at each recording's start is soon enough for the ColPaint wait.
- **The region numbers on Longshot's GPU-write guard: closed** (T17a's storage half and the snapshot): `ui3s` above.
- **`RX_PGO=gen`'s profile: closed.** `scripts/deck/build.sh --no-sync A64_HOT_FUNCS=… A64_HOT_CHUNK=1 RX_PGO=gen`: exit 0, 475 s
  (compile 279 s: the hot pieces only; hot flags `8f2fbb3642`), the counter sections in the binary (`nm`: 5 symbols). The
  training run `pgo-gen` (200 s on the route, `HOS_PGO=/home/deck/raiders/work/t22d_pgo/pieces.profraw`, `.dump` touched at
  170 s): `run.sh` put `HOS_PGO` in the environment (`env: HOS_ENV_FILE: HOS_PGO left out (set in the environment, which goes
  first)`), Longshot's `pgo_rt.c` wrote 4,184,640 bytes, and `llvm-profdata merge` then `show` (LLVM 23,
  `~/raiders/deps/emsdk/upstream/bin`) read it: 3,502 functions, 489,937 blocks. T22's `pgo_posix.c` is not needed. Not done:
  a new `raiders_pieces.prof` from it (T22c, with the lift it trains on). The normal build was then rebuilt with the acceptance
  command for the user check: exit 0, 197 s, hot flags `006be0dfa5` again (the profile-use objects from the cache, "compiled in 1s"), `longshot` 566 MB, no counter symbols (`nm`).
  - The build also says `58 lifted chunks without -O1's module passes (LONGSHOT_LIGHT_PASSES, functions under 1024 KB)`: a
    Longshot compile-time trade, and one more lead for the slowdown above.
- **Saves on Longshot's save mount:** the game now mounts `save-work/` and commits to `save/` (both under the `--user` folder;
  the log prints the path with `\`, as the pre-sync build did). `occ-beach`'s copy was committed as the 4,907 B beach save,
  T16's size at that point (**verified**, the run's `user/save/…/save.dat`).
- **Longshot's frame-rate cap row on Raiders** (`HOS_FPS_MAX`, which goes over the row for a run; the gear menu held open,
  `HOS_RAIDERS_TIME_LOG=1`):
  - `cap120`: `vi: frame rate cap 120: pacing, the game's limiter and its time step follow it`; the game stays at 58.9-59.4 fps
    and 0.982-0.991 of wall time. Raiders' own wait holds it to 60, so the row past 60 does nothing here; harmless.
  - `cap30`: 29.9-30.1 fps at **0.498-0.502 of wall time**: Raiders steps a fixed 1/60 s a frame (T22b), so the row's 30 FPS
    plays the game at half speed. The row's help says 30 "always uses real-time game speed"; that is Ocarina's
    `realtime_step`, which returns at once for Raiders (no `hos_gfx_module`). Hiding the row or its 30 for Raiders
    (`row_shown`, as the transition-autosave row) is a candidate for T22c or T24; `HOS_FPS_CAP` (T22b) is unaffected.

### The user check

The user, at the Deck in Gaming Mode on 2026-11-27, through the Raiders shortcut (`scripts/deck/steam_launch.sh`, windowed with
sound, on the synced standalone build):

- `t22d-user1 --user-from /home/deck/raiders/work/t17_user_seed`: **the hub and a level look as before, better if anything ("no
  visual artifacts"); sound is good; a `Gadget_*` movie played.** Saved, quit from Steam. The run's save: 5,964 B, md5
  `0b86a2c7…` (the seed's was `d9dfb4bb…`).
- `t22d-user2 --user-from /home/deck/raiders/work/runs/t22d-user1/user`: **the save carried over** (Continue resumed where the
  first launch saved); the rest as in the first. Saved again (5,737 B), quit from Steam.
- **The slowdown is noticeable in play**, and the user tied it to what is on screen: more objects, lower fps; facing the ocean,
  higher. The first launch's log agrees (per 120-present window, **verified**): 57.8 fps at 400-799 draws a frame, 49.6 at
  800-1,199, 43.5 at 1,200-1,599; the pre-sync build in `pre-recheck` ran 56.6 fps at 800-1,199 draws, `sync-base1` 46.5.
  So the extra cost grows with the draws: about 3 ms a frame at 1,000 draws (**inferred** from the two builds' fps at that
  count), a per-draw cost in the replay or the game's own drawing code. That is T22c's first lead.
- Both logs: 0 skipped frames, 0 device lost; four movies on the VP9 decoder (`a movie of 46 pictures …; 2 skipped to keep up
  with its sound`, and 64, 7, 92 pictures with 4, 0, 0 skipped); `audio: output on the default device …, stereo`, no underrun
  lines. The real `save.dat` after both: `6030255b…`, unchanged.
- Seen in passing, not new: windowed and Gaming Mode runs log Ocarina's `boot: widescreen: picture 2304x1440, scene 1728x1080`
  for the Deck's 16:10 screen; the pre-sync build logged the same in `ui3-pre`, the headless route runs do not, and the user
  saw the picture right.

### Step 7: the plan text

- `CLAUDE.md`: done in session 1 (the `longshot` remote and the merge command, `longshot_log.txt`/`longshot_env.txt`,
  `switches.def` as the switch table's source, `CLAUDE.md` over upstream's agent files). Unchanged here.
- `docs/plans/reports/upstream-sync.md`: its T22d line (2026-11-24, `8aa5ab87`, the 40 conflicted files) was written in
  session 1; unchanged.
- The pending tasks, names only:

  | File | Edit |
  |---|---|
  | `T22c-raiders-sixty-fps.md` | "Read first": the tools are `scripts/perf.py` (`threads`, `renderer`, `stacks`, `hotlist`), `scripts/flash.py` and `scripts/raiders_framelog.py` (was `scripts/dev.py`); step 2: `scripts/perf.py threads` / `renderer` for `crit.py` / `vkprof.py`; acceptance: `hookshot_log.txt` → `longshot_log.txt` (4 lines), `scripts/framelog.py` → `scripts/raiders_framelog.py` |
  | `T23-stability-soak.md` | "Read first": `gpu/vk/switches.def` and `docs/dev/reference/switches.md` (was `docs/development.md` "The GPU"); `git show 72ada26f:docs/swapchain-recovery.md` (Longshot removed it in `068fb8eb`); `docs/user/common-issues.md` (was `readme.md` "If something goes wrong"); acceptance `hookshot_log.txt` → `longshot_log.txt`; the closing note says the rename was taken |
  | `T24-packaging.md` | `longshot-launch`, `longshot-folder`, `longshot-builder.desktop`, `linux_tools.py`; `.forgejo/workflows/build-linux.yml` (was `.github/workflows/linux-appimage.yml`); `docs/dev/reference/releases.md` (was `docs/versioning.md`, `docs/linux-update-sysroot.md`); `longshot`, `longshot_vk.so`, `LONGSHOT_GAME`, `longshot_env.txt`, `README.md` |
  | `T25-upstream-prs.md` | nothing: it already names Longshot |

- **For the planning session (more than a name):** T24's builder files are gone in Longshot (`hookshot_builder.py`,
  `linux_update.py`: the Linux builder is `builder/linux/linux_tools.py` and the launchers), `HOOKSHOT_NO_UPDATE_CHECK` no
  longer exists (no update check), CI is Forgejo and CircleCI with no `.github/workflows` (T24 step 4), and its line numbers
  in `nx2/make_game.py` (`main` from 1199, `:1305`) moved (`main` is at 3181). T22c: the slowdown above changes its
  starting point. T23: `RX_VK_HANG_DUMP`'s "Windows-only" is to re-check on Longshot.

## Acceptance

| Command | Output | Result |
|---|---|---|
| `git merge-base --is-ancestor 8aa5ab87 HEAD && echo "sync ok"` | `sync ok` | **Met** (the merge commit's parents: `72ada26f`, `8aa5ab87`) |
| `git merge-base --is-ancestor 78e1112 HEAD && echo "history ok"` | `history ok` | **Met** |
| `.venv/bin/python -I -B tests/run_all.py` (with the two `LONGSHOT_*_HEADERS`, `--jobs 4`) | `915 passed, 72 failed, 23 skipped in 1324 s` | **Met as the task words it**: every failure explained in `mac-test-baseline.md`'s synced section (62 fail on plain Longshot too; 10 are the step-4 fixes' tests) |
| The same, after step 4 (session 2, `work/t22d/suite_step4.log`) | `923 passed, 64 failed, 23 skipped in 1319 s` | **Met**: the 10 step-4 failures are gone (9 pass, `test_pgo_posix` removed); 62 are session 1's plain-Longshot list, name for name (`comm` of the two logs' failures); 2 were new, `test_env_on` and `test_capture_pool_refresh`, both fixed after the run (`477ccf6c`, `fac5d680`) and passing alone. The suite was not run again in full after those two |
| `git grep -c 'hos_game_is' -- host gpu nx2 \| awk ...` | `49`; after step 4 `51` | **Met** (23 or more; the renderer's own gates are `vk_game_oot`, 9 more) |
| `git grep -nE 'hookshot\|HOOKSHOT' -- host gpu nx2 scripts tests games CLAUDE.md \| wc -l` | `81`; after step 4 `80` | **Met**: each hit explained under "The rename" (80 upstream lines; ours, `ub_index.h`'s header, is `(raiders)` since `afac2e9c`) |
| `git ls-files \| grep -Ec '^(work\|refs\|\.venv)/'` | `0` | **Met** |
| `tests/test_no_network.py` | `Ran 6 tests ... OK` | **Met** (the Mac side of "offline"; the run without a non-loopback socket on the synced build is step 6) |
| The same, session 4 (`work/t22d/suite_session4.log`) | `925 passed, 62 failed, 23 skipped in 1290 s` | **Met**: the 62 are the plain-Longshot list, name for name; no other failure (`mac-test-baseline.md`, the final row) |
| The four `git` lines above, again at session 4's tip | `sync ok`, `history ok`, `51`, `80`, `0` | **Met** (unchanged since step 4) |
| `scripts/deck/build.sh A64_HOT_FUNCS=/home/deck/raiders/work/hot_funcs.txt A64_HOT_CHUNK=1 RX_PGO=/home/deck/raiders/work/raiders_pieces.prof` | exit 0, `build (lift): 2093 s`, `compiled in 1891s, 0 failed` | **Met** (a full relift; `setup.sh` not needed) |
| `sync-base1`-`3`: T22c's route command and its held-60 check lines | slowest windows 393/397/398 frames, time log 0.759/0.660/0.697, p99 29.80/31.73/31.07 ms; 46.3/41.9/42.2 fps; 1,130/2,204/2,223 ub | **Recorded** (T22c's new baseline; not a pass or fail here). 0 skipped frames, 0 device lost in each: **met**. **Slower than pre-sync by 15-25%, cause unknown** ("The route is slower") |
| `ui3s`: T17c's route and region check (`scripts/raiders_framelog.py`) | HUD bottom left 6.4 per 1,000, the higher control region 5.6; three 36+ block events, camera moves into a rock face | **Met**: 6.4 ≤ 11.2; no 36+ event at the water warning or the wipe |
| The gear menu against `gear-pre` (pixels) | nearest-shot mean difference 0.36-0.57, against the menu's own 2.30-3.45 | **Met** |
| The ground after the gear menu, the HUD and brightness (T17a, T17b) | `ui3s` against `ui3-pre` by eye | **Met** |
| `RX_VK_GPU_CLOCK`, two interleaved pairs | peak 40.7 / 43.8 fps, off 37.3 / 37.9 | **Met**: Longshot's default kept for Raiders |
| Offline: `--net-check` | `# net-check: 24 samples every 5 s, 0 failures` (`gear-post`) | **Met** |
| Saves: the real `save.dat` md5 before and after every run | `6030255b7a97b10397ffb41148fad20c` throughout (22 runs, `pgo-gen`, and after the user check) | **Met** |
| The user check (the hub, a level, sound, a `Gadget_*` movie, save and continue) | hub and level as before, sound in step, a `Gadget_*` movie, the save carried over to the second launch; the slowdown noticeable where many objects are drawn | **Met** (the user, 2026-11-27); the slowdown recorded for T22c |
| `scripts/raiders_framelog.py work/runs/ui3-pre/framelog --regions 60` against the old script | `diff`: same | **Met** (T17c's check gives the same numbers on step 1's framelog) |
| `scripts/check_third_party.py` | `third_party: 17 parts as their notes say` | **Met** |

## Deviations

- **The pin moved:** `8aa5ab87`, not the planning text's `90fae88c`; the conflict set is the same.
- **Where the tools went:** into `scripts/perf.py` and `scripts/flash.py`, not `scripts/dev.py` as the task says (`dev.py`
  holds builds, runs and the job queue).
- **`vk_internal.h`** is not one of the task's known cases: it auto-merged, but our T17a declarations then clashed with
  Longshot's (`memory_gpu_written`), so it takes Longshot's side whole and T17a's declarations go with T17a.
- **`scripts/dev/mac_setup.sh` was not re-run** after the merge (refused by this session's permission check: it may install
  packages). `liba64emit` was built before the merge, and Longshot changed `third_party/a64-kit`. Checks that build or load
  it may fail for that reason alone (listed in `mac-test-baseline.md` if so).
- **Session scope:** session 1 stopped after step 3 and session 2 after step 4, as the task's "Sessions and stop rule" plans
  (session 3 was not needed for step 4). Session 4 did steps 5-7.
- **Session 4: diagnosis runs beyond step 6's list.** Fourteen A/B runs on the route (`diag-*`, `pre-recheck`) to look for the
  slowdown's cause, and `pre-recheck` ran the pre-sync binary from a scratch copy of `run.sh` (`work/t22d/run_pre.sh`), with
  its update check off and `--net-check` (0 failures). No cause was found; nothing was changed for it (T22c's scope).
- **Session 4: `scripts/deck/setup.sh` fixed** (`8f10dc08`), a file the merge broke that the task's "Files to touch" names
  (`scripts/deck/*`). It was not run.
- **Session 4: an Ocarina-only input left ungated:** `nx2/ran_funcs.txt` (register locals), with the reason under step 5.
- **Session 2: the checklist had one wrong row.** T14 was listed "open" in `vk_draw.cpp`; T14 was skipped with no code.
- **Session 2: one Ocarina gate outside step 3.** Longshot's core-cache alias in `AllocateTlsSlot` (`0x84e9f7ac`) was not in
  step 2's list; it is gated in T19's port (`97f11a33`).
- **Session 2: fixes ported in a new form, not as they were** (T13 on Longshot's queries, T17a on its snapshot and guard,
  T18 beside its aux): each says so under "Where a port is not what it was", with what session 4 must check.
- **Session 2: a compile check on the Deck** in a `/tmp` copy, outside the task's plan for this session, to catch C++
  errors before session 4's long build. Read only from `~/raiders/deps`; nothing in `~/raiders` changed.
