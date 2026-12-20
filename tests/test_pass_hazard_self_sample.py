"""A draw that samples a target an earlier draw of its pass wrote gets a pass of its own, even when it writes that target too.

Raiders paints its ink into a 6400x6400 map with several draws a frame, each sampling the map and writing it
(programs bde1247ec233e52b, 7aaac42e0a5689b5; run lse-e). draw_hazards left out of the hazard every target the draw
itself writes (samples & written & ~writes), so the second and third such draws of one pass read the map without the
barrier a new pass brings: what the draw before them had painted was not seen. hazard_samples now keeps those targets,
and still leaves out a draw that samples only what it writes itself (nothing earlier in the pass wrote it).
RX_VK_SELF_SAMPLE_SPLIT=0 restores the old rule.
    python -I -B tests/test_pass_hazard_self_sample.py [--cxx g++]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # (tests/srccut.py: python -I leaves this folder off the path)
from srccut import block   # noqa: E402

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

MAIN = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); std::exit(1); } } while (0)
int main() {
    // an earlier draw wrote target 0; this draw samples it and writes it: a hazard (the old rule: none)
    CHECK(hazard_samples(0x1, 0x1, 0x1, true) == 0x1);
    CHECK(hazard_samples(0x1, 0x1, 0x1, false) == 0);
    // nothing earlier wrote it: a draw that samples only what it writes itself is left as it is, either way
    CHECK(hazard_samples(0x1, 0x0, 0x1, true) == 0);
    CHECK(hazard_samples(0x1, 0x0, 0x1, false) == 0);
    // a target an earlier draw wrote that this draw samples and does not write: a hazard under both rules
    CHECK(hazard_samples(0x2, 0x2, 0x1, true) == 0x2 && hazard_samples(0x2, 0x2, 0x1, false) == 0x2);
    // depth (bit 8) as a colour target
    CHECK(hazard_samples(0x100, 0x100, 0x100, true) == 0x100 && hazard_samples(0x100, 0x100, 0x100, false) == 0);
    std::printf("PASS: a draw sampling a target its pass already wrote is a hazard, even when it writes it too\n");
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    source = (ROOT / "gpu" / "vk" / "vk_draw.cpp").read_text(encoding="utf-8")
    fn = block(source, "uint16_t hazard_samples(")
    haz = block(source, "uint16_t draw_hazards(")
    if "hazard_samples(samples, ps.written, writes" not in haz:
        raise SystemExit("draw_hazards does not decide its hazard by hazard_samples")
    if "RX_VK_SELF_SAMPLE_SPLIT" not in source:
        raise SystemExit("no RX_VK_SELF_SAMPLE_SPLIT")
    with tempfile.TemporaryDirectory(prefix="pass-hazard-self-") as tmp:
        cpp, exe = Path(tmp) / "fixture.cpp", Path(tmp) / "fixture.exe"
        cpp.write_text("#include <cstdint>\n" + fn + "\n" + MAIN, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
