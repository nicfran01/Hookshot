"""(raiders) Ocarina of Time's own code runs only when the game is Ocarina (host/hos_game.h hos_game_is, from gen/hos_image.c).

Read from the sources, as upstream's tests read them:
- every hos_oot_* function host/ defines (found, not listed: an upstream merge that adds one without the guard fails here),
  and the Discord status, return at their first statement unless hos_game_is("oot"); a definition whose whole body is
  (void) casts (oot_menu.c's builds without the menus' mouse) does nothing to guard;
- the host tells the renderer the game before the renderer's start (host/rx_backend.c load_vulkan, HOS_OPT_GAME_OOT), and the
  renderer keeps it (vk_menu.cpp menu_option_set, gpu/vk/vk_game.h);
- the renderer's Ocarina parts ask it: the Debug tab's tools and their switch (cheats_on, row_shown), the default program skip
  (vk_draw.cpp), with RX_VK_SKIP_PROG set still winning; and (T22d, Longshot's) the late-readback default (vk_replay.cpp), the
  Simulated turf page's guest reads and edits (menu/sim_turf.cpp) and the performance statistics (perf_report.cpp). The
  visual workaround (vk_shader.cpp oot_visual) is gone upstream: its switch is a GONE row;
- (T22d) Longshot's Ocarina code that generic host code reaches returns for another game: the HUD's layout each present
  (hos_wide_ui_tick), the Skip title row's presses (hos_oot_autoload_input), Sprint's input filter (hos_sprint_input), the
  crash window (hos_crash_watch_start), and the return-address checks in the SDK's waits and clock (nn_os_sync.c,
  hos_thread.c);
- hos.h's HOS_GAME_TITLE is the game's title, and a test's own definition of it still comes first;
- MKWVK_API_VERSION is Longshot's: HOS_OPT_GAME_OOT is an option id, not a field.
No game files.

    python -I -B tests/test_game_gates.py
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = re.compile(r'^\s*if \(!hos_game_is\("oot"\)\) return( 0)?;')
# (the files whose every hos_oot_* definition is guarded: upstream's two (T07) and the one Longshot's generic input code calls
# into (T22d). Longshot's other oot_*.c files hold hooks that only Ocarina's patched C calls (nx2/oot_patches.py, which games/
# raiders/patches.py never installs): they stay as upstream wrote them)
GATED = {"host/hos_main.c", "host/oot_menu.c", "host/oot_autoload.c"}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


def body(text, head):
    """The function from its head to its closing brace at column 0"""
    start = text.index(head)
    end = text.index("\n}\n", start)
    return text[start:end + 2]


def first_statement(text, start):
    """The first line of the body after the definition at start that is not a preprocessor line or blank"""
    lines = text[start:].split("\n")[1:]
    for line in lines:
        if line.strip() and not line.lstrip().startswith("#"):
            return line
    return ""


class HostGateTests(unittest.TestCase):
    def test_every_ocarina_entry_point_returns_for_another_game(self):
        found = []
        for path in sorted((ROOT / "host").rglob("*.c")):
            text = path.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r"^(?:int|void|float|uint64_t|int64_t|const char \*)\s+(hos_oot_\w+)\([^;{]*\)\s*\{(.*)$", text,
                                 re.M):
                name, rest = m.group(1), re.sub(r"/\*.*?\*/|//.*$", "", m.group(2))   # (a comment after the brace is no body)
                rel = path.relative_to(ROOT).as_posix()
                if rel not in GATED:   # ((T22d) Longshot's oot_*.c: reached from Ocarina's patched C alone; see GATED)
                    continue
                if rest.strip():   # (a one-line definition)
                    inner = rest.strip().rstrip("}").strip()
                    self.assertRegex(inner, r"^(\(void\)\w+(, \(void\)\w+)*;)?$",
                                     "%s %s: a one-line body that does something, without the guard" % (rel, name))
                    continue
                found.append((rel, name))
                self.assertRegex(first_statement(text, m.start()), GUARD,
                                 "%s %s: its first statement is not the Ocarina guard" % (rel, name))
        names = {n for _, n in found}
        for want in ("hos_oot_hearts_enabled", "hos_oot_is_player", "hos_oot_flight_shortcut_ready", "hos_oot_flight_rotation",
                     "hos_oot_flight_pose", "hos_oot_lift_player", "hos_oot_free_view", "hos_oot_menu_focus",
                     "hos_oot_menu_tick", "hos_oot_opening", "hos_oot_stats", "hos_oot_teleport_ask", "hos_oot_autoload_input",
                     "hos_oot_menu_sprint_active"):
            self.assertIn(want, names)
        self.assertEqual(len(found), 29, found)   # (hos_main.c 20, oot_menu.c 5 (both builds' menus), oot_autoload.c 4)

    def test_longshots_ocarina_code_that_generic_code_reaches(self):
        # ((T22d) each called from host code that runs for any game, not only from Ocarina's patched C)
        for rel, head, guard in (
                ("host/hos_wide_ui.c", "void hos_wide_ui_tick(void) {", 'if (!hos_game_is("oot")) return;'),
                ("host/oot_sprint.c", "uint64_t hos_sprint_input(", 'if (!hos_game_is("oot")) return buttons;'),
                ("host/hos_crash_dialog.c", "void hos_crash_watch_start(int argc, char **argv) {", None)):
            text = read(rel)
            fn = body(text, head)
            if guard:
                self.assertTrue(first_statement(text, text.index(head)).strip().startswith(guard), (rel, head))
            else:
                self.assertLess(fn.index('if (!hos_game_is("oot")) {'), fn.index("hos_crash_watch_wanted("))
        sync = read("host/nn_os_sync.c")
        self.assertIn("const int observe_idle = oot && c->x[30] == 0x834a3084 && nvn_detached_observe_present_wait(c);", sync)
        self.assertIn("if (oot && c->x[30] == 0x81207a6c) nvn_detached_pre_acquire(c);", sync)
        self.assertEqual(sync.count('if (oot < 0) oot = hos_game_is("oot");'), 2)
        tick = read("host/hos_thread.c")
        self.assertIn("if (oot && c->x[30] == 0x8348c770) hos_gfx_module = c->x[19];", tick)

    def test_discord_status(self):
        text = read("host/discord_rpc.c")
        self.assertRegex(first_statement(text, text.index("void hos_discord_start(void) {")), GUARD)

    def test_the_helpers(self):
        h = read("host/hos_game.h")
        for decl in ("extern const char hos_game_id[];", "extern const char hos_game_cfg_title[];",
                     "extern const char hos_game_data_dir[];", "int hos_game_is(const char *id);",
                     "const char *hos_game_window_title(void);"):
            self.assertIn(decl, h)
        main = read("host/hos_main.c")
        self.assertIn('int hos_game_is(const char *id) { return id && !strcmp(hos_game_id, id); }', main)
        self.assertIn('const char *hos_game_window_title(void) { return hos_game_cfg_title[0] ? hos_game_cfg_title : "Longshot"; }',
                      main)
        hos = read("host/hos.h")
        self.assertIn('#include "hos_game.h"', hos)
        self.assertRegex(hos, r"#ifndef HOS_GAME_TITLE\b[^\n]*\n#define HOS_GAME_TITLE hos_game_window_title\(\)\n#endif")
        # (the two windows take the title through the macro, and the display test defines its own)
        self.assertIn("HOS_GAME_TITLE", read("host/display.c"))
        self.assertIn("HOS_GAME_TITLE", read("host/posix/display_sdl.c"))
        self.assertIn('#define HOS_GAME_TITLE "authored window"', read("tests/display_startup_failure_test.cpp"))

    def test_the_lift_writes_the_identity(self):
        self.assertIn("hos_game_id[]", read("nx2/standalone.py"))


class RendererGateTests(unittest.TestCase):
    def test_the_host_says_before_the_start(self):
        rx = read("host/rx_backend.c")
        load = body(rx, "static const MkwVkRenderer *load_vulkan(")
        say = load.index('r->option_set(HOS_OPT_GAME_OOT, hos_game_is("oot"))')
        self.assertLess(load.index("r->version != MKWVK_API_VERSION"), say)
        self.assertLess(say, load.rindex("return r;"))
        self.assertLess(rx.index("load_vulkan(dll)"), rx.index("r->start(hwnd)"))   # (said in load, started after)

    def test_the_renderer_keeps_it(self):
        api = read("gpu/vk/vk_api.h")
        self.assertIn("enum { HOS_OPT_GAME_OOT = 4089 };", api)
        run = __import__("subprocess").run
        # (raiders) Longshot's version at the last merge from it (the merge base), not at longshot/main: a later fetch moves
        # longshot/main past what was merged (c3c6161d: the Rust builder, version 109; BLOCKER-T22c-2026-12-15-longshot-rust.md)
        base = run(["git", "-C", str(ROOT), "merge-base", "HEAD", "longshot/main"], capture_output=True, text=True).stdout.strip()
        upstream = run(["git", "-C", str(ROOT), "show", base + ":gpu/vk/vk_api.h"],
                       capture_output=True, text=True).stdout if base else ""
        want = re.search(r"#define MKWVK_API_VERSION (\d+)", upstream or api).group(1)
        self.assertRegex(api, r"#define MKWVK_API_VERSION %s\b" % want)   # (an option id, no new field: Longshot's version)
        game = read("gpu/vk/vk_game.h")
        self.assertIn("inline std::atomic<bool> vk_game_oot{true};", game)
        menu = read("gpu/vk/vk_menu.cpp")
        setter = body(menu, "void menu_option_set(int id, int value) {")
        self.assertIn("if (id == HOS_OPT_GAME_OOT) {", setter)
        self.assertLess(setter.index("HOS_OPT_GAME_OOT"), setter.index("save()"))   # (before anything saved)
        # (no id clash with the ids the setter already takes: 7, the cheats' and the inventory's)
        items = read("gpu/vk/oot_cheat_items.h")
        self.assertIn("#define OOT_CHEAT_ITEM_BASE 4096", items)
        self.assertIn("#define OOT_CHEAT_AGE_ID 4090", items)

    def test_the_debug_tools_are_ocarinas(self):
        menu = read("gpu/vk/vk_menu.cpp")
        self.assertIn('#include "vk_game.h"', menu)
        self.assertRegex(menu, r"bool cheats_on\(\) \{ return vk_game_oot\.load\(std::memory_order_relaxed\) && "
                               r"\(cheats_env \|\| opts\.debug_tools\); \}")
        shown = body(menu, "bool row_shown(int i) {")
        self.assertIn("((rows[i].cheat < 0 && v != &opts.damage_taken) || cheats_on())", shown)
        self.assertIn("((v != &opts.debug_tools && v != &opts.transition_autosave) || vk_game_oot.load(std::memory_order_relaxed))",
                      shown)

    def test_the_visual_workaround_is_gone(self):
        # ((T22d) Longshot removed it: nothing is left to gate)
        self.assertNotIn("oot_visual(", read("gpu/vk/vk_shader.cpp"))
        self.assertIn('GONE(RX_VK_OOT_VISUAL, ', read("gpu/vk/switches.def"))

    def test_longshots_renderer_parts_are_ocarinas(self):
        # ((T22d) the late readbacks rest on how Ocarina reads its results; the Simulated turf page reads and edits Ocarina's
        # guest resources; the statistics post to Longshot's server)
        replay = read("gpu/vk/vk_replay.cpp")
        self.assertIn('#include "vk_game.h"', replay)
        late = body(replay, "bool readback_late_wanted(uint64_t size, bool newest) {")
        self.assertIn("if ((!e || !*e) && vk_game_oot.load(std::memory_order_relaxed)) {", late)
        self.assertLess(late.index("vk_game_oot"), late.index("default_sizes()"))
        turf = read("gpu/vk/menu/sim_turf.cpp")
        tick = turf[turf.index("void sim_turf_settings_tick(int64_t now) {"):]
        self.assertTrue(tick.split("\n")[1].strip().startswith("if (!vk_game_oot.load(std::memory_order_relaxed)) return;"))
        perf = read("gpu/vk/perf_report.cpp")
        init = body(perf, "bool perf_report_init() {")
        self.assertTrue(init.split("\n")[1].strip().startswith("if (!vk_game_oot.load(std::memory_order_relaxed)) return false;"))

    def test_the_default_skip_is_ocarinas(self):
        draw = read("gpu/vk/vk_draw.cpp")
        self.assertIn('#include "vk_game.h"', draw)
        self.assertIn('static const bool skip_env_unset = !getenv("RX_VK_SKIP_PROG");', draw)
        self.assertIn("const bool default_list = skip_env_unset && vk_game_oot.load(std::memory_order_relaxed);", draw)
        self.assertRegex(draw, r"default_list && cp->key == 0x53509044401d78d2ull && !at\.n")
        # (the explicit list is read whatever the game)
        self.assertIn('const char* list = getenv("RX_VK_SKIP_PROG") && strcmp(getenv("RX_VK_SKIP_PROG"), "-") ? '
                      'getenv("RX_VK_SKIP_PROG") : "";', draw)


if __name__ == "__main__":
    unittest.main()
