# T22c · The order thread's hold on `sync_order_mu` (2026-12-16)

Session 4 left this lead open: the Presentation Thread waited 6-8 ms a present for `sync_order_mu`, held by the order
thread (`sync_watch`). After the recorder thread and the per-draw series, it still waited 3-5 ms a present
(`T22c-perdraw-port.md`). The user asked to take it on. Branch `task/T22c-order-thread`, from `task/T22c-perdraw-port` at
`62ea7ff6`.

Every claim is **verified** (the command, file or log line named) unless it says **inferred** or **unknown**.

## Short answer

- **The wait is the frame's critical path, not contention.** All of the Presentation Thread's wait is at its **present**:
  9.2-9.7 ms, in about half the frames. It waits behind one hold of the order thread a frame that **replays the frame's main
  work**: three submissions stopped at a wait for the main thread's CPU signal, 9.8-10.3 ms. A frame cannot be shown before
  its work is recorded. Had the order thread not replayed that work, the present's own `drain(0)` would have, on the
  Presentation Thread, in the same time. A hand-off or a shorter hold would not shorten the frame (**inferred** from the
  counters below).
- **What is the order thread's own:**
  - its start after the signal, 0.44-0.47 ms on average, the millisecond it sleeps;
  - the capture at the CPU event, 0.27 ms.
- **Tried and reverted: `RX_VK_WATCH_WAKE`**, the signal waking the order thread at once.
  - **Latency:** its start fell to 0.03 ms.
  - **Route:** 58.9 / 58.7 / 57.8 fps woken against 58.1 / 58.5 / 58.2 off, inside the runs' spread.
  - It is reverted (`0ded94b3`), as #2030 was.
- **Kept:** the `RX_VK_LOG_SETTLE` counters that found this (`cd355762`, `cd584979`). They are measurement only.
- **Where the last ~3 fps are:** the ~9.6 ms of replay of the frame's main work after the main thread's signal. It is
  single-threaded on the order thread and on the frame's critical path. Making it shorter is per-draw work. Making it start
  earlier would need that work recorded before the data it reads is written (**unknown** whether any of it can be).

## The counters

`RX_VK_LOG_SETTLE=1` (a diag switch) now also logs, every 3000 readbacks:
- each thread's `sync_order_mu` locks and waits by where they were asked (submit, present, a fence or wait, a readback's
  look, a catch-up);
- the order thread's holds by what they did (let nothing on, let stopped work on, forced a drain), with the submissions
  they replayed and the others' waits behind each kind;
- the order thread's start after the CPU's latest signal;
- the capture at a CPU event's met wait.

Off, the lock costs the same one flag load as before.

## The measurements (the route, the per-draw build plus the counters)

**`ot-measure1`** (a typical 3000-readback line):

| Thread, site | Locks a present | Waited | Each | A present |
|---|---|---|---|---|
| Presentation Thread at present | 1.00 | 405 of 749 | 9.69 ms | 5.23 ms |
| Presentation Thread at submit | 3.00 | 73 | 0.01 ms | 0.00 ms |
| Presentation Thread at a fence or wait | 1.00 | 1 | 0.00 ms | 0.00 ms |
| main thread at a fence or wait | 3.98 | 1,145 | 0.48 ms | 0.72 ms |
| main thread at submit | 2.00 | 0 | — | 0.00 ms |

| The order thread's holds | A present | Each | Submissions replayed | Others waited behind them |
|---|---|---|---|---|
| let nothing on | 2.49 | 0.001 ms | 0 | 0.00 ms a present |
| let stopped work on | 0.54 | 10.27 ms | 1,215 (3 a hold) | 5.23 ms a present |

**`ot-measure3` and `-4`** (with the latency and capture counters):
- **Latency:** the holds that let work on began 0.444-0.472 ms after the CPU's latest signal (most 1.3-2.0 ms).
- **Capture:** the captures at a CPU event's met wait took 0.27 ms each, with the recording they finish (0.26 ms a present).
- **The holds:** 9.84-9.86 ms each.
- **Speed:** 58.3 and 57.9 fps.

**Also verified:**
- **Not CPU-saturated:** the threads' CPU share in 10 s (`HOS_THREAD_TIMES=10`) sums to about 280% of a core, on a process
  that may run on 6 logical processors.
- **The order thread:** 29-31% of a core, about 5 ms a frame: the replay above.
- **The stopped work** (`queues ordered by their events`): about 4.4 submissions a frame stop at a wait, nearly all go on
  once it is met, and 3 waits were gone past in the run.

## RX_VK_WATCH_WAKE (tried, reverted)

- **The change:** `event_signal_queued` bumped a count under a small lock and notified a condition variable. `sync_watch`
  waited on it for a millisecond at most instead of `Sleep(1)`.
- **The check:** `tests/test_watch_wake.py` checked the wiring and the wait, compiled from the source. It failed on the source
  before the change.
- **The A/B:** one build (`vk_replay.cpp` md5 `08951f58…` on both machines), three interleaved pairs, order off, on, on, off,
  off, on. The real save was unchanged in all six runs.

| Run | Wake | Mean fps | 1% low | p99 | Slowest 10 s window | Slowest time-log | Start after the signal | Present wait, each |
|---|---|---|---|---|---|---|---|---|
| `ow-off1` | =0 | 58.1 | 34.0 | 20.71 | 541 | 0.885 | 0.41-0.45 ms | 9.65 ms |
| `ow-on1` | on | 58.9 | 34.6 | 20.25 | 555 | 0.966 | 0.03 ms | 8.69 ms |
| `ow-on2` | on | 58.7 | 35.5 | 20.02 | 566 | 0.960 | 0.03 ms | 8.85 ms |
| `ow-off2` | =0 | 58.5 | 33.6 | 20.43 | 560 | 0.946 | 0.37-0.45 ms | 8.78 ms |
| `ow-off3` | =0 | 58.2 | 33.9 | 20.24 | 554 | 0.957 | 0.40-0.47 ms | 9.39 ms |
| `ow-on3` | on | 57.8 | 33.5 | 21.04 | 537 | 0.858 | 0.03 ms | 8.45 ms |

- **Verdict:** the means are 58.5 against 58.3. The lowest run is a woken one. No difference beyond the spread.
- **Why it could only be small:** at most 0.45 ms on the half of frames that wait, about 0.2 ms a frame (**inferred**).
- The 0, 1 or 2 present waits a run in the "at present" line moved with each run's pace more than with the switch.

## What this means for T22c

The held-60 check's best route runs are now:
- slowest 10 s window 554-566 of 590;
- slowest time-log window 0.946-0.966 of 0.98;
- p99 20.0-20.5 ms, which passes.

The remaining lead is the replay of the frame's main work: ~9.6 ms after the main thread's signal, single-threaded.
- **A profile of that replay:** the order thread's samples, with session 2's sampler (`HOS_SAMPLE`), would show where its
  time goes now that the per-draw series is in.
- **Longshot's later replay changes not yet looked at:** #3903 part sizes by outstanding GPU work, #3760 clears as load ops.
- **Starting that replay before the signal** would need the work's reads of guest memory to be known as not changed by what
  the main thread writes before it. That is **unknown**, and a correctness risk of the kind T22d's black frames came from.

## State left behind

- **Branch:** `task/T22c-order-thread`, five commits on `62ea7ff6`:
  - the two counter commits;
  - `RX_VK_WATCH_WAKE` and its revert;
  - this report.
  - Nothing pushed.
- **The Deck:** the build of this branch's head (`vk_replay.cpp` md5 `6feba371…` on both machines; no `RX_VK_WATCH_WAKE` in
  `longshot_vk.so`). The runs `ot-measure1`-`4` and `ow-*` are in `~/raiders/work/runs/`.
- **Not in git:** `work/t22c/picks/` (outputs, `summ.txt`, `held60.txt`, the build and run logs).
