"""Regression tests for the bugs the 2026-12-13 audit found (one test per fix, so none comes back).

Run from the project folder:  python3 -m unittest tests.test_audit_fixes
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import fomod  # noqa: E402


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="folm-audit-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text="x"):
        p = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as fh:
            fh.write(text)
        return p


class FomodPaths(Tmp):
    """A FOMOD may not write outside the mod's folder, nor copy files from outside its archive."""

    def entry(self, source, destination, kind="file"):
        return {"source": source, "destination": destination, "kind": kind, "priority": 0}

    def test_destination_cannot_leave_the_mod(self):
        root = os.path.dirname(self.write("archive/x.txt"))
        dest = os.path.join(self.tmp, "stage", "Mod")
        os.makedirs(dest)
        r = fomod.install_files(root, [self.entry("x.txt", "..\\..\\escaped.txt"),
                                       self.entry("x.txt", "Data/ok.txt")], dest)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escaped.txt")))
        self.assertTrue(os.path.exists(os.path.join(dest, "Data", "ok.txt")))
        self.assertEqual(r["files"], 1)

    def test_source_cannot_leave_the_archive(self):
        self.write("secret.txt", "private")
        root = os.path.dirname(self.write("archive/x.txt"))
        dest = os.path.join(self.tmp, "stage", "Mod")
        os.makedirs(dest)
        fomod.install_files(root, [self.entry("../secret.txt", "secret.txt")], dest)
        self.assertFalse(os.path.exists(os.path.join(dest, "secret.txt")))



class ArchiveErrors(unittest.TestCase):
    def test_error_in_the_name_is_not_a_failure(self):
        from unittest import mock
        from folm_core import archive
        out = "Extracting archive: /d/Weapon Error Fix-123.7z\nEverything is Ok\n"
        with mock.patch("subprocess.run", return_value=mock.Mock(returncode=0, stdout=out, stderr="")):
            self.assertTrue(archive._run(["7z"])[0])
        bad = "ERROR: Data Error : x.esp\n"
        with mock.patch("subprocess.run", return_value=mock.Mock(returncode=2, stdout=bad, stderr="")):
            self.assertFalse(archive._run(["7z"])[0])



class Mo2Plugins(Tmp):
    def test_new_vegas_style_lists_only_active_plugins(self):
        from folm_core import mo2import
        self.write("p/plugins.txt", "FalloutNV.esm\r\nMyMod.esp\r\n")
        self.write("p/loadorder.txt", "FalloutNV.esm\r\nOffMod.esp\r\nMyMod.esp\r\n")
        self.assertEqual(mo2import._plugins(os.path.join(self.tmp, "p")),
                         (["FalloutNV.esm", "MyMod.esp"], ["OffMod.esp"]))

    def test_star_style(self):
        from folm_core import mo2import
        self.write("p/plugins.txt", "*A.esp\nB.esp\n")
        self.assertEqual(mo2import._plugins(os.path.join(self.tmp, "p")), (["A.esp"], ["B.esp"]))



class NvfHome(Tmp):
    """NVForever's programs are told FOLM's idea of its home, so a Flatpak FOLM doesn't start it on an empty one."""

    def test_launch_and_tools_get_nvforever_home(self):
        from unittest import mock
        from folm_core import nvforever
        seen = []
        with mock.patch.dict(os.environ, {"NVFOREVER_HOME": os.path.join(self.tmp, "nvf")}), \
                mock.patch("subprocess.Popen", side_effect=lambda *a, **k: seen.append(k) or mock.Mock()), \
                mock.patch("subprocess.run", side_effect=lambda *a, **k: seen.append(k) or
                           mock.Mock(returncode=0, stdout="{}", stderr="")):
            nvforever.launch(self.write("nvf/bin/nvforever.sh"), guard=False)
            nvforever._run_json(["fnvtool", "paths"])
        self.assertEqual([k["env"]["NVFOREVER_HOME"] for k in seen], [os.path.join(self.tmp, "nvf")] * 2)

    def test_debug_files_are_not_content(self):
        from folm_core import nvforever
        self.assertIn(".pdb", nvforever.DOCS)



class CopiedFiles(Tmp):
    """Mods on another drive are copied, not hard-linked. Undeploy must take those copies out even after the mod's
    own file changed or the mod was removed (they used to stay, and the next deploy backed them up as game files)."""

    def deploy_copies(self):
        import errno
        from unittest import mock
        from folm_core import deploy
        game = os.path.join(self.tmp, "game")
        os.makedirs(os.path.join(game, "Data"))
        self.src = self.write("mods/M/config/a.ini", "v=1")
        man, bak = os.path.join(self.tmp, "deployed.json"), os.path.join(self.tmp, "bak")
        with mock.patch("os.link", side_effect=OSError(errno.EXDEV, "cross-device")):
            deploy.deploy(game, os.path.join(game, "Data"), os.path.join(self.tmp, "mods"), ["M"], man, bak,
                          log=lambda *a: None)
        self.target = os.path.join(game, "Data", "config", "a.ini")
        self.assertTrue(os.path.isfile(self.target) and not os.path.samefile(self.target, self.src))
        return lambda: deploy.undeploy(man, log=lambda *a: None)

    def test_mod_file_edited_after_deploy(self):
        undeploy = self.deploy_copies()
        with open(self.src, "w") as fh:
            fh.write("v=22")                                # the user edits the mod's INI: another size
        undeploy()
        self.assertFalse(os.path.exists(self.target))

    def test_mod_removed_after_deploy(self):
        undeploy = self.deploy_copies()
        shutil.rmtree(os.path.join(self.tmp, "mods", "M"))
        undeploy()
        self.assertFalse(os.path.exists(self.target))

    def test_copy_edited_in_the_game_is_kept(self):
        undeploy = self.deploy_copies()
        with open(self.target, "a") as fh:
            fh.write("\nmine=1")                            # an edit made to the deployed copy: the user's work
        undeploy()
        self.assertTrue(os.path.exists(self.target))



class GameFolders(Tmp):
    def manager(self, data="Data"):
        from unittest import mock
        from folm_core.manager import Manager
        env = mock.patch.dict(os.environ, {"HOME": os.path.join(self.tmp, "user"), "FOLM_OFFLINE": "1",
                                           "XDG_DATA_HOME": os.path.join(self.tmp, "user", "share")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("FOLM_HOME", None)
        self.game = os.path.join(self.tmp, "steamapps", "common", "Fallout3")
        self.write(f"steamapps/common/Fallout3/{data}/Fallout3.esm")
        self.write("steamapps/common/Fallout3/Fallout3.exe")
        m = Manager("wanderer")
        return m

    def test_lowercase_data_folder(self):
        m = self.manager("data")
        m.init(game_dir=self.game, prefix=os.path.join(self.tmp, "pfx"))
        self.assertEqual(m.data_dir, os.path.join(self.game, "data"))

    def test_relative_paths_are_made_full(self):
        m = self.manager()
        cwd = os.getcwd()
        os.chdir(os.path.dirname(self.game))
        try:
            m.init(game_dir="Fallout3/", prefix="../pfx")
        finally:
            os.chdir(cwd)
        self.assertEqual(m.data["game_dir"], self.game)
        self.assertEqual(m.data["prefix"], os.path.join(self.tmp, "steamapps", "pfx"))

    def test_no_stub_fallout_ini(self):
        m = self.manager()
        m.init(game_dir=self.game, prefix=os.path.join(self.tmp, "pfx"))
        m._game_settings_proton(True)
        self.assertFalse(os.path.exists(os.path.join(m.ini_dir(), "Fallout.ini")))


if __name__ == "__main__":
    unittest.main()
