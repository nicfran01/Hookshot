"""(raiders, T22) The link order from an all-thread sample (HOS_SAMPLE_ALL, scripts/crit.py): every function of the game's
executable (longshot.exe, on Linux longshot) that the sampled threads ran in, hottest first, one a line, for nx2/build.py's
work/hot_order.txt (lld's --symbol-ordering-file on Linux, /order on Windows), which packs them together. Nothing in the
tree wrote that file before: upstream's came with its play profile.

A sample charges, once each, the innermost frame in the executable (the code that ran, or that called out of it: libc, the
driver) and the innermost lifted function (f_...), as scripts/perf.py hotlist does. The renderer's threads count too, for the
runtime functions they call. Ties go by name, so the same sample gives the same file.

    python -I scripts/hotorder.py work/runs/<run>_all.txt <out> [min samples, default 1]
    (RX_MAPS=<folder>: another build's linker maps, or on Linux the game folder)
"""
import bisect
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profiling import symbols as prof  # noqa: E402  ((T22d) Longshot's symbol readers, where scripts/prof.py's went)


def order(lines, game, addrs, names, least=1):
    """(names hottest first, samples counted): lines are HOS_SAMPLE_ALL's "<ms> <thread>|<frames>", leaf first"""
    c = collections.Counter()
    total = 0
    for line in lines:
        _, _, st = line.rstrip("\n").partition("|")
        if not st:
            continue
        total += 1
        seen = set()
        for f in st.split(";"):
            mod, _, off = f.rpartition("+")
            if mod != game:
                continue
            try:
                i = bisect.bisect_right(addrs, int(off, 16)) - 1
            except ValueError:
                continue
            n = names[i] if i >= 0 else ""
            if not n:
                continue
            if not seen:
                seen.add(n)   # (the innermost frame in the executable)
            if n.startswith("f_"):
                seen.add(n)   # (and the innermost lifted function)
                break
        c.update(seen)
    out = [n for n, k in sorted(c.items(), key=lambda kv: (-kv[1], kv[0])) if k >= least]
    return out, total


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    maps = prof.load_symbols()
    game = next((m for m in prof.GAME_MODS if m in maps), None)
    if not game:
        sys.exit("no longshot.map (Windows) or longshot binary (Linux) in %s: set RX_MAPS" % os.environ.get("RX_MAPS", prof.BUILD))
    addrs, names = maps[game]
    least = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        out, total = order(f, game, addrs, names, least)
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(n + "\n" for n in out))
    lifted = sum(1 for n in out if n.startswith("f_"))
    print("%d samples; %d functions in the order (%d lifted, %d runtime)" % (total, len(out), lifted, len(out) - lifted))


if __name__ == "__main__":
    main()
