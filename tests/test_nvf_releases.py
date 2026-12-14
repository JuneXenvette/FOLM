"""NVForever releases: a newer one unpacked beside the saved one wins; NVForever's own installed.json beats the
folder's name; a half-staged update is noticed (2026-12-14: 0.9.1 path saved, 0.9.2 staging cut short)."""
import json
import os
import tempfile
import unittest

from folm_core import nvforever


def release(root, name, version=None, staged=()):
    d = os.path.join(root, name)
    os.makedirs(d)
    sh = os.path.join(d, "nvforever.sh")
    with open(sh, "w") as fh:
        fh.write("#!/bin/sh\n")
    os.chmod(sh, 0o755)
    if version:
        os.makedirs(os.path.join(d, "update"))
        with open(os.path.join(d, "update", "installed.json"), "w") as fh:
            json.dump({"version": version, "files": []}, fh)
    for f in staged:
        open(os.path.join(d, f), "w").close()
    return sh


class Releases(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_newer_beside_saved_wins(self):
        old = release(self.root, "NVForever-v0.9.1-x86_64-unknown-linux-gnu", "0.9.1")
        new = release(self.root, "NVForever-v0.9.2-x86_64-unknown-linux-gnu")
        self.assertEqual(nvforever.find_launcher(old), new)

    def test_versions_compare_as_numbers(self):
        old = release(self.root, "NVForever-v0.9.2-x86_64")
        new = release(self.root, "NVForever-v0.10.0-x86_64")
        self.assertEqual(nvforever.find_launcher(old), new)

    def test_saved_newest_stays(self):
        release(self.root, "NVForever-v0.9.1-x86_64")
        new = release(self.root, "NVForever-v0.9.2-x86_64")
        self.assertEqual(nvforever.find_launcher(new), new)

    def test_updated_in_place_counts(self):
        """A 0.9.1 folder NVForever's updater brought to 0.9.3 beats a 0.9.2 folder beside it."""
        inplace = release(self.root, "NVForever-v0.9.1-x86_64", "0.9.3")
        release(self.root, "NVForever-v0.9.2-x86_64")
        self.assertEqual(nvforever.find_launcher(inplace), inplace)

    def test_staged_update_seen(self):
        sh = release(self.root, "NVForever-v0.9.1-x86_64", "0.9.1", staged=("nvf-viewer.nvf-new", "LICENSE.nvf-new"))
        self.assertEqual(nvforever.staged_update(sh), ["LICENSE.nvf-new", "nvf-viewer.nvf-new"])
        self.assertEqual(nvforever.staged_update(release(self.root, "NVForever-v0.9.2-x86_64")), [])
        self.assertEqual(nvforever.staged_update(None), [])


class StartFailure(unittest.TestCase):
    GL = "Error: NoGlutinConfigs(ConfigTemplate { ... }, Error { kind: BadConfig })"

    def test_stale_drivers_in_flatpak_say_restart(self):
        self.assertIn("Close FOLM completely", nvforever.start_failure(self.GL, flatpak=True))

    def test_outside_flatpak_shows_output(self):
        m = nvforever.start_failure(self.GL, flatpak=False)
        self.assertIn("NoGlutinConfigs", m)
        self.assertNotIn("Close FOLM", m)

    def test_early_exit(self):
        import subprocess, sys
        ok = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(5)"])
        try:
            self.assertIsNone(nvforever.early_exit(ok, wait=1))
        finally:
            ok.kill(); ok.wait()
        bad = subprocess.Popen([sys.executable, "-c", "raise SystemExit(3)"])
        self.assertIsNotNone(nvforever.early_exit(bad, wait=5))
        self.assertIsNone(nvforever.early_exit(None))


if __name__ == "__main__":
    unittest.main()
