/* (raiders, T22b) Splatoon Raiders' game time against wall time: a log, gated on its main build id (games/raiders/game.py
   TIME_HOOKS), never by address coincidence (docs/plans/reports/BLOCKER-T22b-2026-11-23.md).

   Raiders steps a fixed 1/60 s each frame and nothing feeds it real time, so below 60 fps the game runs at fps / 60 speed
   (docs/plans/reports/BLOCKER-T22a-2026-11-20.md). A fixed-step loop (the update run once for each 60th of wall time) kept
   game time but broke the picture, so it is not in the build (BLOCKER-T22b: work/t22b/t22b_fixed_step.patch has it).

   HOS_RAIDERS_TIME_LOG=1 (diagnostic): every 300 presents, the module clock against wall time, the speed meter.

   GetSystemTick (host/hos_thread.c) passes its caller here. Two of Raiders' per-frame clock reads give the objects the log reads:
   - the return to 0x831d77a4 is in sead's framework frame (f_831d7600, vtable 0x84bf6640 + 0xe0), after its stages: x19 is
     the framework;
   - the return to 0x83dcb3c8 is in the module system's update (f_83dcaac0, vtable 0x84c52218 + 0x10): x19 is the module
     system (its +272 is its clock, in ticks) and x28 the update's argument. */
#include "hos.h"
#ifndef LONGSHOT_ENV_H   /* (env_on: the switches' one rule) */
#include "../gpu/vk/compat/longshot_env.h"
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* (games/raiders/game.py TIME_HOOKS: tests/test_raiders_time.py checks the two agree) */
#define RAIDERS_BUILD "abb30e2fb1cdf3bf618a0da346b6e4274ea1e4f5"
#define RT_LR_FRAMEWORK 0x831d77a4ULL   /* f_831d7600's clock read after the frame's stages: x19 = the framework */
#define RT_LR_MODULES 0x83dcb3c8ULL     /* f_83dcaac0's clock read after its time step: x19 = modules, x28 = the argument */

int raiders_time_build(const char *build_id) { return build_id && !strcmp(build_id, RAIDERS_BUILD); }
static int on(void) {
    static int v = -1;
    if (v < 0) v = raiders_time_build(hos_main_build_id);
    return v;
}
static int log_on(void) {
    static int v = -1;
    if (v < 0) v = env_on("HOS_RAIDERS_TIME_LOG");
    return v;
}

static int read_ok(uint64_t a, uint64_t n) { return a && hos_guest_range(a, n) != NULL; }
static float rf(uint64_t a) { float f; memcpy(&f, GP(a), 4); return f; }

static volatile uint64_t framework, modules, update_arg;
static float arg_seen[2];   /* (the update argument's first two floats at the read, [1/60, 1]: it lives on the caller's stack) */
void raiders_time_clock_read(Ctx *c) {
    if (!on() || !log_on()) return;
    const uint64_t lr = c->x[30];
    if (lr == RT_LR_FRAMEWORK) framework = c->x[19];
    else if (lr == RT_LR_MODULES) {
        modules = c->x[19], update_arg = c->x[28];
        if (read_ok(c->x[28], 8)) arg_seen[0] = rf(c->x[28]), arg_seen[1] = rf(c->x[28] + 4);
    }
}

void raiders_time_presented(int64_t now) {
    if (!on() || !log_on()) return;
    static long long n;
    static int64_t at_before, clock_before;
    if (n++ % 300) return;
    const uint64_t fw = framework, m = modules, arg = update_arg;
    char line[600];
    int k = snprintf(line, sizeof line, "raiders time: present %lld", n - 1);
    if (read_ok(fw, 0x100))
        k += snprintf(line + k, sizeof line - k, ", framework %#llx interval %u rate %u frame %.2f ms", (unsigned long long)fw,
                      G32(fw + 136), G32(fw + 224), (double)(int64_t)G64(fw + 240) * 1e3 / (double)HOS_TICK_HZ);
    if (arg) k += snprintf(line + k, sizeof line - k, ", arg [%g %g]", arg_seen[0], arg_seen[1]);
    if (read_ok(m, 280)) {
        const int64_t clock = (int64_t)G64(m + 272);
        k += snprintf(line + k, sizeof line - k, ", modules %#llx clock %lld", (unsigned long long)m, (long long)clock);
        if (at_before && now > at_before)   /* (tests read this bracket: keep its shape) */
            k += snprintf(line + k, sizeof line - k, " (%.3f of wall time, %.1f fps)",
                          (double)(clock - clock_before) / (double)HOS_TICK_HZ * 1e9 / (double)(now - at_before),
                          300e9 / (double)(now - at_before));
        clock_before = clock;
    }
    at_before = now;
    hos_log("%s", line);
}
