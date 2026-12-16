"""(raiders, T22c Longshot picks) Threaded rendering's Auto runs the recorder thread alone for Raiders below Auto's tier
(gpu/vk/raiders_threads.h raiders_recorder_below_tier, called from gpu/vk/vk_menu.cpp threaded_choice).

On the Steam Deck Raiders' process may run on 3 physical cores, below kAutoCores (4), so Auto left both threads off. The
recorder thread alone was +6.8 fps on the T17 route (docs/plans/reports/T22c-longshot-picks.md), as Longshot found for
Ocarina on the Deck (#3157, #3159).

1. The rule, compiled with the real threaded_rendering.h, at every row value, 0-16 cores, safe or not, Raiders or Ocarina:
   Raiders and Auto's "fewer cores" answer, or without_mirrors' "off" below its tier, give the recorder thread alone (render
   thread off); every other answer, and every Ocarina answer, is the rule's own.
2. threaded_choice, cut from vk_menu.cpp and run: Raiders on 3 cores without mirrors logs "Auto: the recorder thread only
   (3 cores of 6 logical processors; ...)" and picks the recorder; Ocarina on 3 cores stays off; Raiders with
   RX_VK_CAPTURE=0 stays off; Raiders' row Off stays off.
python -I -B tests/test_raiders_threads.py [--cxx clang++]
"""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]
VK = ROOT / "gpu" / "vk"

RULE_FIXTURE = r'''
#include "raiders_threads.h"
#include <cstdio>
#include <cstring>
#include <initializer_list>
using namespace mkwvk::threaded;
static int failures;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL line %d: %s (setting %d, cores %u, unsafe %d, raiders %d)\n", __LINE__, #x, setting, cores, unsafe, raiders); failures++; } } while (0)
int main() {
    for (int setting : {(int)AUTO, (int)ON, (int)OFF, 7})
        for (unsigned cores = 0; cores <= 16; cores++)
            for (int unsafe = 0; unsafe < 2; unsafe++)
                for (int gate = 0; gate < 2; gate++)
                    for (int raiders = 0; raiders < 2; raiders++) {
                        const Choice base = choose(setting, cores, unsafe != 0, gate != 0);
                        const char* why = "before";
                        const Choice c = raiders_recorder_below_tier(base, raiders != 0, false, why);
                        const char* why2 = "before";   // (without_mirrors' answer, as threaded_choice passes it)
                        const bool picked = auto_picked(base);
                        const Choice nm = picked ? without_mirrors(base, cores) : base;
                        const Choice c2 = raiders_recorder_below_tier(nm, raiders != 0, picked, why2);
                        if (raiders && picked) CHECK(!c2.render_thread && c2.recorder_thread && c2.why == Why::AutoRecorderOnly);
                        else if (!picked) CHECK(c2.render_thread == c.render_thread && c2.recorder_thread == c.recorder_thread &&
                                                c2.why == c.why);   // (not the mirrors' answer: as without it)
                        else CHECK(c2.render_thread == nm.render_thread && c2.recorder_thread == nm.recorder_thread);
                        if (picked) CHECK(std::strcmp(why2, "before") == 0);   // (the mirrors' reason is threaded_choice's)
                        if (raiders && base.why == Why::AutoFewCores) {
                            CHECK(!c.render_thread && c.recorder_thread && c.why == Why::AutoRecorderOnly);
                            CHECK(std::strstr(why, "Raiders") != nullptr);
                        } else {
                            CHECK(c.render_thread == base.render_thread && c.recorder_thread == base.recorder_thread &&
                                  c.why == base.why);
                            CHECK(std::strcmp(why, "before") == 0);
                        }
                        // (what Raiders gains is below the tier only: the row's words and an unsafe run are kept)
                        if (raiders && setting == OFF) CHECK(!c.recorder_thread && !c.render_thread);
                        if (raiders && setting == AUTO && gate && unsafe) CHECK(!c.recorder_thread);
                        if (raiders && setting == AUTO && gate && !unsafe && cores < kAutoCores) CHECK(c.recorder_thread);
                    }
    if (failures) return 1;
    std::printf("PASS rule\n");
    return 0;
}
'''

CHOICE_FIXTURE = r'''
#define _CRT_SECURE_NO_WARNINGS
#include "raiders_threads.h"
#include "compat/longshot_env.h"
#include <atomic>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
static std::atomic<bool> vk_game_oot{true};
namespace mkwvk {
static struct { int threaded_rendering = 0; } opts;
static unsigned fake_cores = 0;
static void menu_init() {}
static unsigned usable_cpus() { return fake_cores * 2; }
static unsigned usable_cores() { return fake_cores; }
static bool pools_mirrored() { return false; }
static void logf(const char* f, ...) {
    va_list ap;
    va_start(ap, f);
    std::vprintf(f, ap);
    va_end(ap);
    std::printf("\n");
}
@@THREADED_CHOICE@@
}
int main(int argc, char** argv) {
    if (argc != 4) return 2;
    mkwvk::opts.threaded_rendering = std::atoi(argv[1]);
    mkwvk::fake_cores = (unsigned)std::atoi(argv[2]);
    vk_game_oot.store(std::atoi(argv[3]) == 0);
    const mkwvk::threaded::Choice& c = mkwvk::threaded_choice();
    std::printf("render=%d recorder=%d\n", c.render_thread ? 1 : 0, c.recorder_thread ? 1 : 0);
    return 0;
}
'''
AUTO, ON, OFF = 0, 1, 2
# (the row, cores, Raiders, the environment; the render thread, the recorder thread, the start line's beginning)
CHOICE_CASES = [
    (AUTO, 3, 1, {}, 0, 1, "Auto: the recorder thread only (3 cores of 6 logical processors; the render thread off: (raiders)"),
    (AUTO, 2, 1, {}, 0, 1, "Auto: the recorder thread only (2 cores of 4 logical processors"),
    (AUTO, 3, 0, {}, 0, 0, "Auto: off (3 cores of 6 logical processors"),
    (AUTO, 3, 1, {"RX_VK_CAPTURE": "0"}, 0, 0, "Auto: off (not safe on this run: RX_VK_CAPTURE)"),
    (OFF, 3, 1, {}, 0, 0, "Off"),
    (ON, 3, 1, {}, 1, 1, "On (the render thread and the recorder thread)"),
    (AUTO, 4, 1, {}, 0, 1, "Auto: the recorder thread only (4 cores of 8 logical processors; the render thread off: the buffer"),
    (AUTO, 5, 1, {}, 0, 1, "Auto: the recorder thread only (5 cores of 10 logical processors; the render thread off: the buffer"),
    (AUTO, 4, 0, {}, 0, 0, "Auto: off (not safe on this run: the buffer pools have no mirrors)"),
    (AUTO, 6, 0, {}, 0, 1, "Auto: the recorder thread only (6 cores of 12 logical processors"),
]


def block(src, marker):
    i = src.index(marker)
    depth, j = 0, src.index("{", i)
    while True:
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        j += 1
        if depth == 0:
            return src[i:j] + ("();" if src[j:j + 3] == "();" else "")


def build(cxx, source, tmp, name):
    cpp, exe = Path(tmp) / (name + ".cpp"), Path(tmp) / (name + ".exe")
    cpp.write_text(source, encoding="utf-8")
    r = subprocess.run([cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-I" + str(VK), str(cpp),
                        "-o", str(exe)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("FAIL: %s did not build:\n%s" % (name, r.stdout + r.stderr))
    return exe


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    menu = (VK / "vk_menu.cpp").read_text(encoding="utf-8")
    choice = block(menu, "static const threaded::Choice& threaded_choice() {")
    call = "c = threaded::raiders_recorder_below_tier(c, !vk_game_oot.load(std::memory_order_relaxed), no_mirrors, unsafe);"
    if call not in choice:
        raise SystemExit("FAIL: threaded_choice does not ask raiders_recorder_below_tier for a game that is not Ocarina")
    if "            no_mirrors = true;\n" not in choice:
        raise SystemExit("FAIL: threaded_choice does not tell the Raiders rule that the mirrors' answer was taken")
    if not choice.index("threaded::without_mirrors(c, cores);") < choice.index(call) < choice.index("threaded::describe("):
        raise SystemExit("FAIL: threaded_choice asks the Raiders rule before the mirrors' answer or after the start line")
    with tempfile.TemporaryDirectory(prefix="raiders-threads-") as tmp:
        out = subprocess.run([str(build(a.cxx, RULE_FIXTURE, tmp, "rule"))], capture_output=True, text=True, timeout=60)
        if out.returncode:
            raise SystemExit("FAIL: the rule:\n" + out.stdout + out.stderr)
        exe = build(a.cxx, CHOICE_FIXTURE.replace("@@THREADED_CHOICE@@", choice), tmp, "choice")
        base = {k: v for k, v in os.environ.items() if k not in ("RX_VK_CAPTURE", "RX_VK_LOW_SPEC", "RX_VK_DUMP", "RX_VK_BENCH")}
        for setting, cores, raiders, env, render, recorder, line in CHOICE_CASES:
            r = subprocess.run([str(exe), str(setting), str(cores), str(raiders)], env=dict(base, **env), capture_output=True,
                               text=True, timeout=60)
            lines = r.stdout.strip().splitlines()
            logged = [x[len("vk: Threaded rendering: "):] for x in lines if x.startswith("vk: Threaded rendering: ")]
            want = "render=%d recorder=%d" % (render, recorder)
            if r.returncode or not lines or lines[-1] != want or len(logged) != 1 or not logged[0].startswith(line):
                raise SystemExit("FAIL: row %d, %d cores, %s, %s: %r, expected %s and a line starting %r" % (
                    setting, cores, "Raiders" if raiders else "Ocarina", env or "no switch", r.stdout + r.stderr, want, line))
    print("PASS: Raiders' Auto runs the recorder thread alone below Auto's tier; Ocarina, the row's On and Off and an unsafe run "
          "as before (%d cases run)" % len(CHOICE_CASES))


if __name__ == "__main__":
    main()
