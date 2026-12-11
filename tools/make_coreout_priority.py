#!/usr/bin/env python3
"""Build "FOLM CoreOut Priority.esp": CoreOut's record changes win over the plugins that would undo them.

Why (user, 2026-12-11): icon and UI mods that load after CoreOut.esp carry the vanilla copy of a perk to change its
icon, and the game takes the last copy, so CoreOut's change to it is silently lost (VK's Extra Icons DLC did that to
Day Tripper). The rule: **CoreOut always wins**, unless the other change is super important (then it's handled by
hand). And what the other plugins changed that CoreOut didn't touch (the icon, a description, YUPTTW's fixes from
before CoreOut) is kept on top.

How: for every record CoreOut.esp overrides (not its own new forms) that another plugin in the load order also
overrides, the record is cut into parts (a subrecord type, or a whole section: a perk's entries, an item's effects,
a script). The base is the copy CoreOut started from: the last of CoreOut's own masters that has the record. Each
part then comes from CoreOut if CoreOut changed it from the base; otherwise from the last plugin (load order) that
changed it; otherwise from the base. The patch carries the merged record when it differs from the copy that wins
today. Form ids inside parts are translated between the plugins' master lists; a part this script can't read the
form ids of is never taken from another plugin (CoreOut's or the base's copy stays) and is listed.

Record types FOLM's Conflict Patch already merges (cells, references, NPCs, races, armor, dialogue lines, leveled
lists...) are left to it, so the two patches never fight. Load this patch last, after the Conflict Patch.

usage: make_coreout_priority.py [--mod-order MOD_ORDER_TXT MODS_DIR] PLUGINS_TXT OUTPUT_ESP [DATA_DIR...]
  --mod-order: a mod manager's mod list ("+name" = on, the top one wins a shared file: NVForever's and MO2's
  format) and the folder holding those mod folders; plugins are looked for in the enabled mods, top first.
  DATA_DIR: folders holding plugins directly (the game's Data folder), searched after the mods.
  The output's own name and the FOLM Merge Fix / Conflict Patch builds are never sources.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from folm_core.esp import Group, Plugin, Record, Subrecord, build_subrecords, read_masters  # noqa: E402

COREOUT = "coreout.esp"
FORM_VERSION = 15
# left to the Conflict Patch (its TYPES and PARENTS) and the Merge Fix (form lists): FOLM-personal/patches
CONFLICT_PATCH_TYPES = {b"CELL", b"REFR", b"ACHR", b"ACRE", b"LVLC", b"LVLN", b"LVLI", b"NPC_", b"CREA", b"ARMO",
                        b"INFO", b"RACE", b"STAT", b"SCOL", b"TREE", b"ACTI", b"MSTT", b"WRLD", b"DIAL", b"NAVM",
                        b"FLST"}                       # FLST: the Merge Fix merges form lists
NEVER_SOURCES = ("folm merge fix", "folm conflict patch")
# sections taken as one part: from the first of these subrecords to the end of the record
SECTION_START = {b"PERK": b"PRKE", b"ALCH": b"EFID", b"INGR": b"EFID", b"SPEL": b"EFID", b"ENCH": b"EFID"}
WHOLE = {b"SCPT"}                       # a compiled script: all or nothing
NO_IDS = [b"SPIT", b"EDID", b"FULL", b"DESC", b"ICON", b"MICO", b"MODL", b"MODT", b"MODS", b"OBND", b"EFIT", b"EPFT",
          b"EPF2", b"EPF3", b"PRKF", b"PRKC", b"PRKE", b"SCHR", b"SCDA", b"SCTX", b"SCRV", b"SLSD", b"SCVR",
          b"ETYP", b"FNAM", b"FLTV", b"ITXT", b"INAM", b"DNAM", b"TNAM"]
# where the form ids are, by subrecord type (byte offsets of 4-byte form ids); CTDA, DATA in perk entries and EPFD
# are worked out by ids() below
IDS = {t: [] for t in NO_IDS}
IDS.update({t: [0] for t in (b"SCRI", b"EFID", b"SCRO", b"YNAM", b"ZNAM", b"SNAM", b"XNAM", b"CNTO", b"QNAM",
                             b"ONAM", b"RNAM", b"ANAM", b"BNAM", b"LNAM", b"NAM0", b"NAM1", b"NAM2", b"NAM3",
                             b"WNAM", b"CNAM", b"EITM", b"REPL", b"BIPL", b"VNAM", b"PNAM", b"KNAM")})
# these types' DATA hold no form ids: their DATA can come from another plugin
DATA_NO_IDS = {b"ALCH", b"PERK", b"CHAL", b"MESG", b"GLOB", b"MISC", b"KEYM", b"BOOK", b"WEAP", b"AMMO", b"CONT"}
ENIT_IDS = [8, 16]                      # ALCH ENIT: withdrawal effect, consume sound


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


class Unreadable(Exception):
    pass


def ctda_ids(v, nm):
    """Form ids of a condition: the two parameters when they can be one (an int parameter below 0x01000000 belongs to
    no master but FalloutNV.esm, index 0 in every plugin here, so it's left as it is), the reference when the
    condition runs on one, the comparison value when it's a global."""
    out = []
    for o in (12, 16):
        f = u32(v, o)
        if f >> 24 and f >> 24 < nm:
            out.append(o)
    if len(v) >= 28 and u32(v, 20) == 2:
        out.append(24)
    if v[0] & 0x04:
        out.append(4)
    return out


def ids(rtype, subs, nm):
    """For each subrecord of a part, its form id offsets; Unreadable when a type isn't known."""
    out, prke, epft = [], None, None
    for t, v in subs:
        if t == b"CTDA":
            offs = ctda_ids(v, nm)
        elif t == b"PRKE":
            prke, offs = v[0], []
        elif t == b"EPFT":
            epft, offs = v[0], []
        elif t == b"DATA" and rtype == b"PERK" and prke is not None:
            offs = [0] if prke in (0, 1) else []          # quest stage / ability; entry points have no ids here
        elif t == b"EPFD":
            offs = [0] if epft in (3, 4, 5) else []       # leveled item, spell, activate: a form
        elif t == b"ENIT" and rtype == b"ALCH":
            offs = ENIT_IDS
        elif t == b"DATA" and rtype in DATA_NO_IDS:
            offs = []
        elif t == b"COED":
            offs = [0]
        elif t in IDS:
            offs = IDS[t]
        else:
            raise Unreadable(t.decode("latin1"))
        out.append([o for o in offs if o + 4 <= len(v)])
    return out


def parts(rec):
    """The record's parts: {name: [(type, data), ...]} in order. A perk's entries and an item's effects are one part
    each (b"+0", b"+1"... by position: an effect is EFID, EFIT and its conditions), so CoreOut changing one effect
    or adding one at the end keeps another plugin's fix to a different effect (YUPTTW's conditions on the water)."""
    subs = [(s.type, s.data) for s in rec.subrecords]
    if rec.type in WHOLE:
        return {b"*": subs}
    out, start, entry = {}, SECTION_START.get(rec.type), None
    for t, v in subs:
        if t == start:
            entry = b"+%d" % sum(1 for n in out if n[:1] == b"+")
        if entry is not None:
            out.setdefault(entry, []).append((t, v))
        else:
            out.setdefault(t, []).append((t, v))
    return out


def to_names(rtype, part, ms):
    """A part with its form ids as (plugin, low id): comparable across plugins."""
    offs = ids(rtype, part, len(ms))
    out = []
    for (t, v), os_ in zip(part, offs):
        refs = []
        for o in os_:
            f = u32(v, o)
            if f == 0:
                continue
            refs.append((o, ms[min(f >> 24, len(ms) - 1)], f & 0xFFFFFF))
        out.append((t, v, tuple(refs)))
    return out


def key(named):
    """Comparison key: the bytes with the form ids blanked, plus the ids by name."""
    k = []
    for t, v, refs in named:
        b = bytearray(v)
        for o, _, _ in refs:
            struct.pack_into("<I", b, o, 0)
        k.append((t, bytes(b), refs))
    return tuple(k)


def encode(named, masters):
    out = []
    for t, v, refs in named:
        b = bytearray(v)
        for o, owner, low in refs:
            struct.pack_into("<I", b, o, (masters.index(owner) << 24) | low)
        out.append(Subrecord(t, bytes(b)))
    return out


def find(name, dirs):
    for d in dirs:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def enabled_mods(mod_order, mods_dir):
    """The enabled mods' folders, highest priority first."""
    out = []
    for line in open(mod_order, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("+") and os.path.isdir(os.path.join(mods_dir, line[1:])):
            out.append(os.path.join(mods_dir, line[1:]))
    return out


def load_order(plugins_txt, dirs, out_name):
    lines = [l.strip() for l in open(plugins_txt, encoding="cp1252") if l.strip() and not l.startswith("#")]
    starred = any(l.startswith("*") for l in lines)          # "*name" = active (newer format); else every line is
    order = [l.lstrip("*") for l in lines if l.startswith("*") or not starred]
    paths = {}
    for name in order:
        low = name.lower()
        if low == out_name.lower() or low.startswith(NEVER_SOURCES):
            continue
        p = find(name, dirs)
        if p:
            paths[low] = (name, p)
    return paths


def main(plugins_txt, out, dirs):
    out_name = os.path.basename(out)
    paths = load_order(plugins_txt, dirs, out_name)
    if COREOUT not in paths:
        sys.exit("CoreOut.esp isn't in the load order")
    order = list(paths)
    co_ms = [m.lower() for m in read_masters(paths[COREOUT][1])]
    loaded = {}

    def plugin(low):
        if low not in loaded:
            p = Plugin.load(paths[low][1])
            ms = [m.lower() for m in p.masters] + [low]
            recs = {}
            for r in p.records():
                if r.type in CONFLICT_PATCH_TYPES or r.type in (b"GRUP", b"TES4"):
                    continue
                recs[(r.type, ms[min(r.form_id >> 24, len(ms) - 1)], r.form_id & 0xFFFFFF)] = r
            loaded[low] = (ms, recs)
        return loaded[low]

    co_ms_full, co_recs = plugin(COREOUT)
    targets = {k: r for k, r in co_recs.items() if k[1] != COREOUT}
    versions = {k: [] for k in targets}            # key -> [(plugin, record, masters)] in load order
    for low in order:
        if low == COREOUT:
            for k, r in targets.items():
                versions[k].append((low, r, co_ms_full))
            continue
        ms, recs = plugin(low)
        for k in targets:
            if k in recs:
                versions[k].append((low, recs[k], ms))

    merged, notes = [], []
    for k, vs in versions.items():
        others = [v for v in vs if v[0] != COREOUT]
        if not others:
            continue
        base = next((v for v in reversed(vs) if v[0] in co_ms), None)
        rest = [v for v in vs if v[0] not in co_ms]            # CoreOut and the non-masters, in load order
        if base is None or not any(v[0] != COREOUT for v in rest):
            continue
        co = next(v for v in rest if v[0] == COREOUT)
        rtype = k[0]
        try:
            bp = {n: to_names(rtype, p, base[2]) for n, p in parts(base[1]).items()}
            cp = {n: to_names(rtype, p, co[2]) for n, p in parts(co[1]).items()}
        except Unreadable as e:
            notes.append(f"{rtype.decode()} {k[1]} {k[2]:06X}: NOT handled, can't read {e} in it (fix by hand)")
            continue
        result, src = {}, {}
        for n in list(cp) + [n for n in bp if n not in cp]:
            b, c = bp.get(n), cp.get(n)
            if (b and key(b)) != (c and key(c)):
                result[n] = c                                   # CoreOut changed it: CoreOut wins
                for low, r, ms in rest:                         # say who else changed it (the user judges)
                    if low == COREOUT:
                        continue
                    try:
                        p = {m: to_names(rtype, q, ms) for m, q in parts(r).items()}.get(n)
                    except Unreadable:
                        continue
                    if (p and key(p)) not in ((b and key(b)), (c and key(c))):
                        notes.append(f"{rtype.decode()} {k[1]} {k[2]:06X}: {n.decode('latin1').lstrip('+')} changed by "
                                     f"CoreOut and {low}: CoreOut's kept")
                continue
            pick = c
            for low, r, ms in rest:
                if low == COREOUT:
                    continue
                try:
                    p = {m: to_names(rtype, q, ms) for m, q in parts(r).items()}.get(n)
                except Unreadable as e:
                    notes.append(f"{rtype.decode()} {k[1]} {k[2]:06X}: {low}'s {n.decode()} left out (can't read {e})")
                    continue
                if (p and key(p)) != (b and key(b)):
                    pick, src[n] = p, low
            result[n] = pick
        for low, r, ms in rest:                                 # parts only other plugins have (added subrecords)
            if low == COREOUT:
                continue
            try:
                for n, q in parts(r).items():
                    if n not in result:
                        result[n] = to_names(rtype, q, ms)
            except Unreadable:
                pass
        ordered = []
        head = [n for n in cp if n[:1] != b"+"] + [n for n in result if n not in cp and n[:1] != b"+"]
        entries = sorted((n for n in result if n[:1] == b"+"), key=lambda n: int(n[1:]))
        for n in head + entries:                                # CoreOut's order, added parts, then the entries
            if result.get(n):
                ordered += result[n]
        merged.append((k, vs[-1], ordered, co, src))

    # masters: every plugin a kept record or form id needs, in load order
    need = {COREOUT}                                    # never loads without CoreOut, always sorts after it
    for k, winner, named, co, src in merged:
        need.add(k[1])
        for _, _, refs in named:
            need.update(o for _, o, _ in refs)
    masters = [low for low in order if low in need]
    groups, kept = {}, 0
    for k, winner, named, co, src in merged:
        wms = winner[2]
        try:
            now = key(sum((to_names(k[0], p, wms) for p in parts(winner[1]).values()), []))
        except Unreadable:
            now = None
        if now == key(named) and winner[0] == COREOUT:
            continue
        if now == key(named):
            continue                                            # the winner already has every part we'd write
        if any(o not in masters for _, o, _ in sum((list(r) for _, _, r in named), [])):
            notes.append(f"{k[0].decode()} {k[1]} {k[2]:06X}: skipped (a form id's plugin isn't loaded)")
            continue
        subs = encode(named, masters)
        fid = (masters.index(k[1]) << 24) | k[2]
        r = Record(k[0], co[1].flags & ~0x00040000, fid, 0, FORM_VERSION, 0, build_subrecords(subs))
        groups.setdefault(k[0], Group(k[0], 0, 0, 0, 0, 0)).children.append(r)
        kept += 1
        notes.append(f"{k[0].decode()} {k[1]} {k[2]:06X} {next((v.decode('latin1').rstrip(chr(0)) for t, v, _ in named if t == b'EDID'), '')}:"
                     f" CoreOut's changes kept over {winner[0]}"
                     + (" + " + ", ".join(f"{n.decode('latin1').lstrip('+')} from {p}" for n, p in src.items()) if src else ""))
    names = {low: paths[low][0] for low in order}
    hsubs = [Subrecord(b"HEDR", struct.pack("<fII", 1.34, kept, 0x800)), Subrecord(b"CNAM", b"FOLM Team\0"),
             Subrecord(b"SNAM", b"CoreOut's record changes win over later plugins; their other changes stay on top. "
                                b"Built by FOLM for this load order: rebuild when plugins change.\0")]
    for m in masters:
        hsubs += [Subrecord(b"MAST", names[m].encode("cp1252") + b"\0"), Subrecord(b"DATA", b"\0" * 8)]
    header = Record(b"TES4", 0, 0, 0, FORM_VERSION, 0, build_subrecords(hsubs))
    Plugin(header, list(groups.values()), name=out_name).save(out)
    for n in notes:
        print(" ", n)
    print(f"wrote {out}: {kept} record(s), {len(masters)} master(s)")
    return kept, notes


if __name__ == "__main__":
    args = sys.argv[1:]
    mods = []
    if args[:1] == ["--mod-order"] and len(args) >= 3:
        mods = enabled_mods(args[1], args[2])
        args = args[3:]
    if len(args) < 2:
        sys.exit(__doc__)
    main(args[0], args[1], mods + args[2:])
