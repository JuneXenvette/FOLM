"""Wine prefix layouts (a Nexus report, 2026-12-12: FOLM couldn't find plugins.txt in a Lutris prefix): Proton's
<compatdata>/pfx/drive_c/users/steamuser, Lutris/plain Wine's <prefix>/drive_c/users/<Linux user>, and a plugins.txt
set by hand. No game or Steam needed.

Run from the project folder:  python3 -m unittest tests.test_prefix_layout
"""
import getpass
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import wineprefix  # noqa: E402
from folm_core.manager import FolmError, Manager  # noqa: E402


class Layouts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="folm-pfx-")
        self.env = mock.patch.dict(os.environ, {"HOME": os.path.join(self.tmp, "user"), "FOLM_OFFLINE": "1",
                                                "XDG_DATA_HOME": os.path.join(self.tmp, "user", "share")})
        self.env.start()
        os.environ.pop("FOLM_HOME", None)
        os.makedirs(os.environ["HOME"])
        self.game = os.path.join(self.tmp, "steamapps", "common", "Fallout3")
        os.makedirs(os.path.join(self.game, "Data"))
        open(os.path.join(self.game, "Fallout3.exe"), "w").close()
        open(os.path.join(self.game, "Data", "Fallout3.esm"), "w").close()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def manager(self, prefix):
        m = Manager("wanderer")
        m.init(game_dir=self.game, prefix=prefix)
        return m

    def test_proton(self):
        prefix = os.path.join(self.tmp, "compatdata", "22370")
        os.makedirs(os.path.join(prefix, "pfx", "drive_c", "users", "steamuser"))
        m = self.manager(prefix)
        self.assertEqual(wineprefix.wine_dir(prefix), os.path.join(prefix, "pfx"))
        self.assertEqual(m.plugins_txt, os.path.join(prefix, "pfx", "drive_c", "users", "steamuser", "AppData",
                                                     "Local", "Fallout3", "plugins.txt"))
        self.assertTrue(m.ini_dir().startswith(os.path.join(prefix, "pfx", "drive_c", "users", "steamuser")))

    def test_proton_prefix_not_made_yet(self):
        prefix = os.path.join(self.tmp, "compatdata", "22370")       # Steam hasn't run the game yet
        m = self.manager(prefix)
        self.assertIn(os.path.join("pfx", "drive_c", "users", "steamuser"), m.plugins_txt)

    def test_lutris(self):
        prefix = os.path.join(self.tmp, "lutris", "fallout-3")
        me = getpass.getuser()
        os.makedirs(os.path.join(prefix, "drive_c", "users", "Public"))
        os.makedirs(os.path.join(prefix, "drive_c", "users", me))
        m = self.manager(prefix)
        self.assertEqual(wineprefix.wine_dir(prefix), prefix)
        self.assertEqual(wineprefix.user_reg(prefix), os.path.join(prefix, "user.reg"))
        self.assertEqual(m.plugins_txt, os.path.join(prefix, "drive_c", "users", me, "AppData", "Local",
                                                     "Fallout3", "plugins.txt"))
        self.assertTrue(m.ini_dir().startswith(os.path.join(prefix, "drive_c", "users", me, "Documents")))

    def test_lutris_other_user_name(self):
        prefix = os.path.join(self.tmp, "lutris", "fallout-3")
        os.makedirs(os.path.join(prefix, "drive_c", "users", "Public"))
        os.makedirs(os.path.join(prefix, "drive_c", "users", "someone"))     # made on another machine
        self.assertEqual(wineprefix.user_dir(prefix), os.path.join(prefix, "drive_c", "users", "someone"))

    def test_set_by_hand(self):
        prefix = os.path.join(self.tmp, "compatdata", "22370")
        m = self.manager(prefix)
        folder = os.path.join(self.tmp, "elsewhere", "Fallout3")
        os.makedirs(folder)
        self.assertEqual(m.set_plugins_txt(folder), os.path.join(folder, "plugins.txt"))   # a folder is fine
        self.assertEqual(Manager("wanderer").plugins_txt, os.path.join(folder, "plugins.txt"))   # saved
        with self.assertRaises(FolmError):
            m.set_plugins_txt(os.path.join(self.tmp, "nowhere", "plugins.txt"))
        m.set_plugins_txt("auto")
        self.assertIn("steamuser", m.plugins_txt)


if __name__ == "__main__":
    unittest.main()
