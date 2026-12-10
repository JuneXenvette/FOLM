"""CoreOut's NVForever build: make_coreout.py --nvf and make_coreout_esp.py --nvf (docs/mods/coreout-nvforever.md).
Both switch module globals, so each check runs in its own Python. The xNVSE build must stay as it was."""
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


class Nvf(unittest.TestCase):
    def test_xnvse_build_has_none_of_it(self):
        out = run("import make_coreout as c, make_coreout_esp as e\n"
                  "f = c.merged_files()\n"
                  "print('NvfPerks' in c.LN, 'NvfPerks.gek' in c.UDF, 'CONvfXP' in e.ID,\n"
                  "      any('ArriveLoop' in k or 'ArriveLoop' in v for k, v in f.items()),\n"
                  "      '/depth' in c.compass_gek(), 'compass_icon_group' in c.compass_gek(), e.NVF)")
        # the two perks' ids are reserved in ID in every build (fixed numbers); only the NVForever build writes them
        self.assertEqual(out.split(), ["False", "False", "True", "False", "True", "False", "False"])

    def test_scripts(self):
        out = run("import make_coreout as c, make_coreout_esp as e\nc.use_nvf()\n"
                  "f = c.merged_files()\n"
                  "gek = c.UDF['NvfPerks.gek']\n"
                  "ids = [f'{e.ID[n] & 0xFFFFFF:06X}' for n in e.NVF_IDS]\n"
                  "print('NvfPerks' in c.LN, all(i in gek for i in ids),\n"
                  "      'ArriveLoop.gek' in f['NVSE/plugins/Scripts/gr_home_sweet_home.txt'],\n"
                  "      'NVSE/user_defined_functions/HSH/ArriveLoop.gek' in f,\n"
                  "      '/depth' in c.compass_gek(), c.compass_gek().count('compass_icon_group:'),\n"
                  "      'compass_npc_icon_group' in c.compass_gek(), c.QUEST_XP == e.NVF_XP)")
        self.assertEqual(out.split(), ["True", "True", "True", "True", "False", "4", "True", "True"])

    def test_compass_map_range(self):
        out = run("import make_coreout as c\nc.use_nvf()\ng = c.compass_gek()\n"
                  "print(g.count('SetNumericGameSetting \"iMapMarkerVisibleDistance\"'), '*COMapDist' in g)\n"
                  "import importlib; importlib.reload(c)\nprint('iMapMarkerVisibleDistance' in c.compass_gek())")
        self.assertEqual(out.split(), ["2", "True", "False"])

    def test_scripts_pass_the_checks(self):
        out = run("import make_coreout as c\nc.use_nvf()\n"
                  "texts = {**{'u/' + k: v for k, v in c.UDF.items()}, **c.merged_files()}\n"
                  "texts['u/Compass.gek'] = c.compass_gek()\n"
                  "for rel, t in texts.items():\n"
                  "    t = c.long_names(t)\n    c.old.check(t)\n    c.lint(rel, t)\n"
                  "print('ok')")
        self.assertEqual(out.split(), ["ok"])

    def test_esp_ids_fixed_either_order(self):
        """The perks' ids don't move when the build is switched (2026-12-10: they used to follow the last id, so a
        new id moved them and scripts built earlier gave the player another form)."""
        out = run("import make_coreout_esp as e\nbefore = [e.ID[n] for n in e.NVF_IDS]\nfixed = [e.FIRST_ID + 0x39, e.FIRST_ID + 0x3A]\ne.use_nvf()\ne.use_nvf()\n"
                  "a = [e.ID[n] for n in e.NVF_IDS]\ne.use_nv_only()\n"
                  "b = [e.ID[n] for n in e.NVF_IDS]\n"
                  "print(a == before == fixed, [x & 0xFFFFFF for x in a] == [x & 0xFFFFFF for x in b],\n"
                  "      all(x >> 24 == 6 for x in b), len(set(e.ID.values())) == len(e.ID))")
        self.assertEqual(out.split(), ["True", "True", "True", "True"])

    def test_esp_perks(self):
        out = run("import make_coreout_esp as e\ne.use_nvf()\n"
                  "p = e.nvf_perks(e.NVF_XP, e.NVF_SKILL_POINTS)\n"
                  "import struct\n"
                  "for r in p:\n"
                  "    d = [s.data for s in r.subrecords if s.type == b'DATA']\n"
                  "    v = [struct.unpack('<f', s.data)[0] for s in r.subrecords if s.type == b'EPFD']\n"
                  "    print(r.form_id == e.ID[e.NVF_IDS[p.index(r)]], d[0][2:5] == bytes([1, 0, 1]), d[1].hex(),\n"
                  "          round(v[0], 3))")
        self.assertEqual(out.split(), ["True", "True", "090301", "2.3", "True", "True", "0a0301", "0.5"])


if __name__ == "__main__":
    unittest.main()
