#!/usr/bin/env python3
"""Build "True Difficulty.esp": difficulty decides how hard the wasteland hits you, and high-level NPCs
stop being bullet sponges. Only game settings (GMST), so it's safe to add to or remove from a save.

What it changes, and why:
- How much damage you TAKE climbs with the difficulty (fDiffMultHPToPC*): enough to make you careful,
  not instant death. At high level your own health is large (100 + Endurance x 20 + 5 per level), so
  the multipliers are higher than vanilla's.
- How much damage you DEAL drops more slowly than vanilla (fDiffMultHPByPC*): vanilla halves your
  damage on Very Hard, which is what makes enemies spongy there.
- NPCs get 2 health per level instead of 5 (fAVDNPCHealthLevelMult). Many NPCs level with you with no
  cap; at level 150 a raider had about 880 health in vanilla, now about 430.

The difficulty settings are built into the game (no plugin has them), so they're added as new settings
by name, like every GMST mod does. Usage: make_true_difficulty.py OUTPUT_ESP
"""

import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from folm_core.esp import Group, Plugin, Record, Subrecord, build_subrecords  # noqa: E402

VERSION = "1.0"
#                      setting                    value   vanilla
SETTINGS = [("fDiffMultHPToPCVE",     0.75),   # 0.5   damage you take
            ("fDiffMultHPToPCE",      1.25),   # 0.75
            ("fDiffMultHPToPCN",      1.75),   # 1.0
            ("fDiffMultHPToPCH",      2.25),   # 1.5
            ("fDiffMultHPToPCVH",     3.0),    # 2.0
            ("fDiffMultHPByPCVE",     1.5),    # 2.0   damage you deal
            ("fDiffMultHPByPCE",      1.25),   # 1.5
            ("fDiffMultHPByPCN",      1.0),    # 1.0
            ("fDiffMultHPByPCH",      0.9),    # 0.75
            ("fDiffMultHPByPCVH",     0.8),    # 0.5
            ("fAVDNPCHealthLevelMult", 2.0)]   # 5.0   NPC health per level

MASTERS = ["FalloutNV.esm"]
FIRST_ID = 0x01000800                      # own records: index 01 (after the one master)
FORM_VERSION = 15                          # New Vegas


def header(n):
    subs = [Subrecord(b"HEDR", struct.pack("<fII", 1.34, n, (FIRST_ID & 0xFFFFFF) + n)),
            Subrecord(b"CNAM", b"FOLM Team\0"),
            Subrecord(b"SNAM", (f"True Difficulty {VERSION}: the difficulty setting decides how hard the "
                                "wasteland hits you; high-level NPCs are no longer bullet sponges. "
                                "Game settings only.\0").encode())]
    for m in MASTERS:
        subs += [Subrecord(b"MAST", m.encode() + b"\0"), Subrecord(b"DATA", b"\0" * 8)]
    return Record(b"TES4", 0, 0, 0, FORM_VERSION, 0, build_subrecords(subs))


def gmst(i, name, value):
    subs = [Subrecord(b"EDID", name.encode() + b"\0"), Subrecord(b"DATA", struct.pack("<f", value))]
    return Record(b"GMST", 0, FIRST_ID + i, 0, FORM_VERSION, 0, build_subrecords(subs))


def main(dst):
    g = Group(b"GMST", 0, 0, 0, 0, 0)
    g.children += [gmst(i, n, v) for i, (n, v) in enumerate(SETTINGS)]
    Plugin(header(len(SETTINGS)), [g], name=os.path.basename(dst)).save(dst)
    p = Plugin.load(dst)                    # read it back and check it
    got = {}
    for r in p.records():
        e = next(s.data for s in r.subrecords if s.type == b"EDID").rstrip(b"\0").decode()
        got[e] = struct.unpack("<f", next(s.data for s in r.subrecords if s.type == b"DATA"))[0]
    assert p.masters == MASTERS and got == {n: struct.unpack("<f", struct.pack("<f", v))[0] for n, v in SETTINGS}
    print(f"Wrote {dst}: {len(got)} settings, masters {p.masters}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
