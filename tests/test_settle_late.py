"""(raiders, T22c session 4) A readback of a range the late rule reads whoever wrote it takes no look at the stopped queues
(gpu/vk/vk_replay.cpp: invalidate, settle_late_skips; RX_VK_SETTLE_LATE).

The look (sync_settle_met) lets on stopped work whose wait is met, so that its write-back is known before the readback looks
its range up. For a range RX_VK_READBACK_LATE's size rule reads without its wait, the lookup's answer is read at once either
way, so the look changes nothing the CPU reads; it only waited for sync_order_mu, held by the presenting thread's replay: on
the Steam Deck's T17 route every look was for a CPU signal, let nothing on and waited 8-9 ms, about 4-5 ms a frame of
Raiders' job threads (docs/plans/reports/T22c-sixty-fps.md, session 4).

Cut from the source and compiled: readback_late_wanted, settle_late_on, settle_late_skips, and invalidate's catch-up chain
(from `if (behind0 && !no_catchup) {` to its end), with sync_settle_met counting the looks. Run in a process per case:
RX_VK_SETTLE_LATE unset (Raiders: on; Ocarina: off), =0, =1; RX_VK_READBACK_LATE unset, =0, =newest; the range's size.
Without settle_late_skips in the source (before the change) the chain is run as it is, and the Raiders cases fail.
python -I -B tests/test_settle_late.py [--cxx g++]
"""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""
#define _CRT_SECURE_NO_WARNINGS
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include "readback_late.h"
#include "vk_game.h"
#include "compat/longshot_env.h"
static void logf(const char*, ...) {}
static struct { struct { bool readback_late_newest; } policy; } dev = {{false}};
static int looks;
static bool sync_settle_met() { looks++; return true; }   // (the CPU has signalled since the last look: it looks)
static void wait_queue_empty() {}
static void readback_fell_back(int = 0) {}
static void settle_note(int, int64_t) {}
static bool settle_log_on() { return false; }
static std::atomic<int> blocked_n{1};
static std::atomic<int64_t> settle_skipped{0}, settle_late_skipped{0}, settled{0};
@@WANTED@@
@@LATE@@
static bool readback_looks(uint64_t size) {
    const bool behind0 = true, no_catchup = false, unforced = true, behind = false, exact = false;
    const int settle_why_at = -1;
    const int64_t settle_t0 = 0;
    bool w = false;
    (void)unforced, (void)settle_why_at, (void)settle_t0, (void)size;
    @@CHAIN@@
    (void)w;
    return looks > 0;
}
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    if (std::getenv("TEST_OTHER_GAME")) vk_game_oot.store(false);
    std::printf("%d\n", readback_looks(std::strtoull(argv[1], nullptr, 16)) ? 1 : 0);
    return 0;
}
"""
# Before the change: no settle_late_* in the source; the chain as it was
BEFORE = r"""
static bool settle_late_skips(uint64_t) { return false; }
"""
# (RX_VK_SETTLE_LATE, RX_VK_READBACK_LATE (None: unset), Raiders (1) or Ocarina (0), the size in hex, a look expected)
CASES = [
    (None, None, 1, "3980", 0),   # (Raiders' default: its 0x3980-byte ranges read late, so no look)
    (None, None, 1, "40", 1),     # (another size waits for its write-back: the look as before)
    ("0", None, 1, "3980", 1),    # (=0: the look as before)
    ("1", None, 1, "3980", 0),
    (None, "0", 1, "3980", 1),    # (no late rule: every readback waits, and looks first)
    (None, "newest", 1, "3980", 1),   # (newest is not read late whoever wrote it: the look as before)
    (None, "40", 1, "40", 0),     # (a size rule set: that size)
    (None, None, 0, "3980", 1),   # (Ocarina, unset: off, as Longshot has it)
    ("1", None, 0, "3980", 0),    # (on when set)
]


def cut(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i) + len(end)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    replay = (ROOT / "gpu/vk/vk_replay.cpp").read_text(encoding="utf-8")
    wanted = cut(replay, "bool readback_late_wanted(uint64_t size, bool newest) {", "\n}\n")
    inv = replay[replay.index("void invalidate(uint64_t gpu, uint64_t size) {"):]
    chain = cut(inv, "if (behind0 && !no_catchup) {", "w = !behind || exact;\n            }")
    if "bool settle_late_on() {" in replay:
        late = cut(replay, "bool settle_late_on() {", "\n}\n") + cut(replay, "bool settle_late_skips(uint64_t size) {", "\n}\n")
        # (the skip comes before the look, so the look is never taken for such a range)
        if chain.index("settle_late_skips(size)") > chain.index("sync_settle_met()"):
            raise SystemExit("FAIL: invalidate asks sync_settle_met before settle_late_skips")
    else:
        late = BEFORE
    fixture = FIXTURE.replace("@@WANTED@@", wanted).replace("@@LATE@@", late).replace("@@CHAIN@@", chain)
    with tempfile.TemporaryDirectory(prefix="settle-late-") as temp:
        src = Path(temp) / "settle_late.cpp"
        exe = Path(temp) / "settle_late.exe"   # (the name llvm-mingw writes on Windows; any name runs on Linux)
        src.write_text(fixture, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-Wno-unused-variable",
                        "-I", str(ROOT / "gpu/vk"), str(src), "-o", str(exe)], check=True)
        base = {k: v for k, v in os.environ.items() if k not in ("RX_VK_SETTLE_LATE", "RX_VK_READBACK_LATE", "TEST_OTHER_GAME")}
        failures = 0
        for settle, late_rule, raiders, size, want in CASES:
            env = dict(base)
            if settle is not None:
                env["RX_VK_SETTLE_LATE"] = settle
            if late_rule is not None:
                env["RX_VK_READBACK_LATE"] = late_rule
            if raiders:
                env["TEST_OTHER_GAME"] = "1"
            r = subprocess.run([str(exe), size], env=env, text=True, capture_output=True, timeout=20)
            ok = r.returncode == 0 and r.stdout.strip() == str(want)
            failures += not ok
            print("%s  %s, RX_VK_SETTLE_LATE %s, RX_VK_READBACK_LATE %s, 0x%s: %s" % (
                "ok  " if ok else "FAIL", "Raiders" if raiders else "Ocarina", "unset" if settle is None else "=" + settle,
                "unset" if late_rule is None else "=" + late_rule, size,
                ("looks" if want else "no look") + ("" if ok else " expected, got " + (r.stdout + r.stderr).strip())))
    if failures:
        raise SystemExit("FAIL: a readback of a range read late whoever wrote it still looks at the stopped queues (%d cases)" % failures)
    print("PASS: a readback of a range read late by its size takes no look at the stopped queues (Raiders' default; =0 as before)")


if __name__ == "__main__":
    main()
