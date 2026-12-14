#!/usr/bin/env python3
"""Build "CoreOut.esp": the plugin half of CoreOut (tools/make_coreout.py builds the scripts).

What's in it:
- The start-of-game prompt (VCG01CasualHardcoreMessage, FalloutNV.esm 11E661: Doc Mitchell's and TTW's Vault 101
  start both show it) asks "Core or Grim" instead of "Hardcore yes or no". Button 0 (was No) is Core, button 1 (was
  Yes) is Grim. CoreOut's scripts read the answer and keep Hardcore on. The prompt's own script shows the box only
  while it's unanswered (CoreOut asks early; Doc Mitchell's door and TTW's Vault 101 exit used to ask again).
- Perk Point Book (COPerkPointBook): one extra perk pick when read (CoreOut's scripts); --test-stock puts 150 in
  Chet's shop at 1 cap each, for testing, with 10 Daddy's Lessons, Vol. 1 (TTW builds), and Chet repairs at skill 100. The item card's "Strength Req." label reads "STR" (GMST sInventoryStrReq).
- Character creation (2026-12-09): the S.P.E.C.I.A.L. menus (Vit-o-Matic, "You're SPECIAL!" book, TTW's Vault 101
  exit) get a budget of 26 instead of 40 on Grim (COPreset global), where every stat starts at 3. The tag menus
  (Doc Mitchell's, TTW's Vault 101 exit, Old World Blues' re-spec) ask for 4 skills; the Tag! perk is cut.
- Globals COPreset (0 not set, 1 Core, 2 Grim) and CONoSex (1 = sex differences off), kept in step by CoreOut's
  Glob.gek, so the abilities below can follow the MCM.
- Abilities on every human race (RACE SPLO), so NPCs play by the same rules as the player:
  - CoreOutSexAbility (NPCs; the player's comes from the scripts): women Agility +1, speed +3%, base Strength above 8
    pulled down to 8; men Strength +1, Melee and Unarmed damage +2, speed -3%, base Agility above 8 pulled down to 8.
  - CoreOutStrengthAbility (everyone): Melee damage +1 per point of base Strength above 5, -1 per point below.
- Strength section perks (2026-11-30), built from vanilla's own entry-point layout (Slayer, Laser Commander):
  - COUnarmedStrength (hidden, player): unarmed damage x (1 + 0.002 x Strength), one entry per Strength value.
  - COTeamDamage (hidden, player's companion list via AddPerk X 1): vanilla's Nerve gives companions +5% damage
    per point of the player's Charisma; this brings it to +1%: x (1 + 0.01 C) / (1 + 0.05 C), one entry per value.
  - Heavy Hitter / Quick Hands (level-up picks, one or the other): melee and unarmed damage, or attack speed, by
    Strength.
  - CoreOutGrimAbility (NPCs, Grim preset only): weapon skills (Guns, Energy Weapons, Big Guns) -3 per point of base
    Perception below 5, +2 per point above.
  Base values are used, so the abilities never feed back into their own conditions.
- Trap lists for the "traps hit harder" rule (Perception section): COTrapList, COTrapHurtList, COTrapBlastList,
  COTrapPlaceList, COTrapWeaponList, COMineList, built from the game data (trap_lists()); the scripts do the killing.
- COSensesAbility (stealth rework): creatures and ghouls Perception +10 (capped at 10) and Night Eye; anyone awake
  within melee range of the player Perception +10. Never the player or a companion. Creatures get it from Senses.gek.
- Sickness (Endurance section, 2026-11-30): Wasteland Fever stage abilities, Antibiotics (Followers' vendors), cause
  lists, a "Dirty water" marker on drink spells that give rads, and a doctor topic in the vanilla doctor quests.
- Effects vanilla lacks (copies of the Increase ones, flagged detrimental): CO Reduce Melee Damage, CO Reduce
  Unarmed Damage, CO Reduce Speed, CO Reduce Sneak; and CO Night Eye (a copy of IncreasePerception on Night Eye).

Needs Tale of Two Wastelands (user, 2026-11-28): TTW and its masters are CoreOut.esp's masters, in TTW's own order,
so the game won't load CoreOut without TTW. Each copied record comes from TTW when TTW changes it (the Ghoul race
and IncreaseSpeedMult today), otherwise from FalloutNV.esm, so CoreOut never undoes TTW. With the masters in TTW's
order, TTW's records copy over byte for byte, no renumbering. Race mods that load later win over CoreOut's races;
FOLM's Conflict Patch merges race SPLO lists, so both keep their changes.
New Vegas-only build (2026-12-05, for NVForever: plan step 3 in docs/mods/coreout-nvforever.md): --nv-only gives the
same plugin with only FalloutNV.esm and its DLCs as masters, so it loads without TTW. Same file name and form ids
(the low 24 bits), so CoreOut's scripts work with either. What only exists in TTW's masters is left out.
NVForever build (2026-12-09, --nvf, with or without --nv-only): adds two hidden perks, CONvfXP (every XP gain x2.3)
and CONvfSkillPoints (skill points x0.5), for the two Stewie's Tweaks rules NVForever doesn't take from a mod's INI.
With TTW it also skips TTW's start question and always takes the Mojave start (2026-12-10: TTW's Capital Wasteland
side doesn't run in NVForever yet).
usage: make_coreout_esp.py [--nvf] [--test-stock] FALLOUTNV_ESM TALEOFTWOWASTELANDS_ESM OUTPUT_ESP
       make_coreout_esp.py [--nvf] [--test-stock] --nv-only FALLOUTNV_ESM OUTPUT_ESP
"""

import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from folm_core.esp import COMPRESSED, Group, Plugin, Record, Subrecord, build_subrecords, read_masters, scan  # noqa: E402
from folm_core import scriptcode as sc  # noqa: E402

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
INC_STR, RED_STR, INC_PER = 0x01515C, 0x032DE5, 0x01515D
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
     "CoreOutSexAbility", "CoreOutStrengthAbility", "CoreOutGrimAbility", "CODaddyBook1",
     "COUnarmedStrength", "COTeamDamage", "COHeavyHitter", "COQuickHands",
     "COReduceSneak", "CoreOutArmorAbility", "COHeavyArmorEnd", "COHeavyArmorList", "COMediumArmorList",
     "COTrapList", "COTrapHurtList", "COTrapBlastList", "COTrapPlaceList", "COTrapWeaponList", "COMineList",
     "CONightEye", "COSensesAbility",
     # sickness (Endurance section, 2026-11-30)
     "COSick", "COSickDrinkMark", "COSickStage1", "COSickStage2", "COSickStage3", "COAntibiotics",
     "COSickWaterList", "COSickMeatList", "COSickHumanMeatList", "COSickVerminList", "COSickGhoulList",
     "COGroundBedList", "COSickHealTopics", "COSickCure", "COSickCureInfo", "CORecipeBoilWater",
     "CORecipeVendWater", "CORecipeVendAntibiotics",
     "COSickDrinkSpells", "COCleanCells", "COCleanWorlds", "COCleanMarkers",
     # easter eggs (docs/mods/easter-eggs.md, 2026-12-05)
     "COMailPackage", "COWaterChip", "COWaterPurifier", "COMailRumor", "COMailRumorInfo",
     # Perk Point book (perk-rework.md; user, 2026-12-09)
     "COPerkPointBook",
     # the item card's "Strength Req." label (user, 2026-12-09: mushed into its number)
     "COStrReqLabel",
     # test build only (--test-stock): Chet repairs (user, 2026-12-09)
     "COChetRepair", "COChetRepairInfo",
     # the NVForever build's two perks (use_nvf): fixed numbers since 2026-12-10. They used to come after the last
     # id, so every new id moved them, and scripts built before that gave the player the wrong form
     "CONvfXP", "CONvfSkillPoints",
     # skill books +5 (fBookPerkBonus, 2026-12-10)
     "COBookPoints",
     # the doctor's cure line in the other two doctor quests (2026-12-10)
     "COSickCureInfoV", "COSickCureInfoSL",
     # the NVForever build: no places on the compass (iMapMarkerVisibleDistance 0, 2026-12-10)
     "COMapMarkerRange",
     # Day Tripper's addiction part, on CoreOut's own hidden perk (2026-12-11: icon mods override Day Tripper itself)
     "CODayTripperAddiction",
     # the critical-hit chain (perk stage A5, 2026-12-11): five challenges, CoreOut's own steps 1 and 5
     "COChalCrit1", "COChalCrit2", "COChalCrit3", "COChalCrit4", "COChalSneakCrit",
     "CODesperateMeasures", "COUnseenHand",
     # Free Radical's rank, for RadAway's per-rank effects (stage A4, 2026-12-11; scripts keep it in step)
     "COFreeRadRank",
     # the Skill checks package (2026-12-11): passed-check responses, and the speech-check perks' challenges
     "COSkillCheckInfos", "COSpeechCheckInfos", "COChalBlackWidow", "COChalLadyKiller", "COChalBachelor",
     "COChalCherchez",
     # Camel of the Wastes' rank, for the drinks' per-rank effects (2026-12-11)
     "COCamelRank",
     # the Economy package (2026-12-11): the haggle chain (Scoundrel I-III, Master Trader) and Scoundrel's Barter
     "COChalHaggle1", "COChalHaggle2", "COChalHaggle3", "COChalHaggle4", "COScoundrel1", "COScoundrel2",
     "COScoundrel3",
     # the faction stores (bear-store.md, 2026-12-13): access (0 none, 1 Speech 100, 2 the faction perk), the two
     # stock boxes in CoreOut's own cell, the Speech 100 line, the store line, Dale Barton's repair line
     "COBearOK", "COBullOK", "COBearStock", "COBullStock", "COStoreCell", "COBearStockRef", "COBullStockRef",
     "COStoreSpeech", "COStoreSpeechBearPass", "COStoreSpeechBearFail", "COStoreSpeechBullPass",
     "COStoreSpeechBullFail", "COStoreTrade", "COStoreTradeBear", "COStoreTradeBull", "COStoreInfos",
     "CODaleRepair", "CODaleRepairInfo"])}
# (new ids go at the end only, so existing saves keep pointing at the right records)
NEW_MGEF = [("COReduceMeleeDamage", "CO Reduce Melee Damage", INC_MELEE),
            ("COReduceUnarmedDamage", "CO Reduce Unarmed Damage", INC_UNARMED),
            ("COReduceSpeedMult", "CO Reduce Speed", INC_SPEED),
            ("COReduceSneak", "CO Reduce Sneak", 0x031D73),   # copy of IncreaseSkillSneak (vanilla has no reduce)
            ("CONightEye", "CO Night Eye", INC_PER),          # copy of IncreasePerception, actor value Night Eye
            ("COSickDrinkMark", "Dirty water", INC_SPEED)]   # 2 s marker on dirty drink spells (sickness)
DETRIMENTAL = 0x4
NEW_MGEF_AV = {"CONightEye": 50}                       # MGEF DATA offset 68: the actor value it changes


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
            mel = INC_MELEE
        else:
            mel = ID["COReduceMeleeDamage"]
        out += effect(mel, d, AV_MELEE, [base(AV_STR, s)])
    return out   # unarmed: +0.2% per Strength point instead, in the COUnarmedStrength perk (2026-11-30)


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


NV_MASTERS = MASTERS[:6]
NV_ONLY = False                      # FalloutNV.esm and its DLCs, in TTW's order (the same as the game's)


def use_nv_only():
    """Switch this module to the New Vegas-only build: NV masters, own ids renumbered (same low 24 bits), and
    the fixed form id lists drop what lives in TTW's masters."""
    global MASTERS, FIRST_ID, NV_ONLY
    NV_ONLY = True
    MASTERS = list(NV_MASTERS)
    FIRST_ID = (len(MASTERS) << 24) | 0x800
    for name in list(ID):
        ID[name] = FIRST_ID + (ID[name] & 0xFFFFFF) - 0x800
    for ids in (DOCTORS, HEAL_TOPICS, SICK_VENDORS, CLEAN_MARKERS, CLEAN_WORLDS):
        ids[:] = [f for f in ids if f >> 24 < len(MASTERS)]


# ---- NVForever build (--nvf, docs/mods/coreout-nvforever.md) ----
# NVForever doesn't take fXPMultiplier or the skill-point rule from a mod's Stewie's Tweaks INI (only from the
# player's own settings), but it does run the perks' Adjust Experience Points and Adjust Gained Skill Points entry
# points (its experience.rs / levelup.rs, v0.9.1). So the NVForever build carries those two rules as hidden perks,
# which CoreOut's load script gives the player. Not in the xNVSE build: there Stewie's Tweaks already applies
# them, and the perks would apply them twice.
NVF = False
EP_ADJUST_XP, EP_ADJUST_SKILL_POINTS = 9, 10   # entry point numbers (vanilla: Swift Learner, Educated; 1 tab each)
NVF_XP = 2.3              # make_coreout.QUEST_XP (Stewie's fXPMultiplier; XP.gek scales the rest down to 0.5)
NVF_SKILL_POINTS = 0.5    # Stewie's iSkillPointBase 5 / fPointsPerInt 0.25 is half the vanilla 10 + Int x 0.5


NVF_IDS = ["CONvfXP", "CONvfSkillPoints"]


def use_nvf():
    """Switch to the NVForever build. Its two perks have fixed ids in ID (only this build writes them)."""
    global NVF
    NVF = True


def nvf_perks(quest_xp, skill_mult):
    hidden = [0, 0, 1, 0, 1]                  # trait no, level 0, 1 rank, not playable, hidden
    return [perk_rec("CONvfXP", "CoreOut: experience (NVForever)",
                     f"Every experience gain x{quest_xp:g} (Stewie's Tweaks' XP multiplier, which NVForever doesn't "
                     "read from mods).", hidden, [], [entry(EP_ADJUST_XP, 1, quest_xp)]),
            perk_rec("CONvfSkillPoints", "CoreOut: skill points (NVForever)",
                     f"Skill points per level x{skill_mult:g}.", hidden, [], [entry(EP_ADJUST_SKILL_POINTS, 1, skill_mult)])]


def build(nv_path, ttw_path, dst):
    need = {PROMPT, MAGAZINE, *RACES, *(m[2] for m in NEW_MGEF), *EGG_SOURCES, NASH_NEWS, VENDOR_CHET, GS_CHET,
            *LEVEL_UP_SOUNDS, GIBSON, DALE}
    src = {r.form_id: r for r in scan(nv_path, ids=need)}
    if ttw_path:
        ttw_masters = read_masters(ttw_path)
        if ttw_masters != MASTERS[:-1]:
            sys.exit(f"TTW's masters changed: {ttw_masters}")
        from_ttw = []
        for r in scan(ttw_path, ids=need):  # FalloutNV.esm records TTW changes: index 00 in TTW's own master list
            if r.form_id in need:
                src[r.form_id] = r
                from_ttw.append(f"{r.type.decode()} {r.form_id:06X}")
        print("taken from TTW:", ", ".join(from_ttw) or "none")
    missing = need - set(src)
    if missing:
        sys.exit(f"not in {nv_path}: {sorted(hex(m) for m in missing)}")

    groups = []
    g = Group(b"GMST", 0, 0, 0, 0, 0)          # game settings come first; a plugin's GMST replaces the setting by name
    g.children.append(rec(b"GMST", ID["COStrReqLabel"], [Subrecord(b"EDID", z("sInventoryStrReq")),
                                                          Subrecord(b"DATA", z(STR_REQ_LABEL))]))
    groups.append(g)
    g.children.append(rec(b"GMST", ID["COBookPoints"], [Subrecord(b"EDID", z("fBookPerkBonus")),
                                                         Subrecord(b"DATA", struct.pack("<f", BOOK_POINTS))]))
    if NVF:   # NVForever's compass reads this from the plugins only, so Compass.gek can't change it there (user: "just the compass itself")
        g.children.append(rec(b"GMST", ID["COMapMarkerRange"], [Subrecord(b"EDID", z("iMapMarkerVisibleDistance")),
                                                                 Subrecord(b"DATA", struct.pack("<i", 0))]))
    g = Group(b"GLOB", 0, 0, 0, 0, 0)
    g.children += [glob("COPreset"), glob("CONoSex"), glob("COFreeRadRank"), glob("COCamelRank")]
    groups.append(g)

    abilities = ["CoreOutSexAbility", "CoreOutStrengthAbility", "CoreOutGrimAbility", "CoreOutArmorAbility",
                 "COSensesAbility"]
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
                if name in NEW_MGEF_AV:
                    struct.pack_into("<i", d, 68, NEW_MGEF_AV[name])
                else:
                    struct.pack_into("<I", d, 0, struct.unpack_from("<I", d, 0)[0] | DETRIMENTAL)
                subs[i] = Subrecord(b"DATA", bytes(d))
        r.raw = build_subrecords(subs)
        r._subs = None
        g.children.append(r)
    groups.append(g)

    g = Group(b"SPEL", 0, 0, 0, 0, 0)
    g.children += [spel("CoreOutSexAbility", "CoreOut: sex differences", sex_effects()),
                   spel("CoreOutStrengthAbility", "CoreOut: Strength", strength_effects()),
                   spel("CoreOutGrimAbility", "CoreOut: Grim accuracy", grim_effects()),
                   spel("CoreOutArmorAbility", "CoreOut: armor and Agility", armor_effects()),
                   spel("COSensesAbility", "CoreOut: senses", senses_effects())]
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

    scpt, perk, chal, cont, lists, win = perk_pass(os.path.dirname(os.path.abspath(nv_path)))
    radaway = [r for r in perk if r.type == b"ALCH"]   # RadAway rides along with the perk pass (Free Radical's ranks)
    perk = [r for r in perk if r.type != b"ALCH"]
    book = perk_book(src[MAGAZINE])
    books = [book, point_book(src[MAGAZINE])]
    npcs, repair_dial = [repairer(src[GIBSON]), repair_service(src[DALE])], []
    if TEST_STOCK:
        cont = cont + [chet_test_stock(src[VENDOR_CHET])]
        chet, chet_dial = chet_repairs(src[GS_CHET])
        npcs.append(chet)
        repair_dial += chet_dial
    perk = perk + strength_perks() + [heavy_armor_perk()]
    crit_chals, crit_perks = crit_chain()
    chal, perk = chal + crit_chals, perk + crit_perks
    checks, speech = skill_check_infos(os.path.dirname(os.path.abspath(nv_path)))
    stores = faction_stores(next(x for x in win[SCHOOL_SAFE][0].subrecords if x.type == b"MODL"))
    checks, speech = checks + stores["passed"], speech + stores["passed"]
    lists = lists + [formlist("COSkillCheckInfos", checks), formlist("COSpeechCheckInfos", speech)] + stores["FLST"]
    chal = chal + speech_chals() + haggle_chals()
    if NVF:
        perk += nvf_perks(NVF_XP, NVF_SKILL_POINTS)
    sick = sickness(win)
    camel = camel_pass(win, sick["SPEL"] + sick["ALCH"] + radaway)
    start_scpt, start_qust = char_creation(win)
    scpt = scpt + start_scpt
    if NVF and not NV_ONLY:
        scpt = scpt + [mojave_start(win)]
    del win
    eggs = easter_eggs(src)
    g = next(x for x in groups if x.label == b"GLOB")
    g.children += [glob("COSick"), glob("COMailRumor")] + stores["GLOB"]
    g = next(x for x in groups if x.label == b"SPEL")
    g.children += sick["SPEL"] + [r for r in camel if r.type == b"SPEL"] + scoundrel_spells()
    for typ, recs, after in ((b"SCPT", scpt, b"MGEF"), (b"CONT", cont + sick["CONT"] + stores["CONT"], b"SPEL"),
                             (b"MISC", eggs["MISC"], b"CONT"),
                             (b"ALCH", books + sick["ALCH"] + eggs["ALCH"] + radaway + [r for r in camel if r.type == b"ALCH"], b"CONT"), (b"DIAL", sick["DIAL"] + eggs["DIAL"] + repair_dial + stores["DIAL"], b"ALCH"),
                             (b"CELL", stores["CELL"], b"ALCH"), (b"NPC_", npcs, b"MISC"),
                             (b"QUST", start_qust, b"DIAL"), (b"FLST", lists + sick["FLST"], b"QUST"), (b"PERK", perk, b"FLST"),
                             (b"RCPE", sick["RCPE"], b"MESG"), (b"CHAL", chal, b"RCPE"),
                             (b"SOUN", [muted(src[LEVEL_UP_SOUNDS[1]])], b"RACE"),
                             (b"MUSC", [muted(src[LEVEL_UP_SOUNDS[0]])], b"MESG")):
        g = Group(typ, 0, 0, 0, 0, 0)
        g.children += recs
        at = next(i for i, x in enumerate(groups) if x.label == after) + 1
        groups.insert(at, g)   # keep the engine's group order

    n = sum(1 for x in groups for _ in x.records())
    Plugin(header(n), groups, name=os.path.basename(dst)).save(dst)
    check(dst)


# ---- Perk rework stages A1-A2 (docs/mods/perk-stages.md, perk-table.tsv) ----
# A1 cuts: playable flag off (DATA byte 3), so they leave the level-up screen and saves that have one keep it.
CUT_PERKS = {"MysteriousStranger", "MissFortunePerk", "DLC03NoWeakness", "DLC03Puppies", "DLC03AlmostPerfect",
             "DLC03KarmicRebalance"}
# Daddy's Boy / Daddy's Girl leave the level-up screen too: their ranks come from books and quests (Starts package).
CUT_PERKS |= {"DaddysBoy", "DaddysGirl"}
# Tag! leaves too: every character tags 4 skills at creation instead (perk-rework.md; user, 2026-12-09)
CUT_PERKS |= {"Tag"}
# The speech-check perks leave the level-up screen: 25 speech checks won against a sex grant them (Skill checks package)
CUT_PERKS |= {"BlackWidow", "LadyKiller", "ConfirmedBachelor", "CherchezLaFemme"}
# The critical-hit chain's vanilla steps leave the level-up screen too: challenges grant them (stage A5, 2026-12-11)
CUT_PERKS |= {"Finesse", "BetterCriticals", "GrimReaperSprint"}
# Intense Training stays, at 5 ranks instead of 10: S.P.E.C.I.A.L. books (placed drops and quest rewards) are the
# rest of the way to raise a stat (user, 2026-12-10; it was cut for a few hours that day)
INTENSE_TRAINING_RANKS = 5
# DNAvenger (Old World Blues, challenge perk): +20/40/60% damage against cazadores, was +10/20/30 (perk-rework.md,
# "everyone hates these"; stage A4). Its three entries are x1.1, x1.2, x1.3 by rank.
DNAVENGER = "NVDLC03DNAvengerPerk"
DNAVENGER_MULTS = (1.2, 1.4, 1.6)
# Day Tripper (challenge perk): chems still last x1.33, and addiction comes easier: x1.25 addiction chance (user,
# 2026-12-11). Same entry as Chem Resistant's x0.5 (entry point 0x17, multiply). It lives on CoreOut's own hidden perk
# CODayTripperAddiction (works only while the player has Day Tripper), because icon mods (VK's Extra Icons DLC)
# override Day Tripper and load after CoreOut. Day Tripper itself only gets the line in its description.
DAY_TRIPPER = "ChemChallengePerk"
DAY_TRIPPER_ID = 0x15EAD8                     # FalloutNV.esm
EP_ADDICTION_CHANCE = 0x17
DAY_TRIPPER_ADDICTION = 1.25
# Free Radical and Tough Guy: 5 ranks, one per completion of their challenge, which repeats now (10 RadAways / 10
# crippled limbs a rank: the old 50 over five ranks). The scripts' Ranks.gek tops ranks up and stops the repeating at
# rank 5 (stage A4, 2026-12-11). Rank 5 of each: +1 skill point every level-up (the 4+ ranks rule).
RANKED_PERKS = {"RadAwayChallengePerk": 5, "SelfLimbDamageChallengePerk": 5, "WaterChallengePerk": 10}
RANKED_CHALLENGES = {"NVChallengeFreeRadical": ("Free Radical", 10, 5), "NVChallengeTough": ("Tough Guy", 10, 5),
                     "NVChallengeNotADrop": ("Camel of the Wastes", 100, 10)}   # name, count a rank, ranks
RANKED_INTERVAL, CHAL_RECURRING = 5, 0x02
# Camel of the Wastes (FalloutNV.esm 167E26): 10 ranks, one per 100 drinks ("Not a Drop" repeats; 1000 in all), +2%
# hydration a rank (20% at rank 10; vanilla was about 15% at once). Its effect is a HasPerk-gated extra "Restore
# Dehydration" on every drink (14 in the TTW masters); that effect becomes rank 1 (global COCamelRank == 1) where it is,
# and ranks 2-10 are added at the end, so other plugins' fixes to the other effects still merge by position.
CAMEL_ID, CAMEL_RANKS, CAMEL_PER_RANK = 0x167E26, 10, 0.02
TOUGH_GUY_MULTS = (0.985, 0.97, 0.955, 0.94, 0.94)  # limb damage taken by rank: ~1.5% tougher a rank for ranks 1-4
EP_SKILL_POINTS_PER_LEVEL = 10
# RadAway (FalloutNV.esm 015167): rads removed 50 at once, or 5/s for 10 s on Hardcore. Free Radical was +10 / +1/s
# for 10 s (+20%) on HasPerk; now +5% a rank on the global COFreeRadRank: 2.5 rads a rank, rounded (magnitudes and
# durations are whole numbers). Written whole, with YUPTTW's IsHardcore condition on every effect.
RADAWAY, RESTORE_RADS, AV_RADS, IS_HARDCORE_FN, FREE_RADICAL_ID = 0x015167, 0x01517A, 54, 586, 0x15EADA
FREE_RADICAL_BONUS = (3, 5, 8, 10, 13)
# Economy package (2026-12-11): haggling is the road to Master Trader. Scoundrel (TTW: 10/20/30% off) becomes 3 ranks
# of +5 Barter each (+ better haggle odds, in the scripts); Master Trader (25% off) becomes 10% off, granted at the
# chain's end; Barter Town (TTW challenge perk, 10/20/30% off) becomes one rank of better haggle odds. Scoundrel and
# Master Trader leave the level-up screen.
EP_BUY_PRICE, INC_BARTER, AV_BARTER = 0x11, 0x031D6A, 32
MASTER_TRADER_MULT, SCOUNDREL_BARTER = 0.9, 5
HAGGLE_CHAIN = [  # (id, name, description, haggles): cumulative 10 / 25 / 50 / 100; rewards in the scripts' Ranks.gek
    ("COChalHaggle1", "Scoundrel I", "Haggle with vendors 10 times.", 10),
    ("COChalHaggle2", "Scoundrel II", "Haggle with vendors 15 more times.", 15),
    ("COChalHaggle3", "Scoundrel III", "Haggle with vendors 25 more times.", 25),
    ("COChalHaggle4", "Master Trader", "Haggle with vendors 50 more times.", 50),
]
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


WIN_TYPES = (b"SCPT", b"PERK", b"CHAL", b"ARMO", b"ALCH", b"CREA", b"LVLC", b"FURN", b"WATR", b"SPEL", b"MGEF",
             b"DIAL", b"NPC_", b"QUST", b"CELL", b"WRLD")   # winning copies kept for the passes below (sickness: the rest)


def perk_pass(data_dir):
    """Winning copies (last master wins, like the game) of challenge reward scripts, cut perks and cut challenges."""
    win = {}                                  # CoreOut form id -> record, for the record types we need
    for idx, name in enumerate(MASTERS):
        path = os.path.join(data_dir, name)
        own = [MASTERS.index(m) for m in read_masters(path)] + [idx]
        for r in scan(path, types=WIN_TYPES + (b"ACTI", b"WEAP"), ids=(SCHOOL_SAFE, *SICK_VENDORS)):
            if r.type in WIN_TYPES + (b"ACTI", b"WEAP") or (r.type == b"CONT" and r.form_id in (SCHOOL_SAFE, *SICK_VENDORS)):
                fid = (own[r.form_id >> 24] << 24) | (r.form_id & 0xFFFFFF)
                win[fid] = (r, own)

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
        if edid(r) in RANKED_CHALLENGES:
            c, subs = copy(r, fid)
            assert own == list(range(len(own))) or not any(s.type == b"SCRI" for s in subs), \
                f"{edid(r)}: copy needs form id remapping"
            for i, sub in enumerate(subs):
                if sub.type == b"DATA":
                    d = list(struct.unpack("<IIIIHHI", sub.data))
                    pname, goal, top = RANKED_CHALLENGES[edid(r)]
                    d[1], d[2], d[3] = goal, d[2] | CHAL_RECURRING, min(d[3] or RANKED_INTERVAL, goal // 2)
                    subs[i] = Subrecord(b"DATA", struct.pack("<IIIIHHI", *d))
                elif sub.type == b"DESC":
                    pname, goal, top = RANKED_CHALLENGES[edid(r)]
                    subs[i] = Subrecord(b"DESC", sub.data.rstrip(b"\0") + f" Every {goal} is a rank of "
                                        f"{pname}, up to {top}.".encode() + b"\0")
            c.raw = build_subrecords(subs)
            c._subs = None
            chal.append(c)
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
        elif r.type == b"PERK" and edid(r) == "IntenseTraining":
            c, subs = copy(r, fid)
            i = next(i for i, s in enumerate(subs) if s.type == b"DATA")
            d = bytearray(subs[i].data)
            d[2] = INTENSE_TRAINING_RANKS      # DATA: trait, min level, ranks, playable, hidden
            subs[i] = Subrecord(b"DATA", bytes(d))
            c.raw = build_subrecords(subs)
            c._subs = None
            perk.append(c)
        elif r.type == b"PERK" and edid(r) == DNAVENGER:
            c, subs = copy(r, fid)
            assert all(struct.unpack("<I", s.data[12:16])[0] >> 24 == 0 for s in subs if s.type == b"CTDA"), \
                "DNAvenger: a condition names a form outside FalloutNV.esm: needs remapping"
            at = [i for i, s in enumerate(subs) if s.type == b"EPFD"]
            assert len(at) == len(DNAVENGER_MULTS), "DNAvenger's entries changed"
            for i, m in zip(at, DNAVENGER_MULTS):
                subs[i] = Subrecord(b"EPFD", struct.pack("<f", m))
            i = next(i for i, s in enumerate(subs) if s.type == b"DESC")
            subs[i] = Subrecord(b"DESC", subs[i].data.replace(b"+10% per rank", b"+20% per rank"))
            assert b"+20% per rank" in subs[i].data, "DNAvenger's description changed"
            c.raw = build_subrecords(subs)
            c._subs = None
            perk.append(c)
        elif r.type == b"PERK" and edid(r) in RANKED_PERKS:
            c, subs = copy(r, fid)
            assert own == list(range(len(own))), f"{edid(r)}: copy needs form id remapping"
            first = next((i for i, s in enumerate(subs) if s.type == b"PRKE"), len(subs))
            head, old_entries = subs[:first], subs[first:]
            i = next(i for i, s in enumerate(head) if s.type == b"DATA")
            d = bytearray(head[i].data)
            d[2] = RANKED_PERKS[edid(r)]
            head[i] = Subrecord(b"DATA", bytes(d))
            i = next(i for i, s in enumerate(head) if s.type == b"DESC")
            if edid(r) == "WaterChallengePerk":
                assert not old_entries, "Camel has perk entries now"
                desc, entries = (b"Your frequent water consumption has led to improved benefits from drinking "
                                 b"hydrating fluids: +2% hydration per rank (20% at rank 10). Rank 10: +1 skill point "
                                 b"every level-up.\0"), []
            elif edid(r) == "RadAwayChallengePerk":
                assert not old_entries, "Free Radical has perk entries now"
                desc, entries = (b"RadAway removes 5% more radiation per rank (25% at rank 5). Rank 5: +1 skill "
                                 b"point every level-up.\0"), []
            else:
                assert [s.type for s in old_entries] == [b"PRKE", b"DATA", b"EPFT", b"EPFD", b"PRKF"], \
                    "Tough Guy's entry changed"
                assert struct.unpack("<f", next(s.data for s in old_entries if s.type == b"EPFD"))[0] == \
                    struct.unpack("<f", struct.pack("<f", 0.8))[0], "Tough Guy's number changed"
                desc = head[i].data.rstrip(b"\0") + (b" Your limbs take 1.5% less damage per rank (6% at rank 4). "
                                                     b"Rank 5: crippled limbs mend enough to work once a fight is "
                                                     b"over, and +1 skill point every level-up.\0")
                entries = []
                for rank, mult in enumerate(TOUGH_GUY_MULTS):
                    for sub in old_entries:
                        if sub.type == b"PRKE":
                            sub = Subrecord(b"PRKE", bytes([sub.data[0], rank, sub.data[2]]))
                        elif sub.type == b"EPFD":
                            sub = Subrecord(b"EPFD", struct.pack("<f", mult))
                        entries.append(sub)
            head[i] = Subrecord(b"DESC", desc)
            entries += [Subrecord(b"PRKE", bytes([2, RANKED_PERKS[edid(r)] - 1, 1])), Subrecord(b"DATA", bytes([EP_SKILL_POINTS_PER_LEVEL, 2, 1])),
                        Subrecord(b"EPFT", b"\1"), Subrecord(b"EPFD", struct.pack("<f", 1.0)), Subrecord(b"PRKF", b"")]
            c.raw = build_subrecords(head + entries)
            c._subs = None
            perk.append(c)
        elif r.type == b"ALCH" and fid == RADAWAY:
            c, subs = copy(r, fid)
            first = next(i for i, s in enumerate(subs) if s.type == b"EFID")
            efits = [struct.unpack("<IIIIi", s.data) for s in subs if s.type == b"EFIT"]
            assert [e[0] for e in efits[:2]] == [50, 5] and efits[1][2] == 10, f"RadAway's effects changed: {efits}"
            assert all(struct.unpack("<I", s.data)[0] == RESTORE_RADS for s in subs if s.type == b"EFID")

            def rads(mag, dur, hardcore, rank=0):
                out = [Subrecord(b"EFID", struct.pack("<I", RESTORE_RADS)),
                       Subrecord(b"EFIT", struct.pack("<IIIIi", mag, 0, dur, 0, AV_RADS)),
                       cond(IS_HARDCORE_FN, 1 if hardcore else 0)]
                if rank:
                    out += [cond(HAS_PERK, 1, FREE_RADICAL_ID), cond(GET_GLOBAL, rank, ID["COFreeRadRank"])]
                return out
            effs = rads(50, 0, False) + rads(5, 10, True)
            for rank, bonus in enumerate(FREE_RADICAL_BONUS, 1):
                effs += rads(bonus, 0, False, rank) + rads(1, bonus, True, rank)
            c.raw = build_subrecords(subs[:first] + effs)
            c._subs = None
            perk.append(c)
        elif r.type == b"PERK" and edid(r) in ("Scoundrel", "MasterTrader", "TTWBarterTownChallengePerk"):
            c, subs = copy(r, fid)
            assert own == list(range(len(own))), f"{edid(r)}: copy needs form id remapping"
            first = next((i for i, x in enumerate(subs) if x.type == b"PRKE"), len(subs))
            head, old_entries = subs[:first], subs[first:]
            blocks = []
            for x in old_entries:
                if x.type == b"PRKE":
                    blocks.append([])
                blocks[-1].append(x)
            i = next(i for i, x in enumerate(head) if x.type == b"DATA")
            d = bytearray(head[i].data)
            entries = []
            if edid(r) == "Scoundrel":
                d[2], d[3] = 3, 0                        # 3 ranks, granted by the haggle chain
                desc = (b"You've got a way with a sales pitch. Each rank: +5 Barter and better odds when you haggle. "
                        b"Earned by haggling with vendors, and it leads somewhere.\0")
                for rank in range(3):                    # TTW's quest-stage entries stay; the price cut goes
                    entries += [x for b in blocks if b[0].data[0] == 0 and b[0].data[1] == rank for x in b]
                    entries += [Subrecord(b"PRKE", bytes([1, rank, 0])),
                                Subrecord(b"DATA", struct.pack("<I", ID[f"COScoundrel{rank + 1}"])), Subrecord(b"PRKF", b"")]
            elif edid(r) == "MasterTrader":
                d[3] = 0
                desc = (b"Every vendor sells to you for 10% less. The last step of the Scoundrel haggling challenges: "
                        b"+1 skill point every level-up.\0")
                assert len(blocks) == 1 and blocks[0][1].data[0] == EP_BUY_PRICE, "Master Trader's entry changed"
                entries = [x if x.type != b"EPFD" else Subrecord(b"EPFD", struct.pack("<f", MASTER_TRADER_MULT))
                           for x in blocks[0]]
                entries += [Subrecord(b"PRKE", bytes([2, 0, 1])), Subrecord(b"DATA", bytes([EP_SKILL_POINTS_PER_LEVEL, 2, 1])),
                            Subrecord(b"EPFT", b"\1"), Subrecord(b"EPFD", struct.pack("<f", 1.0)), Subrecord(b"PRKF", b"")]
            else:
                d[2] = 1
                desc = b"Your business sense pays off at the counter: better odds when you haggle.\0"
            head[i] = Subrecord(b"DATA", bytes(d))
            j = next(i for i, x in enumerate(head) if x.type == b"DESC")
            head[j] = Subrecord(b"DESC", desc)
            c.raw, c._subs = build_subrecords(head + entries), None
            perk.append(c)
        elif r.type == b"PERK" and edid(r) == DAY_TRIPPER:
            c, subs = copy(r, fid)
            i = next(i for i, s in enumerate(subs) if s.type == b"DESC")
            subs[i] = Subrecord(b"DESC", subs[i].data.rstrip(b"\0") + b" The catch: you get hooked more easily.\0")
            c.raw = build_subrecords(subs)
            c._subs = None
            perk.append(c)
        elif r.type == b"PERK" and edid(r) == "Comprehension":
            c, subs = copy(r, fid)
            i = next(i for i, s in enumerate(subs) if s.type == b"EPFD")
            subs[i] = Subrecord(b"EPFD", struct.pack("<f", BOOK_POINTS_COMPREHENSION))
            c.raw = build_subrecords(subs)
            c._subs = None
            perk.append(c)
    cont = []
    if not NV_ONLY:                           # the book teaches Daddy's Boy/Girl, Fallout 3 perks: TTW only
        r, own = win[SCHOOL_SAFE]
        assert own == list(range(len(own))), "safe copy needs form id remapping"
        c, subs = copy(r, SCHOOL_SAFE)
        at = max(i for i, s in enumerate(subs) if s.type in (b"CNTO", b"COED")) + 1
        subs[at:at] = [Subrecord(b"CNTO", struct.pack("<Ii", ID["CODaddyBook1"], 1))]
        c.raw = build_subrecords(subs)
        c._subs = None
        cont = [c]

    assert sum(edid(r) == "Comprehension" for r in perk) == 1, "Comprehension not found"
    assert sum(edid(r) == "IntenseTraining" for r in perk) == 1, "Intense Training not found"
    assert sum(edid(r) == DNAVENGER for r in perk) == 1, "DNAvenger not found"
    assert sum(edid(r) == DAY_TRIPPER for r in perk) == 1, "Day Tripper not found"
    assert {edid(r) for r in perk} >= set(RANKED_PERKS) | {"RadAway"}, "Free Radical, Tough Guy or RadAway not found"
    economy = {"Scoundrel", "MasterTrader", "TTWBarterTownChallengePerk"}
    assert NV_ONLY or {edid(r) for r in perk} >= economy, "Scoundrel, Master Trader or Barter Town not found"
    assert {edid(r) for r in chal} >= set(RANKED_CHALLENGES), "Free Radical's or Tough Guy's challenge not found"
    found = {edid(r) for r in perk} - {"Comprehension", "IntenseTraining", DNAVENGER, DAY_TRIPPER, "RadAway",
                                       *RANKED_PERKS, *economy}
    if NV_ONLY:                               # Fallout 3's perks aren't there to cut
        print(f"New Vegas only: not in these masters, left out: {sorted(CUT_PERKS - found)}")
        found |= CUT_PERKS - found
    if found != CUT_PERKS or len(chal) != len(CUT_CHALLENGES) + len(RANKED_CHALLENGES):
        sys.exit(f"cut perks/challenges missing: {CUT_PERKS - found}, challenges found {len(chal)}")
    print(f"challenge XP: {len(scpt)} reward scripts changed, by old value {dict(sorted(changes.items()))}; "
          f"cut {len(perk) - 8 - sum(edid(r) in economy for r in perk)} perks, Scoundrel/Master Trader/Barter Town reworked, Free Radical/Tough Guy at 5 ranks, Camel at 10, DNAvenger x{DNAVENGER_MULTS}, Day Tripper addiction x{DAY_TRIPPER_ADDICTION}, Intense Training at {INTENSE_TRAINING_RANKS} ranks, {len(chal)} challenges re-pointed")
    heavy, medium = armor_classes(win)
    print(f"armor lists: {len(heavy)} heavy, {len(medium)} medium (playable, winning records)")
    traps = trap_lists(win)
    print("trap lists: " + ", ".join(f"{k} {len(v)}" for k, v in traps.items()))
    return scpt, perk, chal, cont, ([formlist("COHeavyArmorList", heavy), formlist("COMediumArmorList", medium)] +
                                    [formlist(k, v) for k, v in traps.items()]), win


# ---- Character creation (user, 2026-12-09; special-sections.md part 0) ----
# - The start prompt asks once. Its script shows the box on every activation, and Doc Mitchell's last line (and
#   TTW's Vault 101 exit) activates it again after CoreOut has already asked: the box came back with its answer
#   ignored. OnActivate now shows it only while bModeSet is 0 (not answered yet).
# - Grim starts every S.P.E.C.I.A.L. at 3: CoreOut's scripts lower the stats before the menu, and the menus get
#   Grim's budget (7 x 3 + 5 = 26) instead of 40, so the player sees the 3s and spends the same 5 free points.
#   The Vit-o-Matic (NV), the "You're SPECIAL!" book (TTW) and the Vault 101 exit's "change S.P.E.C.I.A.L." choice
#   (TTW, SetSPECIALPoints 40) read the COPreset global. Not the Old World Blues re-spec (it resets every stat to 5).
# - 4 tag skills instead of 3 (Tag! is cut above): Doc Mitchell's tag menu (VCG01 stage 90), TTW's Vault 101 exit
#   and the Old World Blues re-spec ask for 4. Other paths (the G.O.A.T.) get the 4th from CoreOut's scripts.
GET_GLOBAL_OP, SHOW_MESSAGE, SET_TAG_SKILLS, SET_SPECIAL_POINTS = 0x104A, 0x1059, 0x121A, 0x1218
SHOW_VIGOR_TESTER, SHOW_SPECIAL_BOOK = 0x1245, 0x11EE
SPECIAL_BUDGET, GRIM_SPECIAL_BUDGET, TAG_SKILLS = 40, 26, 4
PROMPT_SCRIPT = 0x11F291                     # VCG01CasualHardcoreMessage's script (NV and TTW share it)
SPECIAL_MENUS = {0x104C03: SHOW_VIGOR_TESTER,      # Vit-o-Matic (NV; TTW's copy skips it after the FO3 start)
                 0x0602ECB9: SHOW_SPECIAL_BOOK,    # CG01SpecialBookSCRIPT (Fallout3.esm, TTW)
                 0x0605CF93: SET_SPECIAL_POINTS}   # Vault 101 exit review (TTW): button 2
TAG_SCRIPTS = [0x0605CF93, 0x1164A4]         # TTW's Vault 101 exit review, the Old World Blues re-spec
VCG01 = 0x104C1C                             # Doc Mitchell's quest: stage 90 opens the tag menu


def _int_stmt(op, n, extra=()):
    return sc.Statement(op, struct.pack("<H", 1 + len(extra)) + sc.int_param(n) + b"".join(extra))


def _tags_to(stmts, count):
    """SetTagSkills 3 [x] -> SetTagSkills count [x]; returns how many were changed."""
    n = 0
    for s in stmts:
        if s.op == SET_TAG_SKILLS and s.data[2:7] == sc.int_param(3):
            s.data = s.data[:2] + sc.int_param(count) + s.data[7:]
            n += 1
    return n


def _script_subs(subs, stmts, add_refs=(), text=None):
    """Write changed code back into a script's subrecords: SCHR counts, SCDA, extra SCRO refs, SCTX."""
    code = sc.build(stmts)
    refs = sum(1 for s in subs if s.type in (b"SCRO", b"SCRV"))
    out = []
    for s in subs:
        if s.type == b"SCHR":
            d = bytearray(s.data)
            struct.pack_into("<II", d, 4, refs + len(add_refs), len(code))
            out.append(Subrecord(b"SCHR", bytes(d)))
        elif s.type == b"SCDA":
            out.append(Subrecord(b"SCDA", code))
        elif s.type == b"SCTX" and text:
            out.append(Subrecord(b"SCTX", text(s.data.decode("latin1")).encode("latin1")))
        else:
            out.append(s)
    if add_refs:
        last = max(i for i, s in enumerate(out) if s.type in (b"SCRO", b"SCRV"))
        out[last + 1:last + 1] = [Subrecord(b"SCRO", struct.pack("<I", f)) for f in add_refs]
    return out


def _local_index(subs, name):
    for i, s in enumerate(subs):
        if s.type == b"SLSD" and subs[i + 1].data.rstrip(b"\0").decode().lower() == name.lower():
            return struct.unpack_from("<I", s.data)[0]
    raise SystemExit(f"no local variable {name}")


def _identity(r, own, what):
    assert own == list(range(len(own))), f"{what} {r.form_id:08X}: copy needs form id remapping"


# TTW's start question on NVForever (user, 2026-12-10): TTW's Capital Wasteland side won't run in NVForever until it
# is finished, so the NVForever build with TTW always takes TTW's own Mojave start (Doc Mitchell's house, 2281, the
# radio): TTWStartScript's ShowMessage TTWStartMessage is taken out and its answer set to 1 ("Start in Mojave
# Wasteland"). The xNVSE build still asks: the Capital Wasteland works there.
TTW_START_SCRIPT, MOJAVE_BUTTON = "TTWStartScript", 1
GET_BUTTON_PRESSED = 0x101F


def mojave_start(win):
    """NVForever + TTW: TTW's start script without its question, always the Mojave start. -> SCPT"""
    hits = [fid for fid, (r, own) in win.items() if r.type == b"SCPT" and edid(r) == TTW_START_SCRIPT]
    assert len(hits) == 1, f"{TTW_START_SCRIPT}: {len(hits)}"
    r, own = win[hits[0]]
    _identity(r, own, TTW_START_SCRIPT)
    c, subs = copy(r)
    stmts = sc.parse(next(s.data for s in subs if s.type == b"SCDA"))
    asks = [i for i, s in enumerate(stmts) if s.op == SHOW_MESSAGE]
    assert len(asks) == 1, f"{TTW_START_SCRIPT}: {len(asks)} messages"
    button = _local_index(subs, "iButton")
    answer = [i for i, s in enumerate(stmts) if s.op == sc.SET
              and s.data[:3] == b"s" + struct.pack("<H", button) and struct.pack("<H", GET_BUTTON_PRESSED) in s.data]
    assert len(answer) == 1, f"{TTW_START_SCRIPT}: {len(answer)} GetButtonPressed"
    expr = f" {MOJAVE_BUTTON}".encode()
    stmts[answer[0]] = sc.Statement(sc.SET, b"s" + struct.pack("<HH", button, len(expr)) + expr)
    del stmts[asks[0]]
    subs = _script_subs(subs, stmts, text=lambda t: re.sub(
        r"(?i)set\s+iButton\s+to\s+GetButtonPressed",
        f"set iButton to {MOJAVE_BUTTON}   ; CoreOut (NVForever): always the Mojave start", re.sub(
            r"(?im)^\s*ShowMessage\s+TTWStartMessage[^\r\n]*\r?\n", "", t, count=1), count=1))
    c.raw = build_subrecords(subs)
    c._subs = None
    print("TTW start: no question, always the Mojave start (NVForever)")
    return c


def char_creation(win):
    """Overrides of the start prompt's script, the S.P.E.C.I.A.L. menus and the tag menus. -> (SCPT, QUST)"""
    scpt = {}

    r, own = win[PROMPT_SCRIPT]
    _identity(r, own, "prompt script")
    c, subs = copy(r)
    stmts = sc.parse(next(s.data for s in subs if s.type == b"SCDA"))
    at = next(i for i, s in enumerate(stmts) if s.op == SHOW_MESSAGE)
    assert stmts[at - 1].op == sc.BEGIN and stmts[at + 1].op == sc.END, "unexpected prompt script layout"
    mode = _local_index(subs, "bModeSet")
    stmts[at:at + 1] = [sc.if_(sc.IF, sc.expr(sc.local("s", mode), "0", "==")), stmts[at], sc.Statement(sc.ENDIF)]
    subs = _script_subs(subs, stmts, text=lambda t: re.sub(
        r"(?i)(begin\s+onactivate\s*\r?\n)(\s*)(showmessage[^\r\n]*)(\r?\n)",
        r"\1\2if bModeSet == 0   ; CoreOut: ask once\4\2\t\3\4\2endif\4", t, count=1))
    c.raw = build_subrecords(subs)
    c._subs = None
    scpt[PROMPT_SCRIPT] = c

    for fid, op in SPECIAL_MENUS.items():
        if fid not in win:                    # Fallout 3's in the New Vegas-only build
            assert NV_ONLY and fid >> 24 >= len(NV_MASTERS), hex(fid)
            continue
        r, own = win[fid]
        _identity(r, own, "S.P.E.C.I.A.L. menu script")
        c, subs = copy(r)
        stmts = sc.parse(next(s.data for s in subs if s.type == b"SCDA"))
        hits = [i for i, s in enumerate(stmts) if s.op == op and s.data == _int_stmt(op, SPECIAL_BUDGET).data]
        assert len(hits) == 1, f"{fid:08X}: {len(hits)} menu calls"
        preset = sum(1 for s in subs if s.type in (b"SCRO", b"SCRV")) + 1
        at, old = hits[0], stmts[hits[0]]
        stmts[at:at + 1] = [sc.if_(sc.IF, sc.expr(sc.call(GET_GLOBAL_OP, sc.ref(preset)), "2", "==")),
                            _int_stmt(op, GRIM_SPECIAL_BUDGET), sc.Statement(sc.ELSE, b"\0\0"), old,
                            sc.Statement(sc.ENDIF)]
        if fid in TAG_SCRIPTS:
            assert _tags_to(stmts, TAG_SKILLS) == 1, f"{fid:08X}: tag menu"

        def text(t, op=op):
            name = {SHOW_VIGOR_TESTER: "ShowLoveTesterMenuParams", SHOW_SPECIAL_BOOK: "(?:ssbmp|ShowSPECIALBookMenuParams)",
                    SET_SPECIAL_POINTS: "SetSPECIALPoints"}[op]
            t = re.sub(rf"(?im)^(\s*)({name})\s+{SPECIAL_BUDGET}\b([^\r\n]*)(\r?\n)",
                       rf"\1if GetGlobalValue COPreset == 2   ; CoreOut Grim: every stat starts at 3\4"
                       rf"\1\t\2 {GRIM_SPECIAL_BUDGET}\4\1else\4\1\t\2 {SPECIAL_BUDGET}\3\4\1endif\4", t, count=1)
            return re.sub(r"(?i)(SetTagSkills\s+)3\b", rf"\g<1>{TAG_SKILLS}", t)
        c.raw = build_subrecords(_script_subs(subs, stmts, [ID["COPreset"]], text))
        c._subs = None
        scpt[fid] = c

    for fid in TAG_SCRIPTS:
        if fid in scpt or fid not in win:
            continue
        r, own = win[fid]
        c, subs = copy(r, fid)
        stmts = sc.parse(next(s.data for s in subs if s.type == b"SCDA"))
        assert _tags_to(stmts, TAG_SKILLS) == 1, f"{fid:08X}: tag menu"
        subs = _script_subs(subs, stmts, text=lambda t: re.sub(r"(?i)(SetTagSkills\s+)3\b", rf"\g<1>{TAG_SKILLS}", t))
        if own != list(range(len(own))):      # Old World Blues' copy in the New Vegas-only build
            subs = [Subrecord(b"SCRO", struct.pack("<I", (own[struct.unpack("<I", s.data)[0] >> 24] << 24)
                                                   | (struct.unpack("<I", s.data)[0] & 0xFFFFFF)))
                    if s.type == b"SCRO" else s for s in subs]
        c.raw = build_subrecords(subs)
        c._subs = None
        scpt[fid] = c

    r, own = win[VCG01]
    _identity(r, own, "Doc Mitchell's quest")
    c, subs = copy(r)
    changed = 0
    for i, s in enumerate(subs):
        if s.type == b"SCDA":
            stmts = sc.parse(s.data)
            if _tags_to(stmts, TAG_SKILLS):
                subs[i] = Subrecord(b"SCDA", sc.build(stmts))
                changed += 1
        elif s.type == b"SCTX":
            subs[i] = Subrecord(b"SCTX", re.sub(rb"(?i)(SetTagSkills\s+)3\b", rb"\g<1>4", s.data))
    assert changed == 1, f"Doc Mitchell's tag menu: {changed}"
    c.raw = build_subrecords(subs)
    c._subs = None
    print(f"character creation: prompt asks once, {len(scpt) - 1} menu scripts, Doc Mitchell's tag menu")
    return [scpt[f] for f in sorted(scpt)], [c]


# ---- Strength section perks (docs/mods/special-sections.md, 2026-11-30) ----
# Entry point layout copied from vanilla: PRKE (type 2 = entry point, rank 0, priority 0), DATA (entry point,
# function 3 = multiply value, tab count), PRKC tab + CTDA conditions, EPFT 1 (float), EPFD value, PRKF.
EP_WEAPON_DAMAGE, EP_ATTACK_SPEED = 0, 43     # Calculate Weapon Damage (3 tabs), Modify Attack Speed (2 tabs)
GET_AV, GET_LEVEL, GET_WEAPON_SKILL, HAS_PERK = 14, 80, 109, 449
AV_MELEE_SKILL, AV_UNARMED_SKILL, AV_CHA = 38, 45, 8
OR, LE, RUN_REF, PLAYER_REF = 0x01, 0xA0, 2, 0x14
HEAVY_HITTER_PER_POINT = 0.02                 # +2% melee/unarmed damage per Strength point (Str 10: +20%)
QUICK_HANDS_PER_POINT = 0.015                 # +1.5% melee/unarmed attack speed per Strength point (Str 10: +15%)


def cond(func, value, p1=0, op=EQ, run=0, ref=0):
    return Subrecord(b"CTDA", struct.pack("<B3sfHHIIII", op, b"\0\0\0", float(value), func, 0, p1, 0, run, ref))


def entry(ep, tabs, mult, owner=(), weapon=()):
    out = [Subrecord(b"PRKE", bytes([2, 0, 0])), Subrecord(b"DATA", bytes([ep, 3, tabs]))]
    if owner:
        out += [Subrecord(b"PRKC", b"\0")] + list(owner)
    if weapon:
        out += [Subrecord(b"PRKC", b"\1")] + list(weapon)
    return out + [Subrecord(b"EPFT", b"\1"), Subrecord(b"EPFD", struct.pack("<f", mult)), Subrecord(b"PRKF", b"")]


def melee_or_unarmed():
    return [cond(GET_WEAPON_SKILL, 1, AV_MELEE_SKILL, EQ | OR), cond(GET_WEAPON_SKILL, 1, AV_UNARMED_SKILL, EQ | OR)]


def perk_rec(name, full, desc, data, reqs, entries, icon=None):
    subs = [Subrecord(b"EDID", z(name)), Subrecord(b"FULL", z(full)), Subrecord(b"DESC", z(desc))]
    if icon:
        subs.append(Subrecord(b"ICON", z(icon)))
    subs += reqs + [Subrecord(b"DATA", bytes(data))]
    for e in entries:
        subs += e
    return rec(b"PERK", ID[name], subs)


def strength_perks():
    hidden = [0, 0, 1, 0, 1]                  # trait no, level 0, 1 rank, not playable, hidden
    unarmed = [entry(EP_WEAPON_DAMAGE, 3, 1 + 0.002 * s, owner=[cond(GET_AV, s, AV_STR)],
                     weapon=[cond(GET_WEAPON_SKILL, 1, AV_UNARMED_SKILL)]) for s in range(1, 11)]
    team = [entry(EP_WEAPON_DAMAGE, 3, (1 + 0.01 * c) / (1 + 0.05 * c),
                  owner=[cond(GET_AV, c, AV_CHA, run=RUN_REF, ref=PLAYER_REF)]) for c in range(1, 11)]
    pick = [0, 6, 1, 1, 0]                    # level-up pick from level 6, 1 rank, playable
    need = [cond(GET_AV, 5, AV_STR, GE)]      # Strength 5
    hh = [entry(EP_WEAPON_DAMAGE, 3, 1 + HEAVY_HITTER_PER_POINT * s, owner=[cond(GET_AV, s, AV_STR)],
                weapon=melee_or_unarmed()) for s in range(1, 11)]
    qh = [entry(EP_ATTACK_SPEED, 2, 1 + QUICK_HANDS_PER_POINT * s, owner=[cond(GET_AV, s, AV_STR)],
                weapon=melee_or_unarmed()) for s in range(1, 11)]
    addiction = [entry(EP_ADDICTION_CHANCE, 1, DAY_TRIPPER_ADDICTION, owner=[cond(HAS_PERK, 1, DAY_TRIPPER_ID)])]
    return [
        perk_rec("CODayTripperAddiction", "CoreOut: Day Tripper (addiction)",
                 "With Day Tripper, addiction chance x1.25.", hidden, [], addiction),
        perk_rec("COUnarmedStrength", "CoreOut: Strength (unarmed)", "Unarmed damage +0.2% per point of Strength.",
                 hidden, [], unarmed),
        perk_rec("COTeamDamage", "CoreOut: companion damage",
                 "Companions gain +1% damage per point of your Charisma (the game's own Nerve is +5%).", hidden, [], team),
        perk_rec("COHeavyHitter", "Heavy Hitter",
                 "You put your whole back into it. Melee and unarmed attacks do +2% damage per point of Strength. "
                 "You can't also have Quick Hands.", pick,
                 need + [cond(HAS_PERK, 0, ID["COQuickHands"])], hh,
                 "interface\\icons\\pipboyimages\\perks\\perk_unstoppable_force.dds"),
        perk_rec("COQuickHands", "Quick Hands",
                 "Strength in the wrists, not the back. Melee and unarmed attacks are +1.5% faster per point of "
                 "Strength. You can't also have Heavy Hitter.", pick,
                 need + [cond(HAS_PERK, 0, ID["COHeavyHitter"])], qh,
                 "interface\\icons\\pipboyimages\\perks\\perk_slayer.dds"),
    ]


# ---- The critical-hit chain (perk stage A5; perk-rework.md, user 2026-11-29 / 2026-12-05 / 2026-12-11) ----
# Five Pip-Boy challenges in a row; each step's reward is granted and the next step unlocked by CoreOut's scripts
# (CritChain.gek). Steps 1-4 are the game's own "hit an enemy" type with value2 1 (critical hits), any body part
# (value1 0) and any weapon (value3 0, no list), the same type as vanilla's weapon crit challenges, so the engine
# counts them. Step 5 counts sneak-attack criticals, which no challenge type tells apart: it's scripted
# (IncrementScriptedChallenge from SneakCrit.gek, JIP's critical-hit event). Steps 2-5 start disabled (locked, out
# of the Pip-Boy) until the step before is done. Counts are per step, each from zero once unlocked.
# Rewards: 1 Desperate Measures (CoreOut's own, in place of TTW Perks Expanded's Black Cat; original by the user's
# rule of 2026-12-05), 2 Finesse, 3 Better Criticals, 4 Grim Reaper's Sprint, 5 Unseen Hand (CoreOut's own, in place
# of Silent Assassin); the chain's last perk carries the 4+ steps rule: +1 skill point every level-up.
CHAL_HIT, CHAL_SCRIPTED = 3, 13
CHAL_START_DISABLED, CHAL_SHOW_ZERO = 1, 4
EP_CRIT_CHANCE, EP_CRIT_DAMAGE, EP_SKILL_POINTS = 1, 2, 10
GET_HEALTH_PERCENT, IS_SNEAKING = 0x1AF, 0x11E
LT = 0x80
CRIT_CHAIN = [  # (id, name, description, threshold); rewards are in make_coreout.py's CritChain.gek
    ("COChalCrit1", "Critical Path I", "Score 25 Critical Hits.", 25),
    ("COChalCrit2", "Critical Path II", "Score 75 more Critical Hits.", 75),
    ("COChalCrit3", "Critical Path III", "Score 150 more Critical Hits.", 150),
    ("COChalCrit4", "Critical Path IV", "Score 300 more Critical Hits.", 300),
    ("COChalSneakCrit", "Critical Path V", "Score 100 Sneak Attack Critical Hits.", 100),
]


# ---- Skill checks package (perk-stages.md, 2026-12-11) ----
# A passed dialogue skill check is a response (INFO) whose condition is "the player's skill >= N": New Vegas writes a
# check as a pass response (>=) and a fail response (<) in the same topic. Every such response goes in
# COSkillCheckInfos (25 XP once each, SkillCheck.gek on JIP's dialog-topic event); Speech ones also in
# COSpeechCheckInfos (they count toward the four perks below). Fallout 3's percent speech challenges aren't
# conditions and aren't counted (Mojave first).
AV_SKILLS, AV_SPEECH, RUN_TARGET = range(32, 46), 43, 1
SPEECH_CHALS = [  # (id, name, description): 25 speech checks won, by your sex and theirs; the scripts grant the perk
    ("COChalBlackWidow", "Black Widow", "As a woman, win 25 speech checks against men."),
    ("COChalLadyKiller", "Lady Killer", "As a man, win 25 speech checks against women."),
    ("COChalBachelor", "Confirmed Bachelor", "As a man, win 25 speech checks against men."),
    ("COChalCherchez", "Cherchez La Femme", "As a woman, win 25 speech checks against women."),
]
SPEECH_GOAL = 25


def camel_effects(subs, own):
    """A drink's subrecords with Camel's HasPerk-gated effect made per-rank, or None if it has none. `own` maps the
    source plugin's master indexes to CoreOut's (form ids in EFID and conditions are rewritten with it)."""
    def fix(sub):
        if sub.type == b"EFID" or (sub.type == b"SCRI"):
            v = struct.unpack("<I", sub.data)[0]
            return Subrecord(sub.type, struct.pack("<I", (own[v >> 24] << 24) | (v & 0xFFFFFF)))
        if sub.type == b"CTDA":
            d = bytearray(sub.data)
            for o in (12, 16):
                v = struct.unpack_from("<I", d, o)[0]
                if 0 < v >> 24 < len(own):
                    struct.pack_into("<I", d, o, (own[v >> 24] << 24) | (v & 0xFFFFFF))
            return Subrecord(b"CTDA", bytes(d))
        return sub
    subs = [fix(x) for x in subs]
    first = next((i for i, x in enumerate(subs) if x.type == b"EFID"), None)
    if first is None:
        return None
    head, effects = subs[:first], []
    for x in subs[first:]:
        if x.type == b"EFID":
            effects.append([])
        effects[-1].append(x)
    def is_camel(e):
        return any(x.type == b"CTDA" and struct.unpack_from("<H", x.data, 8)[0] == HAS_PERK
                   and struct.unpack_from("<I", x.data, 12)[0] == CAMEL_ID for x in e)
    if not any(is_camel(e) for e in effects):
        return None
    extra = []
    for k, e in enumerate(effects):
        if not is_camel(e):
            continue
        efit = next(x for x in e if x.type == b"EFIT")
        mag = struct.unpack_from("<I", efit.data)[0]
        base = max(25, round(mag / 0.15 / 25) * 25)          # the bonus was ~15% of the drink's base hydration
        def rank(n):
            d = bytearray(efit.data)
            struct.pack_into("<I", d, 0, max(1, round(base * CAMEL_PER_RANK * n)))
            return [x if x.type != b"EFIT" else Subrecord(b"EFIT", bytes(d)) for x in e] + \
                [cond(GET_GLOBAL, n, ID["COCamelRank"])]
        effects[k] = rank(1)
        for n in range(2, CAMEL_RANKS + 1):
            extra.append(rank(n))
    return head + [x for e in effects + extra for x in e]


def camel_pass(win, built):
    """Camel's per-rank effects: edits records CoreOut already writes (`built`, e.g. the water spells), returns
    copies of the other drinks that have the effect."""
    have = {r.form_id: r for r in built}
    new = []
    for fid, (r, own) in sorted(win.items()):
        if r.type not in (b"ALCH", b"SPEL", b"INGR"):
            continue
        if fid in have:
            c = have[fid]
            subs = camel_effects(list(c.subrecords), list(range(len(MASTERS) + 1)))
            if subs:
                c.raw, c._subs = build_subrecords(subs), None
            continue
        subs = camel_effects(list(r.subrecords), own)
        if subs:
            c, _ = copy(r, fid)
            c.raw, c._subs = build_subrecords(subs), None
            new.append(c)
    n = sum(1 for r in built if any(x.type == b"CTDA" and struct.unpack_from("<I", x.data, 12)[0] == ID["COCamelRank"]
                                    for x in r.subrecords)) + len(new)
    assert n >= (9 if NV_ONLY else 10), f"Camel: only {n} drinks"     # NV-only: 9 (audit, 2026-12-13)
    print(f"Camel of the Wastes: {n} drinks get per-rank effects")
    return new


def skill_check_infos(data_dir):
    """Pass responses of skill checks in the winning dialogue (last master wins), in CoreOut's numbering."""
    win = {}
    for idx, name in enumerate(MASTERS):
        path = os.path.join(data_dir, name)
        own = [MASTERS.index(m) for m in read_masters(path)] + [idx]
        for r in scan(path, types=(b"INFO",)):
            win[(own[r.form_id >> 24] << 24) | (r.form_id & 0xFFFFFF)] = r
    checks, speech = [], []
    for fid, r in sorted(win.items()):
        avs = set()
        for sub in r.subrecords:
            if sub.type != b"CTDA" or len(sub.data) < 24:
                continue
            op, fn, av = sub.data[0] & 0xE0, struct.unpack_from("<H", sub.data, 8)[0], struct.unpack_from("<I", sub.data, 12)[0]
            run, ref = struct.unpack_from("<I", sub.data, 20)[0], struct.unpack_from("<I", sub.data, 24)[0] if len(sub.data) >= 28 else 0
            if fn == GET_AV and op == GE and av in AV_SKILLS and (run == RUN_TARGET or (run == RUN_REF and ref == PLAYER_REF)):
                avs.add(av)
        if avs:
            checks.append(fid)
            if AV_SPEECH in avs:
                speech.append(fid)
    assert len(checks) > 400 and len(speech) > 100, (len(checks), len(speech))
    print(f"skill checks: {len(checks)} pass responses, {len(speech)} of them Speech")
    return checks, speech


def haggle_chals():
    out = []
    for n, (name, full, desc, goal) in enumerate(HAGGLE_CHAIN):
        flags = CHAL_SHOW_ZERO | (CHAL_START_DISABLED if n else 0)
        data = struct.pack("<IIIIHHI", CHAL_SCRIPTED, goal, flags, 5, 0, 0, 0)
        out.append(rec(b"CHAL", ID[name], [Subrecord(b"EDID", z(name)), Subrecord(b"FULL", z(full)),
                                            Subrecord(b"DESC", z(desc)), Subrecord(b"DATA", data)]))
    return out


def scoundrel_spells():
    return [spel(f"COScoundrel{n}", f"Scoundrel ({n})", effect(INC_BARTER, SCOUNDREL_BARTER * n, AV_BARTER, []))
            for n in (1, 2, 3)]


def speech_chals():
    data = struct.pack("<IIIIHHI", CHAL_SCRIPTED, SPEECH_GOAL, CHAL_SHOW_ZERO | CHAL_START_DISABLED, 5, 0, 0, 0)
    return [rec(b"CHAL", ID[name], [Subrecord(b"EDID", z(name)), Subrecord(b"FULL", z(full)),
                                    Subrecord(b"DESC", z(desc)), Subrecord(b"DATA", data)])
            for name, full, desc in SPEECH_CHALS]


def crit_chain():
    chals = []
    for n, (name, full, desc, goal) in enumerate(CRIT_CHAIN):
        kind = CHAL_SCRIPTED if name == "COChalSneakCrit" else CHAL_HIT
        flags = CHAL_SHOW_ZERO | (CHAL_START_DISABLED if n else 0)
        crit = 1 if kind == CHAL_HIT else 0
        data = struct.pack("<IIIIHHI", kind, goal, flags, 0, 0, crit, 0)
        chals.append(rec(b"CHAL", ID[name], [Subrecord(b"EDID", z(name)), Subrecord(b"FULL", z(full)),
                                             Subrecord(b"DESC", z(desc)), Subrecord(b"DATA", data)]))
    reward = [0, 0, 1, 0, 0]                  # not a trait, level 0, 1 rank, not playable (granted), shown
    desperate = [entry(EP_CRIT_CHANCE, 3, 2.0, owner=[cond(GET_HEALTH_PERCENT, 0.25, op=LT)]),
                 entry(EP_CRIT_CHANCE, 3, 1.5, owner=[cond(GET_HEALTH_PERCENT, 0.25, op=GE),
                                                      cond(GET_HEALTH_PERCENT, 0.5, op=LT)])]
    unseen = [entry(EP_CRIT_DAMAGE, 3, 2.0, owner=[cond(IS_SNEAKING, 1)]),
              [Subrecord(b"PRKE", bytes([2, 0, 0])), Subrecord(b"DATA", bytes([EP_SKILL_POINTS, 2, 1])),
               Subrecord(b"EPFT", b"\1"), Subrecord(b"EPFD", struct.pack("<f", 1.0)), Subrecord(b"PRKF", b"")]]
    perks = [
        perk_rec("CODesperateMeasures", "Desperate Measures",
                 "Backed into a corner, you start finding the soft spots. Below half health your chance of a "
                 "critical hit is x1.5, below a quarter x2.", reward, [], desperate,
                 "interface\\icons\\pipboyimages\\perks\\perk_challenge.dds"),
        perk_rec("COUnseenHand", "Unseen Hand",
                 "They never see it coming. Sneak attack critical hits do double damage. The last step of the "
                 "Critical Path: +1 skill point every level-up.", reward, [], unseen,
                 "interface\\icons\\pipboyimages\\perks\\perk_challenge.dds"),
    ]
    return chals, perks


# ---- Endurance and Agility sections: armor (docs/mods/special-sections.md, 2026-11-30) ----
# Armor class lives in BMDT's general-flags byte (offset 4): 0x08 medium, 0x80 heavy (power armor 0xA0 is heavy
# too), none = light; 0x40 = not playable. Checked on Leather (light), Combat (medium), Metal and T-45d (heavy).
BMDT_MEDIUM, BMDT_HEAVY, BMDT_NONPLAYABLE = 0x08, 0x80, 0x40
GET_EQUIPPED, AV_END, AV_AGI_ = 182, 7, 10
EP_AP_REGEN, EP_AP_COST, EP_ITEM_DAMAGE = 39, 40, 68   # Nerves of Steel / Fast Shot / Regular Maintenance layouts
LT = 0x80
HEAVY_STEP = 0.02                              # 2% per Endurance point below 6 or above 7 (user, 2026-11-30)


def armor_classes(win):
    heavy, medium = [], []
    for fid, (r, own) in sorted(win.items()):
        if r.type != b"ARMO":
            continue
        bmdt = next((x.data for x in r.subrecords if x.type == b"BMDT"), b"")
        if len(bmdt) < 5 or bmdt[4] & BMDT_NONPLAYABLE or not any(x.type == b"FULL" for x in r.subrecords):
            continue
        if bmdt[4] & BMDT_HEAVY:
            heavy.append(fid)
        elif bmdt[4] & BMDT_MEDIUM:
            medium.append(fid)
    return heavy, medium


def formlist(name, fids):
    return rec(b"FLST", ID[name], [Subrecord(b"EDID", z(name))] +
               [Subrecord(b"LNAM", struct.pack("<I", f)) for f in fids])


def wearing(name):
    return cond(GET_EQUIPPED, 1, ID[name])


def armor_effects():
    """Low Agility (below 5): sneaking in medium armor -10, in heavy armor -50 ("nearly impossible"). Everyone."""
    low = cond(GET_AV, 5, AV_AGI_, LT)
    return (effect(ID["COReduceSneak"], 10, 42, [wearing("COMediumArmorList"), low]) +
            effect(ID["COReduceSneak"], 50, 42, [wearing("COHeavyArmorList"), low]))


def heavy_armor_perk():
    """Heavy armor by Endurance (player): 2% worse per point below 6, 2% better per point above 7, on AP costs,
    AP regen and gear wear (the wear hook covers all equipment). Move speed is in Pace.gek."""
    entries = []
    for e in list(range(1, 6)) + list(range(8, 11)):
        f = HEAVY_STEP * (6 - e) if e < 6 else -HEAVY_STEP * (e - 7)   # >0 = worse
        owner = [cond(GET_AV, e, AV_END), wearing("COHeavyArmorList")]
        entries += [entry(EP_AP_COST, 2, 1 + f, owner=owner), entry(EP_AP_REGEN, 2, 1 - f, owner=owner),
                    entry(EP_ITEM_DAMAGE, 1, 1 + f, owner=owner)]
    return perk_rec("COHeavyArmorEnd", "CoreOut: heavy armor and Endurance",
                    "In heavy armor, Endurance below 6 costs 2% per point (AP use, AP regen, wear), above 7 helps.",
                    [0, 0, 1, 0, 1], [], entries)


# ---- Perception section, decision c: traps hit 50% harder (docs/mods/special-sections.md, 2026-11-30) ----
# Traps share their explosions with the player's own explosives (MineFragExplosion, GrenadeFragExplosion...) and
# hurt in four ways, so nothing here changes a trap record: CoreOut's scripts (TrapHit.gek, TrapDmg.gek, TrapNear.gek
# in make_coreout.py) add damage when a hit or a loss of health comes from a trap, using these lists.
# A trap is an activator whose editor id, or its script's, says "trap" (not "trapped") and that can hurt:
# - FireWeapon (shotgun traps, pitching machines, laser tripwires): the projectile's source ref is the trap.
# - destruction stages (grenade bouquets, buried mines, gas fire traps, mailbox bombs, baby carriages): the
#   explosion is spawned with the trap as its owner and no actor behind it.
# - PlaceAtMe <explosion> in the script, no destruction stages (Mothership Zeta cryo traps).
# - scripted damage, "DamageAV health" (bear traps, the electrified toilet), or the engine's own trap hit
#   (fTrapDamage: swinging logs, I-beams, engines, brahmin corpses), both with no attacker and no hit data.
# Tripwires and pressure plates only set off their linked trap; scene triggers named "trap" (Freeside's alley
# ambush, the Neon factory, Arefu's minefield sniper) hurt through actors and are left out by the same rule.
TRAP_NAME = re.compile(r"trap(?!ped)", re.I)
TRAP_FIRES = re.compile(r"\bfireweapon\b", re.I)
TRAP_HURTS = re.compile(r"\b(damageav|damageactorvalue)\s+health\b|\bfTrapDamage\b", re.I)
TRAP_DOES = re.compile(r"(^|[\s.])(do|damageobject)\s+\d", re.I | re.M)
TRAP_PLACES = re.compile(r"\bplaceatme\s+\w*explosion", re.I)
TRAP_KILLS = re.compile(r"(^|[\s.])kill\b", re.I | re.M)
ANIM_HAND_TO_HAND, ANIM_LAND_MINE, ANIM_MINE_DROP = 0, 11, 12


def script_code(r):
    """A script record's source text without comments (SCTX)."""
    tx = next((s.data for s in r.subrecords if s.type == b"SCTX"), b"").decode("latin1")
    return "\n".join(line.split(";")[0] for line in tx.replace("\r", "").split("\n"))


def trap_lists(win):
    """COTrapList: every trap that can hurt. COTrapHurtList: those that hurt with no hit (scripted damage, engine
    trap hits). COTrapBlastList: those with destruction stages (they explode). COTrapPlaceList: those that place an
    explosion without destruction stages. COTrapWeaponList: weapons only traps fire (TrapBaseball, the Point Lookout
    pitching machine's grenades); weapons named "trap" that are hand-to-hand are the player's Bear Trap Fist and
    Dead Money ghost people's, not traps. COMineList: land mines and placed charges (mine animation, or "mine" in
    the editor id): a mine with no actor behind it is one placed in the world, a trap; the player's own have the
    player as attacker and stay as they are."""
    def remap(raw, own):
        i = struct.unpack("<I", raw)[0]
        return (own[i >> 24] << 24) | (i & 0xFFFFFF)

    out = {k: [] for k in ("COTrapList", "COTrapHurtList", "COTrapBlastList", "COTrapPlaceList",
                           "COTrapWeaponList", "COMineList")}
    for fid, (r, own) in sorted(win.items()):
        if r.type == b"WEAP":
            dnam = next((s.data for s in r.subrecords if s.type == b"DNAM"), b"")
            anim = dnam[0] if dnam else -1
            if TRAP_NAME.search(edid(r)) and anim != ANIM_HAND_TO_HAND:
                out["COTrapWeaponList"].append(fid)
            elif anim in (ANIM_LAND_MINE, ANIM_MINE_DROP) or re.search(r"mine", edid(r), re.I):
                out["COMineList"].append(fid)
            continue
        if r.type != b"ACTI":
            continue
        scri = next((s.data for s in r.subrecords if s.type == b"SCRI"), None)
        script = win.get(remap(scri, own), (None, None))[0] if scri else None
        if not (TRAP_NAME.search(edid(r)) or (script is not None and TRAP_NAME.search(edid(script)))):
            continue
        code = script_code(script) if script is not None else ""
        dest = any(s.type == b"DSTD" for s in r.subrecords)
        hurts = bool(TRAP_HURTS.search(code))
        places = bool(TRAP_PLACES.search(code))
        if not (dest or hurts or places or TRAP_FIRES.search(code) or TRAP_DOES.search(code)
                or TRAP_KILLS.search(code)):
            continue
        out["COTrapList"].append(fid)
        if hurts:
            out["COTrapHurtList"].append(fid)
        if dest:
            out["COTrapBlastList"].append(fid)
        elif places:
            out["COTrapPlaceList"].append(fid)
    return out


# ---- Agility section: stealth rework (docs/mods/special-sections.md, "Detection research", 2026-11-30) ----
# The engine's detection score reads the detector's Perception (clamped to 10) and, for the sight part, its Night Eye
# (light at your position x3). COSensesAbility is on every human race (so ghoul NPCs) and CoreOut's Senses.gek adds
# it to creatures near the player (creatures aren't races). Never on the player or a companion.
GET_IS_RACE, GET_IS_CREATURE, GET_PLAYER_TEAMMATE, GET_DISTANCE, GET_SLEEPING = 69, 64, 454, 1, 49
GHOUL_RACE, AV_NIGHT_EYE = 0x003B3E, 50
MELEE_RANGE = 150                              # "close enough to swing a bat at you", game units (Senses.gek too)


def senses_effects():
    """Creatures and ghouls: Perception +10 (so 10, the cap) and Night Eye. Anyone awake within melee range of the
    player: Perception +10 as well (Senses.gek does the player-side part: Sneak 0 while someone is that close)."""
    who = [not_player(), ctda(GET_PLAYER_TEAMMATE, 0)]
    beast = [ctda(GET_IS_CREATURE, 1, op=EQ | OR), ctda(GET_IS_RACE, 1, GHOUL_RACE)]
    close = [ctda(GET_SLEEPING, 0), cond(GET_DISTANCE, MELEE_RANGE, PLAYER_REF, LE)]
    return (effect(INC_PER, 10, AV_PER, who + beast) +
            effect(ID["CONightEye"], 1, AV_NIGHT_EYE, who + beast) +
            effect(INC_PER, 10, AV_PER, who + close))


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
            struct.pack_into("<i", d, 0, 1 if TEST_STOCK else BOOK_VALUE)
            s = Subrecord(b"ENIT", bytes(d))
        keep.append(s)
    r.raw = build_subrecords(keep)
    r._subs = None
    return r


# Perk Point book (perk-rework.md "Perk Point books", user idea 2026-11-29; built 2026-12-09): reading one opens the
# perk window for one extra pick (CoreOut's PointBook.gek, ShowOff's ShowPerkMenu). Where they drop is not decided
# yet; the --test-stock build puts 150 in Chet's shop in Goodsprings at 1 cap each, for testing (user, 2026-12-09),
# and 10 of CoreOut's other perk book (Daddy's Lessons, Vol. 1; TTW builds), also 1 cap.
STR_REQ_LABEL = "STR"                          # "Strength Req." ran into its number on the item card (user, 2026-12-09)
POINT_BOOK_NAME = "Perk Point Book"
POINT_BOOK_VALUE = 25000                       # perk books 25k-50k caps (user, 2026-11-29)
VENDOR_CHET = 0x104C7B                         # VendorContainerChet, FalloutNV.esm
TEST_STOCK = False
TEST_STOCK_COUNT = 150
TEST_DADDY_COUNT = 10                          # Daddy's Lessons, Vol. 1: a rank per read, 3 ranks at most


def point_book(mag):
    r, subs = copy(mag, ID["COPerkPointBook"])
    keep = []
    for s in subs:
        if s.type in (b"EFID", b"EFIT", b"CTDA"):
            continue
        if s.type == b"EDID":
            s = Subrecord(b"EDID", z("COPerkPointBook"))
        elif s.type == b"FULL":
            s = Subrecord(b"FULL", z(POINT_BOOK_NAME))
        elif s.type == b"ENIT":
            d = bytearray(s.data)
            struct.pack_into("<i", d, 0, 1 if TEST_STOCK else POINT_BOOK_VALUE)
            s = Subrecord(b"ENIT", bytes(d))
        keep.append(s)
    r.raw = build_subrecords(keep)
    r._subs = None
    return r


# Skill books (user, 2026-12-10): +5, and +10 with Comprehension. fBookPerkBonus is a book's points before the perks
# (FalloutNV.esm 3, TTW 1); Comprehension's Adjust Book Skill Points entry adds its value (vanilla 1).
BOOK_POINTS = 5.0
BOOK_POINTS_COMPREHENSION = 5.0

# The level-up jingles are muted (user, 2026-12-10: "loud and obnoxious"): the level-up music (DefaultSuccess, the
# default objects' Level Up Music: TTW ships Fallout 3's special\success.mp3 for it) and the level-up menu's
# MUSSuccess. Each keeps its record with no file, so nothing plays; the short UILevelUpText cue stays.
LEVEL_UP_SOUNDS = (0x089580, 0x078594)          # MUSC DefaultSuccess, SOUN MUSSuccess (FalloutNV.esm)


def muted(r):
    """A copy of a sound or music record without its file (FNAM)."""
    c, subs = copy(r)
    c.raw = build_subrecords([s for s in subs if s.type != b"FNAM"])
    c._subs = None
    return c


# Chet repairs at skill 100 in the --test-stock build (user, 2026-12-09): a top-level line in Goodsprings' dialogue
# quest that opens the repair menu (the end script is vanilla Raul's, "ShowRepairMenu"), and his NPC record with
# skills stored instead of auto-calculated, Repair 100, and the Repair service flag.
GS_CHET, GS_DIALOGUE = 0x104C78, 0x104C66      # GSChet, VFreeformGoodsprings (his lines' quest)

REPAIR_PROMPT = "Can you fix up some of my gear?"
REPAIR_REPLY = "Sure. Bring it here, I'll have it good as new. For a price."
SHOW_REPAIR_MENU = 0x117A


AUTO_CALC, SERVICE_REPAIR, SKILL_REPAIR = 0x10, 0x20000, 7    # ACBS flag, AIDT service, DNAM skill index

# Old Lady Gibson repairs at skill 100 in every build (user, 2026-12-10). She already offers repairs ("I need
# something repaired."), at Repair 12: only her skill changes.
GIBSON = 0x084206                               # OldLadyGibson


def repairer(npc):
    """The NPC's record with skills stored instead of auto-calculated, Repair 100 and the Repair service."""
    c, subs = copy(npc)
    for i, s in enumerate(subs):
        d = bytearray(s.data)
        if s.type == b"ACBS":
            struct.pack_into("<I", d, 0, struct.unpack_from("<I", d)[0] & ~AUTO_CALC)
        elif s.type == b"AIDT":
            struct.pack_into("<I", d, 8, struct.unpack_from("<I", d, 8)[0] | SERVICE_REPAIR)
        elif s.type == b"DNAM":
            d[SKILL_REPAIR] = 100
        subs[i] = Subrecord(s.type, bytes(d))
    c.raw = build_subrecords(subs)
    c._subs = None
    return c


def repair_service(npc):
    """The NPC's record with the Repair service on and nothing else changed (his skill stays his own): Dale
    Barton's repair line (faction stores). Wrath of the Bull raises his Repair to 100 by script."""
    c, subs = copy(npc)
    for i, s in enumerate(subs):
        if s.type == b"AIDT":
            d = bytearray(s.data)
            struct.pack_into("<I", d, 8, struct.unpack_from("<I", d, 8)[0] | SERVICE_REPAIR)
            subs[i] = Subrecord(s.type, bytes(d))
    c.raw = build_subrecords(subs)
    c._subs = None
    return c


def chet_repairs(npc):
    return npc_repairs(npc, "COChetRepair", "COChetRepairInfo", GS_DIALOGUE, REPAIR_REPLY)


def npc_repairs(npc, topic_name, info_name, quest, reply):
    """The NPC repairs at skill 100 (repairer), with a top-level line in its dialogue quest that opens the repair
    menu."""
    c = repairer(npc)
    dial = rec(b"DIAL", ID[topic_name],
               [Subrecord(b"EDID", z(topic_name)), Subrecord(b"QSTI", struct.pack("<I", quest)),
                Subrecord(b"FULL", z(REPAIR_PROMPT)), Subrecord(b"PNAM", struct.pack("<f", 50.0)),
                Subrecord(b"DATA", bytes([0, 2]))])                 # topic, top-level
    empty_script = Subrecord(b"SCHR", struct.pack("<IIIIHH", 0, 0, 0, 0, 0, 1))
    info = rec(b"INFO", ID[info_name],
               [Subrecord(b"DATA", bytes(4)), Subrecord(b"QSTI", struct.pack("<I", quest)),
                Subrecord(b"PNAM", struct.pack("<I", 0)),
                Subrecord(b"TRDT", struct.pack("<IiI4sIB3s", 0, 50, 0, b"\1\0\0\0", 0, 1, b"\0\0\0")),
                Subrecord(b"NAM1", z(reply)), Subrecord(b"NAM2", b"\0"), Subrecord(b"NAM3", b"\0"),
                cond(GET_IS_ID, 1, npc.form_id), empty_script, Subrecord(b"NEXT", b""),
                Subrecord(b"SCHR", struct.pack("<IIIIHH", 0, 0, 4, 0, 0, 1)),
                Subrecord(b"SCDA", struct.pack("<HH", SHOW_REPAIR_MENU, 0)),
                Subrecord(b"SCTX", b"ShowRepairMenu")])
    topic = Group(struct.pack("<I", ID[topic_name]), 7, 0, 0, 0, 0)
    topic.children.append(info)
    return c, [dial, topic]


# ---- The faction stores (docs/mods/bear-store.md; user, 2026-12-11/13) ----
# Major Knight (NCR, Triumph of the Bear) has no merchant container; Dale Barton (Legion, Wrath of the Bull) has his
# own on his placed reference (his everyday trade). Each store is a stock box in CoreOut's own interior cell:
# Store.gek makes it the vendor's merchant container for the store's trade only (StoreClose.gek gives Dale his own
# back), restocks it weekly and opens the trade (75% off with the perk, full price after the Speech 100 check).
KNIGHT, DALE = 0x13D6A4, 0x11FBC3                 # vMOMajorKnight, FortDaleBarton (base NPCs)
KNIGHT_QUEST, DALE_QUEST = 0x144122, 0x11F9CF     # vMojave, VFreeformTheFort: their lines' quests
STORE_SPEECH = 100
STORE_SPEECH_PROMPT = "[SPEECH 100] You keep the good stuff in back. Sell it to me."
STORE_TRADE_PROMPT = "Let me see the full stock."
STORE_LINES = {  # side: (NPC, quest, access global, pass reply, fail reply, trade reply)
    "Bear": (KNIGHT, KNIGHT_QUEST, "COBearOK",
             "You know how to make a case. All right, the full stock's open to you. You pay what it's worth, though.",
             "Nice try. That stock's for people the Republic trusts.",
             "Here's everything we've got. Take your time."),
    "Bull": (DALE, DALE_QUEST, "COBullOK",
             "Bold. The quartermasters will allow it. You pay full price, profligate.",
             "The Legion's stores are not opened for every profligate who asks.",
             "Look, then. Do not waste my time."),
}
DALE_REPAIR_REPLY = "Give it here. Legion work is done right."


def plain_info(name, quest, reply, conds, script=()):
    empty_script = Subrecord(b"SCHR", struct.pack("<IIIIHH", 0, 0, 0, 0, 0, 1))
    return rec(b"INFO", ID[name],
               [Subrecord(b"DATA", bytes(4)), Subrecord(b"QSTI", struct.pack("<I", quest)),
                Subrecord(b"PNAM", struct.pack("<I", 0)),
                Subrecord(b"TRDT", struct.pack("<IiI4sIB3s", 0, 50, 0, b"\1\0\0\0", 0, 1, b"\0\0\0")),
                Subrecord(b"NAM1", z(reply)), Subrecord(b"NAM2", b"\0"), Subrecord(b"NAM3", b"\0")] +
               conds + [empty_script, Subrecord(b"NEXT", b"")] + (list(script) or [empty_script]))


def plain_topic(name, quests, prompt, infos):
    dial = rec(b"DIAL", ID[name], [Subrecord(b"EDID", z(name))] +
               [Subrecord(b"QSTI", struct.pack("<I", q)) for q in quests] +
               [Subrecord(b"FULL", z(prompt)), Subrecord(b"PNAM", struct.pack("<f", 50.0)),
                Subrecord(b"DATA", bytes([0, 2]))])                 # topic, top-level
    topic = Group(struct.pack("<I", ID[name]), 7, 0, 0, 0, 0)
    for prev, info in zip([None] + infos, infos):     # PNAM chains the lines, so a pass is tried before its fail
        if prev is not None:
            blank = b"PNAM\x04\x00" + bytes(4)
            assert info.raw.count(blank) == 1
            info.raw = info.raw.replace(blank, b"PNAM\x04\x00" + struct.pack("<I", prev.form_id))
            info._subs = None
    topic.children += infos
    return [dial, topic]


def faction_stores(box_model):
    """-> dict: GLOB, CONT, CELL (the top group's children), DIAL, FLST, and the Speech checks' pass responses."""
    out = {"GLOB": [glob("COBearOK"), glob("COBullOK")], "DIAL": []}
    out["CONT"] = [rec(b"CONT", ID[n], [Subrecord(b"EDID", z(n)), Subrecord(b"FULL", z(full)), box_model,
                                         Subrecord(b"DATA", struct.pack("<Bf", 0, 0.0))])       # no respawn
                   for n, full in (("COBearStock", "Major Knight's stock"), ("COBullStock", "Dale Barton's stock"))]
    cell_id = ID["COStoreCell"] & 0xFFFFFF
    cell = rec(b"CELL", ID["COStoreCell"], [Subrecord(b"EDID", z("COStoreCell")),
                                             Subrecord(b"FULL", z("CoreOut stores")), Subrecord(b"DATA", b"\1")])
    persistent = Group(struct.pack("<I", ID["COStoreCell"]), 8, 0, 0, 0, 0)
    for n, (ref, base) in enumerate((("COBearStockRef", "COBearStock"), ("COBullStockRef", "COBullStock"))):
        persistent.children.append(rec(b"REFR", ID[ref], [
            Subrecord(b"EDID", z(ref)), Subrecord(b"NAME", struct.pack("<I", ID[base])),
            Subrecord(b"DATA", struct.pack("<6f", 100.0 * n, 0, 0, 0, 0, 0))], flags=0x400))     # persistent
    children = Group(struct.pack("<I", ID["COStoreCell"]), 6, 0, 0, 0, 0)
    children.children.append(persistent)
    sub = Group(struct.pack("<i", (cell_id // 10) % 10), 3, 0, 0, 0, 0)
    sub.children += [cell, children]
    block = Group(struct.pack("<i", cell_id % 10), 2, 0, 0, 0, 0)
    block.children.append(sub)
    out["CELL"] = [block]

    speech, trade, passed = [], [], []
    for side, (npc, quest, ok, yes, no, here) in STORE_LINES.items():
        who = cond(GET_IS_ID, 1, npc)
        locked = cond(GET_GLOBAL, 0, ID[ok])
        speech += [plain_info(f"COStoreSpeech{side}Pass", quest, yes,
                              [who, locked, cond(GET_AV, STORE_SPEECH, AV_SPEECH, GE, run=RUN_REF, ref=PLAYER_REF)]),
                   plain_info(f"COStoreSpeech{side}Fail", quest, no, [who, locked])]
        trade.append(plain_info(f"COStoreTrade{side}", quest, here, [who, cond(GET_GLOBAL, 1, ID[ok], GE)]))
        passed.append(ID[f"COStoreSpeech{side}Pass"])
    quests = [KNIGHT_QUEST, DALE_QUEST]
    out["DIAL"] += plain_topic("COStoreSpeech", quests, STORE_SPEECH_PROMPT, speech)
    out["DIAL"] += plain_topic("COStoreTrade", quests, STORE_TRADE_PROMPT, trade)
    repair = [Subrecord(b"SCHR", struct.pack("<IIIIHH", 0, 0, 4, 0, 0, 1)),
              Subrecord(b"SCDA", struct.pack("<HH", SHOW_REPAIR_MENU, 0)), Subrecord(b"SCTX", b"ShowRepairMenu")]
    out["DIAL"] += plain_topic("CODaleRepair", [DALE_QUEST], REPAIR_PROMPT, [
        plain_info("CODaleRepairInfo", DALE_QUEST, DALE_REPAIR_REPLY,
                   [cond(GET_IS_ID, 1, DALE), cond(GET_GLOBAL, 1, ID["COBullOK"], GE)], repair)])
    out["FLST"] = [formlist("COStoreInfos", passed + [ID["COStoreTradeBear"], ID["COStoreTradeBull"]])]
    out["passed"] = passed
    return out


def chet_test_stock(chet):
    c, subs = copy(chet)
    at = max(i for i, s in enumerate(subs) if s.type in (b"CNTO", b"COED")) + 1
    subs[at:at] = [Subrecord(b"CNTO", struct.pack("<Ii", ID["COPerkPointBook"], TEST_STOCK_COUNT))]
    if not NV_ONLY:                           # Daddy's Lessons teaches Fallout 3 perks (3 ranks): TTW only
        subs[at + 1:at + 1] = [Subrecord(b"CNTO", struct.pack("<Ii", ID["CODaddyBook1"], TEST_DADDY_COUNT))]
    c.raw = build_subrecords(subs)
    c._subs = None
    return c


# ---- Endurance section: sickness (docs/mods/special-sections.md, decision b, numbers confirmed 2026-11-30) ----
# Records only; the rolls, stages and cures are CoreOut's scripts (make_coreout.py, Sick*.gek).
RED_END, RED_PER, RED_AP = 0x032DE6, 0x032DE3, 0x035F08     # ReduceEndurance, ReducePerception, ReduceActionPoints
AV_AP = 12
SICK_STAGES = [   # name, [(mgef, magnitude, actor value)]
    ("Queasy", [(RED_END, 1, AV_END), (RED_AP, 10, AV_AP)]),
    ("Sick", [(RED_END, 2, AV_END), (RED_STR, 1, AV_STR), (RED_AGI, 1, AV_AGI), (RED_AP, 15, AV_AP)]),
    ("Fevered", [(RED_END, 3, AV_END), (RED_STR, 2, AV_STR), (RED_AGI, 2, AV_AGI), (RED_PER, 1, AV_PER),
                 (RED_AP, 20, AV_AP)]),
]
SICK_WATER = [0x0151A4, 0x143FF1]          # Dirty Water, Irradiated Water
SICK_MEAT = ["YaoGuaiMeat", "MoleRatMeat", "MirelurkMeat", "DogMeat", "AntMeat", "MirelurkMeatSoftshell",
             "MirelurkMeatHatchling", "BloatflyMeat", "MS05NukalurkMeat", "RadroachMeat", "NVGeckoMeat", "RatMeat",
             "NVCCBunkerRadroachMeat", "LakelurkMeat", "IrradiatedNVGeckoMeat", "GiantRatMeat", "CoyoteMeat",
             "FireAntMeat", "BrahminMeat", "BigHornerMeat"]          # raw meats (cooked, steaks, canned are safe)
SICK_HUMAN_MEAT = ["StrangeMeat", "NVDLC01GhostPeopleMeat"]         # Cannibal perk: never sick from these
VERMIN_MODELS = ("creatures\\radroach", "creatures\\nvgiantrat", "creatures\\molerat")
GHOUL_MODELS = ("creatures\\ghoul", "creatures\\ghouldc")
GROUND_BED = re.compile(r"Mattress|FloorSleep|Bedroll|SuperMutantBed", re.I)
# vanilla paid heal services ("setav variable01 1" + caps): paying any of them cures sickness too
HEAL_TOPICS = [0x0002284E, 0x0002284F, 0x00022853, 0x0002EDD9, 0x0002EDDA, 0x0002EDDB, 0x001253DC, 0x001253DD,
               0x00128FCB, 0x001290A9, 0x001290AA, 0x0014DFD3, 0x0014DFD4, 0x0014EA27, 0x0015BC75, 0x0015BC77,
               0x0015BC7A, 0x020106C2, 0x020106C3, 0x020106C4, 0x0C0090EC]
# doctors with a paid heal service (NV + TTW), for the "I've been feeling sick" line
DOCTORS = [0x000156F0, 0x000CE88C, 0x000D71B6, 0x000E27E6, 0x00104C0C, 0x0010C682, 0x00120DCD, 0x0012AC9F,
           0x00155A03, 0x02008A38, 0x06000A6E, 0x06015696, 0x060156A3, 0x060156D0, 0x060156D9, 0x06025251,
           0x08003E49, 0x000EC7A3, 0x000F3BCE,   # ... Nola, Doc Usanagi, Doctor Kemp
           0x000CE88B, 0x000CEDFA]   # 2026-12-10: the rest the doctor quests' own lines name (Ada Straus...)
DOCTOR_QUESTS = [0x000963D4, 0x000CE959, 0x0015F0C0]   # Doctors, VDoctors, vDialogueSL (vanilla DoctorMedical's)
SICK_VENDORS = [0x124B08, 0x14CCDC, 0x156114]        # Julie Farkas's vendor box, Doc Usanagi's two containers
ANTIBIOTICS_FROM, ANTIBIOTICS_VALUE, ANTIBIOTICS_STOCK = 0x015168, 75, 3   # copy of Rad-X (pill bottle)
CURE_PRICE = 100
# boiling: 1 Dirty Water -> 1 Purified Water at a campfire, Survival 25 (user, 2026-11-30); layout of vanilla's
# campfire recipes (DATA: skill AV, level, category, subcategory)
AV_SURVIVAL, BOIL_SKILL = 44, 25
CAMPFIRE, AID_SUB, FOOD_SUB, PURIFIED_WATER = 0x13B2C0, 0x13E119, 0x1613CE, 0x0151A3
# Dead Money: the Sierra Madre vending machine (a recipe menu paid in chips) sells clean water and Antibiotics, so a
# sickness there can be avoided and cured (user, 2026-11-30). Prices next to its own: food 5 chips, RadAway 20.
VENDING, CHIPS, VEND_WATER, VEND_ANTIBIOTICS = 0x010103A0, 0x01011236, 5, 20
# Clean water in towns (user, 2026-11-30): drinking there gives no rads and no roll. CoreOut's scripts switch the
# dirty drink spells' rads (effect 0) and "Dirty water" marker off while you're in one of these places, by
# worldspace, interior cell (by editor id) or within CLEAN_RADIUS of a town's map marker.
CLEAN_WORLDS = [0x10BEEA, 0x12D94D, 0x12D94E, 0x13B308, 0x13C0B6]   # Freeside, Freeside north, Old Mormon Fort,
#                                                                    the Strip, the Fort
CLEAN_CELLS = re.compile(r"^(GS(?!.*Cave)|Gomorrah|UL[A-Z]|TOPS|2ETops|Lucky38|2EOVault21|Freeside|Westside|4BRRC|"
                         r"CottonwoodCove|Novac|Primm|Jacobstown(Lodge|Bungalow)|CampMC|2CCampGolf|RC[A-Z]|"
                         r"Tenpenny(?!.*Attack))")
CLEAN_MARKERS = [0x0CDF51, 0x0CDF53, 0x12B3C7, 0x15EC59, 0x15EC5A, 0x09289B, 0x0CDF46, 0x0CDF57, 0x0F3775,
                 0x0CDF05]   # map markers: Goodsprings, Red Rock Canyon, Cottonwood Cove, Westside (2), Novac, Primm,
#                              Jacobstown, Camp McCarran, Camp Golf (Rivet City, Tenpenny: interiors only, the
#                              Potomac outside stays dirty)
CURE_PROMPT = f"I've been feeling sick. Can you check me over? ({CURE_PRICE} caps)"
CURE_INFOS = ["COSickCureInfo", "COSickCureInfoV", "COSickCureInfoSL"]   # one per DOCTOR_QUESTS
CURE_REPLY = "Let's have a look. Say 'ah'."
GET_ITEM_COUNT, CAPS, RUN_TARGET = 47, 0x00000F, 1
DAMAGE_RADS = "DamageRadiationLevel"


def same_numbering(own):
    return own == list(range(len(own)))


def model_of(win, fid, seen=()):
    """A creature's model folder, following templates (CREA or leveled list) when it has no model of its own."""
    if fid in seen or fid not in win:
        return ""
    r, own = win[fid]
    remap = lambda d, at=0: (own[struct.unpack_from("<I", d, at)[0] >> 24] << 24) | (struct.unpack_from("<I", d, at)[0] & 0xFFFFFF)
    if r.type == b"CREA":
        m = next((x.data for x in r.subrecords if x.type == b"MODL"), None)
        if m:
            return m.rstrip(b"\0").decode("cp1252").lower().rsplit("\\", 1)[0]
        t = next((x.data for x in r.subrecords if x.type == b"TPLT"), None)
        return model_of(win, remap(t), seen + (fid,)) if t else ""
    if r.type == b"LVLC":
        for x in r.subrecords:
            if x.type == b"LVLO":
                m = model_of(win, remap(x.data, 4), seen + (fid,))
                if m:
                    return m
    return ""


def sickness(win):
    by_edid = {}
    for fid, (r, own) in win.items():
        if r.type in (b"ALCH", b"MGEF"):
            by_edid[(r.type, edid(r))] = fid
    out = {"SPEL": [], "CONT": [], "ALCH": [], "DIAL": [], "FLST": [], "RCPE": []}

    # stage abilities
    for k, (name, effs) in enumerate(SICK_STAGES, 1):
        out["SPEL"].append(spel(f"COSickStage{k}", f"Wasteland Fever: {name}",
                                [x for m, mag, av in effs for x in effect(m, mag, av, [])]))

    # dirty drink spells (any water drink spell that gives rads) get the 2 s "Dirty water" marker
    rads = by_edid[(b"MGEF", DAMAGE_RADS)]
    drink = set()
    for fid, (r, own) in win.items():
        if r.type == b"WATR":
            x = next((s.data for s in r.subrecords if s.type == b"XNAM"), None)
            if x:
                i = struct.unpack("<I", x)[0]
                drink.add((own[i >> 24] << 24) | (i & 0xFFFFFF))
    for fid in sorted(drink):
        r, own = win[fid]
        efid = [(own[struct.unpack("<I", s.data)[0] >> 24] << 24) | (struct.unpack("<I", s.data)[0] & 0xFFFFFF)
                for s in r.subrecords if s.type == b"EFID"]
        if rads not in efid:
            continue                               # purified / clean water: safe
        assert same_numbering(own) or not any(s.type == b"CTDA" for s in r.subrecords), hex(fid)
        c, subs = copy(r, fid)
        subs = [Subrecord(b"EFID", struct.pack("<I", e)) if s.type == b"EFID" else s
                for s, e in zip(subs, _efid_iter(subs, efid))]
        subs += [Subrecord(b"EFID", struct.pack("<I", ID["COSickDrinkMark"])),
                 Subrecord(b"EFIT", struct.pack("<IIIIi", 1, 0, 2, 0, AV_SPEED))]
        assert efid[0] == rads, f"{edid(r)}: rads must be effect 0 (CoreOut's scripts switch it off in clean towns)"
        c.raw = build_subrecords(subs)
        c._subs = None
        out["SPEL"].append(c)
    n_drink = len(out["SPEL"]) - len(SICK_STAGES)

    # Antibiotics
    r, own = win[ANTIBIOTICS_FROM]
    c, subs = copy(r, ID["COAntibiotics"])
    keep = []
    for s in subs:
        if s.type in (b"EFID", b"EFIT", b"CTDA"):
            continue
        if s.type == b"EDID":
            s = Subrecord(b"EDID", z("COAntibiotics"))
        elif s.type == b"FULL":
            s = Subrecord(b"FULL", z("Antibiotics"))
        elif s.type == b"ENIT":
            d = bytearray(s.data)
            struct.pack_into("<i", d, 0, ANTIBIOTICS_VALUE)
            s = Subrecord(b"ENIT", bytes(d))
        keep.append(s)
    assert same_numbering(own) or not any(s.type in (b"YNAM", b"ZNAM", b"ETYP") for s in keep)
    c.raw = build_subrecords(keep)
    c._subs = None
    out["ALCH"].append(c)

    for fid in SICK_VENDORS:
        r, own = win[fid]
        assert same_numbering(own), hex(fid)
        c, subs = copy(r, fid)
        at = max(i for i, s in enumerate(subs) if s.type in (b"CNTO", b"COED", b"EDID", b"FULL", b"MODL")) + 1
        subs[at:at] = [Subrecord(b"CNTO", struct.pack("<Ii", ID["COAntibiotics"], ANTIBIOTICS_STOCK))]
        c.raw = build_subrecords(subs)
        c._subs = None
        out["CONT"].append(c)

    # lists
    for fid in SICK_WATER:
        assert win[fid][0].type == b"ALCH", hex(fid)
    meat = [by_edid[(b"ALCH", e)] for e in SICK_MEAT]
    human = [by_edid[(b"ALCH", e)] for e in SICK_HUMAN_MEAT]
    vermin, ghoul, beds = [], [], []
    for fid, (r, own) in sorted(win.items()):
        if r.type in (b"CREA", b"LVLC"):
            m = model_of(win, fid)
            if m in VERMIN_MODELS:
                vermin.append(fid)
            elif m in GHOUL_MODELS:
                ghoul.append(fid)
        elif r.type == b"FURN" and GROUND_BED.search(edid(r)):
            beds.append(fid)
    for fid in HEAL_TOPICS:
        assert win[fid][0].type == b"DIAL", hex(fid)
    for fid in DOCTORS:
        assert win[fid][0].type == b"NPC_", hex(fid)
    for fid in DOCTOR_QUESTS:
        assert win[fid][0].type == b"QUST", hex(fid)
    out["FLST"] += [formlist("COSickWaterList", SICK_WATER), formlist("COSickMeatList", meat),
                    formlist("COSickHumanMeatList", human), formlist("COSickVerminList", vermin),
                    formlist("COSickGhoulList", ghoul), formlist("COGroundBedList", beds),
                    formlist("COSickHealTopics", HEAL_TOPICS),
                    formlist("COSickDrinkSpells", [r.form_id for r in out["SPEL"][len(SICK_STAGES):]])]
    for fid in CLEAN_WORLDS:
        assert win[fid][0].type == b"WRLD", hex(fid)
    clean = [fid for fid, (r, own) in sorted(win.items()) if r.type == b"CELL" and CLEAN_CELLS.match(edid(r))
             and next((x.data[0] for x in r.subrecords if x.type == b"DATA"), 0) & 1]       # interiors only
    out["FLST"] += [formlist("COCleanCells", clean), formlist("COCleanWorlds", CLEAN_WORLDS),
                    formlist("COCleanMarkers", CLEAN_MARKERS)]

    # the doctor line: a top-level topic in the vanilla doctor quests, shown to doctors while you're sick
    dial = rec(b"DIAL", ID["COSickCure"],
               [Subrecord(b"EDID", z("COSickCure"))] +
               [Subrecord(b"QSTI", struct.pack("<I", q)) for q in DOCTOR_QUESTS] +
               [Subrecord(b"FULL", z(CURE_PROMPT)), Subrecord(b"PNAM", struct.pack("<f", 50.0)),
                Subrecord(b"DATA", bytes([0, 2]))])                 # topic, top-level
    conds = [cond(GET_IS_ID, 1, d, EQ | OR) for d in DOCTORS[:-1]] + [cond(GET_IS_ID, 1, DOCTORS[-1])]
    # Shown whenever you have the caps (2026-12-10): SickDoc.gek charges only if you're sick, with CoreOut's fever
    # or a Simple Diseases disease, which the line can't see. One line per doctor quest: a line is offered only while
    # its own quest runs, and Doctors runs only for the Capital Wasteland's doctors (a faction condition).
    conds += [cond(GET_ITEM_COUNT, CURE_PRICE, CAPS, GE, run=RUN_TARGET)]
    empty_script = Subrecord(b"SCHR", struct.pack("<IIIIHH", 0, 0, 0, 0, 0, 1))
    topic = Group(struct.pack("<I", ID["COSickCure"]), 7, 0, 0, 0, 0)
    for name, quest in zip(CURE_INFOS, DOCTOR_QUESTS):
        topic.children.append(rec(b"INFO", ID[name],
               [Subrecord(b"DATA", bytes(4)), Subrecord(b"QSTI", struct.pack("<I", quest)),
                Subrecord(b"PNAM", struct.pack("<I", 0)),
                Subrecord(b"TRDT", struct.pack("<IiI4sIB3s", 0, 50, 0, b"\1\0\0\0", 0, 1, b"\0\0\0")),
                Subrecord(b"NAM1", z(CURE_REPLY)), Subrecord(b"NAM2", b"\0"), Subrecord(b"NAM3", b"\0")] +
               conds + [empty_script, Subrecord(b"NEXT", b""), empty_script]))
    out["DIAL"] += [dial, topic]

    out["RCPE"] = [rec(b"RCPE", ID["CORecipeBoilWater"],
                       [Subrecord(b"EDID", z("CORecipeBoilWater")), Subrecord(b"FULL", z("Boiled Water")),
                        Subrecord(b"DATA", struct.pack("<IIII", AV_SURVIVAL, BOIL_SKILL, CAMPFIRE, AID_SUB)),
                        Subrecord(b"RCIL", struct.pack("<I", SICK_WATER[0])), Subrecord(b"RCQY", struct.pack("<I", 1)),
                        Subrecord(b"RCOD", struct.pack("<I", PURIFIED_WATER)), Subrecord(b"RCQY", struct.pack("<I", 1))])]
    for name, full, sub, price, item in (("CORecipeVendWater", "Purified Water", FOOD_SUB, VEND_WATER, PURIFIED_WATER),
                                         ("CORecipeVendAntibiotics", "Antibiotics", AID_SUB, VEND_ANTIBIOTICS,
                                          ID["COAntibiotics"])):
        out["RCPE"].append(rec(b"RCPE", ID[name], [
            Subrecord(b"EDID", z(name)), Subrecord(b"FULL", z(full)),
            Subrecord(b"DATA", struct.pack("<iIII", -1, 0, VENDING, sub)),
            Subrecord(b"RCIL", struct.pack("<I", CHIPS)), Subrecord(b"RCQY", struct.pack("<I", price)),
            Subrecord(b"RCOD", struct.pack("<I", item)), Subrecord(b"RCQY", struct.pack("<I", 1))]))
    print(f"sickness: {n_drink} dirty drink spells marked, {len(meat)} raw meats, {len(vermin)} vermin and "
          f"{len(ghoul)} ghoul bases, {len(beds)} ground beds, {len(HEAL_TOPICS)} heal topics, {len(DOCTORS)} doctors, "
          f"{len(clean)} clean-water interiors")
    return out


# ---- Easter eggs (docs/mods/easter-eggs.md, user 2026-12-05; only with Wild Wasteland, the scripts check) ----
# "Undeliverable": the Mojave Express office in Primm holds a package for Vault 13 from December 5, 7:21 AM (the
# Vault Dweller left on December 5, 2161, 7:21 AM). The package and the purifier are aid items like the perk book
# (copies of a skill magazine, effects removed), so CoreOut's scripts see them used (OnUseAidItem) and hand them
# back; the choice window and the purifying are scripts (Package.gek, PkgPick.gek, Purify.gek in make_coreout.py).
EGG_BOX = 0x166D50                             # BoxCase9mm: a small box (model, icon)
EGG_GADGET = 0x022109                          # SensorModule: a gadget (model, icon)
EGG_CHIP = 0x1554ED                            # VHDOverrideChip, a chip MISC item to copy
EGG_SOURCES = (EGG_BOX, EGG_GADGET, EGG_CHIP)
EGG_ITEMS = [  # name, shown name, value, weight, model from
    ("COMailPackage", "Undelivered Package (Vault 13)", 0, 3.0, EGG_BOX),
    ("COWaterPurifier", "Portable Water Purifier", 150, 2.0, EGG_GADGET),
]
CHIP_NAME, CHIP_VALUE, CHIP_WEIGHT = "Water Purification Chip (Vault 13)", 0, 5.0
# The rumor (user, 2026-12-05: hear it as news, in a topic that exists already): Johnson Nash, who runs the Mojave
# Express in Primm, tells it under his own "What's going on in Primm?" topic while global COMailRumor is 1 (the date
# has come, Wild Wasteland, not picked up yet; CoreOut's Glob.gek keeps it in step). Said once, first in the topic.
NASH_NEWS, NASH_QUEST, JOHNSON_NASH = 0x0A208A, 0x0A23D8, 0x0DA729
SAY_ONCE = 0x04
NASH_RUMOR = ("Funny you should ask. Ruby was clearing out the back room and found a package older than the both of "
              "us put together. Addressed to a Vault 13, marked urgent. Nobody's come for it in about a hundred and "
              "twenty years. You're a courier. It's on the counter if you want it.")
LOOKS = (b"MODL", b"MODT", b"ICON", b"MICO")


def _named(subs, name, full):
    out = []
    for s in subs:
        if s.type == b"EDID":
            s = Subrecord(b"EDID", z(name))
        elif s.type == b"FULL":
            s = Subrecord(b"FULL", z(full))
        out.append(s)
    return out


def easter_eggs(src):
    out = {"ALCH": [], "MISC": [], "DIAL": []}
    for name, full, value, weight, look in EGG_ITEMS:
        r, subs = copy(src[MAGAZINE], ID[name])
        looks = [Subrecord(s.type, s.data) for s in src[look].subrecords if s.type in LOOKS]
        keep, placed = [], False
        for s in _named(subs, name, full):
            if s.type in (b"EFID", b"EFIT", b"CTDA"):
                continue
            if s.type == b"OBND":                     # bounds of the new model
                s = next(Subrecord(b"OBND", x.data) for x in src[look].subrecords if x.type == b"OBND")
            if s.type in LOOKS:
                if not placed:
                    keep += looks
                    placed = True
                continue
            if s.type == b"ENIT":
                d = bytearray(s.data)
                struct.pack_into("<i", d, 0, value)
                s = Subrecord(b"ENIT", bytes(d))
            elif s.type == b"DATA":
                s = Subrecord(b"DATA", struct.pack("<f", weight))
            keep.append(s)
        assert placed, name
        r.raw = build_subrecords(keep)
        r._subs = None
        out["ALCH"].append(r)
    r, subs = copy(src[EGG_CHIP], ID["COWaterChip"])
    keep = []
    for s in _named(subs, "COWaterChip", CHIP_NAME):
        if s.type == b"SCRI":
            continue                                  # no quest script on ours
        if s.type == b"DATA":
            s = Subrecord(b"DATA", struct.pack("<if", CHIP_VALUE, CHIP_WEIGHT))
        keep.append(s)
    r.raw = build_subrecords(keep)
    r._subs = None
    out["MISC"].append(r)

    dial, _ = copy(src[NASH_NEWS])                    # the topic itself, unchanged: the line goes under it
    empty_script = Subrecord(b"SCHR", struct.pack("<IIIIHH", 0, 0, 0, 0, 0, 1))
    info = rec(b"INFO", ID["COMailRumorInfo"],
               [Subrecord(b"DATA", bytes([0, 0, SAY_ONCE, 0])), Subrecord(b"QSTI", struct.pack("<I", NASH_QUEST)),
                Subrecord(b"PNAM", struct.pack("<I", 0)),
                Subrecord(b"TRDT", struct.pack("<IiI4sIB3s", 0, 50, 0, b"\1\0\0\0", 0, 1, b"\0\0\0")),
                Subrecord(b"NAM1", z(NASH_RUMOR)), Subrecord(b"NAM2", b"\0"), Subrecord(b"NAM3", b"\0"),
                cond(GET_IS_ID, 1, JOHNSON_NASH), cond(GET_GLOBAL, 1, ID["COMailRumor"]),
                empty_script, Subrecord(b"NEXT", b""), empty_script])
    topic = Group(struct.pack("<I", NASH_NEWS), 7, 0, 0, 0, 0)
    topic.children.append(info)
    out["DIAL"] = [dial, topic]
    return out


def _efid_iter(subs, efid):
    it = iter(efid)
    for s in subs:
        yield next(it) if s.type == b"EFID" else None


def check(dst):
    p = Plugin.load(dst)
    assert p.masters == MASTERS
    by = {}
    for r in p.records():
        by.setdefault(r.type, []).append(r)
    assert len(by[b"RACE"]) == len(RACES)
    sounds = by[b"SOUN"] + by[b"MUSC"]
    assert sorted(r.form_id for r in sounds) == sorted(LEVEL_UP_SOUNDS), sounds
    assert not any(x.type == b"FNAM" for r in sounds for x in r.subrecords), "the level-up jingles should be muted"
    for r in by[b"RACE"]:
        splo = [struct.unpack("<I", s.data)[0] for s in r.subrecords if s.type == b"SPLO"]
        assert splo == [ID["CoreOutSexAbility"], ID["CoreOutStrengthAbility"], ID["CoreOutGrimAbility"],
                        ID["CoreOutArmorAbility"], ID["COSensesAbility"]], hex(r.form_id)
    counts = {}
    mine_id = lambda r: r.form_id >> 24 == len(MASTERS)
    drink = [r for r in by[b"SPEL"] if not mine_id(r)]
    efids = lambda r: [struct.unpack("<I", s.data)[0] for s in r.subrecords if s.type == b"EFID"]
    camel = lambda r: any(s.type == b"CTDA" and struct.unpack_from("<I", s.data, 12)[0] == ID["COCamelRank"]
                          for s in r.subrecords)
    assert sum(ID["COSickDrinkMark"] in efids(r) for r in drink) >= 4 and \
        all(ID["COSickDrinkMark"] in efids(r) or camel(r) for r in drink), "dirty drink spells"
    for r in by[b"SPEL"]:
        if not mine_id(r):
            continue
        subs = r.subrecords
        assert struct.unpack_from("<I", next(s.data for s in subs if s.type == b"SPIT"))[0] == 4
        assert all(len(s.data) == 28 for s in subs if s.type == b"CTDA")
        assert all(len(s.data) == 20 for s in subs if s.type == b"EFIT")
        name = next(s.data for s in subs if s.type == b"EDID").rstrip(b"\0").decode()
        counts[name] = sum(1 for s in subs if s.type == b"EFID")
    assert counts == {"CoreOutSexAbility": 10, "CoreOutStrengthAbility": 9, "CoreOutGrimAbility": 27,
                      "CoreOutArmorAbility": 2, "COSensesAbility": 3, "COSickStage1": 2, "COSickStage2": 4,
                      "COSickStage3": 5, "COScoundrel1": 1, "COScoundrel2": 1, "COScoundrel3": 1}, counts
    lists = {next(s.data for s in r.subrecords if s.type == b"EDID").rstrip(b"\0").decode():
             sum(1 for s in r.subrecords if s.type == b"LNAM") for r in by[b"FLST"]}
    assert lists["COHeavyArmorList"] > 20 and lists["COMediumArmorList"] > 20, lists
    if NV_ONLY:                               # New Vegas alone has fewer traps (no Fallout 3)
        assert lists["COTrapList"] >= 25 and lists["COTrapHurtList"] > 10 and lists["COTrapBlastList"] > 10, lists
        assert lists["COTrapWeaponList"] >= 1 and lists["COMineList"] > 10, lists
    else:
        assert lists["COTrapList"] > 30 and lists["COTrapHurtList"] > 10 and lists["COTrapBlastList"] > 10, lists
        assert lists["COTrapWeaponList"] >= 2 and lists["COMineList"] > 10 and lists["COTrapPlaceList"] >= 1, lists
    assert lists["COSickWaterList"] == 2 and lists["COSickMeatList"] == len(SICK_MEAT), lists
    assert lists["COSickVerminList"] > 50 and lists["COSickGhoulList"] > 50 and lists["COGroundBedList"] > 5, lists
    assert lists["COSickHealTopics"] == len(HEAL_TOPICS), lists
    assert lists["COSickDrinkSpells"] == sum(ID["COSickDrinkMark"] in efids(r) for r in drink) and lists["COCleanCells"] > 80, lists
    assert len(by[b"RCPE"]) == 3
    boil = by[b"RCPE"][0].subrecords
    assert struct.unpack("<IIII", next(s.data for s in boil if s.type == b"DATA"))[:2] == (AV_SURVIVAL, BOIL_SKILL)
    info = {r.form_id: r for r in by[b"INFO"]}
    test = {ID["COChetRepairInfo"]} if TEST_STOCK else set()
    store_infos = {ID[f"COStore{k}{side}{r}"] for side in STORE_LINES for k, r in (("Speech", "Pass"), ("Speech", "Fail"),
                                                                                 ("Trade", ""))} | {ID["CODaleRepairInfo"]}
    assert set(info) == {ID[n] for n in CURE_INFOS} | {ID["COMailRumorInfo"]} | test | store_infos, info
    assert {r.form_id for r in by[b"DIAL"]} == {ID["COSickCure"], NASH_NEWS, ID["COStoreSpeech"], ID["COStoreTrade"],
                                                ID["CODaleRepair"]} | ({ID["COChetRepair"]} if TEST_STOCK else set())
    assert {r.form_id for r in by[b"REFR"]} == {ID["COBearStockRef"], ID["COBullStockRef"]}
    assert all(r.flags & 0x400 for r in by[b"REFR"]) and [r.form_id for r in by[b"CELL"]] == [ID["COStoreCell"]]
    assert {r.form_id for r in by[b"NPC_"]} == {GIBSON, DALE} | ({GS_CHET} if TEST_STOCK else set())
    assert all(sum(1 for s in info[ID[n]].subrecords if s.type == b"CTDA") == len(DOCTORS) + 1 for n in CURE_INFOS)
    assert sum(1 for s in info[ID["COMailRumorInfo"]].subrecords if s.type == b"CTDA") == 2
    assert all(any(s.type == b"CNTO" and struct.unpack_from("<I", s.data)[0] == ID["COAntibiotics"]
                   for s in r.subrecords) for r in by[b"CONT"] if r.form_id in SICK_VENDORS)
    mine = {next(s.data for s in r.subrecords if s.type == b"EDID").rstrip(b"\0").decode():
            sum(1 for s in r.subrecords if s.type == b"PRKE") for r in by[b"PERK"] if r.form_id >> 24 == len(MASTERS)}
    assert mine == {"COUnarmedStrength": 10, "COTeamDamage": 10, "COHeavyHitter": 10, "COQuickHands": 10,
                    "COHeavyArmorEnd": 24, "CODayTripperAddiction": 1, "CODesperateMeasures": 2, "COUnseenHand": 2, **({"CONvfXP": 1, "CONvfSkillPoints": 1} if NVF else {})}, mine
    for r in by[b"MGEF"]:
        d = next(s.data for s in r.subrecords if s.type == b"DATA")
        if r.form_id == ID["CONightEye"]:
            assert struct.unpack_from("<Ii", d, 64) == (0, 50), d      # value modifier, Night Eye
        else:
            assert struct.unpack_from("<I", d)[0] & DETRIMENTAL
    items = {r.form_id: r for r in by[b"ALCH"] + by[b"MISC"]}
    for name, full, value, weight, _ in EGG_ITEMS + [("COWaterChip", CHIP_NAME, CHIP_VALUE, CHIP_WEIGHT, 0)]:
        subs = items[ID[name]].subrecords
        assert next(s.data for s in subs if s.type == b"FULL") == z(full), name
        assert not any(s.type in (b"EFID", b"SCRI") for s in subs), name
        assert any(s.type == b"MODL" for s in subs), name
    start = {r.form_id: r for r in by[b"SCPT"] if r.form_id in (PROMPT_SCRIPT, *SPECIAL_MENUS, *TAG_SCRIPTS)}
    want = {PROMPT_SCRIPT, 0x104C03, 0x1164A4} | (set() if NV_ONLY else {0x0602ECB9, 0x0605CF93})
    assert set(start) == want, sorted(hex(f) for f in start)
    for fid, r in start.items():
        stmts = sc.parse(next(s.data for s in r.subrecords if s.type == b"SCDA"))
        schr = next(s.data for s in r.subrecords if s.type == b"SCHR")
        refs = sum(1 for s in r.subrecords if s.type in (b"SCRO", b"SCRV"))
        assert struct.unpack_from("<II", schr, 4) == (refs, sum(len(x.to_bytes()) for x in stmts)), hex(fid)
        if fid in SPECIAL_MENUS:
            assert struct.unpack("<I", [s.data for s in r.subrecords if s.type == b"SCRO"][-1])[0] == ID["COPreset"]
            budgets = sorted(struct.unpack_from("<i", s.data, 3)[0] for s in stmts if s.op == SPECIAL_MENUS[fid])
            assert budgets == [GRIM_SPECIAL_BUDGET, SPECIAL_BUDGET], (hex(fid), budgets)
        if fid in TAG_SCRIPTS:
            assert [struct.unpack_from("<i", s.data, 3)[0] for s in stmts if s.op == SET_TAG_SKILLS] == [TAG_SKILLS]
    ttw_start = [r for r in by[b"SCPT"] if edid(r) == TTW_START_SCRIPT]
    assert len(ttw_start) == (1 if NVF and not NV_ONLY else 0), len(ttw_start)
    for r in ttw_start:                       # NVForever: no start question, the Mojave start
        stmts = sc.parse(next(s.data for s in r.subrecords if s.type == b"SCDA"))
        schr = next(s.data for s in r.subrecords if s.type == b"SCHR")
        assert struct.unpack_from("<I", schr, 8)[0] == sum(len(x.to_bytes()) for x in stmts)
        assert not any(x.op == SHOW_MESSAGE for x in stmts)
        assert not any(struct.pack("<H", GET_BUTTON_PRESSED) in x.data for x in stmts)
    assert [r.form_id for r in by[b"QUST"]] == [VCG01]
    assert [next(x.data for x in r.subrecords if x.type == b"DATA") for r in by[b"GMST"]] == \
        [z(STR_REQ_LABEL), struct.pack("<f", BOOK_POINTS)] + ([struct.pack("<i", 0)] if NVF else [])
    assert any(r.form_id == ID["COPerkPointBook"] for r in by[b"ALCH"])
    mesg = by[b"MESG"][0]
    assert mesg.form_id == PROMPT
    assert [s.data for s in mesg.subrecords if s.type == b"ITXT"] == [z(b) for b in BUTTONS]
    print(f"Wrote {dst}: {sum(len(v) for v in by.values())} records "
          f"({', '.join(f'{k.decode()} {len(v)}' for k, v in by.items())}); effects {counts}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--test-stock" in args:            # testing only: 150 Perk Point books in Chet's shop, 1 cap each
        args.remove("--test-stock")
        TEST_STOCK = True
    if "--nvf" in args:                   # the NVForever build: either game (docs/mods/coreout-nvforever.md)
        args.remove("--nvf")
        use_nvf()
    if len(args) == 3 and args[0] == "--nv-only":
        use_nv_only()
        build(args[1], None, args[2])
    elif len(args) == 3:
        build(*args)
    else:
        sys.exit(__doc__)
