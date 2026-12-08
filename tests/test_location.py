"""Moving FOLM's own folder and changing the game folder (Settings → Folders). No game or Steam needed.

Run from the project folder:  .venv/bin/python -m unittest tests.test_location
"""
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import location, nvforever  # noqa: E402
from folm_core.manager import FolmError, Manager, home, move_home, use_home  # noqa: E402

QUIET = lambda *a: None  # noqa: E731


class Folders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="folm-loc-")
        self.env = mock.patch.dict(os.environ, {"HOME": os.path.join(self.tmp, "user"), "FOLM_OFFLINE": "1",
                                                "XDG_DATA_HOME": os.path.join(self.tmp, "user", "share")})
        self.env.start()
        os.environ.pop("FOLM_HOME", None)
        os.makedirs(os.environ["HOME"])
        self.old = home()
        self.game = os.path.join(self.tmp, "steamapps", "common", "Fallout3")
        os.makedirs(os.path.join(self.game, "Data"))
        open(os.path.join(self.game, "Fallout3.exe"), "w").close()
        open(os.path.join(self.game, "Data", "Fallout3.esm"), "w").close()   # a real Data folder is never empty
        self.m = Manager("wanderer")
        self.m.init(game_dir=self.game, prefix=os.path.join(self.tmp, "pfx"))

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def zip(self, name, files):
        z = os.path.join(self.tmp, name)
        with zipfile.ZipFile(z, "w") as zf:
            for rel, data in files.items():
                zf.writestr(rel, data)
        return z

    # ---------------------------------------------------------------- FOLM's folder
    def test_default_folder_until_moved(self):
        self.assertEqual(self.old, os.path.join(os.environ["HOME"], "Games", "FOLM"))
        self.assertIsNone(location.chosen())

    def test_folm_home_env_still_wins(self):
        location.remember(os.path.join(self.tmp, "elsewhere"))
        with mock.patch.dict(os.environ, {"FOLM_HOME": os.path.join(self.tmp, "env")}):
            self.assertEqual(home(), os.path.join(self.tmp, "env"))
            self.assertIsNone(location.missing())

    def test_move_takes_mods_out_moves_everything_and_play_works_again(self):
        self.m.install(self.zip("A.zip", {"Data/a.esp": "x"}), "A")
        self.m.deploy(log=QUIET)
        in_game = os.path.join(self.game, "Data", "a.esp")
        self.assertTrue(os.path.exists(in_game))
        lib = os.path.join(self.old, "downloads", "nexus")
        self.m.data["library_folders"] = [lib]
        self.m.save()
        new = os.path.join(self.tmp, "bigdrive", "FOLM")
        r = move_home(new, log=QUIET)
        self.assertFalse(r["copied"])                          # same drive: a rename
        self.assertFalse(os.path.exists(in_game))              # mods came out of the game first
        self.assertFalse(os.path.exists(self.old))
        self.assertEqual(home(), new)                          # remembered for next start
        m = Manager("wanderer")
        self.assertEqual(m.dir, os.path.join(new, "wanderer"))
        self.assertEqual([x["name"] for x in m.mods()], ["A"])
        self.assertEqual(m.data["library_folders"], [os.path.join(new, "downloads", "nexus")])  # paths follow
        m.deploy(log=QUIET)
        with open(in_game) as fh:
            self.assertEqual(fh.read(), "x")

    def test_move_to_another_drive_copies_and_keeps_the_old_folder(self):
        self.m.install(self.zip("A.zip", {"Data/a.esp": "x"}), "A")
        new = os.path.join(self.tmp, "usb", "FOLM")
        with mock.patch.object(location, "same_drive", return_value=False):
            r = move_home(new, log=QUIET)
        self.assertTrue(r["copied"])
        self.assertTrue(os.path.isdir(self.old))                # the caller offers to delete it
        self.assertTrue(os.path.exists(os.path.join(new, "wanderer", "mods", "A", "a.esp")))
        self.assertEqual(home(), new)

    def test_copy_to_another_drive_keeps_hard_links(self):
        """size_of counts a hard-linked file once, so the copy must keep it one file (not one per link)."""
        a = os.path.join(self.old, "work", "snap1", "big.bin")
        os.makedirs(os.path.dirname(a))
        with open(a, "wb") as fh:
            fh.write(b"x" * 1000)
        b = os.path.join(self.old, "work", "snap2", "big.bin")
        os.makedirs(os.path.dirname(b))
        os.link(a, b)
        new = os.path.join(self.tmp, "usb2", "FOLM")
        with mock.patch.object(location, "same_drive", return_value=False):
            move_home(new, log=QUIET)
        self.assertTrue(os.path.samefile(os.path.join(new, "work", "snap1", "big.bin"),
                                         os.path.join(new, "work", "snap2", "big.bin")))

    def test_using_another_folm_folder_takes_mods_out_first(self):
        """The other folder has no record of this one's deployed files: they must leave the game first."""
        self.m.install(self.zip("A.zip", {"Data/a.esp": "x"}), "A")
        self.m.deploy(log=QUIET)
        in_game = os.path.join(self.game, "Data", "a.esp")
        other = os.path.join(self.tmp, "other", "FOLM")
        os.makedirs(os.path.join(other, "wanderer"))
        use_home(other, log=QUIET)
        self.assertFalse(os.path.exists(in_game))
        self.assertEqual(home(), other)

    def test_not_enough_space_changes_nothing(self):
        new = os.path.join(self.tmp, "small", "FOLM")
        Usage = type("U", (), {"free": 0})
        with mock.patch.object(location, "same_drive", return_value=False), \
                mock.patch.object(location.shutil, "disk_usage", return_value=Usage()):
            with self.assertRaises(FolmError) as e:
                move_home(new, log=QUIET)
        self.assertIn("Not enough space", str(e.exception))
        self.assertEqual(home(), self.old)
        self.assertFalse(os.path.exists(new))

    def test_bad_targets_are_refused(self):
        self.assertIn("already is", location.check_move(self.old, self.old))
        self.assertIn("inside FOLM's current folder", location.check_move(self.old, os.path.join(self.old, "x")))
        full = os.path.join(self.tmp, "full")
        os.makedirs(full)
        open(os.path.join(full, "f"), "w").close()
        self.assertIn("isn't empty", location.check_move(self.old, full))

    def test_target_for(self):
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        self.assertEqual(location.target_for(empty), empty)
        busy = os.path.join(self.tmp, "Games2")
        os.makedirs(os.path.join(busy, "other"))
        self.assertEqual(location.target_for(busy), os.path.join(busy, "FOLM"))
        self.assertEqual(location.target_for(self.old), self.old)         # a FOLM folder: use it as is
        new = os.path.join(self.tmp, "not", "yet")
        self.assertEqual(location.target_for(new), new)                   # not there yet: becomes it

    def test_missing_drive_is_reported_not_recreated(self):
        location.remember(os.path.join(self.tmp, "unplugged", "FOLM"))
        self.assertEqual(location.missing(), os.path.join(self.tmp, "unplugged", "FOLM"))
        location.remember(os.path.expanduser(location.DEFAULT))           # back to the default: setting gone
        self.assertFalse(os.path.exists(location.pointer_path()))
        self.assertIsNone(location.missing())

    def test_nvforever_links_follow_the_move(self):
        nvf = os.path.join(self.tmp, "nvf")
        old_root = os.path.join(self.old, "nvforever", "mods")
        os.makedirs(os.path.join(old_root, "M"))
        os.makedirs(os.path.join(nvf, "mods", "Launcher Mod"))
        os.symlink(os.path.join(old_root, "M"), os.path.join(nvf, "mods", "M"))
        new_root = os.path.join(self.tmp, "new", "nvforever", "mods")
        self.assertEqual(nvforever.retarget_links(old_root, new_root, nvf_home=nvf), 1)
        self.assertEqual(os.readlink(os.path.join(nvf, "mods", "M")), os.path.join(new_root, "M"))
        self.assertTrue(os.path.isdir(os.path.join(nvf, "mods", "Launcher Mod")))   # the launcher's own: untouched

    def test_nvforever_links_follow_the_move_through_a_linked_path(self):
        """FOLM links with real paths; a FOLM folder reached through a symlink must still be recognised."""
        nvf = os.path.join(self.tmp, "nvf")
        real = os.path.join(self.tmp, "real-games")
        os.makedirs(os.path.join(real, "FOLM", "nvforever", "mods", "M"))
        os.symlink(real, os.path.join(self.tmp, "games-link"))
        via_link = os.path.join(self.tmp, "games-link", "FOLM", "nvforever", "mods")
        os.makedirs(os.path.join(nvf, "mods"))
        os.symlink(os.path.join(real, "FOLM", "nvforever", "mods", "M"), os.path.join(nvf, "mods", "M"))
        new_root = os.path.join(self.tmp, "new", "nvforever", "mods")
        self.assertEqual(nvforever.retarget_links(via_link, new_root, nvf_home=nvf), 1)
        self.assertEqual(os.readlink(os.path.join(nvf, "mods", "M")), os.path.join(new_root, "M"))

    def test_cli_folders_move_and_show(self):
        import subprocess
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        new = os.path.join(self.tmp, "cli", "FOLM")
        run = lambda *args: subprocess.run([sys.executable, os.path.join(root, "folm.py"), "--edition", "wanderer",
                                            "folders", *args], capture_output=True, text=True, env=os.environ)
        r = run("move", new)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(home(), new)
        r = run()
        self.assertIn(f"FOLM's folder:  {new}  (moved", r.stdout)
        self.assertIn(self.game, r.stdout)

    # ---------------------------------------------------------------- the game folder
    def test_change_game_folder_takes_mods_out_and_finds_the_new_prefix(self):
        self.m.install(self.zip("A.zip", {"Data/a.esp": "x"}), "A")
        self.m.deploy(log=QUIET)
        lib2 = os.path.join(self.tmp, "lib2", "steamapps")
        game2 = os.path.join(lib2, "common", "Fallout3")
        os.makedirs(os.path.join(game2, "Data"))
        open(os.path.join(game2, "FALLOUT3.EXE"), "w").close()        # any letter case
        said = []
        r = self.m.change_game_dir(game2, log=said.append)
        self.assertFalse(os.path.exists(os.path.join(self.game, "Data", "a.esp")))
        self.assertEqual(self.m.data["game_dir"], game2)
        self.assertEqual(r["prefix"], os.path.join(lib2, "compatdata", "22370"))
        self.assertTrue(any("start the game once" in s for s in said))
        self.assertEqual([x["name"] for x in self.m.mods()], ["A"])           # mods and profiles stay

    def test_change_game_folder_refuses_a_folder_without_the_game(self):
        other = os.path.join(self.tmp, "notgame")
        os.makedirs(other)
        with self.assertRaises(FolmError):
            self.m.change_game_dir(other)
        with self.assertRaises(FolmError):
            self.m.change_game_dir(self.game)


class FindNVForever(unittest.TestCase):
    def test_release_unpacked_inside_its_own_folder_newest_first(self):
        """~/Games/NVForever/NVForever-v0.9.1-…/nvforever.sh, two folders deep (the usual way to unpack it)."""
        tmp = tempfile.mkdtemp(prefix="folm-nvf-")
        self.addCleanup(shutil.rmtree, tmp, True)
        with mock.patch.dict(os.environ, {"HOME": tmp}):
            for v in ("0.9.1", "0.10.2"):
                d = os.path.join(tmp, "Games", "NVForever", f"NVForever-v{v}-x86_64-unknown-linux-gnu")
                os.makedirs(d)
                p = os.path.join(d, "nvforever.sh")
                open(p, "w").close()
                os.chmod(p, 0o755)
            self.assertIn("v0.10.2", nvforever.find_launcher())
            # picking the outer folder in Settings works too
            self.assertIn("v0.10.2", nvforever.launcher_under(os.path.join(tmp, "Games", "NVForever")))
            self.assertIsNone(nvforever.launcher_under(os.path.join(tmp, "Games")))


if __name__ == "__main__":
    unittest.main()
