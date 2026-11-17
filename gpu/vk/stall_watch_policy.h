/* (raiders) RX_VK_STALL_SEC: the buffer markers' report written while the process is still alive, once the GPU has sat
 * in the same work for that long.
 *
 * With RX_VK_CHECKPOINTS=1 on AMD (VK_AMD_buffer_marker), each draw and dispatch writes its sequence number twice into host
 * memory: when the command processor reaches it (top of pipe) and once all earlier work is done (bottom of pipe).
 * checkpoints_report() reads them after a submission or a wait returns VK_ERROR_DEVICE_LOST. On the Steam Deck, amdgpu's
 * own timeout (lockup_timeout, 5 s for gfx) resets the ring first, and in Gaming Mode the game can be ended before a
 * call of the replay returns the loss: the hang while loading a level (t21-play-crash1, 2026-11-17) left no report.
 *
 * So a thread looks at the markers a few times a second. When a marker has been reached but its earlier work has not
 * finished, and the newest finished marker has not moved for `sec` seconds, the GPU is stuck in the work after that
 * finished marker: report it, once per stall (a later stall, after progress, is reported again). Markers recorded but
 * not yet submitted are never "reached", so a long pause of the CPU (pipeline compiles, loading) is not a stall.
 *
 * RX_VK_STALL_SEC: unset, 3 (under the 5 s timeout); 0 or a negative number, off; otherwise the seconds.
 */
#pragma once

#include <cstdint>
#include <cstdlib>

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

/// The first marker still in the ring when n have been set.
inline uint32_t ring_first(uint32_t n) { return n > kRing - 1 ? n - (kRing - 1) : 1; }

struct Scan {
    uint32_t last_done = 0;    // (the newest marker whose earlier work all finished)
    uint32_t first_stuck = 0;  // (the first marker after it the GPU reached without finishing the work before it; 0: none)
};

/// reached(s) / done(s): marker s's top-of-pipe and bottom-of-pipe words hold s. Scans from the newer of `from` and the
/// ring's first marker up to n.
template <class Reached, class Done>
Scan scan(uint32_t from, uint32_t n, Reached reached, Done done) {
    Scan r;
    r.last_done = from > 0 ? from - 1 : 0;
    const uint32_t first = ring_first(n);
    if (from < first) from = first;
    for (uint32_t s = from; s && s <= n; s++) {
        if (done(s)) {
            r.last_done = s;
            r.first_stuck = 0;   // (a later marker finished: what came before it was not stuck)
        } else if (!r.first_stuck && reached(s)) {
            r.first_stuck = s;
        }
    }
    return r;
}

/// The timing: update() at each look, true when the stall is to be reported now.
struct Clock {
    uint32_t last_done = 0;
    double since = 0;
    uint32_t reported_at = UINT32_MAX;   // (the last_done of the stall already reported)

    bool update(const Scan& s, double now, double sec) {
        if (sec <= 0) return false;
        if (s.last_done != last_done) {
            last_done = s.last_done;
            since = now;
        }
        if (!s.first_stuck) {
            since = now;   // (nothing reached and unfinished: the GPU is idle or between submissions)
            return false;
        }
        if (now - since < sec || reported_at == last_done) return false;
        reported_at = last_done;
        return true;
    }
};

} // namespace mkwvk::stall_watch
