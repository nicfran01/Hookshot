# T22d · Upstream sync with Longshot: session 1 (steps 0-3)   (2026-11-24)

The fork now merges from Longshot, Hookshot's continuation. This report covers the task's **session 1**: steps 0-3, the
merge committed with Longshot's side in shared files and our lookups, gates and names re-applied. Steps 4-7 (our Raiders fixes
onto the new replay, the Deck build, the route and picture checks, the user check) are sessions 2-4 and are **not done**.
The Deck has not run the synced tree.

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

| Fix | Where it was | Now |
|---|---|---|
| T04-T07 per-game layer, lookups, gates | `nx2/`, `host/`, `gpu/vk/` | **ported** (step 3) |
| T11 NVN device info | `nvn_native.c` | **ported** |
| T15 handheld Npad style | `nn_hid.c` (auto-merged), `nn_applet.c` | **ported** |
| T16 saves folder, env lines | `hos_main.c` | **ported** (`test_save_paths`, `test_env_file` pass) |
| T09a built-in font stand-in | `build.py`, `host/nn_pl_font.c` | **ported** |
| T13/T17 occlusion counts | `gpu/vk/vk_occlusion.cpp` (ours) | **open**: compiled, no longer called; Longshot has its own queries (`RX_VK_OCC_QUERIES`): port or drop by test |
| T14 geometry | `vk_draw.cpp` | **open** |
| T17a UI, mirrors, `memory_gpu_written` | `vk_memory.cpp`, `vk_internal.h`, `vk_draw.cpp`, `parallel_rb_refresh_test.cpp` | **open** (Longshot now has a `memory_gpu_written` of its own, of another meaning) |
| T17b missing ground, pool log | `vk_memory.cpp`, `vk_draw.cpp`, `nvdrv.c` (auto-merged), `nvn_native.c` | **open** (the `nvdrv.c` half is in) |
| T17c world flicker with copies | `vk_replay.cpp` | **open** |
| `level-lag-and-smear` (ub index) | `vk_replay.cpp`, `gpu/vk/ub_index.h` | **open** (the header is unused now) |
| `gpu-hang-level-load` (Raiders' default skip) | `vk_draw.cpp`, `gpu/vk/raiders_skip.h` | **open** (the header is unused now) |
| T18 audio | `nn_audio.c`, `hos_sdl.c`, `win32_posix.c` | **open** |
| T19 movies, TLS slots, `SDK_LIFTED` | `nn_video.c`, `hos_thread.c`; `standalone.py` | `SDK_LIFTED` **ported**; the rest **open** |
| T20 Deck profile | `make_game.py` | **ported** (`longshot_env.txt`) |
| T21 pipeline caches, state list | `vk_draw.cpp`, `vk_draw.h`, `make_game.py` | the list **ported**; the cache **open** |
| T22 PGO on Linux, hot list gate, perf files | `build.py`, `hotlist.py`, `make_game.py` | gate and files **ported**; PGO **dropped** (Longshot's `pgo_rt.c`), to confirm on the Deck |
| T22b frame cap, Raiders' time log | `nn_vi.c`, `hos_thread.c`, `host/raiders_time.c` | **open** (`raiders_time.c` compiles but is not called) |

## Acceptance (as far as session 1 reaches)

| Command | Output | Result |
|---|---|---|
| `git merge-base --is-ancestor 8aa5ab87 HEAD && echo "sync ok"` | `sync ok` | **Met** (the merge commit's parents: `72ada26f`, `8aa5ab87`) |
| `git merge-base --is-ancestor 78e1112 HEAD && echo "history ok"` | `history ok` | **Met** |
| `.venv/bin/python -I -B tests/run_all.py` (with the two `LONGSHOT_*_HEADERS`, `--jobs 4`) | `915 passed, 72 failed, 23 skipped in 1324 s` | **Met as the task words it**: every failure explained in `mac-test-baseline.md`'s synced section (62 fail on plain Longshot too; 10 are the step-4 fixes' tests) |
| `git grep -c 'hos_game_is' -- host gpu nx2 \| awk ...` | `49` | **Met** (23 or more; the renderer's own gates are `vk_game_oot`, 9 more) |
| `git grep -nE 'hookshot\|HOOKSHOT' -- host gpu nx2 scripts tests games CLAUDE.md \| wc -l` | `81` | **Met**: each hit explained under "The rename" (80 upstream lines, 1 ours for step 4) |
| `git ls-files \| grep -Ec '^(work\|refs\|\.venv)/'` | `0` | **Met** |
| `tests/test_no_network.py` | `Ran 6 tests ... OK` | **Met** (the Mac side of "offline"; the run without a non-loopback socket on the synced build is step 6) |
| `scripts/deck/build.sh A64_HOT_FUNCS=... A64_HOT_CHUNK=1 RX_PGO=...` | not run | **Not reached**: step 5 (session 4), after step 4's ports. The synced tree has not been sent to the Deck |
| `sync-base1`-`3`, `ui3s`, the gear menu against `gear-pre`, `RX_VK_GPU_CLOCK` A/B, saves, the user check | not run | **Not reached**: step 6 (session 4) |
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
- **Session scope:** the work stops after step 3, as the task's "Sessions and stop rule" plans. The Deck acceptance lines
  (build, `sync-base1`-`3`, `ui3s`, the user check) are not run.
