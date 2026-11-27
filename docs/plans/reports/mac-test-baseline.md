# Mac test baseline (T02, 2026-11-10)

The game-free suite on the development Mac, and the lifter's differential tests against Raiders. Later tasks compare
against this file: a check listed below as failing or skipped on the Mac is not a regression there; anything else that
fails is.

Source: branch `task/T02-mac-dev-checks` at `d9dfabd` (upstream `78e1112` + T01). Every number below is **verified**
(the command was run on this Mac on this date) unless it says otherwise.

## Setup

`scripts/dev/mac_setup.sh` (new): makes `.venv` if missing, installs only the missing pinned packages
(`lz4 numpy capstone "unicorn>=2.1,<2.2" zstandard`), checks `clang++`, builds `liba64emit` with
`third_party/a64-kit/lift/build_emit.py` (rebuilt only when its sources change), prints the versions and says which
optional test tools are missing. It never reads the game.

| | Run 1 | Run 2 |
|---|---|---|
| What it did | installed `unicorn>=2.1,<2.2` (the planning venv lacked it), built `liba64emit.so` | nothing |
| Time | 5.3 s | 0.2 s |
| Files in `.venv` and `liba64emit.so*` | | identical to after run 1 (mtime, size and path of every file hashed: `cd65437e1ed6ad83` both times) |

The Unicorn pitfall in the task did not apply: PyPI has `unicorn-2.1.4-cp37-abi3-macosx_11_0_arm64.whl`, which installs
on Python 3.14. The Homebrew `python@3.12` fallback was not needed (the script prints it if pip ever fails).

### Tool versions

| Tool | Version |
|---|---|
| macOS | 27.2.1, arm64, Apple M2 (`sysctl -n machdep.cpu.brand_string`) |
| Python (`.venv`) | 3.14.7 (Homebrew `python@3.14`) |
| lz4 / numpy / capstone / unicorn / zstandard | 4.4.5 / 2.5.4 / 5.0.9 / 2.1.4 / 0.25.0 |
| clang / clang++ | Apple clang 17.0.0 (clang-1700.6.4.2) |
| liba64emit | built from source sha1 `f7a5a193bfd6babe931a43fcacb3ed270995d9f3` |
| Homebrew, installed in step 2 | spirv-tools 1.4.363.0 (`spirv-val` = SPIRV-Tools v2026.4), glslang 16.6.0, vulkan-headers 1.4.363.0, spirv-headers 1.4.363.0 (glslang's dependency) |

## Game-free suite

`tests/run_all.py` reports the Mac as `linux` (**verified**: `OS = "windows" if WINDOWS else "linux"`,
`tests/run_all.py` line 31). So the Linux skips (`RUN_ALL_SKIP`) apply on the Mac, and macOS has no skip key of its own.
`run_all.py` is unchanged: the task allowed a `(raiders)` skip there, but skips now live in each test's
`RUN_ALL_SKIP`, keyed by `linux`/`windows` only, so a Mac-only skip would need a new OS value. Nothing was skipped
that way: the Mac failures are listed below instead.

| Run | Command | Passed | Failed | Skipped | Wall time |
|---|---|---|---|---|---|
| Baseline | `.venv/bin/python -I -B tests/run_all.py --jobs 4` | 278 | 9 | 43 | 626 s |
| With Homebrew tools | the same, with `HOOKSHOT_VULKAN_HEADERS=/opt/homebrew/include` and `HOOKSHOT_SPIRV_HEADERS=/opt/homebrew/include` | 312 | 9 | 9 | 782 s |

330 checks in both runs. **The reference for later tasks is the second row.** To reproduce it: run
`scripts/dev/mac_setup.sh`, then `brew install spirv-tools glslang vulkan-headers`, export the two variables, and run
the command. `run_all.py` only finds the headers through those variables or a CPM cache, not through Homebrew's
prefix.

What the Homebrew tools fixed: 34 checks that were skipped for `vulkan_headers` (23), `spirv_headers` + `spirv_val`
(8), `spirv_headers` (2) or `glslang` + `spirv_val` (1) now run, and all 34 pass. The 9 failures are the same set in
both runs.

### Every non-passing check (run with Homebrew tools)

Classes: (a) needs a tool the Mac lacks, (b) assumes Linux or Windows, (c) a real failure.

| Check | Result | Class | Reason |
|---|---|---|---|
| `tests/test_program_cache_reader.py` | TIMEOUT 600 s | a | Its fixture is built with `-fsanitize=address`. The ASan runtime of Apple clang 17 on macOS 27.2.1 hangs at start, before `main` (**verified**: an empty `int main(){return 0;}` built with `-fsanitize=address` is stopped by a 15 s alarm, while the plain and UBSan builds exit at once; `sample` shows it spinning in `__asan::InitializeShadowMemory` → `get_dyld_hdr` → `malloc`). The hung child outlives the runner's timeout and was killed by hand. |
| `tests/test_seed_reader.py` | FAIL 301 s | a | Same ASan hang; the test's own 300 s timeout. |
| `tests/test_mem_gate.py` | FAIL | b | `nx2/build.py` reads free memory from `/proc/meminfo` (Windows: `GlobalMemoryStatusEx`); macOS has neither, so it reads `None`. |
| `tests/test_mem_gate_children.py` | FAIL | b | `nx2/build.py` reads `/proc/<pid>/statm` and `/proc/<pid>/task/*/children`. |
| `tests/test_low_memory_notice.py` | FAIL | b | The fixture includes `<sys/sysinfo.h>` (Linux only). |
| `tests/test_prof_symbols.py` | FAIL | b | The fixture includes `<link.h>` and builds a Linux PIE ELF. |
| `tests/test_hookshot_launch.py` | FAIL | b | The macOS temp folder `/var/folders/...` is a symlink to `/private/var/...`; the test compares a resolved path with an unresolved one. Passes with `TMPDIR` set to a path without a symlink (**verified**). |
| `tests/test_linux_update.py` | FAIL (5 errors) | b | The same symlink: "the update would write through a symbolic link: /var/folders/...". Passes with `TMPDIR` set to a path without a symlink (**verified**). |
| `tests/test_appimage_source_headers.py` | FAIL | b | The same symlink: `Path.resolve()` leaves the unresolved temp root, so the missing header is not found. Passes with `TMPDIR` set to a path without a symlink (**verified**). |
| `nx2/test_insn.py` | skip | b | `RUN_ALL_SKIP` on both OSes: needs the game's modules and Unicorn. Run by hand below. |
| `nx2/test_leaf.py` | skip | b | The same. Run by hand below. |
| `nx2/test_dll.py` | skip | b | Needs a full Windows game build (`work/build/hookshot_game.dll`). |
| `nx2/test_bc_storage_views.py` | skip | b | Needs a Windows Vulkan device. |
| `tests/test_present_aspect_vulkan.py` | skip | a | Needs a Vulkan 1.3 device (none on this Mac). |
| `tests/test_builder_dlss_update.py` | skip | b | Windows Builder, .NET 8 fixture. |
| `tests/test_fs_path_utf8.py` | skip | b | Native Windows filesystem conversion APIs. |
| `tests/test_log_batch.py` | skip | b | The Windows log writer (SRW locks). |
| `tests/test_precompile_compute_guard.py` | skip | b | Windows structured exceptions. |

**No class (c) failure.** Every check not in this table passed.

Not tried (outside T02): Homebrew's `llvm` might have a working ASan runtime for the two class (a) checks
(**unknown**).

## Lifter differential tests on Raiders (step 3)

Run with `OOT_WORK=$PWD/work` and `OOT_DUMP` set as in `CLAUDE.md`. Logs are in `work/t02_*.txt` (not committed).

| Command | Result |
|---|---|
| `python -I nx2/census.py --nx2` | Passed, 6 s. Words per module: rtld 2,512, main 16,598,728, subsdk0 135,452, sdk 2,224,428. Untranslated: 460,368 `udf` words and 6 words that are not instructions; no other mnemonic is untranslated. |
| `python -I nx2/test_insn.py --per 6 --states 12` | **Cannot run on the Mac.** It sampled 3,614 encodings in 737 forms, then the harness build failed: `clang: error: unsupported option '-mcx16' for target 'arm64-apple-darwin27.2.0'`. 0 cases run. |
| `python -I nx2/test_leaf.py --count 500 --states 4` | **Cannot run on the Mac.** It picked and lifted 500 self-contained functions (14,876 instructions, 3 s), then failed to build the harness on the same `-mcx16` error. 0 cases run. |

The acceptance criterion for `test_insn.py` ("all pass", or the failing forms listed) **is not met**: no form could be
tested, so there are no results to list.

### Why, and what it means for the Deck

As a diagnostic only, both tests were run again with a `clang` wrapper first on `PATH` that adds `-arch x86_64`
(Rosetta is running on this Mac). No source was changed. Both then fail on the next line:

- `third_party/a64-kit/tests/insn_test.py` lines 151 and 170: the harness has `#include <windows.h>` and maps its memory
  with `VirtualAlloc`, with no `#ifdef`.
- `nx2/test_leaf.py` line 222 (`#include <windows.h>`) and lines 269-270 (`VirtualAlloc`): the same.

So both harnesses are **Windows only as written**, not just unable to build on arm64 (**verified** by the source lines
and the x86-64 build error). They cannot build on Linux either. The task's fallback ("mark the test Deck only, T08 runs
it there") does not hold:

- T06 step 5 and T08 step 2 (`nx2/test_leaf.py --count 1000 --states 4 --calls` on the Deck) would fail the same way on
  SteamOS (**inferred** from the source; not run on the Deck).
- Running them needs a POSIX path in both harnesses (`mmap` with `MAP_FIXED_NOREPLACE` in place of `VirtualAlloc`) plus
  an x86-64 host. That is new work for the plan: `insn_test.py` is under `third_party/`, which CONTRIBUTING.md says not
  to modify, so it would need a wrapper in `nx2/` or a change upstream. It is a candidate generic fix for T25.
  Recommendation: revise T06 and T08 before they run. Done the same day: new task T08a
  (`docs/plans/tasks/T08a-lifter-tests-linux.md`, change log in `05-roadmap.md`).

## Deviations

- `nx2/test_insn.py` and `nx2/test_leaf.py` are marked **"Windows only (as written)"**, not "Deck only". The reason is
  above.
- `tests/run_all.py` is unchanged (no Mac skip key exists; see "Game-free suite").

## The synced tree (T22d, 2026-11-24)

After the merge of `longshot/main` `8aa5ab87` (`docs/plans/reports/T22d-longshot-sync.md`). The suite is Longshot's now, so
its size changed; **this section is the reference for later tasks**, not the table above.

| Run | Command | Passed | Failed | Skipped | Wall time |
|---|---|---|---|---|---|
| Synced, T22d session 1 | `LONGSHOT_VULKAN_HEADERS=/opt/homebrew/include LONGSHOT_SPIRV_HEADERS=/opt/homebrew/include .venv/bin/python -I -B tests/run_all.py --jobs 4` | 915 | 72 | 23 | 1,324 s |
| **Synced, final (T22d session 4, 2026-11-26, `7758253f`)** | the same | **925** | **62** | **23** | 1,290 s |

**The final numbers (the reference for later tasks):** 925 passed, 62 failed, 23 skipped, 1,010 checks
(`work/t22d/suite_session4.log`). The 62 are the plain-Longshot list below, name for name (**verified**: `comm` of the
unique failing names against session 2's `suite_step4.log` leaves only `test_env_on` and `test_capture_pool_refresh`, which
pass now). No other failure.

(The header variables were renamed with the rest: `HOOKSHOT_*` became `LONGSHOT_*`. The log is `work/t22d/suite_final.log`.)

**Every failure explained** (each **verified**, by running the same checks on an unmodified checkout of `8aa5ab87`,
`work/t22d/suite_longshot_subset.log`):

- **62 fail on plain Longshot too, on this Mac.** By the first telling line of each (`work/t22d/suite_longshot_subset.log`):
  - Linux-only headers or calls: `test_pipeline_play_cache`, `test_pipeline_cache_save`, `test_prof_symbols` (`link.h`),
    `test_audio_output_preferences`, `test_audio_source_load`, `test_control` (`SOCK_CLOEXEC`), `test_crash_dialog` (`pipe2`),
    `test_crash_record` (`ucontext`), `test_fsr4_own_cache`, `test_game_layout`, `test_mods_list`, `test_oot_barrier`,
    `test_oot_state_tap`, `test_options_path`, `test_pcache_header_read`, `test_pipeline_cache_file` (`posix_fallocate`),
    `test_posix_cv_wake` (`linux/futex.h`), `test_preview_save`, `test_settings_atomic` (`host/posix/win32_posix.c` needs Linux);
  - `/proc` and Linux memory reads: `test_mem_gate`, `test_mem_gate_children`, `test_low_memory_notice`, `test_split_giants`;
  - macOS's temp folder behind a symbolic link: `test_program_cache_cleanup`, `test_longshot_ctl`, `test_longshot_launch`,
    `test_nonuniform_image_arrays`, `test_program_cache_one_variant`, and `test_appimage_source_headers` as in T02;
  - the ASan hang of T02 (timeouts or 300 s): `test_seed_reader`, `test_program_cache_reader`, `test_vram_compact`,
    `test_perf_report`; timeouts at 600 s also in `test_audio_source`, `test_heart_containers`, `test_obj_cache_size`;
  - Longshot's own fixtures that no longer match its sources, or Apple clang's stricter warnings: `test_amd_subgroup_profiles`,
    `test_shader_profile_caps` (`driverVersion`), `test_crt_options`, `test_menu_text_field` (`preview_locked`), `test_flat_map`,
    `test_menu_save_atomic`, `test_mirror_trim`, `test_pads_after_menu`, `test_rdna2_mesh_only`, `test_readback_timeout_source`,
    `test_target_image_reuse`, `test_report_run`, `test_reshade_fx`, `test_vibration_menu`, `test_thinlto_tls` (clang++ abort),
    `test_dev_packs`, `test_link_skip`;
  - Linux tooling or containers: `test_appimage_package_retry`, `test_checks_container`, `test_job_queue`,
    `test_pipeline_share`, `test_pipeline_tour`, `test_profile_report_names`, `test_rumble_menu`, `test_sim_turf_settings`,
    `test_tracy_funcs`.
- **10 are ours, and wait for step 4** (each tests a Raiders fix whose code went with Longshot's side of a shared file):
  `test_as_submitted` (T17a), `test_pool_list_all` (T17b), `test_frame_log_offscreen` (T17), `test_audio_effects` (T18),
  `test_movie_tls_slots` (T19), `test_pgo_posix` (T22: dropped for Longshot's `pgo_rt.c` once confirmed on the Deck, the test
  with it), `test_raiders_time` (T22b), `test_raiders_default_skip` (`gpu-hang-level-load`), `test_stall_watch`, and
  `test_ub_index` (`level-lag-and-smear`). Step 4 makes each pass or removes it with its fix.
- **After step 4 (T22d session 2, 2026-11-25):** `923 passed, 64 failed, 23 skipped in 1319 s` (`work/t22d/suite_step4.log`,
  the same command). The ten above are gone: nine pass, `test_pgo_posix` was removed with `host/posix/pgo_posix.c` (Longshot's
  `pgo_rt.c` does it). Of the 64, 62 are the plain-Longshot list above, name for name; `test_env_on` and
  `test_capture_pool_refresh` were new and are fixed (`477ccf6c`, `fac5d680`; each passes alone). The new
  `tests/test_raiders_occ_held.py` passes. Step 5 (session 4) ran the suite again: the final row of the table above.
- `test_sampler_admission` failed on plain Longshot's run and passed here: a concurrency check, flaky on this Mac
  (**inferred**: it asserts a single create across threads).

`scripts/dev/mac_setup.sh` was not re-run after the merge (refused by the session's permission check), so `liba64emit` is
the pre-merge build; no check above fails for that reason (**verified**: none of the 72 is a lifter emitter check).
