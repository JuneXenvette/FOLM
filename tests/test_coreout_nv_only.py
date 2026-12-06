"""CoreOut's New Vegas-only build (no TTW): make_coreout.py --nv-only and make_coreout_esp.py --nv-only.
Both switch module globals, so each check runs in its own Python."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def run(code):
    out = subprocess.run([sys.executable, "-c", f"import sys; sys.path[:0] = [{ROOT!r}, {os.path.join(ROOT, 'tools')!r}]\n"
                          + code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


class NvOnly(unittest.TestCase):
    def test_scripts_drop_ttw_perks(self):
        out = run("import make_coreout as c\nc.nv_only()\n"
                  "print('TTWPerks' in c.LN, 'TTWPerks.gek' in c.UDF, 'Perks.gek' in c.UDF)")
        self.assertEqual(out.split(), ["False", "False", "True"])

    def test_esp_ids_keep_low_bits(self):
        out = run("import make_coreout_esp as e\nold = dict(e.ID)\ne.use_nv_only()\n"
                  "print(e.MASTERS == e.NV_MASTERS, len(e.MASTERS), "
                  "all(e.ID[k] & 0xFFFFFF == v & 0xFFFFFF and e.ID[k] >> 24 == 6 for k, v in old.items()), "
                  "all(f >> 24 < 6 for f in e.DOCTORS + e.CLEAN_MARKERS))")
        self.assertEqual(out.split(), ["True", "6", "True", "True"])


if __name__ == "__main__":
    unittest.main()
