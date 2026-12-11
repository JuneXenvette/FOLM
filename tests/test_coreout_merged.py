"""CoreOut 1.1+: Home (was Home Sweet Home) and Professions are built into CoreOut (tools/make_coreout.py).

Run from the project folder:  .venv/bin/python -m unittest tests.test_coreout_merged
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import make_coreout as co  # noqa: E402


class Merged(unittest.TestCase):
    def build(self, *extra):
        out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out, True)
        old = sys.argv
        sys.argv = ["x", *extra, out]
        try:
            co.main()
        finally:
            sys.argv = old
        return out

    def test_one_menu_with_every_page_and_handler(self):
        out = self.build()
        # CoreOut's own menu, plus the Cheat Terminal's own entry (merged 2026-12-11, stage A3)
        self.assertEqual(sorted(os.listdir(os.path.join(out, "MCM"))), ["CoreOut.json", "FOLMCheat.json"])
        menu = json.load(open(os.path.join(out, "MCM", "CoreOut.json")))
        titles = [s["listTitle"] for s in menu["submenus"].values()]
        for title, _, _ in co.MERGED:
            self.assertIn(title, titles)
        cheat = json.load(open(os.path.join(out, "MCM", "FOLMCheat.json")))
        self.assertEqual(cheat["displayName"], "CoreOut Cheat Terminal")
        udf = os.path.join(out, "NVSE", "user_defined_functions")
        for m in (menu, cheat):
            for s in m["submenus"].values():
                for o in s["options"].values():
                    if "call" in o:
                        self.assertTrue(os.path.exists(os.path.join(udf, *o["call"]["value"].split("\\"))), o["call"])
        self.assertTrue(os.path.exists(os.path.join(out, "NVSE", "plugins", "Scripts", co.cheat.SCRIPT)))

    def test_scripts_keep_their_own_folders_and_hooks(self):
        out = self.build()
        scripts = os.path.join(out, "NVSE", "plugins", "Scripts")
        for name in (co.hsh.SCRIPT, co.prof.SCRIPT, co.prof.LOAD, "gr_coreout.txt", "ln_coreout.txt"):
            self.assertTrue(os.path.exists(os.path.join(scripts, name)), name)
        udf = os.path.join(out, "NVSE", "user_defined_functions")
        self.assertTrue(os.path.exists(os.path.join(udf, "HSH", "Home.gek")))
        self.assertTrue(os.path.exists(os.path.join(udf, "PROF", "Standing.gek")))
        readme = open(os.path.join(out, "CoreOut README.txt")).read()
        self.assertIn("Home (was Home Sweet Home)", readme)
        self.assertIn("Professions", readme)

    def test_home_buttons_keep_their_numbers(self):
        # HSH\Home.gek reads the button by its place on the page: 5 = make this place home, 6 = forget it.
        home = dict(co.merged_pages())["Home"]
        self.assertEqual(home[4]["title"], "Make this place my home")
        self.assertEqual(home[5]["title"], "Forget my home")


if __name__ == "__main__":
    unittest.main()
