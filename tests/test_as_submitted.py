"""(raiders, T17a) Uniform buffers and lately written read-only storage buffers are copied as submitted when the pools
have no VRAM mirrors, except memory the GPU writes. Since T22d (the sync with Longshot) the uniform copies are Longshot's
snapshot (RX_VK_UB_SNAPSHOT, on by default on Intel), turned on here for a game other than Ocarina where the pools have no
mirrors; the storage copies are ours, on the same guard for the GPU's writes (vk_memory.cpp memory_gpu_written).
(raiders, T17c) And a wait for an event the CPU signals, met already at the replay, takes a capture there, as a stopped
queue's resume does, so that the copies after it hold what the game wrote up to its signal.

Compiles gpu/vk/as_submitted_policy.h against its cases (the switches, the storage decision, the frame-generation ring),
and checks by text that vk_draw.cpp's uniform snapshot and storage bindings take their decisions from it before they bind
the pool, that the storage copies are read as submitted, kept per recording and per capture view only, and guarded by
Longshot's notes of the GPU's writes. No game and no GPU.
    python -I -B tests/test_as_submitted.py --cxx c++
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""
#include "as_submitted_policy.h"
#include <cstdio>
namespace as = mkwvk::as_submitted;
static int bad = 0;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL:%d %s\n", __LINE__, #x); bad++; } } while (0)
int main() {
    // the switches: unset follows the mirrors; a number decides; anything else is on (the old "set")
    CHECK(as::switch_on(nullptr, false));      // integrated GPU (the Deck): copied
    CHECK(!as::switch_on(nullptr, true));      // discrete GPU: the mirror already holds the submission's contents
    CHECK(!as::switch_on("0", false));
    CHECK(!as::switch_on("00", true));
    CHECK(as::switch_on("1", true));
    CHECK(as::switch_on("2", false));
    CHECK(as::switch_on("", true));
    CHECK(as::switch_on("yes", true));
    // the uniform snapshot's default for a game other than Ocarina: without mirrors, while RX_VK_UB_SNAPSHOT has no value
    CHECK(as::uniform_default_on(false, false, false));   // (Raiders on the Deck)
    CHECK(!as::uniform_default_on(false, true, false));   // (Ocarina: Longshot's default)
    CHECK(!as::uniform_default_on(false, false, true));   // (mirrors)
    CHECK(!as::uniform_default_on(true, false, false));   // (the switch set decides: device_policy_env did)
    // read-only storage buffers: written lately by the CPU, not the GPU, and not too big
    CHECK(as::copy_storage(true, 4096, true, false));
    CHECK(as::copy_storage(true, as::kStorageCopyMax, true, false));
    CHECK(!as::copy_storage(true, as::kStorageCopyMax + 1, true, false));
    CHECK(!as::copy_storage(true, 4096, false, false));   // (data loaded long ago)
    CHECK(!as::copy_storage(true, 4096, true, true));     // (records a GPU program writes)
    CHECK(!as::copy_storage(false, 4096, true, false));
    CHECK(!as::copy_storage(true, 0, true, false));
    // the ring: the generation as a frame began, looked up some frames later
    as::GenRing r;
    CHECK(r.before(10, 3) == 0);   // (nothing noted: 0, everything recent)
    r.note(10, 100);
    CHECK(r.before(13, 3) == 100);
    r.note(9, 1ull << 40);         // (a generation past 32 bits: memory_generation is 64)
    CHECK(r.before(12, 3) == (1ull << 40));
    r.note(10, 150);               // (later in frame 10: its start stands)
    r.note(11, 200);
    r.note(13, 400);               // (frame 12 not noted)
    CHECK(r.before(13, 3) == 100);
    CHECK(r.before(14, 3) == 200);
    CHECK(r.before(15, 3) == 200); // (12 missing: the newest at or before it, 11)
    CHECK(r.before(16, 3) == 400);
    CHECK(r.before(2, 3) == 0);
    for (uint64_t f = 20; f < 40; f++) r.note(f, (uint32_t)(f * 10));
    CHECK(r.before(39, 3) == 360); // (old slots overwritten as the ring turns)
    CHECK(r.before(39, as::kRing + 2) == 0 || r.before(39, as::kRing + 2) <= 290);
    // (raiders, T17c) a capture at a met wait for a CPU event: without mirrors, unless switched off
    CHECK(as::capture_at_met_wait(nullptr, false));
    CHECK(!as::capture_at_met_wait(nullptr, true));   // (mirrors: nothing copied at the recording)
    CHECK(!as::capture_at_met_wait("0", false));
    CHECK(as::capture_at_met_wait("1", true));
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
    memory = (ROOT / "gpu/vk/vk_memory.cpp").read_text(encoding="utf-8")
    need('#include "as_submitted_policy.h"' in draw, "vk_draw.cpp includes as_submitted_policy.h")

    # uniform buffers: Longshot's snapshot, on for another game without mirrors
    main = (ROOT / "gpu/vk/vk_main.cpp").read_text(encoding="utf-8")
    need('#include "as_submitted_policy.h"' in main and '#include "vk_game.h"' in main, "vk_main.cpp includes the policy and the game")
    env = main.index("device_policy_env(dev.policy, pf, ")
    rule = main.index('as_submitted::uniform_default_on(dev.policy.set(Sw::ub_snapshot), vk_game_oot.load(std::memory_order_relaxed),')
    need(env < rule < main.index("dev.policy.ub_snapshot = true;", rule) < main.index("VkDeviceCreateInfo ci{", rule),
         "the Raiders default is set after the policy's switches (the mirrors final), before the device is made")
    need("return dev.policy.ub_snapshot;" in block(draw, "bool ub_snapshot_wanted() {"), "ub_snapshot_wanted is the policy's")
    need("const int v = dev.policy.mirrors;" in block(memory, "bool mirror_on() {"),
         "the pools' mirrors are device_policy.h's, as the rule reads them")
    need("static const bool on = ub_snapshot_wanted();" in block(draw, "bool uniform_snapshot_on() {"),
         "vk_memory.cpp's guard asks the same answer")
    uniform = block(draw, "VkDescriptorBufferInfo uniform_range(")
    need("static const bool snapshot = ub_snapshot_wanted();" in uniform and
         "BufferRef b = snapshot && !gpu_written ? BufferRef{} : gpu_buffer_bind(u.addr, n, false);" in uniform,
         "uniform_range copies by ub_snapshot_wanted, except GPU-written ranges")

    # read-only storage buffers
    copy = block(draw, "BufferRef storage_as_submitted(uint64_t addr, uint64_t size) {")
    need('as_submitted::switch_on(getenv("RX_VK_SB_SNAPSHOT"), dev.policy.mirrors) && ub_snapshot_wanted()' in copy and
         "!vk_game_oot.load(std::memory_order_relaxed)" in copy,
         "RX_VK_SB_SNAPSHOT follows the mirrors, for another game, with the uniform snapshot's guard on")
    need("memory_generation_before(texture_frame_no(), as_submitted::kRecentFrames)" in copy and
         "memory_written_since(guest, size, since)" in copy, "only storage the CPU wrote in the last frames is copied")
    need("memory_gpu_writes_any() && memory_gpu_written(guest, size) != 0" in copy and
         "as_submitted::copy_storage(on, size, true, gpu_written)" in copy, "GPU-written storage stays in place")
    need("memory_read_as_submitted(addr, cur->mapped + at, size)" in copy, "a storage copy is read as submitted")
    need("cur->sb_copies[addr] = {size, view, cur->stream, at};" in copy and "cur->sb_copies.find(addr)" in copy and
         "it->second.view == view" in copy and "const uint64_t view = memory_capture_view();" in copy,
         "a storage copy is made once a recording and capture view")
    need("r.sb_copies.clear();" in block(draw, "void draw_begin_recording("),
         "a recording's storage copies are forgotten when its slot is used again")
    ring = block(draw, "uint64_t memory_generation_before(uint64_t frame, uint32_t frames) {")
    need("ring.note(frame, memory_generation());" in ring and "ring.before(frame, frames)" in ring,
         "the ring notes and answers the memory generation")
    ssbo = draw[draw.index("const bool plausible = d.count == 1 ||"):]
    need("d.count == 1 && !d.is_written && !wide_n ? storage_as_submitted(base, n)" in ssbo and
         ssbo.index("storage_as_submitted(base, n)") < ssbo.index("gpu_buffer_bind(base, n, d.is_written && !bare)"),
         "only a single read-only storage buffer is asked for a copy, before it is bound in place")
    need(draw.index("BufferRef storage_as_submitted(") < draw.index("const bool plausible = d.count == 1 ||"),
         "storage_as_submitted is defined before build_descriptors")

    # Longshot's guard, which both rest on: noted with the snapshot on, let go once the submission is done
    note = block(memory, "void memory_gpu_writes_note(uint64_t guest, uint64_t size) {")
    need("static const bool on = uniform_snapshot_on();" in note, "the GPU's writes are noted with the snapshot on")
    need("memory_gpu_writes_note(guest, size);" in block(memory, "void memory_stamp_gpu(uint64_t guest, uint64_t size) {"),
         "every GPU write stamp is noted")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="c++")
    a = p.parse_args()
    check_sources()
    with tempfile.TemporaryDirectory(prefix="as-submitted-") as tmp:
        src = Path(tmp) / "as_submitted.cpp"
        exe = Path(tmp) / "as_submitted"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "gpu/vk"), str(src), "-o", str(exe)],
                       check=True)
        subprocess.run([str(exe)], check=True)
    print("PASS: uniform buffers and lately written read-only storage buffers are copied as submitted where the pools are not mirrored")


if __name__ == "__main__":
    main()
