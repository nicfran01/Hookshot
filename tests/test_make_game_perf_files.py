"""(raiders, T22, T22d) Game-free: nx2/make_game.py takes the performance files (the link order, the play profile) by the game's
own names, games/<id>/game.py PERF_FILES. Raiders' profile is raiders_pieces.prof; Ocarina keeps longshot_pieces.prof. The main
build no longer names Ocarina's profile itself, so a Raiders build never picks up a profile made from another game.
(T22d) Nor the play profiles Longshot commits (assets/profiles/: the hot list and the renderer's profile, both from Ocarina's
play): games/<id>/game.py SHIPPED_PROFILES False leaves them out (hot_list_for, vk_profile_for), while a list of the checkout's
own work/ is still staged for any game.

Run with: python -I tests/test_make_game_perf_files.py
"""
import importlib.util
import lzma
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nx2" / "make_game.py"
spec = importlib.util.spec_from_file_location("make_game_perf_under_test", SOURCE)
make_game = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_game)


class PerfFiles(unittest.TestCase):
    def test_each_game_names_its_own(self):
        raiders = make_game._game.by_id("raiders")
        oot = make_game._game.by_id("oot")
        self.assertEqual(make_game.perf_files(raiders), (("hot_order.txt", "raiders_pieces.prof", "longshot_vk.profdata"), "raiders_pieces.prof"))
        names, prof = make_game.perf_files(oot)
        self.assertEqual(prof, "longshot_pieces.prof")
        self.assertIn("longshot.res", names)
        self.assertFalse(make_game.shipped_profiles(raiders))
        self.assertTrue(make_game.shipped_profiles(oot))

    def test_a_game_without_them(self):
        class Bare:
            pass
        self.assertEqual(make_game.perf_files(Bare()), ((), None))
        self.assertTrue(make_game.shipped_profiles(Bare()))   # (upstream's default)

    def test_main_uses_the_lookup(self):
        text = SOURCE.read_text(encoding="utf-8")
        main = text[text.index("\ndef main(a=None):"):]
        self.assertNotIn('"longshot_pieces.prof"', main)
        self.assertIn("perf, profile = perf_files(cfg)", main)
        self.assertLess(main.index("cfg = select_game(exefs)"), main.index("perf, profile = perf_files(cfg)"))
        self.assertIn('env["RX_PGO"] = os.path.join(work, profile)', main)
        self.assertLess(main.index("perf, profile = perf_files"), main.index('env["RX_PGO"]'))
        self.assertIn("hot_list_for(work, os.environ, shipped=shipped_profiles(cfg))", main)
        self.assertIn("vk_profile_for(work, os.environ, shipped=shipped_profiles(cfg))", main)

    def test_the_committed_profiles_are_left_out_when_not_shipped(self):
        with tempfile.TemporaryDirectory() as d:
            root, work = Path(d) / "root", Path(d) / "work"
            (root / "assets" / "profiles").mkdir(parents=True)
            work.mkdir()
            (root / make_game.HOT_LIST_SHIPPED).write_text("f_80001000\n")
            with lzma.open(root / make_game.VK_PROFILE_SHIPPED, "wb") as f:
                f.write(b"profile")
            env = {}
            self.assertIsNone(make_game.hot_list_for(str(work), env, root=str(root), shipped=False))
            self.assertFalse((work / make_game.HOT_LIST).exists())
            self.assertEqual(make_game.hot_list_for(str(work), env, root=str(root), shipped=True), str(work / make_game.HOT_LIST))
            self.assertEqual((work / make_game.HOT_LIST).read_text(), "f_80001000\n")
            # (a list from an earlier build with the committed one is removed when the game does not take it)
            self.assertIsNone(make_game.hot_list_for(str(work), env, root=str(root), shipped=False))
            self.assertFalse((work / make_game.HOT_LIST).exists())
            # (the checkout's own list is staged for any game)
            (root / "work").mkdir()
            (root / "work" / make_game.HOT_LIST).write_text("f_80002000\n")
            self.assertEqual(make_game.hot_list_for(str(work), env, root=str(root), shipped=False), str(work / make_game.HOT_LIST))
            self.assertEqual((work / make_game.HOT_LIST).read_text(), "f_80002000\n")
            yes = lambda p: True   # noqa: E731
            self.assertIsNone(make_game.vk_profile_for(str(work), env, readable=yes, root=str(root), shipped=False))
            self.assertEqual(make_game.vk_profile_for(str(work), env, readable=yes, root=str(root), shipped=True),
                             os.path.join(str(work), make_game.VK_PROFILE_UNPACKED))


if __name__ == "__main__":
    unittest.main()
