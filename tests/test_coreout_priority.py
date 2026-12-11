"""The CoreOut-wins patch (tools/make_coreout_priority.py): CoreOut's changes win, other plugins' changes stay on top."""
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import make_coreout_priority as prio  # noqa: E402
from folm_core.esp import Group, Plugin, Record, Subrecord, build_subrecords  # noqa: E402


def z(s):
    return s.encode() + b"\0"


def plugin(path, masters, records):
    hs = [Subrecord(b"HEDR", struct.pack("<fII", 1.34, len(records), 0x800))]
    for m in masters:
        hs += [Subrecord(b"MAST", z(m)), Subrecord(b"DATA", b"\0" * 8)]
    groups = {}
    for typ, fid, subs in records:
        r = Record(typ, 0, fid, 0, 15, 0, build_subrecords([Subrecord(t, v) for t, v in subs]))
        groups.setdefault(typ, Group(typ, 0, 0, 0, 0, 0)).children.append(r)
    Plugin(Record(b"TES4", 0, 0, 0, 15, 0, build_subrecords(hs)), list(groups.values())).save(path)


def perk(icon, value, desc="Base."):
    return [(b"EDID", z("TestPerk")), (b"FULL", z("Test")), (b"DESC", z(desc)), (b"ICON", z(icon)),
            (b"DATA", bytes([0, 2, 1, 1, 0])), (b"PRKE", bytes([2, 0, 0])), (b"DATA", bytes([0x17, 3, 1])),
            (b"EPFT", b"\x01"), (b"EPFD", struct.pack("<f", value)), (b"PRKF", b"")]


def effect(mgef, conds=()):
    out = [(b"EFID", struct.pack("<I", mgef)), (b"EFIT", struct.pack("<IIIIi", 4, 0, 0, 0, -1))]
    for fn, param in conds:
        out.append((b"CTDA", struct.pack("<B3sfHHIII", 0, b"\0\0\0", 1.0, fn, 0, param, 0, 0)))
    return out


class PriorityPatch(unittest.TestCase):
    def build(self, load):
        """load: [(name, masters, records)] in load order; returns the patch's records by low id and its masters."""
        d = tempfile.mkdtemp()
        for name, masters, records in load:
            plugin(os.path.join(d, name), masters, records)
        txt = os.path.join(d, "plugins.txt")
        with open(txt, "w") as f:
            f.write("".join(f"*{name}\n" for name, _, _ in load))
        out = os.path.join(d, "Priority.esp")
        prio.main(txt, out, [d])
        p = Plugin.load(out)
        return {r.form_id & 0xFFFFFF: r for r in p.records()}, p.masters

    def test_coreout_value_wins_later_icon_stays(self):
        recs, masters = self.build([
            ("Base.esm", [], [(b"PERK", 0x000100, perk("base.dds", 1.0))]),
            ("CoreOut.esp", ["Base.esm"], [(b"PERK", 0x000100, perk("base.dds", 1.25, "CoreOut."))]),
            ("Icons.esp", ["Base.esm"], [(b"PERK", 0x000100, perk("new.dds", 1.0))]),
        ])
        subs = {s.type: s.data for s in recs[0x100].subrecords}
        self.assertEqual(subs[b"ICON"], z("new.dds"))                       # the icon mod's change stays
        self.assertEqual(subs[b"DESC"], z("CoreOut."))                      # CoreOut's text wins
        self.assertEqual(struct.unpack("<f", subs[b"EPFD"])[0], 1.25)       # CoreOut's number wins
        self.assertEqual(masters, ["Base.esm", "CoreOut.esp"])

    def test_nothing_written_when_coreout_already_wins(self):
        recs, _ = self.build([
            ("Base.esm", [], [(b"PERK", 0x000100, perk("base.dds", 1.0))]),
            ("Icons.esp", ["Base.esm"], [(b"PERK", 0x000100, perk("new.dds", 1.0))]),
            ("CoreOut.esp", ["Base.esm"], [(b"PERK", 0x000100, perk("base.dds", 1.25))]),
        ])
        # CoreOut loads last, but Icons' icon is lost today: the patch still writes the merged record
        self.assertEqual({s.type: s.data for s in recs[0x100].subrecords}[b"ICON"], z("new.dds"))

    def test_untouched_override_is_left_alone(self):
        recs, _ = self.build([
            ("Base.esm", [], [(b"PERK", 0x000100, perk("base.dds", 1.0))]),
            ("Icons.esp", ["Base.esm"], [(b"PERK", 0x000100, perk("new.dds", 1.0))]),
            ("CoreOut.esp", ["Base.esm"], [(b"PERK", 0x000200 | 0x01000000, perk("x.dds", 2.0))]),
        ])
        self.assertEqual(recs, {})                                          # CoreOut doesn't touch 000100

    def test_effects_merge_one_by_one(self):
        """CoreOut adds an effect; a later fix adds a condition to the first one (TTW Additional Perks on the
        water spells): both stay, and the condition's form id points at the fix's own plugin."""
        spel = lambda effs: [(b"EDID", z("Water")), (b"SPIT", b"\0" * 16)] + effs
        recs, masters = self.build([
            ("Base.esm", [], [(b"SPEL", 0x000300, spel(effect(0x10) + effect(0x11)))]),
            ("CoreOut.esp", ["Base.esm"], [(b"SPEL", 0x000300, spel(effect(0x10) + effect(0x11) + effect(0x01000900)))]),
            ("Fix.esp", ["Base.esm"], [(b"SPEL", 0x000300, spel(effect(0x10, [(449, 0x01000500)]) + effect(0x11)))]),
        ])
        self.assertEqual(masters, ["Base.esm", "CoreOut.esp", "Fix.esp"])
        subs = [(s.type, s.data) for s in recs[0x300].subrecords]
        efids = [struct.unpack("<I", v)[0] for t, v in subs if t == b"EFID"]
        self.assertEqual(efids, [0x10, 0x11, 0x01000900])                   # CoreOut's added effect, its own index
        ctda = [v for t, v in subs if t == b"CTDA"]
        self.assertEqual(len(ctda), 1)
        self.assertEqual(struct.unpack_from("<I", ctda[0], 12)[0], 0x02000500)  # Fix.esp is master 2 here
        self.assertEqual([t for t, _ in subs].index(b"CTDA"), 4)            # on the first effect

    def test_inactive_plugins_are_skipped(self):
        d = tempfile.mkdtemp()
        txt = os.path.join(d, "plugins.txt")
        with open(txt, "w") as f:
            f.write("# comment\n*A.esp\nB.esp\n")
        for n in ("A.esp", "B.esp"):
            open(os.path.join(d, n), "wb").close()
        self.assertEqual(list(prio.load_order(txt, [d], "Out.esp")), ["a.esp"])


if __name__ == "__main__":
    unittest.main()
