"""(raiders, T22) RX_PGO=gen on Linux: host/pgo_rt.c is COFF-only (__declspec(allocate) section bounds), so a Linux build
leaves it out and links host/posix/pgo_posix.c, which drives compiler-rt's own profile runtime with the same HOS_PGO files.
Checked as text (build.py's choice of file) and by compiling pgo_posix.c into a small counted program: HOS_PGO given on
a line of the HOS_ENV_FILE file (as scripts/deck/run.sh passes it), <path>.reset clears the counters, <path>.dump writes
a raw profile to <path> that llvm-profdata reads, and the at-exit write goes to <path>.exit. Needs a clang with its
profile runtime (Linux, or macOS's own); skipped without one.

    python -I -B tests/test_pgo_posix.py [--cc clang]
"""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--cc", default=os.environ.get("CC", "clang"))
a = p.parse_args()

build = (ROOT / "nx2" / "build.py").read_text(encoding="utf-8")
assert '(f != "pgo_rt.c" or (PGO == "gen" and not LINUX))' in build, "build.py compiles the COFF-only pgo_rt.c on Linux"
i = build.index('host_srcs += [os.path.join(POSIX, f) for f in ("win32_posix.c"')
assert 'if PGO == "gen":\n                    host_srcs.append(os.path.join(POSIX, "pgo_posix.c"))' in build[i:i + 600], \
    "build.py does not link host/posix/pgo_posix.c in a Linux RX_PGO=gen build"
src = (ROOT / "host" / "posix" / "pgo_posix.c").read_text(encoding="utf-8")
for name in ("__llvm_profile_reset_counters();", "__llvm_profile_write_file()", 'getenv("HOS_ENV_FILE")'):
    assert name in src, name

cc = shutil.which(a.cc)
if not cc:
    print("pgo posix: text checks passed; no %s, the compiled check skipped" % a.cc)
    raise SystemExit(0)
profdata = shutil.which("llvm-profdata")
if not profdata and shutil.which("xcrun"):
    r = subprocess.run(["xcrun", "-f", "llvm-profdata"], capture_output=True, text=True)
    profdata = r.stdout.strip() if r.returncode == 0 else None
if not profdata:   # (the one beside the compiler: the toolchain's own reads its runtime's format)
    side = Path(os.path.realpath(cc)).with_name("llvm-profdata")
    profdata = str(side) if side.exists() else None

PROGRAM = r"""
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
volatile long sink;
__attribute__((noinline)) void hot(long i) { if (i & 1) sink += i; else sink -= 1; }
__attribute__((noinline)) void loading(void) { for (int i = 0; i < 1000; i++) sink ^= i; }
int main(int argc, char **argv) {
    loading();
    const char *go = argv[1];
    for (long i = 0; !access(go, F_OK); i++) { hot(i); if (!(i & 0xffff)) usleep(1000); }
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "prog.c").write_text(PROGRAM)
    exe, prof, envf, go = t / "prog", t / "p.profraw", t / "env.txt", t / "go"
    r = subprocess.run([cc, "-O1", "-fprofile-instr-generate", "-o", str(exe), str(t / "prog.c"),
                        str(ROOT / "host" / "posix" / "pgo_posix.c"), "-lpthread"], capture_output=True, text=True)
    if r.returncode:
        if "profile" in r.stderr and ("not found" in r.stderr or "No such file" in r.stderr or "cannot find" in r.stderr):
            print("pgo posix: text checks passed; %s has no profile runtime, the compiled check skipped" % a.cc)
            raise SystemExit(0)
        raise AssertionError(r.stderr)
    envf.write_text("# a run's switches\nHOS_AUDIO=0\nHOS_PGO=%s\n" % prof)
    go.touch()
    env = {k: v for k, v in os.environ.items() if k not in ("HOS_PGO", "LLVM_PROFILE_FILE")}
    env["HOS_ENV_FILE"] = str(envf)
    proc = subprocess.Popen([str(exe), str(go)], env=env, cwd=tmp, stderr=subprocess.PIPE, text=True)

    def wait_gone(path, secs=10):
        end = time.time() + secs
        while path.exists() and time.time() < end:
            time.sleep(0.05)
        assert not path.exists(), "%s was not taken within %d s" % (path.name, secs)

    try:
        time.sleep(0.3)
        Path(str(prof) + ".reset").touch()
        wait_gone(Path(str(prof) + ".reset"))
        time.sleep(0.5)
        Path(str(prof) + ".dump").touch()
        wait_gone(Path(str(prof) + ".dump"))
        time.sleep(0.2)
    finally:
        go.unlink()
        _, err = proc.communicate(timeout=30)
    assert proc.returncode == 0, err
    assert "pgo: counters written to %s (ok)" % prof in err, err
    raw = prof.read_bytes()
    assert raw[:8] == bytes.fromhex("8172666f72706cff"), raw[:8].hex()   # (LLVM's raw profile magic, little-endian)
    assert Path(str(prof) + ".exit").exists(), "the at-exit write did not go to <path>.exit"
    assert not (t / "default.profraw").exists()
    if profdata:
        r = subprocess.run([profdata, "show", "--all-functions", "--counts", str(prof)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        fn =re.search(r"Function count: (\d+)", r.stdout[r.stdout.index("  hot:"):]) if "  hot:" in r.stdout else None
        assert fn and int(fn[1]) > 0, r.stdout
        load = re.search(r"Function count: (\d+)", r.stdout[r.stdout.index("  loading:"):]) if "  loading:" in r.stdout else None
        assert load is None or int(load[1]) == 0, "the reset did not clear loading()'s count:\n" + r.stdout
        print("pgo posix: OK (text, compiled, reset, dump read by %s)" % os.path.basename(profdata))
    else:
        print("pgo posix: OK (text, compiled, reset, dump); no llvm-profdata, the profile was not read back")
