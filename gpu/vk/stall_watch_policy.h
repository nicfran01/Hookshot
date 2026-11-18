/* (raiders) RX_VK_STALL_SEC: the buffer markers' report written while the process is still alive, once the GPU has sat
 * in the same work for that long.
 *
 * With RX_VK_CHECKPOINTS=1 on AMD (VK_AMD_buffer_marker), each draw and dispatch writes its sequence number twice into host
 * memory: when the command processor reaches it (top of pipe) and once all earlier work is done (bottom of pipe).
 * checkpoints_report() reads them after a submission or a wait returns VK_ERROR_DEVICE_LOST. On the Steam Deck, amdgpu's
 * own timeout (lockup_timeout, 5 s for gfx) resets the ring first, and in Gaming Mode the game can be ended before a
 * call of the replay returns the loss: the hang while loading a level (t21-play-crash1, 2026-11-17) left no report.
 *
 * So a thread looks at the markers a few times a second. The sequence numbers are handed out as commands are recorded,
 * on several threads at once (RX_VK_PARALLEL), so they are not the GPU's order: in hang1 the stuck draws were numbered
 * below markers that had finished. Progress is therefore any marker newly finished, in whatever order; a stall is a look
 * with a marker reached but unfinished and no marker newly finished for `sec` seconds. It is reported once, and again
 * after progress. Markers recorded but not yet submitted are never reached, so a pause of the CPU alone (pipeline
 * compiles, loading) is not a stall.
 *
 * RX_VK_STALL_SEC: unset, 3 (under the 5 s timeout); 0 or a negative number, off; otherwise the seconds.
 */
#pragma once

#include <cstdint>
#include <cstdlib>
#include <vector>

namespace mkwvk::stall_watch {

constexpr double kDefaultSec = 3.0;
constexpr uint32_t kRing = 1u << 16;   // (the markers' ring: vk_draw.cpp's checkpoints[] and marker words)

inline double seconds(const char* env) {
    if (!env || !*env) return kDefaultSec;
    char* end = nullptr;
    const double v = std::strtod(env, &end);
    if (end == env) return kDefaultSec;
    return v > 0 ? v : 0;
}

/// The first marker still in the ring when n have been set (markers n - 0xFFFF .. n, as buffer_markers_report reads it).
inline uint32_t ring_first(uint32_t n) { return n > kRing - 1 ? n - (kRing - 1) : 1; }

struct Look {
    uint32_t newly_done = 0;   // (markers seen finished for the first time)
    uint32_t stuck = 0;        // (markers reached whose earlier work has not finished)
    uint32_t first_stuck = 0;  // (the lowest of them; 0: none)
};

/// The markers' state over the looks: which slots were already seen finished, so that each look reads the bottom words of
/// the others only.
struct Markers {
    std::vector<uint32_t> seen = std::vector<uint32_t>(kRing);   // (per slot: the marker already counted finished there)

    /// reached(s) / done(s): marker s's top-of-pipe and bottom-of-pipe words hold s.
    template <class Reached, class Done>
    Look look(uint32_t n, Reached reached, Done done) {
        Look r;
        for (uint32_t s = ring_first(n); s && s <= n; s++) {
            uint32_t& slot = seen[(s - 1) & (kRing - 1)];
            if (slot == s) continue;
            if (done(s)) {
                slot = s;
                r.newly_done++;
            } else if (reached(s)) {
                if (!r.stuck) r.first_stuck = s;
                r.stuck++;
            }
        }
        return r;
    }
};

/// The timing: update() at each look, true when the stall is to be reported now.
struct Clock {
    double since = 0;        // (the last look with progress, or with nothing stuck)
    bool reported = false;   // (this stall's report written)

    bool update(const Look& l, double now, double sec) {
        if (sec <= 0) return false;
        if (l.newly_done || !l.stuck) {
            since = now;
            reported = false;
            return false;
        }
        if (now - since < sec || reported) return false;
        reported = true;
        return true;
    }
};

} // namespace mkwvk::stall_watch
