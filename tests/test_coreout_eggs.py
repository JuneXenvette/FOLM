"""CoreOut's easter eggs (docs/mods/easter-eggs.md): the Vault 13 package and purifier, and "Wished for Winter"."""
import os
import re
import struct
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from folm_core.esp import Record, Subrecord, build_subrecords  # noqa: E402
import make_coreout as co  # noqa: E402
import make_coreout_esp as esp  # noqa: E402

WW = 'HasPerk (GetFormFromMod "FalloutNV.esm" "0ED568")'


def src_rec(typ, fid, *subs):
    return Record(typ, 0, fid, 0, 15, 0, build_subrecords([Subrecord(t, d) for t, d in subs]))


class Records(unittest.TestCase):
    def test_ids_only_added_at_the_end(self):
        names = list(esp.ID)
        eggs = names.index("COMailPackage")
        self.assertEqual(names[eggs:eggs + 5], ["COMailPackage", "COWaterChip", "COWaterPurifier", "COMailRumor",
                                                "COMailRumorInfo"])
        self.assertEqual(names.index("COCleanMarkers"), eggs - 1)   # older ids keep their numbers
        self.assertEqual(names[eggs + 5:], ["COPerkPointBook", "COStrReqLabel", "COChetRepair", "COChetRepairInfo",
                                                "CONvfXP", "CONvfSkillPoints", "COBookPoints", "COSickCureInfoV", "COSickCureInfoSL", "COMapMarkerRange",
                                                "CODayTripperAddiction", "COChalCrit1", "COChalCrit2", "COChalCrit3",
                                                "COChalCrit4", "COChalSneakCrit", "CODesperateMeasures", "COUnseenHand", "COFreeRadRank", "COSkillCheckInfos", "COSpeechCheckInfos", "COChalBlackWidow", "COChalLadyKiller", "COChalBachelor", "COChalCherchez", "COCamelRank", "COChalHaggle1", "COChalHaggle2", "COChalHaggle3", "COChalHaggle4", "COScoundrel1", "COScoundrel2", "COScoundrel3",
                                                "COBearOK", "COBullOK", "COBearStock", "COBullStock", "COStoreCell",
                                                "COBearStockRef", "COBullStockRef", "COStoreSpeech",
                                                "COStoreSpeechBearPass", "COStoreSpeechBearFail",
                                                "COStoreSpeechBullPass", "COStoreSpeechBullFail", "COStoreTrade",
                                                "COStoreTradeBear", "COStoreTradeBull", "COStoreInfos",
                                                "CODaleRepair", "CODaleRepairInfo"])   # newer ones only after them

    def test_items(self):
        mag = src_rec(b"ALCH", esp.MAGAZINE, (b"EDID", b"Mag\0"), (b"OBND", b"\0" * 12), (b"FULL", b"Mag\0"),
                      (b"MODL", b"mag.nif\0"), (b"ICON", b"mag.dds\0"), (b"ETYP", b"\x0c\0\0\0"),
                      (b"DATA", struct.pack("<f", 1)), (b"ENIT", struct.pack("<i16s", 50, b"\0" * 16)),
                      (b"EFID", b"\1\0\0\0"), (b"EFIT", b"\0" * 20), (b"CTDA", b"\0" * 28))
        box = src_rec(b"MISC", esp.EGG_BOX, (b"OBND", b"\1" * 12), (b"MODL", b"box.nif\0"), (b"ICON", b"box.dds\0"))
        gad = src_rec(b"MISC", esp.EGG_GADGET, (b"OBND", b"\2" * 12), (b"MODL", b"gad.nif\0"),
                      (b"MODT", b"x"), (b"ICON", b"gad.dds\0"))
        chip = src_rec(b"MISC", esp.EGG_CHIP, (b"EDID", b"Chip\0"), (b"FULL", b"Chip\0"), (b"MODL", b"chip.nif\0"),
                       (b"SCRI", b"\5\0\0\0"), (b"DATA", struct.pack("<if", 10, 0.1)))
        news = src_rec(b"DIAL", esp.NASH_NEWS, (b"EDID", b"JNashNews\0"), (b"QSTI", struct.pack("<I", esp.NASH_QUEST)))
        out = esp.easter_eggs({esp.MAGAZINE: mag, esp.EGG_BOX: box, esp.EGG_GADGET: gad, esp.EGG_CHIP: chip,
                               esp.NASH_NEWS: news})
        dial, topic = out["DIAL"]
        self.assertEqual(dial.form_id, esp.NASH_NEWS)                     # Nash's own topic, not a new one
        info = topic.children[0].subrecords
        self.assertEqual(struct.unpack("<I", [s.data for s in info if s.type == b"QSTI"][0])[0], esp.NASH_QUEST)
        conds = [struct.unpack_from("<HHI", s.data, 8) for s in info if s.type == b"CTDA"]
        self.assertEqual(conds, [(esp.GET_IS_ID, 0, esp.JOHNSON_NASH), (esp.GET_GLOBAL, 0, esp.ID["COMailRumor"])])
        self.assertEqual([s.data for s in info if s.type == b"DATA"][0][2], esp.SAY_ONCE)
        by = {r.form_id: r.subrecords for r in out["ALCH"] + out["MISC"]}
        get = lambda fid, t: [s.data for s in by[fid] if s.type == t]
        pkg, pur, ch = esp.ID["COMailPackage"], esp.ID["COWaterPurifier"], esp.ID["COWaterChip"]
        self.assertEqual(get(pkg, b"FULL"), [b"Undelivered Package (Vault 13)\0"])
        self.assertEqual(get(pkg, b"MODL"), [b"box.nif\0"])
        self.assertEqual(get(pkg, b"OBND"), [b"\1" * 12])
        self.assertEqual(get(pur, b"MODL") + get(pur, b"MODT"), [b"gad.nif\0", b"x"])
        self.assertEqual(get(pkg, b"EFID") + get(pkg, b"CTDA"), [])            # does nothing by itself
        self.assertEqual(struct.unpack_from("<i", get(pur, b"ENIT")[0])[0], 150)
        self.assertEqual([s.type for s in by[pkg]][:4], [b"EDID", b"OBND", b"FULL", b"MODL"])
        self.assertEqual(get(ch, b"FULL"), [b"Water Purification Chip (Vault 13)\0"])
        self.assertEqual(get(ch, b"SCRI"), [])
        self.assertEqual(struct.unpack("<if", get(ch, b"DATA")[0]), (0, 5.0))


class Scripts(unittest.TestCase):
    def test_registered(self):
        for gek in ("Mail.gek", "Winter.gek"):
            self.assertIn(f'SetGameMainLoopCallback (CompileScript "CoreOut\\{gek}") 1 300 1', co.GR)
        pkg = f'{esp.ID["COMailPackage"] & 0xFFFFFF:06X}'
        self.assertIn(f'CoreOut\\Package.gek") 1 (GetFormFromMod "CoreOut.esp" "{pkg}")', co.GR)

    def test_wild_wasteland_gates_both(self):
        self.assertIn(WW, co.mail_gek())
        self.assertIn(WW, co.winter_gek())

    def test_mail_date_and_place(self):
        g = co.mail_gek()
        self.assertIn("GameMonth == 11", g)                  # December (GameMonth counts from 0)
        self.assertIn("GameDay == 5 && GameHour >= 7.3500", g)
        self.assertIn('"FalloutNV.esm" "0D70E2"', g)         # the Mojave Express office in Primm

    def test_rumor(self):
        g = co.mail_gek()
        self.assertEqual(g.count('Call (CompileScript "CoreOut\\Glob.gek")'), 2)   # date reached, delivered
        self.assertIn("COMailH", g)
        self.assertIn('GetFormFromMod "FalloutNV.esm" "0DA726"', g)        # overheard only in the Mojave
        self.assertIn('if eval (player.AuxVarGetFlt "COMail") == 1\n        let COMailRumor := 1', co.UDF["Glob.gek"])

    def test_package_buttons(self):
        g = co.package_gek()
        hi, lo = re.findall(r'MessageBoxExAlt \(CompileScript "CoreOut\\PkgPick.gek"\) "([^"]*)"', g)
        self.assertEqual(hi.split("|")[1:], ["Keep it as it is", "Leave it for now",
                                             "Rewire it into a water purifier (Repair 50)"])
        self.assertEqual(lo.split("|")[1:], ["Keep it as it is", "Leave it for now"])
        self.assertIn("player.GetAV Repair) >= 50", g)
        self.assertNotIn("Vault 13 died", hi)
        p = co.pkgpick_gek()
        self.assertIn("if iButton == 2", p)
        self.assertIn("if iButton == 1\n        return", p)

    def test_purifier_grim_only_limit(self):
        g = co.purify_gek()
        self.assertIn('if eval (player.AuxVarGetFlt "COPreset") == 2', g)
        self.assertIn("let iLeft := 3 -", g)
        self.assertLess(g.index("COPreset"), g.index("let iLeft"))

    def test_winter(self):
        g = co.winter_gek()
        self.assertIn('(player.AuxVarGetFlt "COPreset") != 2', g)
        self.assertIn(") < 7", g)
        self.assertIn(f'MessageEx "{co.WINTER_LINE}"', g)
        self.assertIn('"Times Wished for a Nuclear Winter: %.0f"', co.UDF["Open.gek"])
        self.assertIn(co.live("winter"), [o["title"] for o in co.menu()["submenus"]["0"]["options"].values()])

    def test_secret(self):
        self.assertNotIn("Vault 13", co.__doc__)               # not in the README
        self.assertNotIn("Winter", co.__doc__)


if __name__ == "__main__":
    unittest.main()
