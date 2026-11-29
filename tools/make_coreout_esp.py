#!/usr/bin/env python3
"""Build "CoreOut.esp": the plugin half of CoreOut (tools/make_coreout.py builds the scripts).

What's in it:
- The start-of-game prompt (VCG01CasualHardcoreMessage, FalloutNV.esm 11E661: Doc Mitchell's and TTW's Vault 101
  start both show it) asks "Core or Grim" instead of "Hardcore yes or no". Button 0 (was No) is Core, button 1 (was
  Yes) is Grim. Neither start script is touched: CoreOut's scripts read the answer and keep Hardcore on.
- Globals COPreset (0 not set, 1 Core, 2 Grim) and CONoSex (1 = sex differences off), kept in step by CoreOut's
  Glob.gek, so the abilities below can follow the MCM.
- Three abilities on every human race (RACE SPLO), so NPCs play by the same rules as the player:
  - CoreOutSexAbility (NPCs; the player's comes from the scripts): women Agility +1, speed +3%, base Strength above 8
    pulled down to 8; men Strength +1, Melee and Unarmed damage +2, speed -3%, base Agility above 8 pulled down to 8.
  - CoreOutStrengthAbility (everyone): Melee and Unarmed damage +1 per point of base Strength above 5, -1 per point
    below.
  - CoreOutGrimAbility (NPCs, Grim preset only): weapon skills (Guns, Energy Weapons, Big Guns) -3 per point of base
    Perception below 5, +2 per point above.
  Base values are used, so the abilities never feed back into their own conditions.
- Three effects vanilla lacks (copies of the Increase ones, flagged detrimental): CO Reduce Melee Damage, CO Reduce
  Unarmed Damage, CO Reduce Speed.

Needs Tale of Two Wastelands (user, 2026-11-28): TTW and its masters are CoreOut.esp's masters, in TTW's own order,
so the game won't load CoreOut without TTW. Each copied record comes from TTW when TTW changes it (the Ghoul race
and IncreaseSpeedMult today), otherwise from FalloutNV.esm, so CoreOut never undoes TTW. With the masters in TTW's
order, TTW's records copy over byte for byte, no renumbering. Race mods that load later win over CoreOut's races;
FOLM's Conflict Patch merges race SPLO lists, so both keep their changes.
usage: make_coreout_esp.py FALLOUTNV_ESM TALEOFTWOWASTELANDS_ESM OUTPUT_ESP
"""

import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from folm_core.esp import COMPRESSED, Group, Plugin, Record, Subrecord, build_subrecords  # noqa: E402

VERSION = "1.0-test"
MASTERS = ["FalloutNV.esm", "DeadMoney.esm", "HonestHearts.esm", "OldWorldBlues.esm", "LonesomeRoad.esm",
           "GunRunnersArsenal.esm", "Fallout3.esm", "Anchorage.esm", "ThePitt.esm", "BrokenSteel.esm",
           "PointLookout.esm", "Zeta.esm", "TaleOfTwoWastelands.esm"]   # TTW's masters in its order, then TTW
FIRST_ID = (len(MASTERS) << 24) | 0x800
FORM_VERSION = 15

PROMPT = 0x11E661
PROMPT_TITLE = "CoreOut"
PROMPT_TEXT = (
    "How do you want to survive the wasteland?\r\n\r\n"
    "CORE: brutal. Bullets hit twice as hard, both ways. XP comes slowly, you need the Strength for your weapons and "
    "the Perception for hard locks, and books are wasted on a dim mind.\r\n\r\n"
    "GRIM: harsher still. Three times the lethality, Strength and skill locks on weapons, your Perception decides "
    "your aim, and hard terminals and advanced medicine need the brains and the training.\r\n\r\n"
    "Hardcore mode is always on, whichever you pick. You can change this later in Mod Config > CoreOut.")
BUTTONS = ["Core", "Grim"]

# vanilla records this plugin uses (FalloutNV.esm)
INC_STR, RED_STR = 0x01515C, 0x032DE5
INC_AGI, RED_AGI = 0x015161, 0x032DE4
INC_MELEE, INC_UNARMED, INC_SPEED = 0x0262C0, 0x031D7C, 0x031D7A
SKILLS = [(0x031D72, 0x032DDB, 41),   # Guns: increase, reduce, actor value
          (0x031D6C, 0x032DDD, 34),   # Energy Weapons
          (0x031D6B, 0x032DDA, 33)]   # Big Guns
AV_STR, AV_PER, AV_AGI, AV_MELEE, AV_SPEED, AV_UNARMED = 5, 6, 10, 17, 21, 56
RACES = [0x000019, 0x0038E5, 0x0038E6, 0x003B3E, 0x00424A, 0x0042BE, 0x0042BF, 0x0042C0, 0x0042C1, 0x0042C2,
         0x0042C3, 0x0042C4, 0x0042C5, 0x04BB8D, 0x04BF70, 0x04BF71, 0x04BF72, 0x0987DC, 0x0987DD, 0x0987DE,
         0x0987DF]                    # every human race but TestQACaucasian (ghouls included)
PLAYER_BASE = 0x000007

# condition functions (checked against FalloutNV.esm's own conditions) and comparisons
GET_IS_SEX, GET_IS_ID, GET_GLOBAL, GET_BASE_AV = 70, 72, 74, 277
EQ, GE = 0x00, 0x60

# own form ids
ID = {name: FIRST_ID + i for i, name in enumerate(
    ["COPreset", "CONoSex", "COReduceMeleeDamage", "COReduceUnarmedDamage", "COReduceSpeedMult",
     "CoreOutSexAbility", "CoreOutStrengthAbility", "CoreOutGrimAbility", "CODaddyBook1"])}
NEW_MGEF = [("COReduceMeleeDamage", "CO Reduce Melee Damage", INC_MELEE),
            ("COReduceUnarmedDamage", "CO Reduce Unarmed Damage", INC_UNARMED),
            ("COReduceSpeedMult", "CO Reduce Speed", INC_SPEED)]
DETRIMENTAL = 0x4


def z(text):
    return text.encode("cp1252") + b"\0"


def ctda(func, value, p1=0, op=EQ):
    return Subrecord(b"CTDA", struct.pack("<B3sfHHIIII", op, b"\0\0\0", float(value), func, 0, p1, 0, 0, 0))


def not_player():
    return ctda(GET_IS_ID, 0, PLAYER_BASE)


def sex(female):
    return ctda(GET_IS_SEX, 1, 1 if female else 0)


def sex_on():
    return ctda(GET_GLOBAL, 0, ID["CONoSex"])


def base(av, value):
    return ctda(GET_BASE_AV, value, av)


def effect(mgef, mag, av, conds):
    return [Subrecord(b"EFID", struct.pack("<I", mgef)),
            Subrecord(b"EFIT", struct.pack("<IIIIi", mag, 0, 0, 0, av))] + conds


def sex_effects():
    out = []
    w = [not_player(), sex_on(), sex(True)]
    m = [not_player(), sex_on(), sex(False)]
    out += effect(INC_AGI, 1, AV_AGI, w)
    out += effect(INC_SPEED, 3, AV_SPEED, w)
    out += effect(RED_STR, 1, AV_STR, w + [base(AV_STR, 9)])
    out += effect(RED_STR, 2, AV_STR, w + [base(AV_STR, 10)])
    out += effect(INC_STR, 1, AV_STR, m)
    out += effect(INC_MELEE, 2, AV_MELEE, m)
    out += effect(INC_UNARMED, 2, AV_UNARMED, m)
    out += effect(ID["COReduceSpeedMult"], 3, AV_SPEED, m)
    out += effect(RED_AGI, 1, AV_AGI, m + [base(AV_AGI, 9)])
    out += effect(RED_AGI, 2, AV_AGI, m + [base(AV_AGI, 10)])
    return out


def strength_effects():
    out = []
    for s in range(1, 11):
        if s == 5:
            continue
        d = abs(s - 5)
        if s > 5:
            mel, una = INC_MELEE, INC_UNARMED
        else:
            mel, una = ID["COReduceMeleeDamage"], ID["COReduceUnarmedDamage"]
        out += effect(mel, d, AV_MELEE, [base(AV_STR, s)])
        out += effect(una, d, AV_UNARMED, [base(AV_STR, s)])
    return out


def grim_effects():
    out = []
    for p in range(1, 11):
        if p == 5:
            continue
        for inc, red, av in SKILLS:
            mgef, mag = (inc, (p - 5) * 2) if p > 5 else (red, (5 - p) * 3)
            out += effect(mgef, mag, av, [not_player(), ctda(GET_GLOBAL, 2, ID["COPreset"]), base(AV_PER, p)])
    return out


def rec(typ, fid, subs, flags=0):
    return Record(typ, flags, fid, 0, FORM_VERSION, 0, build_subrecords(subs))


def glob(name):
    return rec(b"GLOB", ID[name], [Subrecord(b"EDID", z(name)), Subrecord(b"FNAM", b"s"),
                                    Subrecord(b"FLTV", struct.pack("<f", 0.0))])


def spel(name, full, effects):
    subs = [Subrecord(b"EDID", z(name)), Subrecord(b"FULL", z(full)),
            Subrecord(b"SPIT", struct.pack("<III", 4, 0, 0) + b"\0\0\0\0")] + effects
    return rec(b"SPEL", ID[name], subs)


def copy(r, fid=None):
    """A plain (uncompressed) copy of a master record, to edit."""
    subs = [Subrecord(s.type, s.data) for s in r.subrecords]
    return Record(r.type, r.flags & ~COMPRESSED, r.form_id if fid is None else fid, 0, FORM_VERSION, 0,
                  build_subrecords(subs)), subs


def header(n):
    subs = [Subrecord(b"HEDR", struct.pack("<fII", 1.34, n, (FIRST_ID & 0xFFFFFF) + len(ID))),
            Subrecord(b"CNAM", b"FOLM Team\0"),
            Subrecord(b"SNAM", z(f"CoreOut {VERSION}: the start prompt asks Core or Grim, and every human race "
                                 "gets CoreOut's stat rules. Needs CoreOut's scripts."))]
    for m in MASTERS:
        subs += [Subrecord(b"MAST", z(m)), Subrecord(b"DATA", b"\0" * 8)]
    return Record(b"TES4", 0, 0, 0, FORM_VERSION, 0, build_subrecords(subs))


def build(nv_path, ttw_path, dst):
    need = {PROMPT, MAGAZINE, *RACES, *(m[2] for m in NEW_MGEF)}
    nv = Plugin.load(nv_path)
    src = {r.form_id: r for r in nv.records() if r.form_id in need}
    del nv
    ttw = Plugin.load(ttw_path)
    if ttw.masters != MASTERS[:-1]:
        sys.exit(f"TTW's masters changed: {ttw.masters}")
    from_ttw = []
    for r in ttw.records():                 # FalloutNV.esm records TTW changes: index 00 in TTW's own master list
        if r.form_id in need:
            src[r.form_id] = r
            from_ttw.append(f"{r.type.decode()} {r.form_id:06X}")
    print("taken from TTW:", ", ".join(from_ttw) or "none")
    missing = need - set(src)
    if missing:
        sys.exit(f"not in {nv_path}: {sorted(hex(m) for m in missing)}")

    groups = []
    g = Group(b"GLOB", 0, 0, 0, 0, 0)
    g.children += [glob("COPreset"), glob("CONoSex")]
    groups.append(g)

    abilities = ["CoreOutSexAbility", "CoreOutStrengthAbility", "CoreOutGrimAbility"]
    g = Group(b"RACE", 0, 0, 0, 0, 0)
    for fid in RACES:
        r, subs = copy(src[fid])
        at = max(i for i, s in enumerate(subs) if s.type in (b"EDID", b"FULL", b"DESC")) + 1
        subs[at:at] = [Subrecord(b"SPLO", struct.pack("<I", ID[a])) for a in abilities]
        r.raw = build_subrecords(subs)
        r._subs = None
        g.children.append(r)
    groups.append(g)

    g = Group(b"MGEF", 0, 0, 0, 0, 0)
    for name, full, from_id in NEW_MGEF:
        r, subs = copy(src[from_id], ID[name])
        for i, s in enumerate(subs):
            if s.type == b"EDID":
                subs[i] = Subrecord(b"EDID", z(name))
            elif s.type == b"FULL":
                subs[i] = Subrecord(b"FULL", z(full))
            elif s.type == b"DATA":
                d = bytearray(s.data)
                struct.pack_into("<I", d, 0, struct.unpack_from("<I", d, 0)[0] | DETRIMENTAL)
                subs[i] = Subrecord(b"DATA", bytes(d))
        r.raw = build_subrecords(subs)
        r._subs = None
        g.children.append(r)
    groups.append(g)

    g = Group(b"SPEL", 0, 0, 0, 0, 0)
    g.children += [spel("CoreOutSexAbility", "CoreOut: sex differences", sex_effects()),
                   spel("CoreOutStrengthAbility", "CoreOut: Strength", strength_effects()),
                   spel("CoreOutGrimAbility", "CoreOut: Grim accuracy", grim_effects())]
    groups.append(g)

    g = Group(b"MESG", 0, 0, 0, 0, 0)
    r, subs = copy(src[PROMPT])
    buttons = iter(BUTTONS)
    for i, s in enumerate(subs):
        if s.type == b"DESC":
            subs[i] = Subrecord(b"DESC", z(PROMPT_TEXT))
        elif s.type == b"FULL":
            subs[i] = Subrecord(b"FULL", z(PROMPT_TITLE))
        elif s.type == b"ITXT":
            subs[i] = Subrecord(b"ITXT", z(next(buttons)))
    assert next(buttons, None) is None, "the prompt should have exactly two buttons"
    r.raw = build_subrecords(subs)
    r._subs = None
    g.children.append(r)
    groups.append(g)

    scpt, perk, chal, cont = perk_pass(os.path.dirname(os.path.abspath(nv_path)))
    book = perk_book(src[MAGAZINE])
    for typ, recs, after in ((b"SCPT", scpt, b"MGEF"), (b"CONT", cont, b"SPEL"), (b"ALCH", [book], b"CONT"),
                             (b"PERK", perk, b"ALCH"), (b"CHAL", chal, b"MESG")):
        g = Group(typ, 0, 0, 0, 0, 0)
        g.children += recs
        at = next(i for i, x in enumerate(groups) if x.label == after) + 1
        groups.insert(at, g)   # keep the engine's group order

    n = sum(len(x.children) for x in groups)
    Plugin(header(n), groups, name=os.path.basename(dst)).save(dst)
    check(dst)


# ---- Perk rework stages A1-A2 (docs/mods/perk-stages.md, perk-table.tsv) ----
# A1 cuts: playable flag off (DATA byte 3), so they leave the level-up screen and saves that have one keep it.
CUT_PERKS = {"MysteriousStranger", "MissFortunePerk", "DLC03NoWeakness", "DLC03Puppies", "DLC03AlmostPerfect",
             "DLC03KarmicRebalance"}
# Daddy's Boy / Daddy's Girl leave the level-up screen too: their ranks come from books and quests (Starts package).
CUT_PERKS |= {"DaddysBoy", "DaddysGirl"}
# Friendly Help and Fast Times are challenge perks (never playable): their challenges get the plain 50 XP reward
# script instead (x5 below = 250 XP), so finishing one still pays but grants no perk.
CUT_CHALLENGES = {"NVChallengeFast", "NVChallengeMysterious", "NVChallengeMissFort"}
LOW_XP_SCRIPT = 0x15EAAA                      # ChallengeLowXPSCRIPT, FalloutNV.esm: player.RewardXP 50
# A2 challenge XP (user, 2026-11-29): x5 up to 250 XP, x3.7 for the 500 and 1000 XP ones.
REWARD_XP = bytes.fromhex("77110700 01006e".replace(" ", ""))   # RewardXP opcode, 7 bytes of params, 1 int


def new_xp(xp):
    if xp <= 250:
        return xp * 5
    if xp in (500, 1000):
        return round(xp * 3.7)
    return xp


def edid(r):
    return next((s.data.rstrip(b"\0").decode("latin1") for s in r.subrecords if s.type == b"EDID"), "")


def perk_pass(data_dir):
    """Winning copies (last master wins, like the game) of challenge reward scripts, cut perks and cut challenges."""
    win = {}                                  # CoreOut form id -> record, for the record types we need
    for idx, name in enumerate(MASTERS):
        p = Plugin.load(os.path.join(data_dir, name))
        own = [MASTERS.index(m) for m in p.masters] + [idx]
        for r in p.records():
            if r.type in (b"SCPT", b"PERK", b"CHAL") or (r.type == b"CONT" and r.form_id == SCHOOL_SAFE):
                fid = (own[r.form_id >> 24] << 24) | (r.form_id & 0xFFFFFF)
                win[fid] = (r, own)
        del p

    def remap(raw, own):
        i = struct.unpack("<I", raw)[0]
        return (own[i >> 24] << 24) | (i & 0xFFFFFF)

    reward = {}                               # script form id -> CHAL count, scripts any challenge runs
    chal = []
    for fid, (r, own) in win.items():
        if r.type != b"CHAL":
            continue
        scri = next((s.data for s in r.subrecords if s.type == b"SCRI"), None)
        if scri:
            reward[remap(scri, own)] = reward.get(remap(scri, own), 0) + 1
        if edid(r) in CUT_CHALLENGES:
            c, subs = copy(r, fid)
            for i, s in enumerate(subs):      # every form id inside must use CoreOut's master numbering
                if s.type == b"SCRI":
                    subs[i] = Subrecord(b"SCRI", struct.pack("<I", LOW_XP_SCRIPT))
            assert own == list(range(len(own))), f"{edid(r)}: copy needs form id remapping"
            c.raw = build_subrecords(subs)
            c._subs = None
            chal.append(c)

    scpt, changes = [], {}
    for fid in sorted(reward):
        if fid not in win:
            continue
        r, own = win[fid]
        c, subs = copy(r, fid)
        changed = False
        for i, s in enumerate(subs):
            if s.type == b"SCDA":
                d, at = bytearray(s.data), 0
                while (at := d.find(REWARD_XP, at)) >= 0:
                    p = at + len(REWARD_XP)
                    old = struct.unpack_from("<i", d, p)[0]
                    if new_xp(old) != old:
                        struct.pack_into("<i", d, p, new_xp(old))
                        changes[old] = changes.get(old, 0) + 1
                        changed = True
                    at = p + 4
                subs[i] = Subrecord(b"SCDA", bytes(d))
            elif s.type == b"SCTX":
                t = re.sub(r"(?i)(RewardXP\s+)(\d+)", lambda m: m.group(1) + str(new_xp(int(m.group(2)))),
                           s.data.decode("latin1"))
                subs[i] = Subrecord(b"SCTX", t.encode("latin1"))
        if not changed:
            continue
        if own != list(range(len(own))):      # SCRO refs point into the source file's own master list
            subs = [Subrecord(b"SCRO", struct.pack("<I", remap(s.data, own))) if s.type == b"SCRO" else s
                    for s in subs]
        c.raw = build_subrecords(subs)
        c._subs = None
        scpt.append(c)

    perk = []
    for fid, (r, own) in win.items():
        if r.type == b"PERK" and edid(r) in CUT_PERKS:
            c, subs = copy(r, fid)
            assert own == list(range(len(own))) or not any(s.type in (b"CTDA", b"PRKE", b"EPFT") for s in subs), \
                f"{edid(r)}: copy needs form id remapping"
            i = next(i for i, s in enumerate(subs) if s.type == b"DATA")
            d = bytearray(subs[i].data)
            d[3] = 0                          # playable off
            subs[i] = Subrecord(b"DATA", bytes(d))
            c.raw = build_subrecords(subs)
            c._subs = None
            perk.append(c)
    r, own = win[SCHOOL_SAFE]
    assert own == list(range(len(own))), "safe copy needs form id remapping"
    c, subs = copy(r, SCHOOL_SAFE)
    at = max(i for i, s in enumerate(subs) if s.type in (b"CNTO", b"COED")) + 1
    subs[at:at] = [Subrecord(b"CNTO", struct.pack("<Ii", ID["CODaddyBook1"], 1))]
    c.raw = build_subrecords(subs)
    c._subs = None
    cont = [c]

    found = {edid(r) for r in perk}
    if found != CUT_PERKS or len(chal) != len(CUT_CHALLENGES):
        sys.exit(f"cut perks/challenges missing: {CUT_PERKS - found}, challenges found {len(chal)}")
    print(f"challenge XP: {len(scpt)} reward scripts changed, by old value {dict(sorted(changes.items()))}; "
          f"cut {len(perk)} perks, {len(chal)} challenges re-pointed")
    return scpt, perk, chal, cont


# ---- Starts package, first piece: the Daddy's Boy/Girl book in the Goodsprings schoolhouse safe ----
# The book is an aid item like the skill magazines (copy of one, effects removed), so CoreOut's scripts see it
# being read (OnUseAidItem, PerkBook.gek in make_coreout.py) and add the Boy or Girl rank by the player's sex.
MAGAZINE = 0x0EC4A4                            # a skill magazine, FalloutNV.esm: model, icons, sounds
SCHOOL_SAFE = 0x1164C1                         # LootSafeGoodspringsSchoolhouse (only base of the schoolhouse safe)
BOOK_NAME = "Daddy's Lessons, Vol. 1"
BOOK_VALUE = 25000                             # perk books 25k-50k caps (user, 2026-11-29)


def perk_book(mag):
    r, subs = copy(mag, ID["CODaddyBook1"])
    keep = []
    for s in subs:
        if s.type in (b"EFID", b"EFIT", b"CTDA"):
            continue
        if s.type == b"EDID":
            s = Subrecord(b"EDID", z("CODaddyBook1"))
        elif s.type == b"FULL":
            s = Subrecord(b"FULL", z(BOOK_NAME))
        elif s.type == b"ENIT":
            d = bytearray(s.data)
            struct.pack_into("<i", d, 0, BOOK_VALUE)
            s = Subrecord(b"ENIT", bytes(d))
        keep.append(s)
    r.raw = build_subrecords(keep)
    r._subs = None
    return r


def check(dst):
    p = Plugin.load(dst)
    assert p.masters == MASTERS
    by = {}
    for r in p.records():
        by.setdefault(r.type, []).append(r)
    assert len(by[b"RACE"]) == len(RACES)
    for r in by[b"RACE"]:
        splo = [struct.unpack("<I", s.data)[0] for s in r.subrecords if s.type == b"SPLO"]
        assert splo == [ID["CoreOutSexAbility"], ID["CoreOutStrengthAbility"], ID["CoreOutGrimAbility"]], hex(r.form_id)
    counts = {}
    for r in by[b"SPEL"]:
        subs = r.subrecords
        assert struct.unpack_from("<I", next(s.data for s in subs if s.type == b"SPIT"))[0] == 4
        assert all(len(s.data) == 28 for s in subs if s.type == b"CTDA")
        assert all(len(s.data) == 20 for s in subs if s.type == b"EFIT")
        name = next(s.data for s in subs if s.type == b"EDID").rstrip(b"\0").decode()
        counts[name] = sum(1 for s in subs if s.type == b"EFID")
    assert counts == {"CoreOutSexAbility": 10, "CoreOutStrengthAbility": 18, "CoreOutGrimAbility": 27}, counts
    for r in by[b"MGEF"]:
        flags = struct.unpack_from("<I", next(s.data for s in r.subrecords if s.type == b"DATA"))[0]
        assert flags & DETRIMENTAL
    mesg = by[b"MESG"][0]
    assert mesg.form_id == PROMPT
    assert [s.data for s in mesg.subrecords if s.type == b"ITXT"] == [z(b) for b in BUTTONS]
    print(f"Wrote {dst}: {sum(len(v) for v in by.values())} records "
          f"({', '.join(f'{k.decode()} {len(v)}' for k, v in by.items())}); effects {counts}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2], sys.argv[3])
