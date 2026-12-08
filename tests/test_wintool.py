"""Running Windows installers and patchers (folm_core/wintool.py): the parts that need no Wine.

Run from the project folder:  .venv/bin/python -m unittest tests.test_wintool
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import wintool  # noqa: E402


class GameDrives(unittest.TestCase):
    def test_each_game_gets_its_own_drive(self):
        with tempfile.TemporaryDirectory() as tmp:
            dosdev = os.path.join(tmp, "dosdevices")
            nv, fo3 = os.path.join(tmp, "Fallout New Vegas"), os.path.join(tmp, "Fallout 3 goty")
            for d in (dosdev, nv, fo3):
                os.makedirs(d)
            drives = wintool.game_drives(dosdev, [nv, fo3, nv])
            self.assertEqual(drives, {nv: "G:\\", fo3: "H:\\"})
            self.assertEqual(os.readlink(os.path.join(dosdev, "g:")), nv)
            self.assertEqual(os.readlink(os.path.join(dosdev, "h:")), fo3)

    def test_old_letters_are_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            dosdev, game = os.path.join(tmp, "dosdevices"), os.path.join(tmp, "game")
            os.makedirs(dosdev)
            os.makedirs(game)
            os.symlink("/somewhere/else", os.path.join(dosdev, "g:"))
            os.symlink("/old/second", os.path.join(dosdev, "h:"))
            wintool.game_drives(dosdev, [game])
            self.assertEqual(os.readlink(os.path.join(dosdev, "g:")), game)
            self.assertFalse(os.path.lexists(os.path.join(dosdev, "h:")))

    def test_no_games(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(wintool.game_drives(tmp, []), {})


if __name__ == "__main__":
    unittest.main()
