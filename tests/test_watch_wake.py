"""(raiders, the order thread) RX_VK_WATCH_WAKE: the CPU's nvnEventSignal (event_signal_queued) wakes the order thread
(sync_watch) at once instead of at its next millisecond's look (gpu/vk/vk_replay.cpp).

On the Steam Deck's T17 route about half the frames' main work waits for the main thread's CPU signal; the order thread
lets it on and the present waits for it. The order thread began 0.44-0.47 ms after the signal on average, the millisecond it
slept (docs/plans/reports/T22c-order-thread.md).

1. The source: event_signal_queued wakes the watch after the signal is counted and in the list (ev_cpu_signals), and only
   on the submitting thread's path; sync_watch waits on the condition variable for a millisecond at most, ends its wait at a
   new signal, and keeps Sleep(1) when the switch is off; watch_wake bumps the count under the lock and notifies.
2. The wait, compiled from the source's own lines with a stand-in loop: a signal made while the watch waits ends its wait
   well before the millisecond, one made before it starts waiting is not lost, and with no signal it waits the millisecond.
python -I -B tests/test_watch_wake.py [--cxx clang++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]


def block(text, marker):
    """From marker to the brace closing its first one"""
    start = text.index(marker)
    at = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    return text[start:at]


FIXTURE = r'''
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <thread>

std::mutex watch_wake_mu;
std::condition_variable watch_wake_cv;
uint64_t watch_wake_gen = 0;
@@WAKE@@
// (sync_watch's wait, as the source has it)
static double wait_once(uint64_t& woken) {
    const auto t0 = std::chrono::steady_clock::now();
    @@WAIT@@
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}
int main() {
    int bad = 0;
    uint64_t woken = 0;
    // (no signal: the millisecond)
    double ms = wait_once(woken);
    if (ms < 0.9) std::printf("FAIL: with no signal the watch waited %.3f ms, not the millisecond\n", ms), bad++;
    // (a signal made before the watch waits: not lost, the wait ends at once)
    watch_wake();
    ms = wait_once(woken);
    if (ms > 0.5) std::printf("FAIL: a signal made before the wait was lost (%.3f ms)\n", ms), bad++;
    // (a signal made while it waits: the wait ends then, well before the millisecond, many times over)
    for (int i = 0; i < 200; i++) {
        std::thread t([] { std::this_thread::sleep_for(std::chrono::microseconds(100)); watch_wake(); });
        ms = wait_once(woken);
        t.join();
        if (ms > 0.9 && bad < 5) std::printf("FAIL: a signal during the wait did not end it (%.3f ms)\n", ms), bad++;
    }
    if (bad) return 1;
    std::printf("ok: the wait\n");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    src = (ROOT / "gpu/vk/vk_replay.cpp").read_text(encoding="utf-8")
    fail = []
    sig = block(src, "void event_signal_queued(uint64_t gpu, uint32_t value) {")
    sync_path = sig[:sig.index("return;")]
    if "if (watch_wake_on()) watch_wake();" not in sync_path:
        fail.append("event_signal_queued does not wake the watch on the submitting thread's path")
    elif sync_path.index("ev_cpu_signals.fetch_add(1, std::memory_order_release);") > sync_path.index("watch_wake();"):
        fail.append("event_signal_queued wakes the watch before the signal is counted")
    watch = block(src, "void sync_watch() {")
    wait = watch[watch.index("if (watch_wake_on()) {"):watch.index("if (!blocked_n.load()) continue;")]
    if "watch_wake_cv.wait_for(wk, std::chrono::milliseconds(1), [&] { return watch_wake_gen != woken; });" not in wait:
        fail.append("sync_watch does not wait on the wake for a millisecond at most, ended by a new signal")
    if "Sleep(1);" not in wait:
        fail.append("sync_watch with RX_VK_WATCH_WAKE=0 no longer sleeps its millisecond")
    wake = block(src, "void watch_wake() {")
    if "watch_wake_gen++;" not in wake or "watch_wake_cv.notify_one();" not in wake:
        fail.append("watch_wake does not count the signal under its lock and notify")
    if 'env_on_or("RX_VK_WATCH_WAKE", 1)' not in block(src, "bool watch_wake_on() {"):
        fail.append("RX_VK_WATCH_WAKE is not on by default")
    if fail:
        raise SystemExit("FAIL: " + "; ".join(fail))
    # (the wait's own lines: the if-branch, without its else)
    wait_lines = wait[len("if (watch_wake_on()) {"):wait.index("} else {")]
    fixture = FIXTURE.replace("@@WAKE@@", wake).replace("@@WAIT@@", wait_lines)
    with tempfile.TemporaryDirectory(prefix="watch-wake-") as tmp:
        cpp, exe = Path(tmp) / "t.cpp", Path(tmp) / "t.exe"
        cpp.write_text(fixture, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", "-pthread", "-Wall", "-Wextra", "-Werror", str(cpp), "-o", str(exe)], check=True)
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        print(r.stdout.strip())
        if r.returncode:
            raise SystemExit("FAIL: the order thread's wait")
    print("PASS: RX_VK_WATCH_WAKE: the CPU's signal wakes the order thread at once; a millisecond with none, Sleep(1) at =0")


if __name__ == "__main__":
    main()
