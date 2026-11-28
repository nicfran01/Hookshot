/* (raiders, level-lag-and-smear) An index of the replay's inline uniform updates (UPDATE_UB, vk_replay.cpp ub_updates) by
 * address.
 *
 * Every uniform buffer a draw binds (ub_overlay) and every handle word it reads (ub_read) asks which of the updates
 * still in flight overlap its range. The answer was a walk of the whole list, and the gap cache that saved the walk
 * was dropped by each new update (ub_list_epoch), so nearly every lookup walked it: a frame cost draws x updates.
 * In a Splatoon Raiders level on the Steam Deck the list held thousands of updates (4,800 a frame), a descriptor
 * build took ~90 us instead of ~10 us, and the game ran at 8 fps with the GPU idle (docs/plans/reports/
 * level-lag-and-smear.md). Here each update is listed under the 256-byte granules it covers, so a lookup reads only
 * the updates near its range.
 *
 * Positions are those of the list (0 = its oldest update); pop_front drops the oldest, as ub_prune does, and truncate
 * the newest, as the frame bench's resize does. A query takes [first, lim) of positions, as the walk did.
 * Game-free test: tests/test_ub_index.py.
 */
#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <deque>
#include <unordered_map>
#include <vector>

namespace mkwvk {

class UbIndex {
public:
    static constexpr uint64_t kShift = 8;            // (256-byte granules)
    static constexpr uint64_t kMaxGranules = 1024;   // (an update over 256 KB: listed apart, looked at by every query)

    size_t size() const { return ranges_.size(); }

    void push(uint64_t dst, uint64_t bytes) {
        const uint64_t seq = base_ + ranges_.size();
        const uint64_t end = dst + bytes < dst ? ~uint64_t{0} : dst + bytes;
        ranges_.push_back({dst, end});
        if (!bytes) return;   // (covers nothing: never found)
        if (wide(dst, end)) {
            wide_.push_back(seq);
            return;
        }
        for (uint64_t g = dst >> kShift; g <= (end - 1) >> kShift; g++) by_granule_[g].push_back(seq);
    }

    void pop_front() {
        if (ranges_.empty()) return;
        const Range r = ranges_.front();
        const uint64_t seq = base_;
        ranges_.pop_front();
        base_++;
        if (r.end <= r.dst) return;
        if (wide(r.dst, r.end)) {
            if (!wide_.empty() && wide_.front() == seq) wide_.pop_front();
            return;
        }
        for (uint64_t g = r.dst >> kShift; g <= (r.end - 1) >> kShift; g++) {
            auto it = by_granule_.find(g);
            if (it == by_granule_.end()) continue;
            if (!it->second.empty() && it->second.front() == seq) it->second.pop_front();
            if (it->second.empty()) by_granule_.erase(it);
        }
    }

    void truncate(size_t n) {   // (keeps the n oldest)
        while (ranges_.size() > n) {
            const Range r = ranges_.back();
            const uint64_t seq = base_ + ranges_.size() - 1;
            ranges_.pop_back();
            if (r.end <= r.dst) continue;
            if (wide(r.dst, r.end)) {
                if (!wide_.empty() && wide_.back() == seq) wide_.pop_back();
                continue;
            }
            for (uint64_t g = r.dst >> kShift; g <= (r.end - 1) >> kShift; g++) {
                auto it = by_granule_.find(g);
                if (it == by_granule_.end()) continue;
                if (!it->second.empty() && it->second.back() == seq) it->second.pop_back();
                if (it->second.empty()) by_granule_.erase(it);
            }
        }
    }

    void clear() {
        base_ += ranges_.size();
        ranges_.clear(), by_granule_.clear(), wide_.clear();
    }

    /// Whether an update at a position in [first, lim) overlaps [addr, addr + n)
    bool any(uint64_t addr, uint64_t n, size_t first, size_t lim) const {
        uint64_t stop;
        if (!span(addr, n, first, lim, &stop)) return false;
        bool found = false;
        visit(addr, stop, first, lim, [&](uint64_t, const Range& r) {
            if (r.dst < stop && addr < r.end) return found = true, false;
            return true;
        });
        return found;
    }

    /// No update at a position in [first, lim) overlaps [addr, addr + n): true, and [lo, hi) a range around it that none
    /// overlaps (the walk's ub_gap gave the widest one; this one stops at the granules around the range)
    bool gap(uint64_t addr, uint64_t n, size_t first, size_t lim, uint64_t* lo, uint64_t* hi) const {
        if (!n || addr + n < addr) return false;
        const uint64_t stop = addr + n;
        uint64_t left = (addr >> kShift) << kShift;
        const uint64_t g1 = (stop - 1) >> kShift;
        uint64_t right = g1 + 1 > (~uint64_t{0} >> kShift) ? ~uint64_t{0} : (g1 + 1) << kShift;
        bool clear = true;
        uint64_t s;
        if (span(addr, n, first, lim, &s))
            visit(addr, stop, first, lim, [&](uint64_t, const Range& r) {
                if (r.dst < stop && addr < r.end) return clear = false, false;
                if (r.end <= addr) left = std::max(left, r.end);
                else if (r.dst >= stop) right = std::min(right, r.dst);
                return true;
            });
        if (!clear) return false;
        *lo = left, *hi = right;
        return true;
    }

    /// The positions in [first, lim) of the updates that overlap [addr, addr + n), oldest first, from the newest one that
    /// covers all of it (the older ones it hides change nothing). Applied in this order they give what the walk gave
    void overlapping(uint64_t addr, uint64_t n, size_t first, size_t lim, std::vector<size_t>& out) const {
        out.clear();
        uint64_t stop;
        if (!span(addr, n, first, lim, &stop)) return;
        uint64_t from = base_ + first;   // (the newest whole cover: what is older than it is hidden)
        const auto cover = [&](uint64_t seq, const Range& r) {
            if (r.dst <= addr && r.end >= stop) {
                from = std::max(from, seq);
                return false;
            }
            return true;
        };
        if (!wide_.empty()) newest_first(wide_, first, lim, cover);
        if (auto it = by_granule_.find(addr >> kShift); it != by_granule_.end()) newest_first(it->second, first, lim, cover);
        const size_t from_pos = (size_t)(from - base_);
        visit(addr, stop, from_pos, lim, [&](uint64_t seq, const Range& r) {
            if (r.dst < stop && addr < r.end) out.push_back((size_t)(seq - base_));
            return true;
        });
        std::sort(out.begin(), out.end());
        out.erase(std::unique(out.begin(), out.end()), out.end());
    }

private:
    struct Range {
        uint64_t dst, end;
    };
    std::deque<Range> ranges_;   // (by position)
    uint64_t base_ = 0;          // (the sequence number of position 0)
    std::unordered_map<uint64_t, std::deque<uint64_t>> by_granule_;   // (granule -> sequence numbers, ascending)
    std::deque<uint64_t> wide_;  // (the sequence numbers of the updates over kMaxGranules granules, ascending)

    static bool wide(uint64_t dst, uint64_t end) { return ((end - 1) >> kShift) - (dst >> kShift) >= kMaxGranules; }

    bool span(uint64_t addr, uint64_t n, size_t& first, size_t& lim, uint64_t* stop) const {
        if (!n || addr + n < addr) return false;
        lim = std::min(lim, ranges_.size());
        if (first >= lim) return false;
        *stop = addr + n;
        return true;
    }

    /// fn(seq, range) for each listed update at a position in [first, lim) in the granules of [addr, stop) and the wide
    /// list, newest first in each list (an update over several granules comes once a granule); fn returns false to stop
    template <class Fn>
    void visit(uint64_t addr, uint64_t stop, size_t first, size_t lim, Fn&& fn) const {
        lim = std::min(lim, ranges_.size());
        if (first >= lim) return;
        bool go = true;
        const auto each = [&](uint64_t seq, const Range& r) { return go = fn(seq, r); };
        if (!wide_.empty()) newest_first(wide_, first, lim, each);
        for (uint64_t g = addr >> kShift; go && g <= (stop - 1) >> kShift; g++) {
            auto it = by_granule_.find(g);
            if (it != by_granule_.end()) newest_first(it->second, first, lim, each);
        }
    }

    template <class Fn>
    void newest_first(const std::deque<uint64_t>& list, size_t first, size_t lim, Fn&& fn) const {
        const auto lo = std::lower_bound(list.begin(), list.end(), base_ + first);
        auto it = std::lower_bound(lo, list.end(), base_ + lim);
        while (it != lo) {
            --it;
            if (!fn(*it, ranges_[(size_t)(*it - base_)])) return;
        }
    }
};

/// The bytes all the updates in flight leave, newest over oldest: for each byte the newest update's value and its sequence
/// number. A lookup over the whole list (positions [0, size), the serial replay's every lookup) costs its range's bytes,
/// however many updates are in flight or how they pile up on it. The index above walks every update on a range's bytes:
/// in a Raiders level thousands of small updates landed in the same uniform buffers, each overlay still read them all
/// (lag-ab, docs/plans/reports/level-lag-and-smear.md). pop_front drops the oldest: a byte it left newest is no
/// longer covered (the older ones are gone already). truncate cannot be undone byte by byte: clear and push the rest again.
class UbShadow {
public:
    static constexpr uint64_t kShift = 8;
    static constexpr uint64_t kSize = 1ull << kShift;

    size_t size() const { return ranges_.size(); }

    void push(uint64_t dst, uint64_t bytes, const uint8_t* data) {
        const uint64_t tag = base_ + ranges_.size() + 1;   // (0: no update)
        const uint64_t end = dst + bytes < dst ? ~uint64_t{0} : dst + bytes;
        ranges_.push_back({dst, end});
        for (uint64_t a = dst; a < end;) {
            Granule& g = granules_[a >> kShift];
            const uint64_t o = a & (kSize - 1), k = std::min<uint64_t>(kSize - o, end - a);
            for (uint64_t i = 0; i < k; i++) {
                g.covered += !g.tag[o + i];
                g.tag[o + i] = tag;
            }
            std::memcpy(g.data + o, data + (a - dst), (size_t)k);
            a += k;
        }
    }

    void pop_front() {
        if (ranges_.empty()) return;
        const Range r = ranges_.front();
        const uint64_t tag = base_ + 1;
        ranges_.pop_front();
        base_++;
        for (uint64_t a = r.dst; a < r.end;) {
            const uint64_t o = a & (kSize - 1), k = std::min<uint64_t>(kSize - o, r.end - a);
            auto it = granules_.find(a >> kShift);
            if (it != granules_.end()) {
                Granule& g = it->second;
                for (uint64_t i = 0; i < k; i++)
                    if (g.tag[o + i] == tag) g.tag[o + i] = 0, g.covered--;
                if (!g.covered) granules_.erase(it);
            }
            a += k;
        }
    }

    void clear() {
        base_ += ranges_.size();
        ranges_.clear(), granules_.clear();
    }

    /// Whether any update in flight covers a byte of [addr, addr + n)
    bool any(uint64_t addr, uint64_t n) const {
        bool found = false;
        each(addr, n, [&](const Granule& g, uint64_t o, uint64_t k, uint64_t) {
            for (uint64_t i = 0; i < k && !found; i++) found = g.tag[o + i] != 0;
            return !found;
        });
        return found;
    }

    /// The updates' bytes over p, the bytes of [addr, addr + n): what applying them all in order gives
    void apply(uint64_t addr, uint64_t n, uint8_t* p) const {
        each(addr, n, [&](const Granule& g, uint64_t o, uint64_t k, uint64_t at) {
            for (uint64_t i = 0; i < k; i++)
                if (g.tag[o + i]) p[at + i] = g.data[o + i];
            return true;
        });
    }

private:
    struct Range {
        uint64_t dst, end;
    };
    struct Granule {
        uint64_t tag[kSize] = {};   // (the newest update's sequence number + 1, 0: none)
        uint8_t data[kSize] = {};
        uint32_t covered = 0;
    };
    std::deque<Range> ranges_;
    uint64_t base_ = 0;
    std::unordered_map<uint64_t, Granule> granules_;

    /// fn(granule, offset in it, bytes, offset in the range) for the granules that hold any of [addr, addr + n); false stops
    template <class Fn>
    void each(uint64_t addr, uint64_t n, Fn&& fn) const {
        if (!n || addr + n < addr || granules_.empty()) return;
        const uint64_t end = addr + n;
        for (uint64_t a = addr; a < end;) {
            const uint64_t o = a & (kSize - 1), k = std::min<uint64_t>(kSize - o, end - a);
            auto it = granules_.find(a >> kShift);
            if (it != granules_.end() && !fn(it->second, o, k, a - addr)) return;
            a += k;
        }
    }
};

} // namespace mkwvk
