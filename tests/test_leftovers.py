"""Leftovers and stalls: install unpack folders, a save the game writes faster than FOLM looks, and
xEdit's developer message stalling an automatic clean.

Run from the project folder:  .venv/bin/python -m unittest tests.test_leftovers
"""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import datetime  # noqa: E402

from folm_core import lowmemsave, tools  # noqa: E402
from folm_core.manager import UNPACK, Manager  # noqa: E402


class Leftovers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="folm-left-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_old_unpack_folders_go_new_ones_stay(self):
        """A stopped install leaves its unpack folder; the next FOLM start removes it once it's a day old.
        A fresh one may be another FOLM's install in progress, and other folders are never touched."""
        with mock.patch.dict(os.environ, {"FOLM_HOME": self.tmp}):
            ed = os.path.join(self.tmp, "courier")
            old_ago = time.time() - 2 * 86400
            for f in (UNPACK + "abc", "tmpk3_x9qzr", UNPACK + "fresh", "tmpnotmine1x", "Mods"):
                os.makedirs(os.path.join(ed, f))
            for f in (UNPACK + "abc", "tmpk3_x9qzr", "tmpnotmine1x", "Mods"):
                os.utime(os.path.join(ed, f), (old_ago, old_ago))
            Manager("courier")
            self.assertEqual(sorted(os.listdir(ed)), sorted([UNPACK + "fresh", "tmpnotmine1x", "Mods"]))

    def test_a_save_written_before_the_watch_starts_still_counts(self):
        """The game can answer the request before FOLM's watcher thread first looks at the saves folder."""
        data, saves = os.path.join(self.tmp, "Data"), os.path.join(self.tmp, "Saves")
        os.makedirs(data)
        os.makedirs(saves)
        go = threading.Event()

        class Slow(lowmemsave.Saver):
            def _run(self):
                go.wait(5)
                super()._run()

        done = threading.Event()
        sv = Slow(data, saves, on_done=lambda s: done.set(), give_up=5, quiet=0.2)
        sv.start()
        for ext in (".fos", ".nvse"):
            with open(os.path.join(saves, lowmemsave.NAME + ext), "wb") as fh:
                fh.write(b"save")
        go.set()
        self.assertTrue(done.wait(30))
        self.assertTrue(sv.result and sv.result.startswith(lowmemsave.NAME + "_"), sv.problem)

    def test_xedit_developer_message_marked_shown_for_auto_clean(self):
        """xEdit's "message from the developer" waits for a click and stalls a Quick Auto Clean. Marking it
        shown today (in the settings file beside plugins.txt, whatever its case) keeps every other setting."""
        self.assertEqual(tools.xedit_version_number("4.1.5f"), 4010506)
        self.assertEqual(tools.xedit_version_number("4.1.5"), 4010500)
        self.assertIsNone(tools.xedit_version_number("beta 128"))
        folder = os.path.join(self.tmp, "FalloutNV")
        os.makedirs(folder)
        open(os.path.join(folder, "plugins.txt"), "w").close()
        with open(os.path.join(folder, "Plugins.fnvviewsettings"), "w", newline="\r\n") as fh:
            fh.write("[FNV LOD Options]\nObjectsLOD=1\n\n[DeveloperMessage]\nLastShownOn=46000\nVersion=4010505\n")
        path = tools.skip_developer_message(os.path.join(folder, "plugins.txt"), "courier", "4.1.5f",
                                            today=datetime.date(2026, 12, 8))
        self.assertEqual(os.path.basename(path), "Plugins.fnvviewsettings")
        text = open(path, newline="").read()
        self.assertIn("ObjectsLOD=1\r\n", text)
        self.assertIn("[DeveloperMessage]\r\nLastShownOn=46364\r\nVersion=4010506\r\n", text)
        self.assertEqual(os.listdir(folder).count("Plugins.fnvviewsettings"), 1)
        fo3 = os.path.join(self.tmp, "Fallout3")
        os.makedirs(fo3)
        made = tools.skip_developer_message(os.path.join(fo3, "plugins.txt"), "wanderer", "4.1.5f")
        self.assertEqual(os.path.basename(made), "plugins.fo3viewsettings")


if __name__ == "__main__":
    unittest.main()
