"""(raiders) Raiders' default RX_VK_SKIP_PROG: the draws of cffdbb02c4dfbd39, which hangs the Deck's GPU while a level
loads (docs/plans/reports/gpu-hang-level-load.md), are left out unless RX_VK_SKIP_PROG is set; Ocarina is untouched.

Compiles gpu/vk/raiders_skip.h against its cases, checks that its list is games/raiders/game.py SKIP_PROGRAMS, and checks
by text that vk_draw.cpp asks it where RX_VK_SKIP_PROG is read, after the live skips and before the explicit list. No game
and no GPU.
    python -I -B tests/test_raiders_default_skip.py --cxx c++
"""
import argparse
import ast
from pathlib import Path
import re
import subprocess
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""
#include "raiders_skip.h"
#include <cstdio>
namespace rs = mkwvk::raiders_skip;
static int bad = 0;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL:%d %s\n", __LINE__, #x); bad++; } } while (0)
int main() {
    const uint64_t hang = 0xcffdbb02c4dfbd39ull;
    CHECK(rs::default_skip(true, false, hang));                    // (Raiders, switch unset: left out)
    CHECK(!rs::default_skip(false, false, hang));                  // (RX_VK_SKIP_PROG set, =- included: drawn)
    CHECK(!rs::default_skip(true, true, hang));                    // (Ocarina: its own list)
    CHECK(!rs::default_skip(true, false, 0xcffdbb02c4dfbd38ull));  // (the whole key, not a prefix)
    CHECK(!rs::default_skip(true, false, 0x53509044401d78d2ull));  // (Ocarina's default is not Raiders')
    CHECK(!rs::default_skip(true, false, 0));
    if (!bad) std::printf("policy: all cases\n");
    return bad != 0;
}
"""


def block(text, marker):
    start = text.index(marker)
    at = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    return text[start:at]


def need(cond, message):
    if not cond:
        raise SystemExit("FAIL: " + message)


def game_skip_programs():
    tree = ast.parse((ROOT / "games/raiders/game.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "SKIP_PROGRAMS" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise SystemExit("FAIL: games/raiders/game.py has no SKIP_PROGRAMS")


def check_sources():
    header = (ROOT / "gpu/vk/raiders_skip.h").read_text(encoding="utf-8")
    listed = header[header.index("kDefaultPrograms[] = {"):]
    listed = listed[:listed.index("};")]
    keys = tuple("%016x" % int(k, 16) for k in re.findall(r"0x([0-9a-f]{16})ull", listed))
    need(keys == game_skip_programs(), "raiders_skip.h lists games/raiders/game.py SKIP_PROGRAMS: %s against %s"
         % (keys, game_skip_programs()))
    need("cffdbb02c4dfbd39" in keys, "the level-load hang's program is in the default list")

    draw = (ROOT / "gpu/vk/vk_draw.cpp").read_text(encoding="utf-8")
    need('#include "raiders_skip.h"' in draw, "vk_draw.cpp includes raiders_skip.h")
    start = draw.index("{   // (longshot, RX_VK_SKIP_PROG=<key prefix,...>")   # (after RX_VK_SKIP_FILE's skip_live, which RX_VK_DRAW_OVERHEAD_LEAN guards)
    region = draw[start:draw.index("static const std::vector<std::pair<uint64_t, uint64_t>> skip_keys", start)]
    call = "raiders_skip::default_skip(skip_env_unset, vk_game_oot.load(std::memory_order_relaxed), cp->key)"
    need(call in region, "the default is asked where RX_VK_SKIP_PROG is read, with the switch and the game flag")
    need(region.index('static const bool skip_env_unset = !getenv("RX_VK_SKIP_PROG");') < region.index(call),
         "after skip_env_unset is read")
    need(region.index(call) < region.index("return;", region.index(call)) <
         region.index("// (the list parsed once into key prefixes"), "the draw returns before the explicit list")
    # (Ocarina's own default is unchanged: tests/test_game_gates.py)
    need("default_list && cp->key == 0x53509044401d78d2ull && !at.n" in region, "Ocarina's default stays")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="c++")
    a = p.parse_args()
    check_sources()
    with tempfile.TemporaryDirectory(prefix="raiders-skip-") as tmp:
        src = Path(tmp) / "raiders_skip.cpp"
        exe = Path(tmp) / "raiders_skip"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "gpu/vk"), str(src), "-o", str(exe)],
                       check=True)
        subprocess.run([str(exe)], check=True)
    print("PASS: Raiders leaves out cffdbb02c4dfbd39 by default (RX_VK_SKIP_PROG set replaces it); Ocarina keeps its own")


if __name__ == "__main__":
    main()
