"""CoreOut traps rule (Perception section, decision c): which records the plugin builder counts as traps."""
import os
import struct
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from folm_core.esp import Record, Subrecord, build_subrecords  # noqa: E402
import make_coreout  # noqa: E402
import make_coreout_esp as esp  # noqa: E402
import make_cheat_holotape as old  # noqa: E402

OWN = list(range(len(esp.MASTERS)))


def rec(typ, fid, edid, *subs):
    return Record(typ, 0, fid, 0, 15, 0, build_subrecords([Subrecord(b"EDID", edid.encode() + b"\0"), *subs]))


def acti(fid, edid, script=None, dest=False):
    subs = [Subrecord(b"SCRI", struct.pack("<I", script))] if script else []
    if dest:
        subs.append(Subrecord(b"DSTD", b"\0" * 20))
    return rec(b"ACTI", fid, edid, *subs)


def scpt(fid, edid, text):
    return rec(b"SCPT", fid, edid, Subrecord(b"SCTX", text.encode()))


def weap(fid, edid, anim):
    return rec(b"WEAP", fid, edid, Subrecord(b"DNAM", bytes([anim]) + b"\0" * 15))


class TrapLists(unittest.TestCase):
    def setUp(self):
        records = [
            scpt(0x100, "trapBearTrapScript", "begin onTriggerEnter\n trapVictim.DamageAV health 45\nend"),
            acti(0x101, "TrapBearTrap", 0x100),
            scpt(0x102, "TrapGrenadeBunchSCRIPT", "begin onTrigger\n do 5 ;damage\nend"),
            acti(0x103, "TrapGrenadeBunch", 0x102, dest=True),
            scpt(0x104, "TrapShotgunSCRIPT", "begin onActivate\n fireWeapon WeapNVSingleShotgun\nend"),
            acti(0x105, "trapShotgun", 0x104),
            scpt(0x106, "TrapMaceSCRIPT", "float fTrapDamage\nbegin onActivate\n set fTrapDamage to 40\nend"),
            acti(0x107, "TrapSwingingLog01", 0x106),
            scpt(0x108, "DLC05CryoTrapSCRIPT", "begin gameMode\n PlaceAtMe DLC05CryoTrapExplosion\nend"),
            acti(0x109, "DLC05CryoTrap", 0x108),
            # scene triggers named "trap" that hurt nothing themselves, and a "trapped" quest trigger
            scpt(0x10A, "VFSTrapAlleyTrigger01Script", "begin onTriggerEnter player\n ; do 5\n setStage VFS 10\nend"),
            acti(0x10B, "VFSTrapAlleyTrigger01", 0x10A),
            scpt(0x10C, "VMS18PhilippeTrappedTriggerSCRIPT", "begin onTriggerEnter\n do 5\nend"),
            acti(0x10D, "VMS18PhilippeTrappedTrigger", 0x10C),
            scpt(0x10F, "LeverSCRIPT", "begin onActivate\n do 5\nend"),
            acti(0x10E, "Lever01", 0x10F),          # neither it nor its script is named a trap
            weap(0x200, "TrapBaseball", 10),
            weap(0x201, "NVDLC01WeapBearTrapFist", 0),   # the player's unarmed weapon
            weap(0x202, "WeapMineFrag", 11),
            weap(0x203, "WeapNVC4PlasticExplosive", 12),
            weap(0x204, "WeapNVSingleShotgun", 5),
        ]
        self.lists = esp.trap_lists({r.form_id: (r, OWN) for r in records})

    def test_traps_that_hurt(self):
        self.assertEqual(self.lists["COTrapList"], [0x101, 0x103, 0x105, 0x107, 0x109])

    def test_kinds(self):
        self.assertEqual(self.lists["COTrapHurtList"], [0x101, 0x107])   # scripted damage, engine trap hits
        self.assertEqual(self.lists["COTrapBlastList"], [0x103])         # destruction stages
        self.assertEqual(self.lists["COTrapPlaceList"], [0x109])         # places explosions, no stages

    def test_weapons(self):
        self.assertEqual(self.lists["COTrapWeaponList"], [0x200])
        self.assertEqual(self.lists["COMineList"], [0x202, 0x203])

    def test_scripts_point_at_the_lists(self):
        hit, near = make_coreout.traphit_gek(), make_coreout.trapnear_gek()
        for name, text in (("COTrapWeaponList", hit), ("COMineList", hit), ("COTrapList", hit),
                           ("COTrapBlastList", near), ("COTrapPlaceList", near), ("COTrapHurtList", near)):
            self.assertIn(f'"{esp.ID[name] & 0xFFFFFF:06X}"', text, name)
        for text in (hit, near, make_coreout.trapadd_gek(), make_coreout.UDF["TrapDmg.gek"],
                     make_coreout.UDF["TrapHurt.gek"]):
            old.check(text)
        self.assertNotIn("\\\\", make_coreout.UDF["TrapDmg.gek"])


if __name__ == "__main__":
    unittest.main()
