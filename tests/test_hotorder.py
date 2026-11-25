"""(raiders, T22) Game-free: scripts/hotorder.py writes the link order (work/hot_order.txt) from an all-thread sample, and
scripts/perf.py hotlist (T22d: where scripts/hotlist.py went) adds Ocarina's Zstd decoder list only for Ocarina. A synthetic linker map (the Windows path, which needs
no compiler) names the frames: the order is hottest first, each sample charging its innermost frame in the executable and
its innermost lifted function once, frames outside the executable and the renderer's own module left out, ties by name.

    python -I -B tests/test_hotorder.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import hotorder  # noqa: E402

MAP = (" Address         Publics by Value              Rva+Base               Lib:Object\n\n"
       " 0001:00000000       f_80002000                 0000000140001000 f   code.obj\n"
       " 0001:00000100       f_80002400                 0000000140001100 f   code.obj\n"
       " 0001:00000200       hos_mutex_lock             0000000140001200 f   hos.obj\n"
       " 0001:00000300       f_80003000                 0000000140001300 f   code.obj\n")


def run(script, args, maps, **env):
    r = subprocess.run([sys.executable, "-I", str(SCRIPTS / script)] + args, capture_output=True, text=True,
                       env=dict({k: v for k, v in os.environ.items() if k not in ("LONGSHOT_GAME", "OOT_EXEFS", "OOT_DUMP")},
                                RX_MAPS=str(maps), **env))
    assert r.returncode == 0, (script, r.stdout, r.stderr)
    return r.stdout


def check(cond, what):
    if not cond:
        raise SystemExit("FAIL: " + what)


# the function itself: a lifted function calling the runtime (both charged), a lifted leaf, a libc leaf under a lifted
# caller, a frame in the renderer's module, and a line with no stack
addrs, names = [0x1000, 0x1100, 0x1200, 0x1300], ["f_80002000", "f_80002400", "hos_mutex_lock", "f_80003000"]
lines = (["%d sead::MainThread|longshot.exe+1210;longshot.exe+1010\n" % i for i in range(3)] +
         ["%d Job|longshot.exe+1110;longshot.exe+1310\n" % i for i in range(5)] +
         ["%d Job|ntdll.dll+40;longshot.exe+1310\n" % i for i in range(2)] +
         ["9 mkw_vk_replay|longshot_vk.dll+500\n", "10 x|\n"])
out, total = hotorder.order(lines, "longshot.exe", addrs, names)
# (f_80003000 runs under f_80002400 in five samples, but the innermost lifted function ends the walk: it is charged only by the
# two samples under libc. f_80002000 and hos_mutex_lock have three each: by name)
check(out == ["f_80002400", "f_80002000", "hos_mutex_lock", "f_80003000"], "order: %s" % out)
check(total == 11, "every sampled line counted: %d" % total)
out2, _ = hotorder.order(lines, "longshot.exe", addrs, names, least=3)
check(out2 == ["f_80002400", "f_80002000", "hos_mutex_lock"], "min samples: %s" % out2)

with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "longshot.map").write_text(MAP)
    samples = t / "all.txt"
    samples.write_text("".join(lines))
    order_file = t / "hot_order.txt"
    said = run("hotorder.py", [str(samples), str(order_file)], t)
    check(order_file.read_text() == "".join(n + "\n" for n in out), order_file.read_text())
    check("11 samples; 4 functions in the order (3 lifted, 1 runtime)" in said, said)
    # perf.py hotlist: Ocarina's Zstd decoder list only for Ocarina
    hot = t / "hot.txt"
    run("perf.py", ["hotlist", str(samples), str(hot)], t, LONGSHOT_GAME="raiders")
    check("f_80115c80" not in hot.read_text().split(), "perf.py hotlist added Ocarina's Zstd decoder list to Raiders' hot list")
    check(hot.read_text().split()[0] == "f_80002400", hot.read_text())
    run("perf.py", ["hotlist", str(samples), str(hot)], t, LONGSHOT_GAME="oot")
    check("f_80115c80" in hot.read_text().split(), "perf.py hotlist no longer adds the Zstd decoder list for Ocarina")
print("hotorder: OK")
