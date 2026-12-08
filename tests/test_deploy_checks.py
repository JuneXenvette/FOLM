"""Conflict and Overwrite checks (folm_core/deploy.py) and the old-installer 32-bit check (folm_core/legacy.py).

Run from the project folder:  .venv/bin/python -m unittest tests.test_deploy_checks
"""
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import deploy, legacy, wintool  # noqa: E402


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="folm-checks-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, rel, data=b"x", when=None):
        p = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data)
        if when is not None:
            os.utime(p, (when, when))
        return p

    def test_game_files_seen_through_a_linked_data_folder(self):
        """os.walk doesn't enter a symlinked Data folder: the game's own files must still count."""
        self.write("ssd/Data/Meshes/Rock.nif", b"vanilla")
        game = os.path.join(self.tmp, "game")
        os.makedirs(game)
        os.symlink(os.path.join(self.tmp, "ssd", "Data"), os.path.join(game, "Data"))
        self.write("mods/A/Meshes/Rock.nif", b"a")
        c = deploy.conflicts(game, os.path.join(game, "Data"), os.path.join(self.tmp, "mods"), ["A"])
        self.assertEqual(c, {"Meshes/Rock.nif": ["(game)", "A"]})

    def test_update_with_old_archive_dates_beats_a_stale_overwrite_copy(self):
        """7z keeps the archive's dates: a mod updated today can carry files dated last year. An Overwrite
        copy made before the update is still the older one."""
        year_ago = time.time() - 365 * 86400
        stale = self.write("mods/Overwrite [Default]/Foo.esp", b"stale", when=time.time() - 7 * 86400)
        self.write("mods/Foo/Foo.esp", b"new", when=year_ago)          # installed now, dated a year ago
        hits = deploy.overwrite_shadows(os.path.join(self.tmp, "mods"), ["Foo"], os.path.dirname(stale))
        self.assertEqual(hits, [{"path": "Foo.esp", "mod": "Foo", "kind": "older"}])

    def test_players_own_edit_after_install_stays_newer(self):
        mod = self.write("mods/Foo/Foo.ini", b"a=1", when=time.time() - 3600)
        later = time.time() + 60                                        # edited after the mod landed
        ow = self.write("mods/Overwrite [Default]/Foo.ini", b"a=2", when=later)
        hits = deploy.overwrite_shadows(os.path.dirname(os.path.dirname(mod)), ["Foo"], os.path.dirname(ow))
        self.assertEqual(hits[0]["kind"], "newer")

    def test_old_installer_without_32bit_says_what_is_missing(self):
        wine = self.write("proton/files/bin/wine")
        self.write("proton/files/share/wine/mono/wine-mono-9.0.0/lib/mono/4.5/mcs.exe", b"MZ")
        with mock.patch.object(wintool, "has_32bit", return_value=False), \
                mock.patch.object(wintool, "ready_prefix") as ready:
            with self.assertRaises(legacy.LegacyError) as e:
                legacy._run_with_wine("s.cs", self.tmp, self.tmp, self.tmp, [], None,
                                      (wine, None, os.path.join(self.tmp, "pfx"), self.tmp), print, 10)
        self.assertIn("32-bit", str(e.exception))
        ready.assert_not_called()


if __name__ == "__main__":
    unittest.main()
