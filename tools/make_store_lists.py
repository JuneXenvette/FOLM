#!/usr/bin/env python3
"""Generate the faction stores' item lists (docs/mods/bear-store.md; user, 2026-12-11): docs/mods/bear-store.tsv (Major
Knight, NCR) and docs/mods/legion-store.tsv (Dale Barton, Legion), from the TTW masters.

What goes in (user): everything of the side, named after it (NCR/Ranger/riot gear, Legion/Centurion/...), the gear
the side's soldiers carry (their leveled lists), Lonesome Road's gear and cut content (the DamWar outfits). Quest
items stay out. Both stores also sell the "grey" uniques and a set of extra uniques.

    tools/make_store_lists.py "<TTW mod folder>"
"""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from folm_core.esp import read_masters, scan  # noqa: E402

NV = ["FalloutNV.esm", "DeadMoney.esm", "HonestHearts.esm", "OldWorldBlues.esm", "LonesomeRoad.esm",
      "GunRunnersArsenal.esm", "CaravanPack.esm", "ClassicPack.esm", "MercenaryPack.esm", "TribalPack.esm"]
SOLDIER = {"trooper", "troop", "troops", "ranger", "rangers", "mp", "soldier", "sergeant", "sgt", "officer",
           "lieutenant", "lt", "captain", "cpt", "capt", "colonel", "col", "major", "general", "private", "pvt",
           "corporal", "cpl", "heavy", "vet", "veteran", "sniper", "engineer", "recruit", "patrol", "recon", "army",
           "squad", "medic", "scout", "military", "grunt", "infantry"}
LEGION_NPC = re.compile(r"legion|legate|centurion|caesar|lanius|praetorian|vexillarius|decanus", re.I)
NOT_LEGION_NPC = re.compile(r"ncr|slave|vulpes|prisoner|captive|crucif|dead", re.I)   # the Legion's slaves and captives
NCR_ITEM = re.compile(r"ncr|ranger|riotgear|riot gear|trooper|salvaged power", re.I)
LEGION_ITEM = re.compile(r"legion|centurion|decanus|praetorian|vexillarius|legate|caesar|87th tribe|explorer hood", re.I)
CIVILIAN = re.compile(r"gambler|trader|merc |brahmin-skin|sunglasses|slave|token kicker|marked beast", re.I)
SIDES = {
    "ncr": dict(names=("ncr", "ranger", "sequoia", "riotgear", "riot gear", "damwar"),
                not_named=("damwarcenturion", "damwarlegion", "damwarenclave", "damwargreatkhan"),
                other=LEGION_ITEM, npc=lambda e, t: "ncr" in e.lower() and t & SOLDIER),
    "legion": dict(names=("legion", "centurion", "praetorian", "vexillarius", "decanus", "legate", "frumentari",
                          "damwarcenturion", "damwarlegion"),
                   not_named=("damwarenclave", "damwargreatkhan"),
                   other=NCR_ITEM, npc=lambda e, t: bool(LEGION_NPC.search(e)) and not NOT_LEGION_NPC.search(e)),
}
# Quest-tied items stay out (user): Boone's things, the 1st Recon beret, the Ranger Battle Armor (a quest's unique)
QUEST = {"HatNCRBoonesBeret", "ArmorNVBoone01", "ArmorNVBoone02", "HatNCR1stReconBeret", "MS18RangerBattlearmor",
         "MS18RangerHelmet"}
# Picked up by the soldier scan but not the side's (civilian or someone else's clothes)
STRAYS = ("MysteriousStranger", "HelmetNVCLCenturion", "OutfitPrewarNegligee", "AuraToken", "WeapNVLegateSword2",
          "WeapKnifeAssassin")   # the last three: a hidden token, and second copies of a sword and a knife
# The NCR's uniques, and the "grey" ones both sides sell (user, 2026-12-11)
NCR_UNIQUES = [("FalloutNV.esm", 0x129A44), ("FalloutNV.esm", 0x1429E1), ("FalloutNV.esm", 0x129254),
               ("FalloutNV.esm", 0x145EC5), ("LonesomeRoad.esm", 0x0046C4), ("LonesomeRoad.esm", 0x00C717),
               ("HonestHearts.esm", 0x010C71), ("HonestHearts.esm", 0x01124D)]
GREY = [("FalloutNV.esm", 0x106FEB), ("FalloutNV.esm", 0x0F062B), ("FalloutNV.esm", 0x1429E2),
        ("HonestHearts.esm", 0x00DD79), ("LonesomeRoad.esm", 0x00885B), ("LonesomeRoad.esm", 0x00885A),
        ("LonesomeRoad.esm", 0x009255)]
# Extra uniques, in both stores (user): Lucky, La Longue Carabine, Paciencia, Big Boomer, Old Glory, then by editor
# id: the Medicine Stick, the Mysterious Stranger's gear, the DamWar Enclave and Khan outfits
EXTRA = [("FalloutNV.esm", 0x0E2C86), ("FalloutNV.esm", 0x0F56F5), ("GunRunnersArsenal.esm", 0x00080C),
         ("FalloutNV.esm", 0x1673CD), ("LonesomeRoad.esm", 0x0076E0)]
EXTRA_EDID = re.compile(r"MedicineStick|MysteriousStranger|MysteriousMagnum|^.*DamWarEnclave|^.*DamWarGreatKhan", re.I)
EXTRA_NAME = ("Medicine Stick", "Mysterious Magnum")


def load(folder):
    recs = {}
    for f in NV:
        p = os.path.join(folder, f)
        if not os.path.exists(p):
            continue
        ms = read_masters(p) + [f]
        for r in scan(p, types=(b"ARMO", b"WEAP", b"LVLI", b"NPC_", b"AMMO", b"FLST")):
            subs = {}
            for s in r.subrecords:
                subs.setdefault(s.type, []).append(s.data)
            recs[(ms[min(r.form_id >> 24, len(ms) - 1)], r.form_id & 0xFFFFFF)] = (r.type, subs, ms)
    return recs


def text(s, t):
    return s.get(t, [b""])[0].rstrip(b"\0").decode("latin1")


def tokens(e):
    return {t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", e)}


def items_of(recs, key, seen):
    """What a leveled list (or an item) can give, all levels."""
    if key in seen or key not in recs:
        return set()
    seen.add(key)
    t, s, ms = recs[key]
    if t != b"LVLI":
        return {key}
    out = set()
    for d in s.get(b"LVLO", []):
        fid = struct.unpack_from("<I", d, 4)[0]
        out |= items_of(recs, (ms[min(fid >> 24, len(ms) - 1)], fid & 0xFFFFFF), seen)
    return out


def side_list(recs, side):
    rule = SIDES[side]
    sellable = lambda k: k in recs and recs[k][0] in (b"ARMO", b"WEAP") and text(recs[k][1], b"FULL")
    named = {k for k, (t, s, ms) in recs.items() if sellable(k)
             and any(x in (text(s, b"EDID") + " " + text(s, b"FULL")).lower() for x in rule["names"])
             and not any(x in text(s, b"EDID").lower() for x in rule["not_named"])}
    gear = {}
    for k, (t, s, ms) in recs.items():
        e = text(s, b"EDID")
        if t == b"NPC_" and rule["npc"](e, tokens(e)):
            for d in s.get(b"CNTO", []):
                fid = struct.unpack_from("<I", d, 0)[0]
                for it in items_of(recs, (ms[min(fid >> 24, len(ms) - 1)], fid & 0xFFFFFF), set()):
                    n = text(recs[it][1], b"EDID") + " " + text(recs[it][1], b"FULL") if sellable(it) else ""
                    if n and not rule["other"].search(n) and not CIVILIAN.search(n) \
                            and not any(x in n.lower() for x in rule["not_named"]):
                        gear[it] = gear.get(it, 0) + 1
    extra = [k for k in EXTRA if k in recs] + [k for k, (t, s, ms) in recs.items() if sellable(k) and (
        EXTRA_EDID.search(text(s, b"EDID")) or text(s, b"FULL") in EXTRA_NAME)]
    uniques = (NCR_UNIQUES if side == "ncr" else []) + GREY + extra
    rows = []
    for k in sorted(named | set(gear) | set(uniques)):
        if k not in recs:
            continue
        t, s, ms = recs[k]
        e = text(s, b"EDID")
        if e in QUEST or (any(x in e for x in STRAYS) and k not in extra):
            continue
        sec = "unique" if k in uniques else ("armor" if t == b"ARMO" else "weapon")
        note = []
        if "damwar" in e.lower() or "deadtrooper" in e.lower():
            note.append("cut/unused content")
        if k in GREY:
            note.append("grey: both stores")
        if k in extra:
            note.append("extra unique: both stores")
        if k in gear:
            note.append(f"soldiers carry it ({gear[k]})")
        value = struct.unpack_from("<i", s.get(b"DATA", [b"\0" * 4])[0], 0)[0]
        rows.append((sec, k[0][:-4], f"{k[1]:06X}", e, text(s, b"FULL"), value, "; ".join(note)))
    rows += ammo_rows(recs, rows)
    rows.sort(key=lambda r: ({"unique": 0, "armor": 1, "weapon": 2, "ammo": 3}[r[0]], r[4], r[2]))
    return rows


def ammo_rows(recs, rows):
    """The standard ammo of every gun on the list (user, 2026-12-13: ammo, but only for the weapons it sells). A
    weapon's ammo (NAM0) is an ammo record or a form list of the calibre's kinds: its first entry is the standard
    kind (9mm Round, not JHP or +P)."""
    fid_key = lambda ms, fid: (ms[min(fid >> 24, len(ms) - 1)], fid & 0xFFFFFF)
    used = {}
    for sec, plugin, fid, e, name, value, note in rows:
        key = (plugin + ".esm", int(fid, 16))
        t, s, ms = recs[key]
        if t != b"WEAP" or not s.get(b"NAM0"):
            continue
        ammo = fid_key(ms, struct.unpack("<I", s[b"NAM0"][0])[0])
        if ammo in recs and recs[ammo][0] == b"FLST":
            lnam = recs[ammo][1].get(b"LNAM", [])
            ammo = fid_key(recs[ammo][2], struct.unpack("<I", lnam[0])[0]) if lnam else None
        if ammo in recs and recs[ammo][0] == b"AMMO" and text(recs[ammo][1], b"FULL"):
            used.setdefault(ammo, []).append(name)
    out = []
    for k, guns in sorted(used.items()):
        s = recs[k][1]
        value = struct.unpack_from("<i", s[b"DATA"][0], 8)[0] if len(s[b"DATA"][0]) >= 12 else 0
        out.append(("ammo", k[0][:-4], f"{k[1]:06X}", text(s, b"EDID"), text(s, b"FULL"), value,
                    "for " + ", ".join(sorted(set(guns)))))
    return out


def main():
    folder = sys.argv[1]
    recs = load(folder)
    docs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "mods")
    for side, name, who in (("ncr", "bear-store.tsv", "Major Knight, NCR (Triumph of the Bear)"),
                            ("legion", "legion-store.tsv", "Dale Barton, Legion (Wrath of the Bull)")):
        rows = side_list(recs, side)
        with open(os.path.join(docs, name), "w") as out:
            out.write(f"# {who}'s store. Made by tools/make_store_lists.py from the TTW masters (user 2026-12-11: "
                      "everything of the side incl. NPC gear, Lonesome Road and cut content; quest items out).\n")
            out.write("section\tplugin\tid\teditor id\tname\tvalue\tnote\n")
            for r in rows:
                out.write("\t".join(map(str, r)) + "\n")
        print(name, len(rows), "items")


if __name__ == "__main__":
    main()
