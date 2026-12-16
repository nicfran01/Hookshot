// (raiders) Threaded rendering's Auto for Raiders below Auto's tier: the recorder thread alone.
//
// Auto (threaded_rendering.h) runs nothing below kAutoCores (4) physical cores. On the Steam Deck Raiders' process may run on
// 3 of them (the start's line: "Auto: off (3 cores of 6 logical processors; ...)"), so it replayed and recorded on the game's
// submitting thread. Longshot measured the recorder thread alone on the Deck as a CPU win and made Auto pick it there (#3157
// 1c8c2634, from 4 cores without mirrors; #3159 f5c97a60, at any core count), changes made on its Rust-era menu that do not
// cherry-pick here (BLOCKER-T22c-2026-12-15-longshot-rust.md). This is their effect for Raiders below the tier.
//
// Measured (2026-12-15, the Deck, the T17 route, 330 s, from 90 s; one build, three interleaved runs a side;
// docs/plans/reports/T22c-longshot-picks.md): RX_VK_RECORDER=thread 54.6 / 56.8 / 56.8 fps against 53.9 / 47.1 / 46.9, p99
// 21.0-21.5 ms against 22.7-24.9, 1% low 33.2-33.7 against 30.5-31.8, 0 skips, 0 device lost, the picture the same by eye.
//
// Only where Auto said "fewer cores" (AutoFewCores), or "no mirrors" below kAutoRecorderOnlyCores (6: 4- and 5-core systems
// without buffer-pool mirrors, a Deck held to 4 cores among them): the row's On and Off, an unsafe run (the capture off,
// RX_VK_LOW_SPEC, a frame dump, a benchmark replay), the gate off and Auto's own picks are left as they are; the render thread
// stays off. RX_VK_RECORDER set still chooses the recorder over the row (vk_recorder.h mode_from_env). Ocarina: unchanged.
#pragma once

#include "threaded_rendering.h"

namespace mkwvk::threaded {

/// `raiders`: the game is not Ocarina (vk_game_oot, said by the host before the renderer starts). `no_mirrors`: `c` is
/// without_mirrors()'s answer (Auto picked both threads and the buffer pools have no mirrors): below kAutoRecorderOnlyCores
/// that is off, where Longshot's #3157 runs the recorder thread from 4 cores. `unsafe`: the start line's reason, set when
/// this picks the recorder thread below Auto's tier
inline Choice raiders_recorder_below_tier(const Choice& c, bool raiders, bool no_mirrors, const char*& unsafe) {
    if (!raiders) return c;
    if (no_mirrors && c.why == Why::AutoUnsafe) return {false, true, Why::AutoRecorderOnly};   // (the mirrors' reason kept)
    if (c.why != Why::AutoFewCores) return c;
    unsafe = "(raiders) Raiders runs the recorder thread alone below Auto's tier";
    return {false, true, Why::AutoRecorderOnly};
}

} // namespace mkwvk::threaded
