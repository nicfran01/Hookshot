"""(raiders, T22c profile) RX_VK_PIN_SPAN: a look at the stopped queues (schedule) that lets work on keeps the thread on the
replay's core for all of it, one ReplayPin around the look, not a pin and an unpin around each submission's run_submit
(gpu/vk/vk_replay.cpp).

The order thread lets about three submissions on at a time; SetThreadAffinityMask, a sched_setaffinity call and a move to
another core each, was 7.6% of its running samples on the Steam Deck (docs/plans/reports/T22c-profile.md).

1. The source: schedule makes its pin at the first queue it lets on (not for a look that lets nothing on), under the switch,
   and before resume_queue; run_submit keeps its own pin (nested: counted, not made again).
2. ReplayPin cut from the source, compiled with a counting SetThreadAffinityMask and schedule's loop: three submissions let
   on in one look make 2 affinity calls with the span (pin, unpin) and 6 without it; a look that lets nothing on makes none.
python -I -B tests/test_pin_span.py [--cxx clang++]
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
#include <cstdint>
#include <cstdio>
#include <optional>
typedef uintptr_t DWORD_PTR;
typedef unsigned long DWORD;
static int calls = 0;
static DWORD_PTR SetThreadAffinityMask(void*, DWORD_PTR m) { calls++; return m ? 0x3f : 0; }
static void* GetCurrentThread() { return nullptr; }
static DWORD GetLastError() { return 0; }
static void logf(const char*, ...) {}
static bool async_on() { return false; }
static uint64_t replay_pin_mask() { return 0xc0; }
thread_local int replay_pin_depth = 0;
thread_local DWORD_PTR replay_pin_prev = 0;
@@PIN@@;
static bool span = true;
static void run_submit() { ReplayPin pin; }   // (run_submit's own pin)
static void look(int let_on) {   // (schedule's loop: the pin made at the first queue it lets on)
    std::optional<ReplayPin> pin;
    for (int i = 0; i < let_on; i++) {
        if (!pin && span) pin.emplace();
        run_submit();
    }
}
int main() {
    int bad = 0;
    calls = 0, look(3);
    if (calls != 2) std::printf("FAIL: three let on with the span made %d affinity calls, not 2\n", calls), bad++;
    calls = 0, look(0);
    if (calls != 0) std::printf("FAIL: a look that let nothing on made %d affinity calls\n", calls), bad++;
    span = false;
    calls = 0, look(3);
    if (calls != 6) std::printf("FAIL: three let on without the span made %d affinity calls, not 6\n", calls), bad++;
    if (replay_pin_depth != 0) std::printf("FAIL: the pins' count did not come back to 0\n"), bad++;
    if (!bad) std::printf("ok: 2 affinity calls a look with the span, 6 without, none for a look that lets nothing on\n");
    return bad != 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    src = (ROOT / "gpu/vk/vk_replay.cpp").read_text(encoding="utf-8")
    fail = []
    sched = block(src, "void schedule() {")
    make = "if (!pin && pin_span_on()) pin.emplace();"
    if "std::optional<ReplayPin> pin;" not in sched or make not in sched:
        fail.append("schedule does not keep one ReplayPin for the queues it lets on")
    elif not sched.index("if (q.waiting && wait_met_at(q.p)) {") < sched.index(make) < sched.index("resume_queue(queue, false);"):
        fail.append("schedule's pin is not made at the first queue let on, before resume_queue")
    if "ReplayPin pin;" not in block(src, "bool run_submit("):
        fail.append("run_submit no longer pins itself (RX_VK_PIN_SPAN=0, and its other callers, need it)")
    if 'env_on_or("RX_VK_PIN_SPAN", 1)' not in block(src, "bool pin_span_on() {"):
        fail.append("RX_VK_PIN_SPAN is not on by default")
    if fail:
        raise SystemExit("FAIL: " + "; ".join(fail))
    fixture = FIXTURE.replace("@@PIN@@", block(src, "struct ReplayPin {"))
    with tempfile.TemporaryDirectory(prefix="pin-span-") as tmp:
        cpp, exe = Path(tmp) / "t.cpp", Path(tmp) / "t.exe"
        cpp.write_text(fixture, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", str(cpp), "-o", str(exe)],
                       check=True)
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
        print(r.stdout.strip())
        if r.returncode:
            raise SystemExit("FAIL: the pins")
    print("PASS: RX_VK_PIN_SPAN: one pin for all a look lets on")


if __name__ == "__main__":
    main()
