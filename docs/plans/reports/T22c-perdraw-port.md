# T22c · Longshot's per-draw replay series, ported (2026-12-15)

The user asked to port the series that `T22c-longshot-picks.md` ("The per-draw series: why it is a port") left as the next
lead. These are eleven of Longshot's changes, from 1 to 7 December, that cut the replay thread's CPU time per draw. They
were ported onto the C pipeline one commit each, then measured on the Deck. Branch `task/T22c-perdraw-port`, from
`task/T22c-longshot-picks` at `9995c9c4` (the recorder-thread default).

Every claim is **verified** (the command, file or log line named) unless it says **inferred** or **unknown**.

## Short answer

- **Kept: all eleven, on by default as Longshot ships them.**
  - **Speed:** on the T17 route, the series on gave **58.3 / 58.3 / 57.7 fps against 55.4 / 53.7 / 52.9 off** (one build,
    three interleaved pairs). That is a mean of +4.1 fps (+7.6%), and every on run was above every off run.
  - **Frame times:** p99 20.25-20.45 ms against 21.78-22.54. 1% low 33.7-35.7 against 32.0-33.0.
- **The held-60 check is closer** but still fails on two of its three lines:

  | Line | Measured (on) | Needed |
  |---|---|---|
  | Slowest 10 s window | 554-563 frames (was 516-531) | 590 |
  | Slowest time-log window | 0.932-0.951 (was 0.894-0.898) | 0.98 |
  | p99 | 20.25-20.45 ms | under 25 ms (passes) |

- **Correctness:**
  - **A route run with every check mode on** (`pd-check`) found **0 mismatches**: `draw_overhead_lean` 361.7 M checks,
    `ubo_ssbo_fast` 71.3 M, `tex_desc_memo` 49.0 M (98.6% hits), `pipe_fast` 19.1 M, `push_words_bulk` 2.5 M, and our
    uniform index 0 differences. The texture-history and CPU-words checks logged no mismatch either: they log each one at
    once.
  - **The gear menu** is the same by pixels, the route the same by eye, and the beach tutorial keeps 100/100.
  - 0 skips, 0 device lost and the real save unchanged in all 10 Deck runs.
- **Against today's pre-series build:** the recorder-thread default alone gave 56.4 and 56.7 fps (`pk-default1`, `-2`), so
  the series on is about +1.5 fps over it. These are different builds about an hour apart, so this comparison is
  **inferred**. The series' off switches are not the old code exactly: some keep small changes (see "What the off switches
  leave on").

## The commits

Each upstream change is one commit (`git cherry-pick -x`), with a `(raiders) Ported:` paragraph saying how it was adapted.
Upstream order:

| Upstream | Ours | Switch(es) | Adapted |
|---|---|---|---|
| #2920 `05fe90f6` | `454a43b7` | `RX_VK_TEX_DESC_MEMO` | No depth layout (sampled depth stays `GENERAL`; the memo keeps no depth flag). T17a's `storage_as_submitted` asked before the buffer memo, and its copies are never stored in it |
| #2899 `018dd2ef` | `791b2542` | `RX_VK_DESC_DELTA`, `RX_VK_UB_GAP8`, `RX_VK_WB_LEARN_FAST` | No depth-feedback test. The 8-slot gap store shared with our `ub_index` path (`ub_gap_keep`). The same 6 `bind_gen` bumps as upstream, so the per-stage delta sees the same changes |
| #3001 `4e762a4b` | `f9fc33bd` | `RX_VK_TEX_BTREE_GET_FAST` | The quick touch stamps `last_frame` (no SIEVE eviction, #2810). Our `texture_get` was identical to upstream's base, so its memo skips nothing extra |
| #2997 `54877b1a` | `b19fdd38` | `RX_VK_WB_CPU_WORDS_FAST` | The ten functions it changes were identical to upstream's base |
| #2991 `d6329189` | `62977204` | `RX_VK_PIPE_FAST` | `graphics_pipeline`, `PipeFast` and `pipeline_key` were identical to upstream's base |
| #2976 `7efa6701` | `f882b5a4` | `RX_VK_UBO_SSBO_FAST` | The active-UB envelope is kept beside `ub_index` and `ub_shadow` at the push, the prune and the bench's truncate. `storage_as_submitted` comes before `fast_read_bind` |
| #2952 `1ce8f589` | `7ededb5c` | `RX_VK_DESC_SPAN_FAST` | Applied cleanly. Its UBO skip is safe with T17a's snapshot (one copy a range a recording; it turns itself off without dedup) |
| #2968 `b40214d2` | `33a20736` | `RX_VK_RECORDER_FAST` | `vk_recorder.h` and `vk_work.h` were identical to upstream's base |
| #2949 `2eb2f9f1` | `53607021` | `RX_VK_CMD_FAST` | Equal render-target serials keep the pass (no depth layout or clear to compare). Push-constant sites are a subset of upstream's |
| #3048 `7cd35e4b` | `a37e65c8` | `RX_VK_DRAW_OVERHEAD_LEAN` | Every function its guards leave out was identical to upstream's base. Raiders' default skip (`raiders_skip`) still runs. `dlssg_loaded` became our `dlss_fg_wanted`. #3032's image-refusal rule taken (no effect on RADV) |
| #3328 `cf6ce98f` | `75f3fb8c` | `RX_VK_PUSH_WORDS_BULK`, `RX_VK_SPAN_HEAT_PLAIN`, `RX_VK_RECORDER_RETIRED` | `do_present` keeps our present call, with the retired sweep's `texture_frame` |

**Ported in every one:**
- Each new A/B read asks `host->version >= 36` first, as `tests/test_hos_ab.py` holds.
- Upstream's depth/stencil read-only layouts (#2765) are not merged here, so nothing of them was ported.

**Test commits:**
- `fb71100a`: 19 checks follow the series, among them the three T17a uniform-snapshot checks (behaviour unchanged, the
  in-place bind is now `fast_read_bind`) and `test_raiders_default_skip`'s anchor.
- `74909f0a`: two more checks, as Longshot has them.

**How it was checked before the Deck:**
- `work/t22c/picks/syncheck.sh`, a Mac `clang++ -fsyntax-only` of the renderer's files against the previous commit, prints
  only new errors.
- `work/t22c/picks/fncmp.py` compares a function between two revisions.
- Each series' own tests passed before its commit.
- Deck builds after the 2nd, the 9th and the 11th port: exit 0, 0 warnings.

## What the off switches leave on (why "off" is not the pre-series build)

- `host/nvn_native.c` (#2899): `nvnMemoryPoolInvalidateMappedRange` and `nvnBufferInvalidateMappedRange` skip
  `CPU_NO_ACCESS` pools and pools without guest memory.
- #3032's refusal rule in `bind_descriptors`.
- The 8-slot gap cache's helper.
- Descriptor update templates created at layout time (used only with `RX_VK_CMD_FAST`).

So the off runs measure the series' switches, not exactly the old code. That is the measurement Longshot's own PRs make.

## The A/B runs (the route, 330 s; columns from 90 s)

- **The build:** the final series build (`75f3fb8c`'s tree). `vk_draw.cpp` md5 `f3cb174b…` on both machines,
  `longshot_vk.so` built at 22:50, with the acceptance's build command, exit 0, no warnings.
- **The runs:** `work/t22c/picks/route.sh`, as in the picks report. Off sets all fifteen switches to 0
  (`work/t22c/picks/series_env.sh`). Order: off, on, on, off, off, on.
- **Every run's start line:** "Auto: the recorder thread only (3 cores of 6 logical processors; ...)".

| Run | Series | Mean fps | 1% low | p50 | p95 | p99 | Slowest 10 s window | Slowest time-log | ub | Skips / lost |
|---|---|---|---|---|---|---|---|---|---|---|
| `pd-off1` | off | 55.4 | 32.0 | 17.95 | 20.36 | 21.78 | 506 | 0.865 | 2,222 | 0 / 0 |
| `pd-on1` | on | 58.3 | 35.7 | 16.99 | 19.09 | 20.25 | 563 | 0.950 | 2,221 | 0 / 0 |
| `pd-on2` | on | 58.3 | 33.7 | 17.01 | 18.96 | 20.33 | 554 | 0.951 | 2,222 | 0 / 0 |
| `pd-off2` | off | 53.7 | 33.0 | 18.63 | 20.97 | 22.54 | 506 | 0.842 | 2,222 | 0 / 0 |
| `pd-off3` | off | 52.9 | 33.0 | 18.76 | 20.73 | 22.34 | 494 | 0.860 | 2,222 | 0 / 0 |
| `pd-on3` | on | 57.7 | 33.7 | 17.18 | 19.22 | 20.45 | 562 | 0.932 | 2,220 | 0 / 0 |
| `pd-check` | every check mode on | 46.9 | — | 21.16 | 23.47 | 24.94 | 462 | — | — | 0 / 0 |

- The columns are measured as in the earlier reports (`work/t22d/held60.sh`, `work/t22c/s3/summ.py`; `work/t22c/picks/held60.txt`,
  `summ.txt`).
- The check run's speed is not a measurement: it runs both paths.
- **Occlusion counts:** 5,226-5,229 reports in every run, 53.3-54.8% of them 0, 0 left visible.
- The real save's md5 was `6030255b7a97b10397ffb41148fad20c` before and after each of the 10 runs (`work/t22d/saves.txt`).

## The picture

- **The gear menu by pixels** (`pd-gear-on` against `pd-gear-off`; `work/t22d/gearcmp.py` from present 6,000;
  `work/t22c/picks/gearcmp2.txt`):
  - each on shot against its nearest off shot: mean difference 1.65-2.96, 2.49-4.67% of pixels off by more than 32;
  - the off run's own consecutive shots: 2.43-3.49 and 3.81-5.65%.
  - The same within the menu's motion.
- **The route by eye:** `pd-off2`, `pd-on1` and `pd-on2` side by side (`work/t22c/picks/eye/series_off_on.png`, not in git).
  The world, ink, nets, crates and HUD are as off has them, with no missing or corrupt surface.
- **T13's beach check** (`pd-beach-on`):
  - **Health:** 100/100 at presents 8,520, 14,400 and 21,120 at the reticle step (`work/t22c/picks/eye/beach_series.png`).
  - **The occlusion log:** 5,010 reports, 56.4% of them 0, 0 left visible.
- **Not run:** the pop-in count.

## The Mac suite

- **Before the test commits** (`work/t22c/picks/suite3.log`): `920 passed, 80 failed`. The 17 new failures were fixtures
  and text checks (above).
- **After `fb71100a`** (`suite4.log`): `935 passed, 65 failed`. The two new ones are fixed in `74909f0a`.
- **On the final code** (`74909f0a`, `work/t22c/picks/suite5.log`): `937 passed, 63 failed, 23 skipped in 1278 s (linux, 4 at
  once)`.
  - The 63 failures have the same names as session 4's baseline, none new and none gone.
  - The series' own checks pass (`test_tex_desc_memo`, `test_vk_draw_overhead_lean`, `test_vk_cmd_fast`,
    `test_push_words_bulk`, `test_span_heat_plain`, ...), as do ours (`test_raiders_threads`, `test_as_submitted`).
  - No `<name> 2|3.<ext>` copies before any run.

## Next

- The held-60 check needs about 3 fps more on the route's slowest stretch: window 563 of 590, time-log 0.951 of 0.98.
- T22c session 4's lead, the order thread's hold on `sync_order_mu`, is still open. With the recorder thread the
  Presentation Thread's wait for it fell to 2.7-4.1 ms a present (`ordermu.txt`, picks report).
- Longshot's later runtime changes not yet looked at (**unknown** gain):
  - #3903 part sizes by outstanding GPU work, which Longshot measured on a Deck at +3.3% (Goron) and -0.4% (Market);
  - #3760 clears as load ops;
  - #3361 fragment-only barriers (no difference on RADV in Longshot's test).

## State left behind

- **Branch:** `task/T22c-perdraw-port`, 14 commits on `9995c9c4`: the 11 ports, two test commits and this report. Nothing
  pushed. It holds `task/T22c-longshot-picks`, which holds `task/T22c-raiders-sixty-fps`.
- **The Deck:** the final build, and the runs `pd-*` in `~/raiders/work/runs/`.
- **Not in git** (`work/t22c/picks/`): `syncheck.sh`, `fncmp.py`, `series_env.sh`, `other.sh`, the outputs and logs, and
  `eye/` (game pictures).
