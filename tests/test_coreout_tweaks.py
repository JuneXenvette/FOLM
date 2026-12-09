"""CoreOut ships its own Stewie's Tweaks settings (NVSE/plugins/Tweaks/INIs/CoreOut.ini), read by Stewie's Tweaks in
the original game (bMultiINISupport) and by NVForever (docs/mods/coreout-nvforever.md, step 1)."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_coreout  # noqa: E402

REL = os.path.join("NVSE", "plugins", "Tweaks", "INIs", "CoreOut.ini")


def read_ini(text):
    """{(section, key): value} the way Stewie's INIs are written (';' comments, [Section], key = value)."""
    out, sec = {}, None
    for line in text.splitlines():
        t = line.split(";", 1)[0].strip()
        if t.startswith("["):
            sec = t.strip("[]")
        elif "=" in t:
            k, v = (x.strip() for x in t.split("=", 1))
            out[(sec, k)] = v
    return out


class CoreOutTweaks(unittest.TestCase):
    def test_settings_are_coreouts_rules(self):
        ini = read_ini(make_coreout.stewie_ini())
        expect = {("Tweaks", "bDisableFastTravel"): 1, ("Tweaks", "bHideEnemyMarkers"): 1,
                  ("Tweaks", "bMovementPenalties"): 1, ("Tweaks", "bUseCustomBarterPriceMultipliers"): 1,
                  ("Tweaks", "bModifySkillPointsEarned"): 1,
                  ("Tweaks", "bDistanceBasedQuestMarkerVisibilty"): 1, ("Tweaks", "bBetterFlycam"): 1,
                  ("Barter Prices", "fBuyMultWeapon"): 5, ("Barter Prices", "fSellMultWeapon"): 0.5,
                  ("Slower Backpedaling", "iBackSpeedPercentage"): 50,
                  ("Slower Backpedaling", "iLeftStrafeSpeedPercentage"): 75,
                  ("Quest Marker", "fMaxExteriorQuestMarkerDistance"): 0,
                  ("Skill Points", "iSkillPointBase"): 5, ("Skill Points", "fPointsPerInt"): 0.25,
                  ("Reduced XP", "fXPMultiplier"): make_coreout.QUEST_XP}
        for key, value in expect.items():
            self.assertIn(key, ini)
            self.assertAlmostEqual(float(ini[key]), value, msg=key)
        self.assertEqual(sum(k[0] == "Barter Prices" for k in ini), 12)       # six kinds, buying and selling

    def test_main_writes_it(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_coreout.py"), out],
                           check=True, capture_output=True)
            with open(os.path.join(out, REL), newline="") as fh:
                text = fh.read()
            self.assertIn("\r\n", text)                                          # like the game's own INIs
            self.assertIn(("Tweaks", "bDisableFastTravel"), read_ini(text))
            with open(os.path.join(out, "CoreOut README.txt")) as fh:
                self.assertIn("Tweaks/INIs/CoreOut.ini", fh.read().replace("\\", "/"))

    def test_readme_tells_nvforever_players_the_rest(self):
        notes = make_coreout.nvf_notes()
        for _, key, value, _ in make_coreout.STEWIE:
            if key in make_coreout.NVF_READS:
                self.assertNotIn(key + " ", notes)
            else:
                self.assertIn(f"{key} {value:g}", notes)
        self.assertIn(f"fXPMultiplier {make_coreout.QUEST_XP:g}", notes)

    def test_senses_no_hasspell(self):                                      # NVForever doesn't have HasSpell yet
        self.assertNotIn(".HasSpell ", make_coreout.UDF["Senses.gek"])


if __name__ == "__main__":
    unittest.main()
