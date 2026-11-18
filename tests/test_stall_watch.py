"""(raiders) RX_VK_STALL_SEC: with the AMD buffer markers (RX_VK_CHECKPOINTS=1), a thread writes the markers' report
while the process is still alive, once the GPU has sat in the same work for that long (a Deck ring reset can end the
game before a call returns VK_ERROR_DEVICE_LOST).

Compiles gpu/vk/stall_watch_policy.h against its cases (the switch, the scan of the marker words, the clock), and checks
by text that vk_draw.cpp starts the watch where the buffer markers are made and reports through buffer_markers_report.
No game and no GPU.
    python -I -B tests/test_stall_watch.py --cxx c++
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""
#include "stall_watch_policy.h"
#include <cstdio>
#include <vector>
namespace sw = mkwvk::stall_watch;
static int bad = 0;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL:%d %s\n", __LINE__, #x); bad++; } } while (0)
struct Words {   // (marker s: top word, bottom word, as vk_draw.cpp's ring holds them)
    std::vector<uint32_t> top = std::vector<uint32_t>(sw::kRing), bottom = std::vector<uint32_t>(sw::kRing);
    uint32_t bottom_reads = 0;
    void reach(uint32_t s) { top[(s - 1) & (sw::kRing - 1)] = s; }
    void finish(uint32_t s) { reach(s); bottom[(s - 1) & (sw::kRing - 1)] = s; }
    sw::Look look(sw::Markers& m, uint32_t n) {
        return m.look(n, [&](uint32_t s) { return top[(s - 1) & (sw::kRing - 1)] == s; },
                      [&](uint32_t s) { bottom_reads++; return bottom[(s - 1) & (sw::kRing - 1)] == s; });
    }
};
int main() {
    // the switch: unset 3 s, 0 or less off, a number its seconds, junk the default
    CHECK(sw::seconds(nullptr) == 3.0);
    CHECK(sw::seconds("") == 3.0);
    CHECK(sw::seconds("0") == 0);
    CHECK(sw::seconds("-1") == 0);
    CHECK(sw::seconds("1.5") == 1.5);
    CHECK(sw::seconds("x") == 3.0);
    // the ring's first marker (the ring holds markers n - 0xFFFF .. n, as buffer_markers_report reads it)
    CHECK(sw::ring_first(0) == 1);
    CHECK(sw::ring_first(10) == 1);
    CHECK(sw::ring_first(sw::kRing - 1) == 1);
    CHECK(sw::ring_first(sw::kRing + 9) == 10);
    {   // nothing set
        Words w;
        sw::Markers m;
        const sw::Look l = w.look(m, 0);
        CHECK(l.newly_done == 0 && l.stuck == 0 && l.first_stuck == 0);
    }
    {   // all finished: progress, nothing stuck; the next look reads no bottom word again
        Words w;
        sw::Markers m;
        for (uint32_t s = 1; s <= 5; s++) w.finish(s);
        sw::Look l = w.look(m, 5);
        CHECK(l.newly_done == 5 && l.stuck == 0);
        w.bottom_reads = 0;
        l = w.look(m, 5);
        CHECK(l.newly_done == 0 && l.stuck == 0 && w.bottom_reads == 0);
    }
    {   // hang1's shape: numbers handed out on several recording threads, so a stuck draw (4) is numbered below markers
        // that finished (5..7, recorded on another thread and submitted first)
        Words w;
        sw::Markers m;
        for (uint32_t s = 1; s <= 3; s++) w.finish(s);
        w.reach(4);
        for (uint32_t s = 5; s <= 7; s++) w.finish(s);
        sw::Look l = w.look(m, 9);
        CHECK(l.newly_done == 6 && l.stuck == 1 && l.first_stuck == 4);
        l = w.look(m, 9);   // (nothing moves)
        CHECK(l.newly_done == 0 && l.stuck == 1 && l.first_stuck == 4);
    }
    {   // recorded, not submitted: never reached, not a stall
        Words w;
        sw::Markers m;
        for (uint32_t s = 1; s <= 3; s++) w.finish(s);
        const sw::Look l = w.look(m, 100);
        CHECK(l.newly_done == 3 && l.stuck == 0);
    }
    {   // past the ring: only markers n - 0xFFFF .. n are read
        Words w;
        sw::Markers m;
        const uint32_t n = sw::kRing + 100;
        for (uint32_t s = sw::ring_first(n); s <= n - 2; s++) w.finish(s);
        w.reach(n - 1);
        const sw::Look l = w.look(m, n);
        CHECK(l.newly_done == n - 2 - sw::ring_first(n) + 1 && l.stuck == 1 && l.first_stuck == n - 1);
    }
    {   // the clock: reported once a stall has lasted sec, once per stall, again after progress
        sw::Clock c;
        const sw::Look idle{0, 0, 0}, busy{4, 1, 9}, stuck{0, 1, 9};
        CHECK(!c.update(busy, 0.0, 3.0));
        CHECK(!c.update(stuck, 0.2, 3.0));
        CHECK(!c.update(stuck, 2.9, 3.0));
        CHECK(c.update(stuck, 3.1, 3.0));    // (3.1 s since the last look with progress)
        CHECK(!c.update(stuck, 6.0, 3.0));   // (once)
        CHECK(!c.update(busy, 6.2, 3.0));    // (progress: the clock starts again)
        CHECK(!c.update(stuck, 9.1, 3.0));
        CHECK(c.update(stuck, 9.3, 3.0));
        CHECK(!c.update(idle, 9.5, 3.0));    // (the GPU idle: nothing reached and unfinished)
        CHECK(!c.update(stuck, 12.4, 3.0));
        CHECK(c.update(stuck, 12.6, 3.0));
        sw::Clock off;
        CHECK(!off.update(stuck, 0.0, 0) && !off.update(stuck, 100.0, 0));
        sw::Clock playing;   // (frames finishing all the time, a draw always in flight: never)
        for (uint32_t i = 0; i < 100; i++) CHECK(!playing.update(busy, i * 0.2, 3.0));
        sw::Clock paused;    // (the CPU busy for seconds, nothing submitted: never)
        for (uint32_t i = 0; i < 100; i++) CHECK(!paused.update(idle, i * 0.2, 3.0));
    }
    if (!bad) std::printf("policy: all cases\n");
    return bad != 0;
}
"""


def block(text, marker):
    start = text.index(marker)
    at = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    return text[start:at]


def need(cond, message):
    if not cond:
        raise SystemExit("FAIL: " + message)


def check_sources():
    draw = (ROOT / "gpu/vk/vk_draw.cpp").read_text(encoding="utf-8")
    need('#include "stall_watch_policy.h"' in draw, "vk_draw.cpp includes stall_watch_policy.h")
    init = block(draw, "void buffer_markers_init() {")
    need(init.rstrip("}").rstrip().endswith("stall_watch_start();   // (raiders)"),
         "buffer_markers_init starts the watch once the marker words are mapped")
    watch = block(draw, "void stall_watch_start() {")
    need('stall_watch::seconds(getenv("RX_VK_STALL_SEC"))' in watch.replace("sw::", "stall_watch::"),
         "the watch reads RX_VK_STALL_SEC through the policy")
    need("if (sec <= 0 || !marker_words) return;" in watch, "no watch when off or without buffer markers")
    need("marker_words[2 * ((s - 1) & 0xFFFF) + k] == s" in watch, "the words read as set_checkpoint writes them")
    need("markers.look(checkpoint_n.load()," in watch, "each look covers the markers set so far, in any order")
    need(watch.index("clock.update(") < watch.index("buffer_markers_report();") < watch.index("host->log_flush()"),
         "a stall is reported through buffer_markers_report, then the log is flushed")
    need(").detach();" in watch, "the watch runs on a thread of its own")
    need("1 << 16" in draw[draw.index("Checkpoint checkpoints["):][:40] and "kRing = 1u << 16" in
         (ROOT / "gpu/vk/stall_watch_policy.h").read_text(encoding="utf-8"),
         "the policy's ring is vk_draw.cpp's checkpoints ring")
    need(draw.index("void buffer_markers_report() {") < draw.index("void stall_watch_start() {"),
         "the watch is defined after the report it calls")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="c++")
    a = p.parse_args()
    check_sources()
    with tempfile.TemporaryDirectory(prefix="stall-watch-") as tmp:
        src = Path(tmp) / "stall_watch.cpp"
        exe = Path(tmp) / "stall_watch"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "gpu/vk"), str(src), "-o", str(exe)],
                       check=True)
        subprocess.run([str(exe)], check=True)
    print("PASS: RX_VK_STALL_SEC reports the buffer markers once the GPU has sat in the same work, once per stall")


if __name__ == "__main__":
    main()
