/* (raiders) Raiders' default RX_VK_SKIP_PROG: the programs whose draws are left out when the switch is not set, as
 * games/raiders/game.py SKIP_PROGRAMS lists them (tests/test_raiders_default_skip.py keeps the two the same).
 *
 * cffdbb02c4dfbd39 (stages 0:02ff83a48c3b8aee, 1:6d6b06b5cd3001e9) hangs the Steam Deck's GPU (RADV VANGOGH): its
 * fragment stage loops over a count read from storage buffer 0, capped by constant buffer 4 word 2832, and the draw
 * never finishes until amdgpu resets the ring (T13's problem 7, docs/plans/reports/M4-first-frame.md). It is drawn while
 * a level loads: every hand-run session since T13 set RX_VK_SKIP_PROG=cffdbb02c4dfbd39, but the Gaming Mode shortcut
 * did not, and the game hung loading the first level (t21-play-crash1; reproduced in hang1, gone in hang2skip:
 * docs/plans/reports/gpu-hang-level-load.md). What it draws is unknown; the levels you accepted in T17c were drawn
 * without it. A workaround, not a fix: why the loop does not end is still open (T23).
 *
 * RX_VK_SKIP_PROG set, to anything, replaces this list (=- leaves out nothing). Ocarina keeps its own (vk_draw.cpp).
 */
#pragma once

#include <cstdint>

namespace mkwvk::raiders_skip {

constexpr uint64_t kDefaultPrograms[] = {
    0xcffdbb02c4dfbd39ull,
};

/// Whether a draw of program `key` is left out by Raiders' default list: only while RX_VK_SKIP_PROG is unset, and not
/// for Ocarina (vk_game.h: the host's game flag).
inline bool default_skip(bool skip_env_unset, bool game_oot, uint64_t key) {
    if (!skip_env_unset || game_oot) return false;
    for (const uint64_t k : kDefaultPrograms)
        if (k == key) return true;
    return false;
}

} // namespace mkwvk::raiders_skip
