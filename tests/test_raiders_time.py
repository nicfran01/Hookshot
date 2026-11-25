"""(raiders, T22b) Raiders' time log and the frame cap below 60 (host/raiders_time.c, host/nn_vi.c HOS_FPS_CAP).

- The log: with HOS_RAIDERS_TIME_LOG=1, every 300 presents, the module clock against wall time. A clock that moves 1/60 s a
  present reads 1.000 of wall time at 60 fps and 0.500 at 30. Unset, or another game's build: no line, and the clock reads
  keep nothing.
- The gate: raiders_time.c's build id and addresses are games/raiders/game.py's (its pinned build and TIME_HOOKS), and
  GetSystemTick and the present call into it.
- The cap: HOS_FPS_CAP=<30-59> paces presents to 1 / cap for Raiders only; unset, out of range or Ocarina, the display's rate;
  the vsync thread stays at fps_max().

host/raiders_time.c is compiled whole against a small stand-in for hos.h; the cap's functions are cut from host/nn_vi.c by text.

python -I -B tests/test_raiders_time.py [--cc gcc]
"""
import argparse
import importlib.util
import os
import re
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cc", "gcc"]

ROOT = Path(__file__).resolve().parents[1]
TIME_C = ROOT / "host" / "raiders_time.c"
VI_C = ROOT / "host" / "nn_vi.c"


def check(cond, what):
    if not cond:
        raise SystemExit("FAIL: " + what)


def block(source, marker):
    start = source.index(marker)
    return source[start:start + re.search(r"^}", source[start:], re.M).end()]


def raiders_config():
    spec = importlib.util.spec_from_file_location("raiders_game", ROOT / "games" / "raiders" / "game.py")
    cfg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cfg)
    return cfg


HOS_H = r'''#include <stdint.h>
#include <string.h>
typedef struct { uint64_t x[32]; } Ctx;
#define HOS_TICK_HZ 31250000ULL
extern const char hos_main_build_id[];
extern uint8_t guest[0x1000];
#define GP(a) ((void *)(guest + (a)))
#define G64(a) (*(uint64_t *)GP(a))
#define G32(a) (*(uint32_t *)GP(a))
static inline void *hos_guest_range(uint64_t a, uint64_t n) { return a + n <= sizeof guest ? GP(a) : 0; }
void hos_log(const char *fmt, ...);
'''

TIME_MAIN = r'''#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hos.h"
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
uint8_t guest[0x1000];
const char hos_main_build_id[] = BUILD;
static char last[700];
static int lines;
void hos_log(const char *fmt, ...) { va_list a; va_start(a, fmt); vsnprintf(last, sizeof last, fmt, a); va_end(a); lines++; }
void raiders_time_clock_read(Ctx *c);
void raiders_time_presented(int64_t now);
#define FW 0x100
#define MOD 0x400
#define ARG 0x700
int main(int argc, char **argv) {
    const double fps = atof(argv[1]);
    const int want_log = atoi(argv[2]);
    Ctx c = {{0}};
    const float step[2] = {1.0f / 60, 1.0f};
    memcpy(GP(ARG), step, sizeof step);
    G32(FW + 136) = 1, G32(FW + 224) = 60;
    int64_t now = 1000000000LL;
    for (int i = 0; i < 1201; i++) {   /* (a frame: the module update's clock read, the framework's, the present) */
        G64(MOD + 272) += HOS_TICK_HZ / 60;   /* (the module clock: 1/60 s a frame, as Raiders steps) */
        c.x[19] = MOD, c.x[28] = ARG, c.x[30] = 0x83dcb3c8ULL;
        raiders_time_clock_read(&c);
        c.x[19] = FW, c.x[30] = 0x831d77a4ULL;
        raiders_time_clock_read(&c);
        now += (int64_t)(1e9 / fps + 0.5);
        raiders_time_presented(now);
    }
    printf("%d lines; last: %s\n", lines, last);
    if (!want_log) { CHECK(lines == 0); return 0; }
    CHECK(lines == 5);
    char want[64];
    snprintf(want, sizeof want, "(%.3f of wall time, %.1f fps)", fps / 60, fps);
    CHECK(strstr(last, want) != NULL);
    CHECK(strstr(last, "arg [0.0166667 1]") && strstr(last, "interval 1 rate 60"));
    printf("PASS\n");
    return 0;
}
'''

CAP_MAIN = r'''#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../gpu/vk/compat/longshot_env.h"   /* (env_int: the switches' one rule; found from host/) */
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
static void hos_log(const char *fmt, ...) { (void)fmt; }
int hos_ini_option(const char *key, int otherwise) { (void)key; return otherwise; }
static const char *game = GAME;
static int hos_game_is(const char *id) { return !strcmp(id, game); }
@VI@
int main(int argc, char **argv) {
    const long long want = atoll(argv[1]);
    printf("period %lld ns (fps_max %d, cap %d)\n", (long long)frame_period(), fps_max(), fps_cap());
    CHECK(frame_period() == want);
    CHECK(fps_max() == 60);   /* (the vsync thread's rate: never the cap) */
    printf("PASS\n");
    return 0;
}
'''


def compile_run(cc, tmp, name, source, defines, runs, with_time_c=False):
    src = Path(tmp, name + ".c")
    src.write_text(source)
    exe = Path(tmp, name)
    # (the stand-in hos.h first; then host/, from which raiders_time.c's "../gpu/vk/compat/longshot_env.h" is found)
    cmd = [cc, "-std=gnu11", "-O1", "-Wall", "-Werror", "-Wno-unused-function", "-I", tmp, "-I", str(ROOT / "host"), "-o", str(exe),
           str(src)]
    if with_time_c:   # (a copy beside the stand-in hos.h: "hos.h" is looked for beside the file first)
        Path(tmp, "raiders_time.c").write_text(TIME_C.read_text())
        cmd.append(str(Path(tmp, "raiders_time.c")))
    cmd += ["-D%s=%s" % kv for kv in defines.items()]
    r = subprocess.run(cmd, capture_output=True, text=True)
    check(r.returncode == 0, "%s did not compile:\n%s" % (name, r.stderr))
    for args, env in runs:
        e = {k: v for k, v in os.environ.items() if not k.startswith(("HOS_RAIDERS_", "HOS_FPS_"))}
        e.update(env)
        r = subprocess.run([str(exe)] + args, capture_output=True, text=True, env=e)
        print(r.stdout.strip())
        check(r.returncode == 0, "%s %s %s: %s" % (name, args, env, r.stderr.strip()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    cfg = raiders_config()
    time_c, vi_c = TIME_C.read_text(), VI_C.read_text()

    # (the gate: the C file's build and addresses are the game config's)
    hooks = cfg.TIME_HOOKS
    build = re.search(r'#define RAIDERS_BUILD "([0-9a-f]{40})"', time_c).group(1)
    check(build == next(iter(cfg.BUILDS)) == hooks["build"], "raiders_time.c's build is not games/raiders/game.py's pinned one")
    for name, key in (("RT_LR_FRAMEWORK", "framework_clock_lr"), ("RT_LR_MODULES", "modules_clock_lr")):
        got = int(re.search(r"#define %s (0x[0-9a-f]+)ULL" % name, time_c).group(1), 16)
        check(got == hooks[key], "%s %#x is not TIME_HOOKS %s %#x" % (name, got, key, hooks[key]))
    check("HOS_RAIDERS_STEP_TEST" not in time_c, "the research switch HOS_RAIDERS_STEP_TEST is in raiders_time.c")
    # (the calls into it: GetSystemTick and the present)
    tick = block((ROOT / "host" / "hos_thread.c").read_text(), "HLE(_ZN2nn2os13GetSystemTickEv)")
    check("raiders_time_clock_read(c);" in tick and "(raiders" in tick, "GetSystemTick does not pass its caller to raiders_time.c")
    present = block(vi_c, "void hos_vi_native_presented(const int64_t phases[4]) {")
    check("raiders_time_presented(now);" in present, "the present does not call raiders_time.c")
    check("period = frame_period()" in present, "the present's pacing is not frame_period()")
    check("1000000000LL / fps_max();" in block(vi_c, "static DWORD WINAPI vsync_main"), "the vsync thread is not at fps_max()")

    with tempfile.TemporaryDirectory(prefix="raiders-time-") as tmp:
        Path(tmp, "hos.h").write_text(HOS_H)
        log = {"HOS_RAIDERS_TIME_LOG": "1"}
        compile_run(a.cc, tmp, "time_raiders", TIME_MAIN, {"BUILD": '"%s"' % build}, [
            (["60", "1"], log), (["30", "1"], log), (["45", "1"], log),
            (["30", "0"], {}), (["30", "0"], {"HOS_RAIDERS_TIME_LOG": "0"}),
        ], with_time_c=True)
        compile_run(a.cc, tmp, "time_other", TIME_MAIN, {"BUILD": '"e0f3ccfaf50065ae4ea01eb5aeb13b1a45da3348"'},
                    [(["30", "0"], log)], with_time_c=True)   # (another game's build: nothing, whatever is set)

        # (fps_max: Longshot's follows the menu's cap (fps_refresh); unset, 60, as the vsync thread runs. The cap's own rule is
        # this test's)
        check("return fps_now;" in block(vi_c, "static int fps_max(void) {"), "fps_max no longer returns the menu's cap")
        vi = "\n".join(["static volatile int present_interval = 1;", "static int fps_max(void) { return 60; }",
                        block(vi_c, "static int fps_cap(void) {"), block(vi_c, "static int64_t frame_period(void) {")])
        cap = CAP_MAIN.replace("@VI@", vi)
        compile_run(a.cc, tmp, "cap_raiders", cap, {"GAME": '"raiders"'}, [
            ([str(1000000000 // 60)], {}),
            ([str(1000000000 // 30)], {"HOS_FPS_CAP": "30"}),
            ([str(1000000000 // 40)], {"HOS_FPS_CAP": "40"}),
            ([str(1000000000 // 45)], {"HOS_FPS_CAP": "45"}),
            ([str(1000000000 // 59)], {"HOS_FPS_CAP": "59"}),
            ([str(1000000000 // 60)], {"HOS_FPS_CAP": "60"}),     # (out of range: no cap)
            ([str(1000000000 // 60)], {"HOS_FPS_CAP": "29"}),
            ([str(1000000000 // 60)], {"HOS_FPS_CAP": "120"}),
        ])
        compile_run(a.cc, tmp, "cap_oot", cap, {"GAME": '"oot"'}, [([str(1000000000 // 60)], {"HOS_FPS_CAP": "30"})])
    print("PASS: test_raiders_time")


if __name__ == "__main__":
    main()
