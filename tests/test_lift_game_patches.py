"""(raiders) The lift's game patches go through the per-game layer (games/<id>/patches.py, nx2/game.py patches) and Ocarina's
are exactly what Longshot's nx2/lift.py and nx2/chunks.py do (T22d): oot_wide, oot_fov, oot_shadow, oot_shadow_fit, oot_jitter
installed in that order (the three in the middle with main's build id); the lift's asks of the patches (touches,
mentioned_addresses) answered by the used game's; and chunks.edit_c's text edits (oot_patches patch_file, report,
output_size_file, check_output_size) for a game whose TEXT_EDITS is True, with supported the standalone lift of
oot_patches.LIFE_BUILD_ID. Raiders' hooks do nothing, and its C gets the page-mark groups alone. The oot_* modules are
stand-ins here (sys.modules), so the calls are what is checked, not their effect; no game files. Also: the game's identity in
hos_image.c, and games/ in the lift key.

    python -I -B tests/test_lift_game_patches.py
"""
import importlib.util
import os
import re
import struct
import sys
import tempfile
import types
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nx2"))
sys.path.insert(1, str(ROOT / "third_party" / "a64-kit" / "tools"))
import game  # noqa: E402
import oot_patches  # noqa: E402  (the real one: its LIFE_BUILD_ID)

LIFE = oot_patches.LIFE_BUILD_ID
HOOKS = ("install", "supported", "touches", "mentioned_addresses")


def fakes(calls):
    """Stand-ins for the oot_* modules: each records (name, args)"""
    def module(name, *funcs, ret=None):
        m = types.ModuleType(name)
        for f in funcs:
            def call(*a, _n=name + "." + f, _r=(ret or {}).get(f), **k):
                calls.append((_n, a, k))
                return _r(*a) if callable(_r) else _r
            setattr(m, f, call)
        return m
    out = {n: module(n, "install") for n in ("oot_wide", "oot_fov", "oot_shadow", "oot_shadow_fit", "oot_jitter")}
    fake = module("oot_patches", "patch_file", "report", "output_size_file", "check_output_size", "touches", "mentioned_addresses",
                  ret={"patch_file": lambda s, name, supported: (s, {"n": 1}, []), "output_size_file": lambda s, name: (s, [1, 0], []),
                       "touches": lambda text: True, "mentioned_addresses": lambda: {0x80001000}})
    fake.LIFE_BUILD_ID = LIFE
    fake.OUT_EDITS = [object(), object()]
    out["oot_patches"] = fake
    return out


def meta(build):
    return {"modules": [{"name": "rtld", "build_id": "00" * 20}, {"name": "main", "build_id": build}]}


class GamePatchesTests(unittest.TestCase):
    def setUp(self):
        saved = os.environ.pop("LONGSHOT_GAME", None)
        self.addCleanup(lambda: os.environ.update({"LONGSHOT_GAME": saved}) if saved else os.environ.pop("LONGSHOT_GAME", None))

    def test_the_games_modules(self):
        self.assertEqual(game.by_id("oot").LIFT_PATCHES, "games.oot.patches")
        self.assertEqual(game.by_id("raiders").LIFT_PATCHES, "games.raiders.patches")
        for gid in game.all_ids():
            p = game.patches(game.by_id(gid))
            for hook in HOOKS:
                self.assertTrue(callable(getattr(p, hook)), (gid, hook))
            self.assertIsInstance(p.TEXT_EDITS, bool)
        self.assertTrue(game.patches(game.by_id("oot")).TEXT_EDITS)
        self.assertFalse(game.patches(game.by_id("raiders")).TEXT_EDITS)
        self.assertIs(game.patches(game.by_id("oot")), game.patches(game.by_id("oot")))   # (loaded once)

    def test_no_patches_and_a_bad_name(self):
        none = game.patches(types.SimpleNamespace(LIFT_PATCHES=None))
        self.assertIsNone(none.install(object(), object(), LIFE))
        self.assertFalse(none.supported(meta(LIFE), True))
        self.assertFalse(none.touches("void f_80001000(Ctx *c) {}"))
        self.assertEqual(none.mentioned_addresses(), set())
        self.assertFalse(none.TEXT_EDITS)
        for bad in ("os.path", "games.nothere.patches", "games..x"):
            with self.assertRaises(SystemExit):
                game.patches(types.SimpleNamespace(LIFT_PATCHES=bad))

    def test_ocarina_installs_upstreams_five_in_order(self):
        calls, L, img = [], object(), object()
        with mock.patch.dict(sys.modules, fakes(calls)):
            game.patches(game.by_id("oot")).install(L, img, LIFE)
        self.assertEqual(calls, [("oot_wide.install", (L, img), {}), ("oot_fov.install", (L, img, LIFE), {}),
                                 ("oot_shadow.install", (L, img, LIFE), {}), ("oot_shadow_fit.install", (L, img, LIFE), {}),
                                 ("oot_jitter.install", (L, img), {})])

    def test_ocarina_gate_is_upstreams(self):
        p = game.patches(game.by_id("oot"))
        for build, standalone, want in ((LIFE, True, True), (LIFE, False, False), ("ab" * 20, True, False),
                                        ("", True, False)):
            self.assertIs(p.supported(meta(build), standalone), want, (build, standalone))
        self.assertFalse(p.supported({"modules": [{"name": "sdk", "build_id": LIFE}]}, True))
        self.assertEqual(LIFE, game.pinned(game.by_id("oot")))   # (the pin and the patches' build agree)

    def test_ocarina_asks_are_upstreams(self):
        p, calls = game.patches(game.by_id("oot")), []
        with mock.patch.dict(sys.modules, fakes(calls)):
            self.assertTrue(p.touches("text"))
            self.assertEqual(p.mentioned_addresses(), {0x80001000})
        self.assertEqual(calls, [("oot_patches.touches", ("text",), {}), ("oot_patches.mentioned_addresses", (), {})])

    def test_raiders_runs_nothing(self):
        p, calls = game.patches(game.by_id("raiders")), []
        with mock.patch.dict(sys.modules, fakes(calls)):
            p.install(object(), object(), LIFE)
            self.assertFalse(p.supported(meta(LIFE), True))
            self.assertFalse(p.touches("void f_80001000(Ctx *c) {}"))
            self.assertEqual(p.mentioned_addresses(), set())
        self.assertEqual(calls, [])

    def test_the_lift_asks_the_used_game(self):
        # (nx2/game.py use: LONGSHOT_GAME set, so the lift's worker processes see it too; its touches and mentioned_addresses
        # are the used game's, upstream's game's before any)
        calls = []
        with mock.patch.dict(sys.modules, fakes(calls)):
            self.assertTrue(game.touches("text"))   # (none used yet: upstream's game)
            self.assertIs(game.use(game.by_id("raiders")), game.patches(game.by_id("raiders")))
            self.assertEqual(os.environ.get("LONGSHOT_GAME"), "raiders")
            self.assertFalse(game.touches("text"))
            self.assertEqual(game.mentioned_addresses(), set())
            game.use(game.by_id("oot"))
            self.assertEqual(game.mentioned_addresses(), {0x80001000})
        self.assertEqual([c[0] for c in calls], ["oot_patches.touches", "oot_patches.mentioned_addresses"])

    def test_chunks_edit_c(self):
        import chunks
        for patches, text in ((None, True), (game.patches(game.by_id("oot")), True), (game.patches(game.by_id("raiders")), False)):
            with tempfile.TemporaryDirectory() as d:
                for n in ("code_0000.c", "code_0001.c"):
                    with open(os.path.join(d, n), "w") as f:
                        f.write("void f_80001000(Ctx *c) {}\n")
                calls = []
                with mock.patch.dict(sys.modules, fakes(calls)), mock.patch("a64_lift.mark_groups", side_effect=lambda s, st: s) as marks:
                    chunks.edit_c(d, Counter(), True, False, jobs=1, patches=patches)
                names = [c[0] for c in calls]
                if text:
                    self.assertEqual(names, ["oot_patches.patch_file"] * 2 + ["oot_patches.report"] +
                                     ["oot_patches.output_size_file"] * 2 + ["oot_patches.check_output_size"], patches)
                    self.assertEqual(calls[-1], ("oot_patches.check_output_size", ([2, 0],), {"required": False}))
                else:
                    self.assertEqual(names, [], patches)
                self.assertEqual(marks.call_count, 2)   # (the groups for every game: not a game's patch)

    def test_lift_reaches_them_through_the_game(self):
        src = (ROOT / "nx2" / "lift.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"^\s*(import|from)\s+oot_(?!patches\b)", src, re.M))   # (Longshot's top import stays, unused)
        self.assertIsNone(re.search(r"oot_patches\.", src))
        self.assertIn("fastfp.set_patched(_game.mentioned_addresses)", src)
        self.assertIn("local_regs.install(_game.touches)", src)
        self.assertIn("cfg = _game.select(a.exefs)", src)
        self.assertIn("patches = _game.use(cfg)", src)
        self.assertIn("local_regs.keep_mentioned(L, patches.mentioned_addresses())", src)
        self.assertIn('patches.install(L, img, next((m["build_id"] for m in meta["modules"] if m["name"] == "main"), ""))', src)
        self.assertIn("chunks.edit_c(gen, L.stats, patches.supported(meta, a.standalone), whole=not a.max_func, took=took, "
                      "patches=patches)", src)
        self.assertLess(src.index("patches = _game.use(cfg)"), src.index("patches.install(L, img"))
        self.assertLess(src.index("patches.install(L, img"), src.index("discover.discover("))
        chunks_src = (ROOT / "nx2" / "chunks.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"^(import|from)\s+oot_", chunks_src, re.M))   # (only inside a function, for TEXT_EDITS)
        self.assertIn('text = bool(getattr(patches, "TEXT_EDITS", False))', chunks_src)

    def test_hos_image_has_the_games_identity(self):
        import standalone
        npdm = bytearray(0x400)
        npdm[:4] = b"META"
        struct.pack_into("<IIII", npdm, 0x70, 0x100, 0x40, 0x200, 0x100)
        npdm[0x100:0x104] = b"ACI0"
        struct.pack_into("<Q", npdm, 0x110, game.by_id("raiders").PROGRAM_ID)
        img_meta = {"exports": {}, "modules": [], "base": 0x80000000, "end": 0x90000000}
        with tempfile.TemporaryDirectory() as d:
            exefs, gen = os.path.join(d, "exefs"), os.path.join(d, "gen")
            os.makedirs(exefs)
            os.makedirs(gen)
            with open(os.path.join(exefs, "main.npdm"), "wb") as f:
                f.write(npdm)
            for cfg, ids in ((game.by_id("raiders"), ('"raiders"', '"Raiders Recomp"', '"raiders-recomp"')),
                             (None, ('"raiders"', '"Raiders Recomp"', '"raiders-recomp"')),   # (by main.npdm)
                             (game.by_id("oot"), ('"oot"', '"Longshot"', '"longshot"'))):
                env = {k: v for k, v in os.environ.items() if k != "LONGSHOT_GAME"}
                with mock.patch.dict(os.environ, env, clear=True):
                    standalone.write_image_c(gen, object(), img_meta, exefs, game=cfg)
                with open(os.path.join(gen, "hos_image.c")) as f:
                    text = f.read()
                for name, value in zip(("hos_game_id", "hos_game_cfg_title", "hos_game_data_dir"), ids):
                    self.assertRegex(text, r"(?m)^const char %s\[\] = %s;" % (name, re.escape(value)))
                self.assertLess(text.index("hos_main_build_id"), text.index("hos_game_id"))
        self.assertEqual(standalone.c_string('a"b\\c'), '"a\\042b\\134c"')

    def test_a_change_under_games_lifts_again(self):
        spec = importlib.util.spec_from_file_location("make_game_under_test", ROOT / "nx2" / "make_game.py")
        make_game = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(make_game)
        with tempfile.TemporaryDirectory() as d:
            exefs, work = os.path.join(d, "exefs"), os.path.join(d, "work")
            os.makedirs(exefs)
            os.makedirs(os.path.join(work, "image"))
            with open(os.path.join(exefs, "main"), "wb") as f:
                f.write(b"NSO0")
            env = {k: v for k, v in os.environ.items() if not k.startswith(("A64_", "OOT_", "RX_"))}
            with mock.patch.dict(os.environ, env, clear=True):
                key = make_game.lift_key(exefs, work, {})
                real_open = open
                changed = str(ROOT / "games" / "raiders" / "patches.py")

                def edited(path, *a, **k):
                    if os.path.abspath(path) == changed:
                        import io
                        return io.BytesIO(b"PATCHED = 1\n")   # (code: the key hashes a module's code, not its comments)
                    return real_open(path, *a, **k)
                with mock.patch("builtins.open", edited):
                    self.assertNotEqual(make_game.lift_key(exefs, work, {}), key)
                self.assertEqual(make_game.lift_key(exefs, work, {}), key)


if __name__ == "__main__":
    unittest.main()
