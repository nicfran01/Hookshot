"""(raiders, T13) Held samples-passed reports on Longshot's occlusion queries (gpu/vk/vk_replay.cpp occ_held, RX_VK_OCC_REAL).

Splatoon Raiders counts the pixels of each paint unit with a samples-passed report and waits for the report's timestamp word
before it takes the count (docs/plans/reports/M4-first-frame.md, session 5). Longshot writes "visible" (4096) and the
timestamp at the replay and the count over it later, so the game read 4096 and the ground read as enemy ink. Held, the
rule under test is:

- a counted report's words are not written by the replay; occ_collect writes the count and the timestamp together once the
  run's queries are done, and a query never begun (its draw drew nothing) counts 0 once its submission is done;
- runs with colour draws are counted too; a counted run with no query reads 0 at the replay;
- a flag report (NVN_COUNTER_WRITTEN), a run not counted, and Longshot's rule (occ_held false) are as before;
- a slot reported into again first is left to the newer report; a slot whose table entry another took is written while its
  timestamp word still reads 0, and not over a newer report's timestamp;
- occ_held() is on for a game other than Ocarina, RX_VK_OCC_REAL=0/1 either way.

Longshot's ring is cut out of vk_replay.cpp and compiled in tests/test_vk_occlusion_queries.py's fixture (its fake query
pool, command buffer and guest memory), with a main of this test's own. The replay's report case is checked in the source.

    python -I -B tests/test_raiders_occ_held.py [--cxx clang++]
"""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("occ_queries", ROOT / "tests" / "test_vk_occlusion_queries.py")
occ = importlib.util.module_from_spec(spec)
spec.loader.exec_module(occ)

MAIN = r'''
NvnState S;
uint64_t value = 10;
void reset(NvnState& s = S) { occ_counter_reset(s, value); }
std::vector<uint32_t> draws(int n, NvnState& s = S) {
    std::vector<uint32_t> q;
    for (int i = 0; i < n; i++) {
        DrawArgs da;
        occ_take(s, da);
        if (da.occ_pool) q.push_back(da.occ_query), sent_in[da.occ_query] = value;
    }
    return q;
}
// the replay's report case as vk_replay.cpp has it: asked first, written only when not held
bool report(uint64_t addr, uint64_t ts, bool flag = false, NvnState& s = S) {
    const OccRun run = occ_close(s, true);
    const uint64_t rec[2] = {occ_replay_value(run, 4096), ts};
    const bool held = occ_reported(run, addr, ts, flag, value);
    if (flag) guest[addr + 8] = rec[1];
    else if (!held) guest[addr] = rec[0], guest[addr + 8] = rec[1];
    return held;
}
void ran(const std::vector<uint32_t>& q, std::vector<uint64_t> counts) {
    for (size_t i = 0; i < q.size(); i++) gpu[q[i]] = {counts[i], true};
}
int main() {
    occ_pool = (VkQueryPool)1;
    occ_held_on = true;
    occ_begin_buffer(S, value, UINT64_MAX);
    CHECK(S.occ_limit == kOccBuffer);
    // a paint unit: a reset, one draw that writes colour, a report. Counted; its words left alone until the count
    reset();
    S.chmask.mask = 0xf;
    auto a = draws(1);
    S.chmask.mask = 0;
    CHECK(a.size() == 1 && !S.occ_overflow);
    CHECK(report(0x100, 7));
    CHECK(guest[0x100] == 0 && guest[0x108] == 0);   // (the game's reader waits on the timestamp word: not yet)
    occ_collect();
    CHECK(guest[0x100] == 0 && guest[0x108] == 0 && occ_pending.size() == 1);
    ran(a, {37});
    occ_collect();
    CHECK(guest[0x100] == 37 && guest[0x108] == 7 && occ_pending.empty());   // (count and timestamp together)
    done_value = 10;
    occ_collect();
    // a run of two, one never begun (its draw drew nothing): once the submission is done, the other's count
    value = 11;
    reset();
    auto b = draws(2);
    CHECK(report(0x200, 8));
    gpu[b[0]] = {5, true};
    occ_collect();
    CHECK(guest[0x208] == 0 && occ_pending.size() == 1);   // (the GPU not past it: waits)
    done_value = 11;
    occ_collect();
    CHECK(guest[0x200] == 5 && guest[0x208] == 8 && occ_pending.empty());
    // a counted run with no query: 0 at the replay, nothing waits
    value = 12;
    reset();
    CHECK(!report(0x300, 9));
    CHECK(guest[0x300] == 0 && guest[0x308] == 9 && occ_pending.empty());
    // a flag report: its timestamp at the replay, not held
    reset();
    auto f = draws(1);
    CHECK(!report(0x380, 10, true));
    CHECK(guest[0x388] == 10);
    ran(f, {1});
    done_value = 12;
    occ_collect();
    CHECK(guest[0x380] == 0 && occ_pending.empty());   // (a flag's count is not written)
    // reported into again before the first count came: the newer one stands
    value = 13;
    reset();
    auto c1 = draws(1);
    CHECK(report(0x400, 20));
    reset();
    auto c2 = draws(1);
    CHECK(report(0x400, 21));
    ran(c1, {3});
    ran(c2, {4});
    done_value = 13;
    occ_collect();
    CHECK(guest[0x400] == 4 && guest[0x408] == 21 && occ_pending.empty());
    // two slots that share a table entry: the evicted one is still written while its timestamp reads 0 ...
    uint64_t other = 0x500 + 16;
    while (&occ_slot(other) != &occ_slot(0x500)) other += 16;
    value = 14;
    reset();
    auto e1 = draws(1);
    CHECK(report(0x500, 30));
    reset();
    auto e2 = draws(1);
    CHECK(report(other, 31));
    ran(e1, {6});
    ran(e2, {7});
    done_value = 14;
    occ_collect();
    CHECK(guest[0x500] == 6 && guest[0x508] == 30 && guest[other] == 7 && guest[other + 8] == 31);
    // ... and not over a newer report's timestamp
    value = 15;
    reset();
    auto g1 = draws(1);
    CHECK(report(0x500, 40));
    reset();
    auto g2 = draws(1);
    CHECK(report(other, 41));
    guest[0x508] = 42;   // (a newer report there, written by the replay)
    ran(g1, {8});
    ran(g2, {9});
    done_value = 15;
    occ_collect();
    CHECK(guest[0x500] == 6 && guest[0x508] == 42 && guest[other] == 9);
    // Longshot's rule (another game, or RX_VK_OCC_REAL=0): a colour run stays visible, a counted report is written now
    occ_held_on = false;
    value = 16;
    reset();
    S.chmask.mask = 0xf;
    CHECK(draws(1).empty() && S.occ_overflow);
    S.chmask.mask = 0;
    CHECK(!report(0x600, 50));
    CHECK(guest[0x600] == 4096 && guest[0x608] == 50);
    reset();
    auto h = draws(1);
    CHECK(!report(0x700, 51));
    CHECK(guest[0x700] == 4096);
    reset();
    CHECK(!report(0x780, 52) && guest[0x780] == 4096);   // (a run with no query: visible)
    ran(h, {2});
    done_value = 16;
    occ_collect();
    CHECK(guest[0x700] == 2);
    std::puts("ok");
    return 0;
}
'''

SWITCH = r'''
#include <atomic>
#include <cstdio>
#include <cstdlib>
std::atomic<bool> vk_game_oot{false};
%HELD%
int main(int argc, char** argv) {
    vk_game_oot.store(argc > 1 && argv[1][0] == '1');
    std::printf("%d\n", (int)occ_held());
    return 0;
}
'''
SWITCH_CASES = [  # (game is Ocarina, RX_VK_OCC_REAL or None, want)
    (False, None, 1), (True, None, 0), (False, "0", 0), (True, "1", 1), (False, "1", 1), (True, "0", 0),
]


def check_wiring(replay):
    held = replay.index("bool occ_held() {")
    assert held < replay.index("constexpr uint64_t kOccPool"), "occ_held inside the ring the fixture cuts out"
    assert "return !vk_game_oot.load(std::memory_order_relaxed);" in occ.block(replay, "bool occ_held() {")
    report = occ.block(replay, "case NOP_REPORT_COUNTER: {")
    asked = report.index("const bool held = occ_reported(occ_run, c.addr, rec[1], flag_written, rec_cur_value);")
    write = report.index("else if (!held) guest_cpu_write(c.addr, rec, sizeof rec);")
    assert report.index("occ_close(s, ") < asked < write, "the report is asked whether it is held after it is written"
    assert report.count("occ_reported(") == 1
    assert "occ_replay_value(occ_run, " in report[:asked]
    assert "return on || occ_held();" in occ.block(replay, "bool occ_all() {")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="clang++")
    args = parser.parse_args()
    replay = occ.REPLAY.read_text(encoding="utf-8")
    draw = occ.DRAW.read_text(encoding="utf-8")
    check_wiring(replay)
    head = occ.FIXTURE[:occ.FIXTURE.index("// a draw() with the real task-batch block and guard")]
    code = head.replace("%RING%", occ.ring_code(replay)).replace("%GUARD%", occ.guard_code(draw)) + MAIN
    with tempfile.TemporaryDirectory(prefix="occ-held-") as tmp:
        r = subprocess.run([str(occ.compile_and_run(args.cxx, tmp, "held", code))], capture_output=True, text=True)
        if r.returncode or r.stdout.strip() != "ok":
            sys.exit("the held fixture: %s%s" % (r.stdout, r.stderr))
        exe = occ.compile_and_run(args.cxx, tmp, "switch", SWITCH.replace("%HELD%", occ.block(replay, "bool occ_held() {")))
        for oot, real, want in SWITCH_CASES:
            env = {k: v for k, v in os.environ.items() if not k.startswith("RX_VK_OCC")}
            if real is not None:
                env["RX_VK_OCC_REAL"] = real
            got = int(subprocess.run([str(exe), "1" if oot else "0"], check=True, capture_output=True, text=True,
                                     env=env).stdout.strip())
            if got != want:
                sys.exit("occ_held() for %s with RX_VK_OCC_REAL=%s: %d, want %d" % ("Ocarina" if oot else "Raiders", real, got,
                                                                                    want))
    print("raiders occ held: OK (held reports written with their timestamps, colour runs counted, Longshot's rule otherwise; "
          "the switch; the report case's order)")


if __name__ == "__main__":
    main()
