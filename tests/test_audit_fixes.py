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


if __name__ == "__main__":
    unittest.main()
