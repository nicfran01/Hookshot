"""(raiders, T22) Game-free: nx2/make_game.py takes the performance files (the hot list, the link order, the play profile) by the
game's own names, games/<id>/game.py PERF_FILES. Raiders' profile is raiders_pieces.prof; Ocarina keeps hookshot_pieces.prof.
The main build no longer names Ocarina's profile itself, so a Raiders build never picks up a profile made from another game.

Run with: python -I tests/test_make_game_perf_files.py
"""
import importlib.util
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
        self.assertEqual(make_game.perf_files(raiders), (("hot_funcs.txt", "hot_order.txt", "raiders_pieces.prof"), "raiders_pieces.prof"))
        names, prof = make_game.perf_files(oot)
        self.assertEqual(prof, "hookshot_pieces.prof")
        self.assertIn("hookshot.res", names)

    def test_a_game_without_them(self):
        class Bare:
            pass
        self.assertEqual(make_game.perf_files(Bare()), ((), None))

    def test_main_uses_the_lookup(self):
        text = SOURCE.read_text(encoding="utf-8")
        main = text[text.index("\ndef main(a=None):"):]
        self.assertNotIn('"hookshot_pieces.prof"', main)
        self.assertIn("perf, profile = perf_files(select_game(exefs))", main)
        self.assertIn('env["RX_PGO"] = os.path.join(work, profile)', main)
        self.assertLess(main.index("perf, profile = perf_files"), main.index('env["RX_PGO"]'))


if __name__ == "__main__":
    unittest.main()
