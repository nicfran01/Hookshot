"""The uniform update index (gpu/vk/ub_index.h) answers as the walk of the whole update list did, and stays beside it.

A Splatoon Raiders level held thousands of inline uniform updates in flight; every uniform buffer binding and handle read
walked all of them, and the game ran at 8 fps (docs/plans/reports/level-lag-and-smear.md). The index lists each update
under the 256-byte granules it covers. Checked here, against a brute-force walk over random lists:
- any / gap / overlapping for random ranges and position windows [first, lim), as pushes, pops and truncations go on;
- overlapping, applied oldest first, gives the walk's bytes (the updates a later one covers whole may be left out);
- a gap is free of updates and holds the range;
- with 20,000 updates in flight, lookups are far faster than the walk;
- vk_replay.cpp changes the index wherever it changes the deque, and keeps the walks behind RX_VK_UB_INDEX=0.
python -I -B tests/test_ub_index.py [--cxx c++]
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r'''
#include "ub_index.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <random>
#include <vector>
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); std::exit(1); } } while (0)
using mkwvk::UbIndex;
struct Up { uint64_t dst; std::vector<uint8_t> bytes; };
std::deque<Up> list;
bool walk_any(uint64_t a, uint64_t n, size_t first, size_t lim) {
    for (size_t i = first; i < lim && i < list.size(); i++)
        if (list[i].dst < a + n && a < list[i].dst + list[i].bytes.size()) return true;
    return false;
}
void apply(std::vector<uint8_t>& out, uint64_t a, size_t i) {
    const Up& u = list[i];
    const uint64_t lo = std::max(a, u.dst), hi = std::min(a + out.size(), u.dst + u.bytes.size());
    if (lo < hi) std::memcpy(out.data() + (lo - a), u.bytes.data() + (lo - u.dst), hi - lo);
}
int main() {
    std::mt19937_64 rng(1234);
    UbIndex ix;
    const auto rnd = [&](uint64_t n) { return rng() % n; };
    std::vector<size_t> hits;
    uint8_t tag = 1;
    const uint64_t region = 1 << 16;   // (64 KB of addresses: overlaps are common)
    int queries = 0, overlapped = 0, hidden = 0;
    for (int step = 0; step < 60000; step++) {
        const int op = (int)rnd(100);
        if (op < 45) {   // (push: mostly small, some across granules, a few wide, some at one hot address)
            uint64_t dst = op < 10 ? 0x1000 : 0x100000 + rnd(region);
            uint64_t bytes = op < 10 ? 64 : rnd(10) == 0 ? 1 + rnd(4096) : 4 * (1 + rnd(64));
            if (rnd(500) == 0) bytes = (UbIndex::kMaxGranules + 2) << UbIndex::kShift;   // (listed apart)
            Up u{dst, std::vector<uint8_t>(bytes)};
            for (auto& b : u.bytes) b = tag;
            tag = (uint8_t)(tag + 1) ? (uint8_t)(tag + 1) : 1;
            list.push_back(std::move(u));
            ix.push(dst, bytes);
        } else if (op < 60) {
            if (!list.empty()) list.pop_front(), ix.pop_front();
        } else if (op < 61) {
            const size_t keep = list.empty() ? 0 : rnd(list.size() + 1);
            while (list.size() > keep) list.pop_back();
            ix.truncate(keep);
        } else {   // (a lookup over a random window, as a worker's or a recording's)
            CHECK(ix.size() == list.size());
            const uint64_t a = rnd(4) == 0 ? 0x1000 + rnd(128) : 0x100000 + rnd(region + 512) - 256;
            const uint64_t n = 4 * (1 + rnd(rnd(8) == 0 ? 2048 : 16));
            const size_t lim = rnd(3) == 0 ? rnd(list.size() + 2) : list.size() + rnd(3);
            const size_t first = rnd(3) == 0 ? rnd(lim + 1) : 0;
            const bool w = walk_any(a, n, first, lim);
            CHECK(ix.any(a, n, first, lim) == w);
            uint64_t lo = 0, hi = 0;
            const bool g = ix.gap(a, n, first, lim, &lo, &hi);
            CHECK(g == !w);
            if (g) {
                CHECK(lo <= a && hi >= a + n);
                CHECK(!walk_any(lo, hi - lo, first, lim));
            }
            ix.overlapping(a, n, first, lim, hits);
            CHECK(hits.empty() == !w);
            std::vector<uint8_t> want(n, 0), got(n, 0);
            for (size_t i = first; i < lim && i < list.size(); i++) apply(want, a, i);
            for (size_t i : hits) {
                CHECK(i >= first && i < lim && i < list.size());
                apply(got, a, i);
            }
            CHECK(want == got);
            size_t all = 0;
            for (size_t i = first; i < lim && i < list.size(); i++)
                all += list[i].dst < a + n && a < list[i].dst + list[i].bytes.size();
            CHECK(hits.size() <= all);
            hidden += (int)(all - hits.size());
            queries++, overlapped += w;
        }
    }
    CHECK(queries > 20000 && overlapped > 2000 && hidden > 1000);   // (the cases happened)
    // ---- the scale of a level: 20,000 updates in flight, lookups of other ranges among them ----
    list.clear();
    UbIndex big;
    for (int i = 0; i < 20000; i++) {
        const uint64_t dst = 0x40000000 + (uint64_t)i * 512;
        list.push_back({dst, std::vector<uint8_t>(256, 1)});
        big.push(dst, 256);
    }
    const auto t0 = std::chrono::steady_clock::now();
    int found = 0;
    for (int q = 0; q < 4000; q++) found += walk_any(0x40000000 + (uint64_t)(q * 2503 % 20000) * 512 + 256, 64, 0, list.size());
    const auto t1 = std::chrono::steady_clock::now();
    int found2 = 0;
    for (int r = 0; r < 100; r++)
        for (int q = 0; q < 4000; q++) found2 += big.any(0x40000000 + (uint64_t)(q * 2503 % 20000) * 512 + 256, 64, 0, big.size());
    const auto t2 = std::chrono::steady_clock::now();
    CHECK(found == 0 && found2 == 0);
    const double walk_us = std::chrono::duration<double, std::micro>(t1 - t0).count() / 4000;
    const double index_us = std::chrono::duration<double, std::micro>(t2 - t1).count() / 400000;
    std::printf("20000 updates in flight: a lookup %.2f us walking, %.3f us by the index\n", walk_us, index_us);
    CHECK(index_us * 20 < walk_us);
    std::printf("PASS: the uniform update index answers as the walk\n");
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="c++")
    a = p.parse_args()
    src = (ROOT / "gpu" / "vk" / "vk_replay.cpp").read_text(encoding="utf-8")
    # (the index changes wherever the deque does)
    for change, mirror in (("ub_updates.push_back(", "ub_index.push("), ("ub_updates.pop_front();", "ub_index.pop_front();"),
                           ("ub_updates.resize(", "ub_index.truncate(")):
        at = [m.start() for m in re.finditer(re.escape(change), src)]
        if not at:
            raise SystemExit(f"no {change} in vk_replay.cpp: update this check")
        for i in at:
            if mirror not in src[i:i + 400]:
                raise SystemExit(f"{change} at offset {i} does not change the index beside it ({mirror})")
    for bad in ("ub_updates.clear(", "ub_updates.erase(", "ub_updates.emplace", "ub_updates.swap(", "ub_updates = "):
        if bad in src:
            raise SystemExit(f"{bad} changes the deque without the index")
    for marker in ("bool ub_try_gap(", "uint64_t ub_overlay(", "bool ub_read("):
        start = src.index(marker)
        body = src[start:src.index("\n}\n", start)]
        if "ub_index_on()" not in body:
            raise SystemExit(f"{marker} does not use the index")
    if 'getenv("RX_VK_UB_INDEX")' not in src or "RX_VK_UB_INDEX_OFF_FILE" not in src:
        raise SystemExit("the walks are not kept behind RX_VK_UB_INDEX=0 / RX_VK_UB_INDEX_OFF_FILE")
    with tempfile.TemporaryDirectory() as td:
        c = Path(td) / "t.cpp"
        c.write_text(FIXTURE, encoding="utf-8")
        exe = Path(td) / "t"
        subprocess.run([a.cxx, "-std=c++17", "-O2", "-I", str(ROOT / "gpu" / "vk"), str(c), "-o", str(exe)], check=True)
        out = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout
        print(out, end="")


if __name__ == "__main__":
    main()
