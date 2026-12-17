# T22c · A profile of the order thread's replay (2026-12-16/17)

`T22c-order-thread.md` found the order thread's long hold to be the frame's critical path: ~9.6 ms of replay of the frame's
main work after the main thread's CPU signal, which the present waits for. The user asked to profile that replay. Branch
`task/T22c-order-thread`.

Every claim is **verified** (the command, file or log line named) unless it says **inferred** or **unknown**.

## Short answer

- **Where the order thread's running time goes** (`op-prof`, 1,858 running samples of 13,691):
  - 86% is `replay` (via `resume_queue` → `run_submit`), and 60% is `draw()`.
  - The per-draw work is spread out: `build_descriptors` 18%, `split_part` 9.8%, `program_for` 9.7%, `gpu_buffer_bind` 9.3%,
    `flush_ub_updates` 7.4%, and many under 4%.
  - **One concentrated cost: `SetThreadAffinityMask` at 7.6%.** Each stopped submission's `run_submit` moved the thread onto
    the replay's core and back (`ReplayPin`).
- **Kept: `RX_VK_PIN_SPAN`**, one pin for everything a look lets on.
  - Speed: 58.8 / 59.0 / 58.7 fps against 58.4 / 58.0 / 58.7 (+0.5 fps on the mean, at the edge of the spread).
  - Every span run had the lower p99 (19.97-20.02 ms against 20.23-20.37) and the larger slowest 10 s window (562-571
    against 550-563).
  - It changes only where the thread runs, not what it records.
- **Tried, not kept:** the recorder thread on the reserved core's second logical processor (`RX_VK_RECORDER_PIN=sibling`, an
  existing experiment switch). It ran at 56.9 / 56.1 fps alone and 57.5 / 58.5 with the span, against 58.4 / 58.0: worse. It
  shares the core with the replay.
- **The held-60 check:**

  | Line | Best (span runs) | Needed |
  |---|---|---|
  | Slowest 10 s window | 562-571 frames | 590 |
  | Slowest time-log window | 0.957-0.968 | 0.98 |
  | p99 | about 20 ms | under 25 ms (passes) |

  Still about 2 fps short on the slowest stretch.

## The profile

- **The run:** `op-prof` is the route command plus `HOS_PROFILE_EVERY=10 HOS_SAMPLE_ALL=…/all.txt`. The sampler is on from
  100 s to 320 s (`work/t22c/s2/prof_go.sh`). That is session 2's `c60-prof` setup, on the per-draw build with the order
  thread's counters.
- **The samples:** 258 MB of stacks.
- **How it was read:** on the Deck against the build's own binaries, with session 2's `thread_prof.py` (thread
  `mkw_vk_order`: the file's names use `_`), plus `work/t22c/picks/callees_of.py` (new: a function's samples by the function
  below it). Outputs: `work/t22c/picks/op_prof_order.txt`.
- **The order thread ran in 13.6% of the sampled instants.** The rest is `Sleep` in `sync_watch` between looks (96.9% of its
  libc leaves are the sleep's).

**Inclusive shares of its running samples:**

| Function | Share | Below it |
|---|---|---|
| `resume_queue` → `run_submit` | 97.7%, 96.0% | |
| `replay` | 86.2% | |
| `draw` | 60.2% | |
| `build_descriptors` | 18.0% | |
| `split_part` | 9.8% | `flush_ub_updates` 64%, `begin_recording` 25% |
| `program_for` | 9.7% | itself 35%, `answer_handles` 31%, `still_valid` 20% |
| `gpu_buffer_bind` | 9.3% | itself 44%, `texture_gpu_wrote` 22%, `wb_pages_note` 10% |
| `SetThreadAffinityMask` | 7.6% | from `run_submit`'s and `ReplayPin`'s pins |
| `flush_ub_updates` | 7.4% | `gpu_buffer_bind` 51%, `stream_copy` 20% |
| `bind_descriptors_lean` | 3.8% | |
| `tex_desc_touch_slow` | 3.4% | |
| `uniform_range` | 3.3% | |
| `graphics_pipeline` | 3.1% | |

- **Leaf modules:** `longshot_vk.so` 77.8%, libc 20.2% (the affinity calls and the copies), `longshot` 1.5%
  (`collect_in`), the driver 0.5%. With the recorder thread, the Vulkan calls are off this thread.

## RX_VK_PIN_SPAN

- **What it does:** `schedule()` makes one `ReplayPin` at the first stopped queue it lets on and keeps it to the look's end.
  The pins are counted, so each `run_submit`'s own pin inside it makes no call. A look that lets nothing on is not pinned.
  `=0`: each `run_submit` pins and unpins, as before.
- **Why it matters here:** the order thread lets about three submissions on a look (`T22c-order-thread.md`), so each look made
  6 affinity calls and now makes 2.
- **`tests/test_pin_span.py`** (new) checks the source, then compiles `ReplayPin` from it with a counting stand-in for the
  call: 2 calls a look with the span, 6 without, none for a look that lets nothing on.

**The A/B:** one build (`vk_replay.cpp` md5 `f7a87add…` on both machines). Order: base, span, sib, both, both, sib, span, base,
then span, base. Every run is the route command plus the settle counters. The real save was unchanged in all 10 runs; 0
skips, 0 device lost, no Vulkan error.

| Run | Switches | Mean fps | 1% low | p50 | p95 | p99 | Slowest 10 s window | Slowest time-log |
|---|---|---|---|---|---|---|---|---|
| `pp-base1` | `RX_VK_PIN_SPAN=0` | 58.4 | 32.1 | 16.96 | 18.98 | 20.23 | 563 | 0.954 |
| `pp-span1` | (default) | 58.8 | 33.7 | 16.85 | 18.65 | 20.02 | 569 | 0.967 |
| `pp-sib1` | `=0`, `RX_VK_RECORDER_PIN=sibling` | 56.9 | 34.0 | 17.52 | 19.47 | 20.98 | 535 | 0.910 |
| `pp-both1` | `RX_VK_RECORDER_PIN=sibling` | 57.5 | 33.0 | 17.24 | 19.23 | 20.63 | 561 | 0.918 |
| `pp-both2` | `RX_VK_RECORDER_PIN=sibling` | 58.5 | 33.4 | 16.97 | 18.76 | 20.34 | 562 | 0.938 |
| `pp-sib2` | `=0`, `RX_VK_RECORDER_PIN=sibling` | 56.1 | 31.6 | 17.73 | 19.56 | 21.19 | 532 | 0.917 |
| `pp-span2` | (default) | 59.0 | 36.1 | 16.84 | 18.62 | 20.00 | 562 | 0.968 |
| `pp-base2` | `RX_VK_PIN_SPAN=0` | 58.0 | 33.8 | 17.09 | 19.04 | 20.37 | 550 | 0.946 |
| `pp-span3` | (default) | 58.7 | 32.5 | 16.87 | 18.68 | 19.97 | 571 | 0.957 |
| `pp-base3` | `RX_VK_PIN_SPAN=0` | 58.7 | 34.1 | 16.88 | 18.93 | 20.36 | 559 | 0.956 |

- **The third pair was run** because the gain is small. It came out even on the mean. The p99 and the slowest window still
  went the span's way, as in the first two.
- **Not repeated:** the gear and beach checks. Where the thread runs does not change what it records (**inferred**).

## Where the rest is

- **Nothing concentrated is left on this thread.** The remaining cost is per draw and per part, a few percent each:
  - `program_for`'s own lookup and `still_valid`;
  - `answer_handles`;
  - `gpu_buffer_bind` and its `texture_gpu_wrote`;
  - the part's uniform flush.
- **Each needs its own look** at what it does for Raiders' ~2,200 uniform updates a frame. That is per-draw work like the
  series, with smaller gains each (**inferred**).
- **The other lever** is how the frame's main work is split: three submissions replayed one after the other on one thread,
  after the main thread's signal. Recording them on two threads would need the replay's state split (**unknown** cost; a
  large change).

## The Mac checks

- `tests/run_all.py --changed task/T22c-perdraw-port`: every check that reads the changed files (`work/t22c/picks/changed4.log`).
- The result: 167 passed, 8 failed, all 8 baseline names.
- `test_pin_span` passes. `tests/test_readback_part.py`, which cuts `schedule()` out, needed stand-ins for the pin; they are
  in the pin-span commit.

## State left behind

- **Branch:** `task/T22c-order-thread`, now with `a31b4e5d` (`RX_VK_PIN_SPAN`, its test and the fixture fix) and this report. Nothing pushed.
- **The Deck:** the build of the span commit, on by default (its renderer source is `a31b4e5d`'s: only a test changed since). The runs `op-prof` (with its 258 MB `all.txt`) and `pp-*`
  are in `~/raiders/work/runs/`. `op-prof/all.txt` can be deleted once this report is read.
- **Not in git:** `work/t22c/picks/callees_of.py` (also copied to the Deck's `~/raiders/work/t22c/`) and the outputs.
