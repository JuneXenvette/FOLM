"""fo3convert - convert a Fallout 3 plugin so it runs in Tale of Two Wastelands (the New Vegas engine).

Everything is derived from the player's own files, nothing from TTW's conversion package or xEdit:
- Which fields hold FormIDs: learned by comparing the player's original Fallout3.esm (Fallout 3's Data
  folder) with the TTW-built Fallout3.esm (New Vegas's Data folder). TTW moved every Fallout 3 record
  to master index 06, so a field whose value changed from 00xxxxxx to 06xxxxxx is a FormID field. Plus
  a short hand-written list (MANUAL_FIELDS) for fields Fallout3.esm rarely uses.
- Where each Fallout 3 form lives in TTW: kept in Fallout3.esm (most), the same form in FalloutNV.esm
  (TTW points many Fallout 3 references at New Vegas's copy), hardcoded forms (below 0x800) in
  FalloutNV.esm, and anything else by editor ID across TTW's masters.
- Record layouts that differ (ARMO DNAM, IDLE DATA, CELL XCLC): learned the same way.
- Script bytecode: vanilla opcodes are identical in both games (checked: 968 of 969 Fallout3.esm scripts
  compile to the same bytes in TTW). FOSE opcodes are swapped for their xNVSE twins in place (same
  size, so nothing moves); see `swap_opcodes`.

convert() handles the plugin's own records fully; overrides of Fallout 3 records go through the caller's
`keep_override`, because old Fallout 3 mods often carry accidental edits ("dirty" records) that would
undo TTW's fixes. Kept overrides are rebased on TTW's own record: only the subrecords the mod changed
(compared with the original Fallout 3 record) are applied.
"""

import collections
import json
import os
import struct

from .esp import Group, Plugin, Record, Subrecord, build_subrecords

TTW_ESM = "TaleOfTwoWastelands.esm"
HARDCODED = 0x800
COMPRESSED = 0x00040000

# FormID fields the learning can miss (rare in Fallout3.esm). (record type or b"*", subrecord, offset)
_ZERO = [b"SCRI", b"SCRO", b"EITM", b"REPL", b"BIPL", b"XOWN", b"XEZN", b"XEMI", b"XTEL", b"XESP", b"TPLT",
         b"PKID", b"CNTO", b"EFID", b"QSTI", b"TCLT", b"TCLF", b"TPIC", b"XLKR", b"XMRC"]
MANUAL_FIELDS = {(b"*", s, 0) for s in _ZERO}
MANUAL_FIELDS |= {(b"REFR", b"NAME", 0), (b"ACHR", b"NAME", 0), (b"ACRE", b"NAME", 0), (b"INFO", b"NAME", 0),
                  (b"INFO", b"PNAM", 0), (b"INFO", b"SNAM", 0), (b"INFO", b"ANAM", 0), (b"INFO", b"TRDT", 16),
                  (b"ACTI", b"SNAM", 0), (b"ACTI", b"RNAM", 0), (b"ACTI", b"WNAM", 0), (b"ASPC", b"SNAM", 0),
                  (b"ANIO", b"DATA", 0), (b"IDLE", b"ANAM", 0), (b"IDLE", b"ANAM", 4), (b"FACT", b"XNAM", 0),
                  (b"CONT", b"SNAM", 0), (b"CONT", b"QNAM", 0), (b"ALCH", b"ENIT", 8), (b"ALCH", b"ENIT", 16),
                  (b"QUST", b"QSTA", 0), (b"PACK", b"TNAM", 0)}
MANUAL_FIELDS |= {(b"NPC_", s, 0) for s in (b"RNAM", b"CNAM", b"HNAM", b"ENAM", b"VTCK", b"PNAM", b"ZNAM",
                                            b"INAM", b"SNAM")}
MANUAL_FIELDS |= {(b"WEAP", s, 0) for s in (b"NAM0", b"INAM", b"WNAM", b"SNAM", b"XNAM", b"NAM7", b"TNAM",
                                            b"NAM6", b"UNAM", b"NAM9", b"NAM8", b"YNAM", b"ZNAM")}
MANUAL_FIELDS |= {(b"MGEF", b"DATA", o) for o in (8, 24, 32, 36, 40, 44, 48, 52)}
# Condition functions whose first parameter is a form (beyond what the learning finds).
CTDA_FORM_P1 = {1, 5, 32, 45, 47, 53, 56, 58, 59, 60, 67, 68, 69, 71, 72, 73, 74, 79, 84, 132, 136, 161, 182,
                223, 230, 310, 372, 382, 427, 446, 449, 515, 546}
CTDA_FORM_P2 = {230}


def _edid(r):
    for s in r.subrecords:
        if s.type == b"EDID":
            return s.data.rstrip(b"\0").decode("cp1252")
    return ""


def _sub(r, typ):
    return next((s.data for s in r.subrecords if s.type == typ), None)


# ---------------------------------------------------------------------------------------------- learning

def _pairs(orig, ttw):
    ti = len(ttw.masters)
    o = {(r.type, r.form_id & 0xFFFFFF): r for r in orig.records()}
    for r in ttw.records():
        if r.form_id >> 24 == ti:
            a = o.get((r.type, r.form_id & 0xFFFFFF))
            if a is not None:
                yield a, r


def _words(a, b):
    occ_a, occ_b = collections.defaultdict(list), collections.defaultdict(list)
    for s in a.subrecords:
        occ_a[s.type].append(s.data)
    for s in b.subrecords:
        occ_b[s.type].append(s.data)
    for st, la in occ_a.items():
        for da, db in zip(la, occ_b.get(st, [])):
            if len(da) != len(db) or len(da) < 4:
                continue
            fn = struct.unpack_from("<H", da, 8)[0] if st == b"CTDA" and len(da) >= 12 else None
            for off in range(0, len(da) - 3, 4):
                va, = struct.unpack_from("<I", da, off)
                vb, = struct.unpack_from("<I", db, off)
                yield (a.type, st, off if fn is None else (off, fn)), va, vb


def learn(orig_fo3, ttw_fo3, cache=None):
    """FormID field positions and TTW's own choice for each Fallout 3 form it references. Takes a minute
    or two (both masters are read in full); cached in `cache` (JSON) keyed by the two files' sizes."""
    key = [os.path.getsize(orig_fo3), os.path.getsize(ttw_fo3)]
    if cache and os.path.exists(cache):
        with open(cache) as f:
            c = json.load(f)
        if c.get("key") == key:
            return ({_unkey(k) for k in c["fields"]}, {int(k): v for k, v in c["choice"].items()})
    orig, ttw = Plugin.load(orig_fo3), Plugin.load(ttw_fo3)
    ti = len(ttw.masters)
    pairs = list(_pairs(orig, ttw))
    keep = collections.Counter()
    for a, b in pairs:
        for k, va, vb in _words(a, b):
            if va >= HARDCODED and va >> 24 == 0 and vb == (ti << 24 | va):
                keep[k] += 1
    fields = {k for k, n in keep.items() if n >= 2}      # a data field never changes 00xxxxxx -> 06xxxxxx
    seen = collections.defaultdict(collections.Counter)
    for a, b in pairs:
        for k, va, vb in _words(a, b):
            if k in fields and va and va >> 24 == 0:
                seen[va][vb] += 1
    choice = {va: c.most_common(1)[0][0] for va, c in seen.items()}
    if cache:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "w") as f:
            json.dump({"key": key, "fields": [_tokey(k) for k in fields], "choice": choice}, f)
    return fields, choice


def _tokey(k):
    t, s, o = k
    return [t.decode(), s.decode(), list(o) if isinstance(o, tuple) else o]


def _unkey(k):
    t, s, o = k
    return (t.encode(), s.encode(), tuple(o) if isinstance(o, list) else o)


# ---------------------------------------------------------------------------------------------- resolving

class Ttw:
    """The player's TTW masters, read once and kept small: FormIDs and editor IDs per master."""

    def __init__(self, nv_data, orig_fo3):
        self.data = nv_data
        self.order = Plugin.load(os.path.join(nv_data, TTW_ESM)).masters + [TTW_ESM]
        self.ids, self.edids = {}, {}               # master -> set of low ids / lowercased edid -> low id
        for m in self.order:
            p = Plugin.load(os.path.join(nv_data, m))
            own = len(p.masters)
            ids, eds = set(), {}
            for r in p.records():
                if r.form_id >> 24 == own:
                    ids.add(r.form_id & 0xFFFFFF)
                    e = _edid(r).lower()
                    if e:
                        eds.setdefault(e, r.form_id & 0xFFFFFF)
            self.ids[m], self.edids[m] = ids, eds
            del p
        self.orig = {r.form_id & 0xFFFFFF: (r.type, _edid(r)) for r in Plugin.load(orig_fo3).records()}

    def resolve(self, low, choice):
        """(master, low id) in TTW for Fallout 3 form `low`, or (None, low) if it's gone."""
        if low < HARDCODED:
            return "FalloutNV.esm", low
        ti = self.order.index("Fallout3.esm")
        c = choice.get(low)
        if c is not None:
            idx = c >> 24
            if idx <= ti:
                return self.order[idx], c & 0xFFFFFF
        if low in self.ids["Fallout3.esm"]:
            return "Fallout3.esm", low
        e = self.orig.get(low, (None, ""))[1].lower()
        if low in self.ids["FalloutNV.esm"] and e and self.edids["FalloutNV.esm"].get(e) == low:
            return "FalloutNV.esm", low
        if e:
            for m in reversed(self.order):
                for cand in (e, e + "dc"):
                    if cand in self.edids[m]:
                        return m, self.edids[m][cand]
        return None, low


# ---------------------------------------------------------------------------------------------- bytecode

def walk_bytecode(b):
    """(offset of the opcode, opcode, in expression) for each command call in compiled script `b`."""
    i, n = 0, len(b)
    while i + 4 <= n:
        op, ln = struct.unpack_from("<HH", b, i)
        if op == 0x1C:                                   # "ref." prefix: 1C 00 <ref index>
            i += 4
            continue
        if op in (0x15, 0x16, 0x18):                     # set / if / elseif carry an expression
            body = b[i + 4:i + 4 + ln]
            for j in range(len(body) - 4):
                if body[j] == 0x58:                      # 'X' = function call inside an expression
                    o2, plen = struct.unpack_from("<HH", body, j + 1)
                    if o2 >= 0x1000 and j + 5 + plen <= len(body):
                        yield i + 4 + j + 1, o2, True
        elif op >= 0x1000:
            yield i, op, False
        i += 4 + ln


def swap_opcodes(b, table, report, where):
    """Rewrite extender opcodes in compiled script `b` by `table` {old: new}; unknown ones are reported."""
    out = bytearray(b)
    for off, op, _ in walk_bytecode(b):
        if op < 0x1400:
            continue
        if op in table:
            struct.pack_into("<H", out, off, table[op])
        else:
            report["unknown opcodes"].append(f"{where}: {op:#06x}")
    return bytes(out)


# ---------------------------------------------------------------------------------------------- converting

class Converter:
    def __init__(self, ttw, fields, choice, opcodes, report=None):
        self.ttw, self.fields, self.choice, self.opcodes = ttw, fields | MANUAL_FIELDS, choice, opcodes
        self.report = report or collections.defaultdict(list)

    def setup(self, plugin, converted_names):
        """Master mapping for `plugin` (Fallout 3 format). converted_names: plugins converted earlier, which
        become masters under their own names."""
        self.src_masters = plugin.masters
        self.src_own = len(plugin.masters)
        extra = [m for m in plugin.masters if m in converted_names]
        self.out_masters = self.ttw.order + extra
        self.out_own = len(self.out_masters)
        self.used = set()

    def remap(self, v, where):
        if v == 0:
            return 0
        idx, low = v >> 24, v & 0xFFFFFF
        if idx == self.src_own:
            return (self.out_own << 24) | low
        if idx > self.src_own:
            self.report["bad FormIDs"].append(f"{where}: {v:08X}")
            return v
        m = self.src_masters[idx]
        if m == "Fallout3.esm":
            m2, low2 = self.ttw.resolve(low, self.choice)
            if m2 is None:
                self.report["missing in TTW"].append(f"{where}: Fallout3.esm {low:06X} {self.ttw.orig.get(low, ('', ''))[1]}")
                m2, low2 = "Fallout3.esm", low
        elif m in self.out_masters:
            m2, low2 = m, low
        else:
            self.report["unsupported masters"].append(m)
            return v
        self.used.add(m2)
        return (self.out_masters.index(m2) << 24) | low2

    def _is_field(self, rtype, st, off, fn=None):
        k = (rtype, st, off if fn is None else (off, fn))
        return k in self.fields or (b"*", st, off) in self.fields

    def sub(self, rtype, s, where):
        d = bytearray(s.data)
        st = s.type
        if st == b"CTDA" and len(d) >= 28:
            typ, = struct.unpack_from("<B", d, 0)
            fn, = struct.unpack_from("<H", d, 8)
            run, = struct.unpack_from("<I", d, 20)
            offs = []
            if typ & 0x04:
                offs.append(4)                           # compared with a global
            if fn in CTDA_FORM_P1 or self._is_field(rtype, st, 12, fn):
                offs.append(12)
            if fn in CTDA_FORM_P2 or self._is_field(rtype, st, 16, fn):
                offs.append(16)
            if run == 2:
                offs.append(24)                          # run on a reference
            for o in offs:
                v, = struct.unpack_from("<I", d, o)
                struct.pack_into("<I", d, o, self.remap(v, where))
        elif st == b"MODS" and len(d) >= 4:              # alternate textures: count, then name/texture/index
            n, = struct.unpack_from("<I", d, 0)
            o = 4
            for _ in range(n):
                ln, = struct.unpack_from("<I", d, o)
                o += 4 + ln
                v, = struct.unpack_from("<I", d, o)
                struct.pack_into("<I", d, o, self.remap(v, where))
                o += 8
        elif st not in (b"SCDA", b"SCTX", b"EDID", b"FULL", b"DESC", b"NAM1", b"NAM2", b"MODL", b"MOD2",
                        b"MOD3", b"MOD4", b"ICON", b"ICO2", b"MICO", b"MIC2", b"ITXT", b"MODT", b"MO2T",
                        b"MO3T", b"MO4T", b"NIFT", b"NIFZ"):
            for off in range(0, len(d) - 3, 4):
                if self._is_field(rtype, st, off):
                    v, = struct.unpack_from("<I", d, off)
                    struct.pack_into("<I", d, off, self.remap(v, where))
        # layouts that differ between the games (learned from Fallout3.esm vs TTW's)
        if rtype == b"ARMO" and st == b"DNAM" and len(d) == 4:
            d += b"\0" * 8                               # + Damage Threshold (0) and unused
        elif rtype == b"IDLE" and st == b"DATA" and len(d) == 8:
            d = d[:6]
        elif rtype == b"CELL" and st == b"XCLC" and len(d) == 12:
            d = d[:8]
        elif rtype == b"WEAP" and st == b"DNAM" and len(d) == 136:
            self.report["needs New Vegas weapon data"].append(where)
        elif st == b"SCDA":
            d = bytearray(swap_opcodes(bytes(d), self.opcodes, self.report, where))
        return Subrecord(st, bytes(d))

    def record(self, r, new_id=None):
        where = f"{r.type.decode()} {_edid(r) or format(r.form_id, '08X')}"
        subs = [self.sub(r.type, s, where) for s in r.subrecords]
        fid = new_id if new_id is not None else self.remap(r.form_id, where)
        return Record(r.type, r.flags & ~COMPRESSED, fid, r.vc1, 15, r.vc2, build_subrecords(subs))

    def group_label(self, g):
        if g.group_type in (1, 6, 7, 8, 9, 10):          # labels holding a FormID (world, cell, topic)
            v, = struct.unpack("<I", g.label)
            return struct.pack("<I", self.remap(v, f"group {g.group_type}"))
        return g.label

    def header(self, plugin, description):
        subs = [Subrecord(b"HEDR", struct.pack("<fII", 1.34, sum(1 for _ in plugin.records()),
                                               struct.unpack_from("<I", _sub(plugin.header, b"HEDR"), 8)[0])),
                Subrecord(b"CNAM", (_sub(plugin.header, b"CNAM") or b"\0")),
                Subrecord(b"SNAM", description.encode("cp1252") + b"\0")]
        for m in self.out_masters:
            subs += [Subrecord(b"MAST", m.encode() + b"\0"), Subrecord(b"DATA", b"\0" * 8)]
        h = plugin.header
        return Record(b"TES4", h.flags, 0, 0, 15, 0, build_subrecords(subs))


def rebase(conv, mod_rec, orig_rec, ttw_rec, union=(b"QSTI",)):
    """The mod's change to a Fallout 3 record, on top of TTW's version of it. If TTW left the record as
    Fallout 3 had it, the mod's record is used as is. Otherwise only the subrecord types the mod changed
    (compared with the original) are applied to TTW's record, with repeated `union` subrecords merged;
    that is only done for records without interleaved repeats (INFO responses, for one, are), and for
    anything else TTW's record is kept and the clash reported."""
    m, o = conv.record(mod_rec), conv.record(orig_rec)
    seq = lambda r: [(s.type, s.data) for s in r.subrecords]  # noqa: E731
    if seq(o) == seq(ttw_rec):
        return Record(m.type, m.flags & ~COMPRESSED, ttw_rec.form_id, m.vc1, 15, m.vc2, build_subrecords(m.subrecords))
    types = [s.type for s in ttw_rec.subrecords]
    interleaved = any(types.index(x) != i and types[i - 1] != x for i, x in enumerate(types) if i)
    if ttw_rec.type not in (b"NPC_", b"REFR", b"ACHR", b"DIAL", b"CELL") or interleaved:
        conv.report["kept TTW's record (TTW changed it too)"].append(f"{ttw_rec.type.decode()} {_edid(ttw_rec)}")
        return ttw_rec
    groups = lambda r: {t: [s.data for s in r.subrecords if s.type == t] for t in dict.fromkeys(  # noqa: E731
        s.type for s in r.subrecords)}
    gm, go, gt = groups(m), groups(o), groups(ttw_rec)
    for t in set(gm) | set(go):
        if gm.get(t) == go.get(t):
            continue
        if t in union:
            gt[t] = list(dict.fromkeys(gt.get(t, []) + [x for x in gm.get(t, []) if x not in go.get(t, [])]))
        elif t in gm:
            gt[t] = gm[t]
        else:
            gt.pop(t, None)
    order = list(dict.fromkeys(types + [t for t in gm if t not in types]))
    subs = [Subrecord(t, d) for t in order for d in gt.get(t, [])]
    return Record(ttw_rec.type, ttw_rec.flags & ~COMPRESSED, ttw_rec.form_id, ttw_rec.vc1, 15, ttw_rec.vc2,
                  build_subrecords(subs))


def fetch(nv_data, order, form_ids, report):
    """TTW's winning version of each FormID (FormIDs over `order`): {form id: Record}. A copy is only
    exact when the master's own list is a prefix of `order` (FalloutNV, Fallout3.esm and its DLCs, TTW);
    a winner from any other master (the New Vegas DLCs list only FalloutNV.esm) is reported, not copied."""
    want = collections.defaultdict(set)
    for f in form_ids:
        want[order[f >> 24]].add(f & 0xFFFFFF)
    found = {}
    for m in order:
        p = Plugin.load(os.path.join(nv_data, m))
        names = p.masters + [m]
        exact = names == order[:len(names)]
        for r in p.records():
            owner = names[r.form_id >> 24]
            low = r.form_id & 0xFFFFFF
            if low in want.get(owner, ()):
                g = (order.index(owner) << 24) | low
                if exact:
                    found[g] = Record(r.type, r.flags, g, r.vc1, r.form_version, r.vc2, r.raw)
                else:
                    report["winner in a master we can't copy from"].append(f"{m}: {g:08X}")
        del p
    return found
