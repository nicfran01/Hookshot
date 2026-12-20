"""The Ampere -> Maxwell lowering takes IMAD with a negated constant-buffer addend (native op 0x624, bit 63).

One of Raiders' compute programs was refused as "native multiply wide addend mode" at IMAD Rd, RZ, RZ, -c[bank][offset]
(the zero product plus the negated constant: Rd = -c), so the program was never made and its dispatch (an 8x10x1 grid)
was left out in every frame of some levels. For a constant-buffer operand bits 62 and 63 are its absolute value and
negation, as the lowering's operand decoder reads them; an integer multiply has no absolute value, so bit 62 is still
refused. The constant goes to R252 (as every third operand), R252 = RZ - R252 (Maxwell IADD, bit 48 negates B), then the
low-word multiply as for an addend that is not negated.
python -I -B tests/test_lower_imad_negated_constant.py [--cxx clang++]
"""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "g++"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r'''#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include "shader_recompiler/frontend/ampere/lower_to_maxwell.h"
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); std::exit(1); } } while (0)
using Shader::Ampere::Instruction;
static Instruction insn(uint32_t a, uint32_t b, uint32_t c, uint32_t d) { Instruction i{}; i.words[0] = a; i.words[1] = b; i.words[2] = c; i.words[3] = d; return i; }
static const Instruction exit_insn = insn(0x0000794d, 0, 0x03800000, 0x000fea00);   // EXIT
static Shader::Ampere::LoweredProgram lower(Instruction i) { return Shader::Ampere::LowerToMaxwell(std::vector<Instruction>{i, exit_insn}); }
static constexpr uint64_t PT = 7ULL << 16;
// the constant c[bank][offset] into R252 (Maxwell MOV c[][], the third operand's scratch register)
static uint64_t ldc(uint32_t bank, uint32_t offset) {
    return 0x4c98000000000000ULL | PT | 252 | (15ULL << 39) | (uint64_t{offset / 4} << 20) | (uint64_t{bank} << 34);
}
// R252 = RZ + -R252 (Maxwell IADD with B negated)
static constexpr uint64_t NEG = 0x5c10000000000000ULL | PT | 252 | (255ULL << 8) | (252ULL << 20) | (1ULL << 48);
// the multiply's last instruction: Rd = (high << 16) + low (Maxwell SHL-add form, 0x5c18 with 16 at bit 39)
static uint64_t last(uint32_t d) { return 0x5c18000000000000ULL | PT | d | (251ULL << 8) | (250ULL << 20) | (16ULL << 39); }
int main() {
    {   // IMAD R16, RZ, RZ, -c[0x3][0x8] (Raiders' compute program 048439bbb2371e35 at +0x90): R16 = -c
        const auto r = lower(insn(0xff107624, 0x80c00200, 0x078e02ff, 0x000fe400));
        CHECK(r);
        CHECK(r.instructions.size() >= 3);
        CHECK(r.instructions[0] == ldc(3, 8));
        CHECK(r.instructions[1] == NEG);
        bool wrote = false;
        for (uint64_t w : r.instructions) wrote |= w == last(16);
        CHECK(wrote);
    }
    {   // the same with the addend not negated lowers as before: no negation
        const auto r = lower(insn(0xff107624, 0x00c00200, 0x078e02ff, 0x000fe400));
        CHECK(r);
        CHECK(r.instructions[0] == ldc(3, 8));
        CHECK(r.instructions[1] != NEG);
    }
    {   // a register product (R4 * R5) and a negated constant, another destination (R7)
        const auto r = lower(insn(0x04077624, 0x80c00200, 0x078e0205, 0x000fe400));
        CHECK(r);
        CHECK(r.instructions[0] == ldc(3, 8) && r.instructions[1] == NEG);
        bool wrote = false;
        for (uint64_t w : r.instructions) wrote |= w == last(7);
        CHECK(wrote);
    }
    // bit 62 (an absolute value, which an integer multiply does not have) is still refused
    CHECK(!lower(insn(0xff107624, 0x40c00200, 0x078e02ff, 0x000fe400)));
    CHECK(!lower(insn(0xff107624, 0xc0c00200, 0x078e02ff, 0x000fe400)));
    std::printf("PASS: IMAD with a negated constant-buffer addend lowers to MOV c + IADD -R252 + the multiply\n");
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default=shutil.which("clang++") and "clang++" or "g++")
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="lower-imad-neg-") as tmp:
        cpp = Path(tmp) / "fixture.cpp"
        exe = Path(tmp) / "fixture"
        cpp.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", "-Wno-everything" if "clang" in a.cxx else "-w",
                        "-I" + str(ROOT / "gpu" / "vk" / "eden"), "-I" + str(ROOT / "gpu" / "vk" / "compat"),
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
