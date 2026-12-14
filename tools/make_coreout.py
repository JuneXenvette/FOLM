#!/usr/bin/env python3
"""Build "CoreOut": a brutal, immersive wasteland for Fallout: New Vegas and TTW. Hardcore mode is always on, and the
game is far harder than vanilla Very Hard. No adult content. Home (was Home Sweet Home) and Professions are part of it since 1.1.
Requires Classic Fallout Weapons Remastered (Nexus 73805): its weapons fill the enemies' leveled lists.

Presets, picked at the start of the game (the Hardcore prompt becomes "Core / Grim"), or in the MCM:
- Core: the brutal baseline.
- Grim: harsher still (GrimOut sets it).

| | Core | Grim |
|---|---|---|
| Lethality (damage dealt and taken, every difficulty) | 2x | 3x |
| Hardcore mode | always on | always on |
| XP: quests / everything else | 1.75x / 0.5x | the same |
| Skill points, perks | half; one perk every three levels, level cap 100 | the same |
| Weapon requirements | Strength is a hard lock | Strength and skill are hard locks |
| Locks | Hard needs Perception 6, Very Hard 8 | the same |
| Terminals | vanilla | Hard needs Intelligence 6, Very Hard 8 |
| Accuracy | vanilla | weapon skills -3 per Perception below 5, +2 above 5 |
| Medicine | vanilla | Doctor's Bag and Super Stimpak need Medicine 50 |
| Reading | Intelligence 4 or lower can't read; 9 doubles; 10 doubles, magazines last longer, books +1 | the same |
| Traps | hit 50% harder, on top of lethality (a disarmed trap is safe; your own mines are not traps) | the same |
| Companions | always essential (knocked out, never killed) | the same |
| Compass | the dial only; Perception 8 adds quest markers, 10 map markers; never NPCs or enemies | the same |
| Sex differences | women Agility +1, faster, Strength up to 8; men Strength +1, melee/unarmed +2, slower, Agility up to 8 | the same |

Stealth: creatures (animals, insects, mutants, feral ghouls) and ghouls spot you far more easily than humans; anyone
awake within reach of a melee swing sees through your sneaking. Companions never count.
Sickness (Endurance): dirty water, raw meat, vermin and ghoul bites and sleeping on the ground can give you
Wasteland Fever (worse at day 2 and 4, deadly from day 10; chance by Endurance); any doctor (100 caps) or Antibiotics cure it.
Boil Dirty Water at a campfire (Survival 25) for safe water.

Also: Hardcore needs follow the clock (thirst peaks at midday, about three bottles of water a day; sleep builds
faster at night; hunger slows with Survival; half speed in Dead Money), pace (75% "Trek" by default), a Numpad 0 free camera (Shift: freeze the world), and death
is sudden: no slow motion, no death camera, just a black screen and "You have died. Reload your save." CoreOut's own
Stewie's Tweaks file, NVSE/plugins/Tweaks/INIs/CoreOut.ini, carries no fast travel, slower backpedaling, harsher
prices, half skill points and the XP rate (Stewie's Tweaks reads it over its main INI; NVForever reads it too).

How it fits together:
- gr_coreout.txt (once per game start) registers the handlers; ln_coreout.txt (every load) applies this save's
  settings.
- The preset is player aux var COPreset (0 not set yet, 1 Core, 2 Grim). On a new game, Start.gek reads the
  Hardcore prompt's answer from its activator (GetRefVariable "bModeSet"; FalloutNV.esm 11F293, TTW 01C9F3): Hardcore
  on = Grim, off = Core. Then it turns Hardcore on either way. On an older save, the preset defaults to Core, and
  GrimOut switches it to Grim. A save left without an answer for a game day (quick-start mods) gets Core.
- The prompt comes once, before the S.P.E.C.I.A.L. menu: as you wake up at Doc Mitchell's, or before the
  "You're SPECIAL!" book on TTW's Vault 101 start. Grim starts every stat at 3 with the same 5 free points: the
  stats drop before the menu (Special3.gek) and the menu's budget is 26 (CoreOut.esp). No message; you see it there.
- 4 tag skills at the start; the Tag! perk is gone. Doc Mitchell's tag menu and TTW's Vault 101 exit ask for 4
  (CoreOut.esp); any other way in gets the missing picks once (Tags4.gek).
- CoreOut.esp (built separately: plugin records) rewords the prompt and gives every actor the same stat rules
  through a race ability.
- The aux var names (GOLeth, GOPace, GOWReq, GOSx...) are the ones GrimOut 1.8-1.13 used, so existing saves carry
  their choices over.

Pause menu > Mod Config > CoreOut. Handlers compile at game start; errors go to CoreOut-compile.txt in the game
folder.
usage: make_coreout.py [OUT_DIR]   (default ~/FOLM-uploads/build/coreout)
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_cheat_holotape as old  # noqa: E402  (check(): block balance + 512-char brackets)
import make_coreout_esp as esp  # noqa: E402  (CoreOut.esp's own form ids)
from make_coreout_esp import ID as ESP_ID  # noqa: E402  (CoreOut.esp's own form ids)
import make_home_sweet_home as hsh  # noqa: E402  (part of CoreOut since 1.1: see MERGED)
import make_professions as prof  # noqa: E402  (part of CoreOut since 1.1: see MERGED)
import make_cheat_terminal as cheat  # noqa: E402  (part of CoreOut since 2026-12-11: perk stage A3, see MERGED)


def esp_form(name):
    """GetFormFromMod for one of CoreOut.esp's records, from the plugin builder's own id list (ids shift if another
    branch appends first, so never hard-code them)."""
    return f'GetFormFromMod "CoreOut.esp" "{ESP_ID[name] & 0xFFFFFF:06X}"'


VERSION = "1.1-test"
MAP = "CoreOut"
DIFFS = ["VE", "E", "N", "H", "VH"]
VANILLA_TO = [0.5, 0.75, 1.0, 1.5, 2.0]     # damage you take, per difficulty
VANILLA_BY = [2.0, 1.5, 1.0, 0.75, 0.5]     # damage you deal
# index 0 is the default (an unset value reads as 0)
LETHAL = [("Core: 2x both ways", 2.0), ("Grim: 3x both ways", 3.0),
          ("Hard: 1.5x both ways", 1.5), ("Vanilla (difficulty decides)", None)]
# walking/running pace: the player's base SpeedMult (100 = vanilla); index 0 is the default
PACE = [("Trek: 75% (a long walk across the wasteland)", 75),   # user 2026-12-09: 85 "way too fast", then 75
        ("Slog: 70%", 70), ("Normal: 100%", 100)]


def gmst_lines(indent):
    out = []
    for i, (_, mult) in enumerate(LETHAL):
        out.append(f"{indent}{'if' if i == 0 else 'elseif'} iL == {i}")
        for k, d in enumerate(DIFFS):
            to = VANILLA_TO[k] if mult is None else mult
            by = VANILLA_BY[k] if mult is None else mult
            out.append(f'{indent}    SetNumericGameSetting "fDiffMultHPToPC{d}" {to}')
            out.append(f'{indent}    SetNumericGameSetting "fDiffMultHPByPC{d}" {by}')
    out.append(f"{indent}endif")
    return "\n".join(out)


GR = r"""; CoreOut: hook the pause menu and load screens, then check every handler compiles.
SetOnMenuOpenEventHandler (CompileScript "CoreOut\Open.gek") 1 1013
Call (CompileScript "CoreOut\Diag.gek")
SetOnKeyDownEventHandler (CompileScript "CoreOut\FreeCam.gek") 1 82
SetEventHandler "OnActorEquip" (CompileScript "CoreOut\WeapEquip.gek")
SetGameMainLoopCallback (CompileScript "CoreOut\WeapLoop.gek") 1 300 1
SetGameMainLoopCallback (CompileScript "CoreOut\ReadLoop.gek") 1 120 1
SetGameMainLoopCallback (CompileScript "CoreOut\Start.gek") 1 60 1
SetGameMainLoopCallback (CompileScript "CoreOut\Team.gek") 1 300 1
SetGameMainLoopCallback (CompileScript "CoreOut\Compass.gek") 1 60 1
SetGameMainLoopCallback (CompileScript "CoreOut\Senses.gek") 1 30 1
SetGameMainLoopCallback (CompileScript "CoreOut\Needs.gek") 1 30 3
SetGameMainLoopCallback (CompileScript "CoreOut\VaultBooks.gek") 1 300 1
SetGameMainLoopCallback (CompileScript "CoreOut\Goodsprings.gek") 1 300 1
SetGameMainLoopCallback (CompileScript "CoreOut\CritChain.gek") 1 120 1
SetOnCriticalHitEventHandler (CompileScript "CoreOut\SneakCrit.gek") 1 XMarker PlayerREF
SetJohnnyOnChallengeCompleteEventHandler 1 (CompileScript "CoreOut\ChalCount.gek") 0
SetGameMainLoopCallback (CompileScript "CoreOut\Ranks.gek") 1 120 1
Call (CompileScript "CoreOut\RegTopics.gek")
SetOnMenuOpenEventHandler (CompileScript "CoreOut\CheckOpen.gek") 1 1014
SetOnMenuOpenEventHandler (CompileScript "CoreOut\CheckOpen.gek") 1 1055
SetOnMenuCloseEventHandler (CompileScript "CoreOut\CheckClose.gek") 1 1014
SetOnMenuCloseEventHandler (CompileScript "CoreOut\CheckClose.gek") 1 1055
SetOnMenuOpenEventHandler (CompileScript "CoreOut\Haggle.gek") 1 1053
SetOnMenuCloseEventHandler (CompileScript "CoreOut\StoreClose.gek") 1 1053
SetOnMenuOpenEventHandler (CompileScript "CoreOut\RepairOpen.gek") 1 1058
SetOnMenuCloseEventHandler (CompileScript "CoreOut\RepairClose.gek") 1 1058
SetGameMainLoopCallback (CompileScript "CoreOut\Death.gek") 1 1 1
SetOnMenuOpenEventHandler (CompileScript "CoreOut\LockGate.gek") 1 1014
SetOnMenuOpenEventHandler (CompileScript "CoreOut\HackGate.gek") 1 1055
SetOnMenuCloseEventHandler (CompileScript "CoreOut\RaceClose.gek") 1 1036
SetOnUseAidItemEventHandler (CompileScript "CoreOut\MedUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0CB05C")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\MedUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0CCEF2")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4A4")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4A6")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4A7")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4A8")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4A9")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4AA")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4AB")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4AC")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4AD")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4AE")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4AF")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4B0")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "0EC4B1")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\ReadUse.gek") 1 (GetFormFromMod "FalloutNV.esm" "135689")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\PerkBook.gek") 1 (GetFormFromMod "CoreOut.esp" "000808")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\PointBook.gek") 1 (GetFormFromMod "CoreOut.esp" "{pointbook}")
SetOnHitEventHandler (CompileScript "CoreOut\TrapHit.gek") 1 PlayerREF
SetOnHealthDamageEventHandler (CompileScript "CoreOut\TrapDmg.gek") 1 PlayerREF
Call (CompileScript "CoreOut\SickReg.gek")
SetGameMainLoopCallback (CompileScript "CoreOut\SickLoop.gek") 1 60 1
SetOnMenuOpenEventHandler (CompileScript "CoreOut\SleepOpen.gek") 1 1012
SetOnMenuCloseEventHandler (CompileScript "CoreOut\SleepClose.gek") 1 1012
SetGameMainLoopCallback (CompileScript "CoreOut\Mail.gek") 1 300 1
SetGameMainLoopCallback (CompileScript "CoreOut\Winter.gek") 1 300 1
SetOnUseAidItemEventHandler (CompileScript "CoreOut\Package.gek") 1 (GetFormFromMod "CoreOut.esp" "{pkg}")
SetOnUseAidItemEventHandler (CompileScript "CoreOut\Purify.gek") 1 (GetFormFromMod "CoreOut.esp" "{pur}")
""".replace("{pkg}", f"{esp.ID['COMailPackage'] & 0xFFFFFF:06X}").replace("{pur}", f"{esp.ID['COWaterPurifier'] & 0xFFFFFF:06X}").replace(
    "{pointbook}", f"{esp.ID['COPerkPointBook'] & 0xFFFFFF:06X}").replace(
    "{checks}", f"{esp.ID['COSkillCheckInfos'] & 0xFFFFFF:06X}").replace(
    "{stores}", f"{esp.ID['COStoreInfos'] & 0xFFFFFF:06X}")


def regtopics_gek():
    """Register the dialog-topic handlers once per response. The handler's filter is documented as a topic or a
    response (INFO); a form list of them isn't, so it isn't relied on (audit, 2026-12-13)."""
    out = ["""; Register SkillCheck.gek and Store.gek on each of their responses (CoreOut.esp's form lists).
int iI
int iN
ref rL
ref rI

Begin Function {}"""]
    for lst, udf in (("COSkillCheckInfos", "SkillCheck.gek"), ("COStoreInfos", "Store.gek")):
        out.append(f"""    let rL := {esp_form(lst)}
    let iN := ListGetCount rL
    let iI := 0
    while iI < iN
        let rI := ListGetNthForm rL iI
        SetOnDialogTopicEventHandler (CompileScript "CoreOut\\{udf}") 1 rI
        let iI += 1
    loop""")
    out.append("End\n")
    return "\n".join(out)
LN = r"""; CoreOut: apply this save's lethality on every load and new game.
Call (CompileScript "CoreOut\Apply.gek")
Call (CompileScript "CoreOut\DeathReset.gek")
Call (CompileScript "CoreOut\Perks.gek")
if IsModLoaded "TaleOfTwoWastelands.esm"
    Call (CompileScript "CoreOut\TTWPerks.gek")
endif
Call (CompileScript "CoreOut\Pace.gek")
Call (CompileScript "CoreOut\XP.gek")
Call (CompileScript "CoreOut\Sex.gek")
Call (CompileScript "CoreOut\Acc.gek")
Call (CompileScript "CoreOut\Meds.gek")
Call (CompileScript "CoreOut\Glob.gek")
Call (CompileScript "CoreOut\Needs.gek")
"""

UDF = {}
UDF["Apply.gek"] = f"""; Set the damage multipliers from this save's choice (player aux var GOLeth; 0 = Grim).
int iL

Begin Function {{}}
    let iL := player.AuxVarGetFlt "GOLeth"
{gmst_lines("    ")}
End
"""

XP_SETTINGS = ['iXPRewardKillOpponentVeryEasy', 'iXPRewardKillOpponentEasy', 'iXPRewardKillOpponentAverage', 'iXPRewardKillOpponentHard', 'iXPRewardKillOpponentVeryHard', 'iXPRewardKillNPCVeryEasy', 'iXPRewardKillNPCEasy', 'iXPRewardKillNPCAverage', 'iXPRewardKillNPCHard', 'iXPRewardKillNPCVeryHard', 'iXPRewardPickLockVeryEasy', 'iXPRewardPickLockEasy', 'iXPRewardPickLockAverage', 'iXPRewardPickLockHard', 'iXPRewardPickLockVeryHard', 'iXPRewardHackComputerVeryEasy', 'iXPRewardHackComputerEasy', 'iXPRewardHackComputerAverage', 'iXPRewardHackComputerHard', 'iXPRewardHackComputerVeryHard', 'iXPRewardSpeechChallengeVeryEasy', 'iXPRewardSpeechChallengeEasy', 'iXPRewardSpeechChallengeAverage', 'iXPRewardSpeechChallengeHard', 'iXPRewardSpeechChallengeVeryHard', 'iXPRewardKillOpponent', 'iXPRewardPickLock', 'iXPRewardHackComputer', 'iXPRewardDiscoverMapMarker', 'iXPRewardDiscoverSecretArea']
QUEST_XP = 2.3           # Stewie Tweaks fXPMultiplier: every scripted RewardXP (quests, scripted rewards)
OTHER_XP = 0.5           # what kills, lockpicks, hacking, speech checks and discoveries should come to


# ---- Stewie's Tweaks settings CoreOut ships itself (docs/mods/coreout-nvforever.md, step 1) -------------------------
# Were edits to the player's own nvse_stewie_tweaks.ini (taken from Personal's INI 2026-12-05). Shipped as a modular
# INI, NVSE\plugins\Tweaks\INIs\CoreOut.ini: Stewie's Tweaks reads those over its main INI (its bMultiINISupport,
# on by default), and NVForever reads them as its own Tweaks settings (only some keys so far: see the plan).
# Not here: [Barter Use Buy Sell Flags] bAmmoRequiresWeapons is 1 in Personal's INI but only works under
# bBarterCheckActorBuySellFlags, which is off there, so it never did anything; it belongs to the vendor-types plan.
# (section, key, value, why)
STEWIE = [
    ("Tweaks", "bDisableFastTravel", 1, "no fast travel"),
    ("Tweaks", "bHideEnemyMarkers", 1, "no enemies on the compass"),
    ("Tweaks", "bDistanceBasedQuestMarkerVisibilty", 1, "quest markers by distance (the two distances below)"),
    ("Tweaks", "bMovementPenalties", 1, "slower backpedaling and strafing (the speeds below)"),
    ("Tweaks", "bUseCustomBarterPriceMultipliers", 1, "harsh economy (the prices below)"),
    ("Tweaks", "bModifySkillPointsEarned", 1, "half skill points (below)"),
    ("Tweaks", "bBetterFlycam", 1, "the Numpad 0 free camera rolls with Z/C"),
    ("Tweaks", "bHardcoreTweaks", 1, "Hardcore's rules by the switches under [Hardcore Tweaks]"),
    ("Tweaks", "bShowQuestAndNoDRDTItemsInRepairMenu", 1, "repairers fix clothing too (no DT), Repair All for stacks"),
    ("Barter Prices", "fBuyMultWeapon", 5.0, "buying from a merchant"),
    ("Barter Prices", "fBuyMultArmor", 5.0, ""),
    ("Barter Prices", "fBuyMultWeaponMod", 3.0, ""),
    ("Barter Prices", "fBuyMultAmmo", 2.0, ""),
    ("Barter Prices", "fBuyMultAid", 2.0, ""),
    ("Barter Prices", "fBuyMultMisc", 1.5, ""),
    ("Barter Prices", "fSellMultWeapon", 0.5, "selling to a merchant"),
    ("Barter Prices", "fSellMultArmor", 0.5, ""),
    ("Barter Prices", "fSellMultWeaponMod", 0.5, ""),
    ("Barter Prices", "fSellMultAmmo", 0.5, ""),
    ("Barter Prices", "fSellMultAid", 0.5, ""),
    ("Barter Prices", "fSellMultMisc", 0.5, ""),
    ("Slower Backpedaling", "iBackSpeedPercentage", 50, "percent of normal speed"),
    ("Slower Backpedaling", "iBackLeftSpeedPercentage", 65, ""),
    ("Slower Backpedaling", "iBackRightSpeedPercentage", 65, ""),
    ("Slower Backpedaling", "iFrontLeftSpeedPercentage", 90, ""),
    ("Slower Backpedaling", "iFrontRightSpeedPercentage", 90, ""),
    ("Slower Backpedaling", "iLeftStrafeSpeedPercentage", 75, ""),
    ("Slower Backpedaling", "iRightStrafeSpeedPercentage", 75, ""),
    ("Quest Marker", "fMaxExteriorQuestMarkerDistance", 0.0, "0: the compass dial only (Compass.gek shows them by Perception)"),
    ("Quest Marker", "fMaxInteriorQuestMarkerDistance", 0.0, ""),
    ("Skill Points", "iSkillPointBase", 5, "half the vanilla 10"),
    ("Skill Points", "fPointsPerInt", 0.25, "half the vanilla 0.5"),
    ("Reduced XP", "fXPMultiplier", QUEST_XP, f"every XP x{QUEST_XP}; XP.gek brings non-quest XP down to x0.5"),
    # Companions never die (2026-12-10): NVForever treats a teammate in Hardcore as killable even when SetEssential
    # (Team.gek) flagged its base, unless this switch says otherwise. The other two keep Hardcore's own rules.
    ("Hardcore Tweaks", "bEssentialCompanions", 1, "companions are knocked out, never killed"),
    ("Hardcore Tweaks", "bAmmoWeight", 1, "ammo weighs something (as in Hardcore)"),
    ("Hardcore Tweaks", "bSleepingHeals", 0, "sleeping doesn't heal (as in Hardcore)"),
]


# What NVForever v0.9.1 takes from a mod's Tweaks INI (engine/nvf-play/src/tweaks.rs, checked 2026-12-05); the rest
# of STEWIE are player settings there, so CoreOut's README lists them for NVForever players to set by hand.
NVF_READS = {"bDisableFastTravel": "no fast travel", "bHideEnemyMarkers": "no enemies on the compass",
             "bUseCustomBarterPriceMultipliers": "barter prices by kind (switched on; the numbers below are yours "
             "to set)", "bBetterFlycam": "the free camera's Z/C roll",
             "bHardcoreTweaks": "Hardcore's switches", "bShowQuestAndNoDRDTItemsInRepairMenu": "repairers fix clothing too", "bEssentialCompanions": "companions never die",
             "bAmmoWeight": "ammo weight", "bSleepingHeals": "no healing from sleep"}


def nvf_notes():
    """The README's NVForever part, from STEWIE: what NVForever applies by itself and what to set by hand."""
    ok = [NVF_READS[key] for _, key, _, _ in STEWIE if key in NVF_READS]
    lines = ["", "Playing on NVForever (the open-source engine):",
             "CoreOut's scripts run there, and NVForever reads CoreOut's Tweaks file too, but so far it only applies "
             f"these from it: {', '.join(ok)}. Set the rest yourself in NVForever's Tweaks settings for the full rules:"]
    for sec in dict.fromkeys(s for s, *_ in STEWIE):
        keys = [(k, v) for s, k, v, _ in STEWIE if s == sec and k not in NVF_READS]
        if keys:
            lines.append(f"- {sec}: " + ", ".join(f"{k} {v:g}" for k, v in keys))
    lines.append("Without the XP multiplier quests give 1x and everything else about 0.29x.")
    return "\n".join(lines) + "\n"


def stewie_ini():
    """CoreOut.ini for NVSE\\plugins\\Tweaks\\INIs, sections in the order STEWIE first uses them."""
    lines = ["; CoreOut's Stewie's Tweaks settings (built by make_coreout.py; edit it there, not here).",
             "; Stewie's Tweaks reads this file over its main INI; NVForever reads it as its own Tweaks settings.", ""]
    for sec in dict.fromkeys(s for s, *_ in STEWIE):
        lines.append(f"[{sec}]")
        for s, key, value, why in STEWIE:
            if s == sec:
                v = f"{value:.6f}" if isinstance(value, float) else str(value)
                lines.append(f"{key} = {v}" + (f"   ; {why}" if why else ""))
        lines.append("")
    return "\n".join(lines)


# ---- Perception section, decision c: traps hit harder (user, 2026-11-30: +50% instead of one-hit kills) ----
# Traps fire the same explosions as the player's own explosives, so no trap record is changed: these handlers add
# TRAP_EXTRA of the damage when a hit or a loss of health comes from a trap (on top of CoreOut's lethality). The lists are built from the game data by
# make_coreout_esp.py (trap_lists()). JIP's OnHit runs after a hit (the hit data is the new one); JIP's
# OnHealthDamage runs inside every health loss, scripted DamageAV included, with the attacker actor or none.
# The extra damage waits one frame (CallAfterFrames, the amount in player aux var *COTrapAdd), so it never runs
# inside the game's own damage code; *COTrapBusy keeps that extra damage from counting as a trap hit itself.
def co_form(name):
    return f'(GetFormFromMod "CoreOut.esp" "{esp.ID[name] & 0xFFFFFF:06X}")'


TRAP_BLAST_RANGE = 1000      # a trap that just exploded within this range (units; 1000 = about 14 m)
TRAP_SWING_RANGE = 1000      # a swinging trap (log, I-beam) that is moving, measured from its pivot
TRAP_NEAR_RANGE = 300        # a scripted-damage trap (bear trap, electrified toilet) right by the player
TRAP_EXTRA = 0.5             # trap damage +50% (user, 2026-11-30: "up the damage a bit")
TRAP_EXTRA_MAX = 500         # never more than this much extra from one hit


def traphit_gek():
    return f"""; JIP OnHit on the player: was it a trap? Then it hurts {int(TRAP_EXTRA * 100)}% more (CoreOut, both presets).
; 1. a weapon only traps fire (TrapBaseball...), or a mine with no actor behind it (placed in the world);
; 2. a projectile whose source is a trap activator (shotgun traps fire an ordinary shotgun);
; 3. the attacker itself is a trap activator;
; 4. an explosion with no actor behind it (or the player, no weapon: they set it off) next to a trap that just
;    exploded or placed one (TrapNear.gek mode 1): grenade bouquets, buried mines, gas traps.
ref rA
ref rW
ref rP
ref rS
int iTrap

Begin Function {{}}
    if eval (PlayerREF.GetDead) || (PlayerREF.AuxVarGetFlt "*COTrapBusy")
        return
    endif
    let rA := PlayerREF.GetHitAttacker
    let rW := PlayerREF.GetHitWeapon
    let rP := PlayerREF.GetHitProjectile
    let iTrap := 0
    if eval (IsFormValid rW)
        if eval (ListGetFormIndex {co_form("COTrapWeaponList")} rW) >= 0
            let iTrap := 1
        elseif eval (ListGetFormIndex {co_form("COMineList")} rW) >= 0 && (IsFormValid rA) == 0
            let iTrap := 1
        endif
    endif
    if eval iTrap == 0 && (IsFormValid rP)
        let rS := rP.GetProjectileRefSource
        if eval (IsFormValid rS)
            if eval (ListGetFormIndex {co_form("COTrapList")} (rS.GetBaseObject)) >= 0
                let iTrap := 1
            endif
        endif
    endif
    if eval iTrap == 0 && (IsFormValid rA)
        if eval (ListGetFormIndex {co_form("COTrapList")} (rA.GetBaseObject)) >= 0
            let iTrap := 1
        endif
    endif
    if eval iTrap == 0 && (IsFormValid rP)
        if eval (IsFormValid rA) == 0 || (rA == PlayerREF && (IsFormValid rW) == 0)
            let iTrap := Call (CompileScript "CoreOut\\TrapNear.gek") 1
        endif
    endif
    if iTrap
        Call (CompileScript "CoreOut\\TrapAdd.gek") (PlayerREF.GetHitHealthDamage)
    endif
End
"""


UDF["TrapDmg.gek"] = """; JIP OnHealthDamage on the player: health lost with no attacker actor, by a trap? Bear traps and the
; electrified toilet use DamageAV, swinging traps the engine's trap hit; neither leaves hit data (TrapNear mode 2).
float fDmg
ref rSrc

Begin Function {fDmg, rSrc}
    if eval (IsFormValid rSrc) || (PlayerREF.GetDead) || (PlayerREF.AuxVarGetFlt "*COTrapBusy")
        return
    endif
    if eval (Call (CompileScript "CoreOut\\TrapNear.gek") 2)
        Call (CompileScript "CoreOut\\TrapAdd.gek") (Abs fDmg)
    endif
End
"""


def trapadd_gek():
    return f"""; A trap hurt the player: add {int(TRAP_EXTRA * 100)}% of that damage, at most {TRAP_EXTRA_MAX}, one frame later
; (TrapHurt.gek). Amounts from several hits in one frame add up (player aux var *COTrapAdd, not saved).
float fDmg
float fAdd

Begin Function {{fDmg}}
    let fAdd := fDmg * {TRAP_EXTRA}
    if fAdd > {TRAP_EXTRA_MAX}
        let fAdd := {TRAP_EXTRA_MAX}
    endif
    if fAdd > 0
        let fAdd += PlayerREF.AuxVarGetFlt "*COTrapAdd"
        PlayerREF.AuxVarSetFlt "*COTrapAdd" fAdd
        CallAfterFrames 1 (CompileScript "CoreOut\\TrapHurt.gek")
    endif
End
"""


UDF["TrapHurt.gek"] = """; Deal the extra trap damage TrapAdd.gek saved. *COTrapBusy is on while it lands, so the handlers skip it.
float fAdd

Begin Function {}
    let fAdd := PlayerREF.AuxVarGetFlt "*COTrapAdd"
    PlayerREF.AuxVarSetFlt "*COTrapAdd" 0
    if eval fAdd > 0 && (PlayerREF.GetDead) == 0
        PlayerREF.AuxVarSetFlt "*COTrapBusy" 1
        PlayerREF.DamageActorValue Health fAdd
        PlayerREF.AuxVarSetFlt "*COTrapBusy" 0
    endif
End
"""


def trapnear_gek():
    return f"""; Is a trap that just went off by the player? Activators in this cell and the ones around it.
; Mode 1 (a hit by an explosion with no actor behind it): a trap with destruction stages that has exploded
; (stage above 0) within {TRAP_BLAST_RANGE} units, or one that places explosions (cryo traps) as near.
; Mode 2 (health lost with no attacker and no hit): a bear trap that caught the player (its trapVictim), a
; swinging trap in motion (fTrapDamage above 0) within {TRAP_SWING_RANGE} units of its pivot, or another
; scripted-damage trap (electrified toilet) within {TRAP_NEAR_RANGE} units.
; Disarmed traps never qualify: a disarmed bear trap never catches anyone, a harvested trap is gone. A bear trap
; keeps trapVictim after it shut on you, so each one counts once (player aux var COTrapBear: the last one).
int iMode
ref rR
ref rB
ref rV
float fD

Begin Function {{iMode}}
    SetFunctionValue 0
    let rR := GetFirstRef 21 1
    while (IsFormValid rR)
        if eval (rR.GetDisabled) == 0
            let rB := rR.GetBaseObject
            let fD := rR.GetDistance PlayerREF
            if iMode == 1
                if eval (ListGetFormIndex {co_form("COTrapBlastList")} rB) >= 0 && fD < {TRAP_BLAST_RANGE}
                    if eval (rR.GetDestructionStage) > 0
                        SetFunctionValue 1
                        return
                    endif
                elseif eval (ListGetFormIndex {co_form("COTrapPlaceList")} rB) >= 0 && fD < {TRAP_BLAST_RANGE}
                    SetFunctionValue 1
                    return
                endif
            elseif eval (ListGetFormIndex {co_form("COTrapHurtList")} rB) >= 0
                if eval (rR.HasVariable "trapVictim")
                    let rV := rR.GetRefVariable "trapVictim"
                    if eval rV == PlayerREF && fD < {TRAP_NEAR_RANGE} && rR != (PlayerREF.AuxVarGetRef "COTrapBear")
                        PlayerREF.AuxVarSetRef "COTrapBear" rR
                        SetFunctionValue 1
                        return
                    endif
                elseif eval (rR.HasVariable "fTrapDamage")
                    if eval (rR.GetVariable "fTrapDamage") > 0 && fD < {TRAP_SWING_RANGE}
                        SetFunctionValue 1
                        return
                    endif
                elseif fD < {TRAP_NEAR_RANGE}
                    SetFunctionValue 1
                    return
                endif
            endif
        endif
        let rR := GetNextRef
    loop
End
"""


def xp_lines(indent):
    """Scale the game's own XP settings so they net OTHER_XP under the QUEST_XP multiplier. The original values are
    read once per game session (aux vars starting with * aren't saved), so loading again never compounds it."""
    out = []
    factor = round(OTHER_XP / QUEST_XP, 4)
    for n in XP_SETTINGS:
        out += [f'{indent}if eval (PlayerREF.AuxVarGetFlt "*GX{n[9:]}") == 0',
                f'{indent}    PlayerREF.AuxVarSetFlt "*GX{n[9:]}" ((GetNumericGameSetting "{n}") + 0.001)',
                f"{indent}endif",
                f'{indent}SetNumericGameSetting "{n}" (Floor ((PlayerREF.AuxVarGetFlt "*GX{n[9:]}") * {factor} + 0.5))']
    return "\n".join(out)


UDF["XP.gek"] = f"""; Quests at {QUEST_XP}x (user, 2026-12-09; was 1.75), everything else at half (1.11). Stewie Tweaks multiplies ALL XP by fXPMultiplier = {QUEST_XP};
; this scales the game's own XP settings (kills, lockpicks, hacking, speech checks, discoveries) to {round(OTHER_XP/QUEST_XP, 4)} of
; their originals, so they come to 0.5x. Scripted RewardXP (quest stages) keeps the full {QUEST_XP}x.
Begin Function {{}}
{xp_lines("    ")}
End
"""

# 1.12: weapon requirements. WREQ option: 0 = Strength only (default), 1 = Strength and skill, 2 = off.
WREQ = [("Strength only (skill: vanilla penalties)", 0), ("Strength and skill", 1), ("Off (vanilla)", 2)]

UDF["WeapCheck.gek"] = """; Can the player use this weapon? (1.12) Returns 1 if yes, else 0 after unequipping it with a message.
; Strength is a hard requirement; skill too if the MCM says so (aux GOWReq: 0 strength only, 1 both, 2 off).
; Buffs count (Buffout, power armor), so a weak courier can still use a heavy gun while they last.
ref rWeap
ref rQ
int iMode
int iNeed
int iAV
int iQuest
float fHave

Begin Function {rWeap}
    SetFunctionValue 1
    if eval (IsFormValid rWeap) == 0
        return
    endif
    if eval (GetObjectType rWeap) != 40
        return
    endif
    ; quest items and the tools quests make you use never get locked (user rule, 2026-11-29)
    if eval (IsQuestItem rWeap)
        return
    endif
    let iQuest := Call (CompileScript "CoreOut\\QuestWeap.gek") rWeap
    if iQuest
        return
    endif
    ; Amata's 10mm Pistol (the shared NV form) while Escape! runs: a quest hands it over (user, 2026-11-30)
    if eval rWeap == (GetFormFromMod "FalloutNV.esm" "00434F")
        let rQ := GetFormFromMod "Fallout3.esm" "014E86"
        if eval (IsFormValid rQ)
            if eval (GetQuestRunning rQ)
                return
            endif
        endif
    endif
    let iMode := player.AuxVarGetFlt "GOWReq"
    if iMode == 2
        return
    endif
    let iNeed := GetWeaponRequiredStrength rWeap
    ; Weapon Handling lowers every Strength requirement by 2, as in vanilla (user, 2026-11-30: the perk stays)
    if eval (player.HasPerk WeaponHandling)
        let iNeed := iNeed - 2
    endif
    if eval iNeed > 0 && (player.GetAV Strength) < iNeed
        player.UnequipItem rWeap 0 1
        MessageEx "Too heavy for you: %n needs Strength %g." rWeap iNeed
        SetFunctionValue 0
        return
    endif
    if iMode == 1
        let iNeed := GetWeaponRequiredSkill rWeap
        let iAV := GetWeaponSkill rWeap
        let fHave := 100
        if iAV == 32
            let fHave := player.GetAV Barter
        elseif iAV == 33
            let fHave := player.GetAV BigGuns
        elseif iAV == 34
            let fHave := player.GetAV EnergyWeapons
        elseif iAV == 35
            let fHave := player.GetAV Explosives
        elseif iAV == 36
            let fHave := player.GetAV Lockpick
        elseif iAV == 37
            let fHave := player.GetAV Medicine
        elseif iAV == 38
            let fHave := player.GetAV MeleeWeapons
        elseif iAV == 39
            let fHave := player.GetAV Repair
        elseif iAV == 40
            let fHave := player.GetAV Science
        elseif iAV == 41
            let fHave := player.GetAV Guns
        elseif iAV == 42
            let fHave := player.GetAV Sneak
        elseif iAV == 43
            let fHave := player.GetAV Speech
        elseif iAV == 44
            let fHave := player.GetAV Survival
        elseif iAV == 45
            let fHave := player.GetAV Unarmed
        endif
        if iNeed > 0 && fHave < iNeed
            player.UnequipItem rWeap 0 1
            MessageEx "You don't know how to handle %n yet: it needs skill %g." rWeap iNeed
            SetFunctionValue 0
        endif
    endif
End
"""

# Weapons quests make the player use that aren't flagged as quest items (checked in the game data, 2026-11-29),
# plus the flagged ones for safety. WeapCheck never locks these (user rule: quest items skip every requirement).
QUEST_WEAPONS = [("FalloutNV.esm", "14EB3C"),   # Euclid's C-Finder
                 ("FalloutNV.esm", "13621D"), ("FalloutNV.esm", "11A208"),   # R9000 camera, Codac R9000
                 ("FalloutNV.esm", "0E6346"),   # Binoculars
                 ("FalloutNV.esm", "11E46F"), ("FalloutNV.esm", "0F204A"),   # Shovels
                 ("PointLookout.esm", "0082B5"), ("PointLookout.esm", "00D5A8"),   # Point Lookout shovels
                 ("HonestHearts.esm", "010BEF"), ("HonestHearts.esm", "01031A"),   # Honest Hearts detonators
                 ("LonesomeRoad.esm", "007670"),   # Laser Detonator
                 ("OldWorldBlues.esm", "00E1B0"),   # Transportalponder
                 ("FalloutNV.esm", "0C0327"),   # BB gun (Vault 101 birthday)
                 ("Fallout3.esm", "029769"), ("Fallout3.esm", "02869C"),   # Rolling Pin, Slasher Knife (Tranquility Lane)
                 ("Fallout3.esm", "028172"),   # Frag Mine (Tranquility Lane)
                 ("Fallout3.esm", "02D3B7"),   # Repellent Stick (Wasteland Survival Guide)
                 # Operation: Anchorage simulation: it takes your gear and hands out only these (TTW gives them
                 # Strength 2-10; Strength audit, 2026-11-30). The Wasteland copies you keep afterwards stay locked.
                 ("Anchorage.esm", "003A04"), ("Anchorage.esm", "003F3E"), ("Anchorage.esm", "003F3F"),
                 ("Anchorage.esm", "003F40"), ("Anchorage.esm", "003F41"), ("Anchorage.esm", "003F42"),
                 ("Anchorage.esm", "003F43"), ("Anchorage.esm", "003F44"), ("Anchorage.esm", "003F45"),
                 ("Anchorage.esm", "003F46"), ("Anchorage.esm", "003F47"), ("Anchorage.esm", "003F48"),
                 ("Anchorage.esm", "003F49"), ("Anchorage.esm", "003F4A"), ("Anchorage.esm", "003F72"),
                 ("Anchorage.esm", "00AF7D"), ("Anchorage.esm", "00B554"), ("Anchorage.esm", "00C6F0"),
                 ("Anchorage.esm", "00C7C2"), ("Anchorage.esm", "00CBFC")]


def questweap_gek():
    out = ["; Returns 1 if this weapon is one a quest makes the player use (see QUEST_WEAPONS in make_coreout.py).",
           "ref rWeap", "ref rQ", "", "Begin Function {rWeap}", "    SetFunctionValue 0"]
    for mod, fid in QUEST_WEAPONS:
        out += [f'    let rQ := GetFormFromMod "{mod}" "{fid}"',
                "    if eval (IsFormValid rQ) && rQ == rWeap",
                "        SetFunctionValue 1",
                "        return",
                "    endif"]
    out += ["End", ""]
    return "\n".join(out)


UDF["WeapEquip.gek"] = """; JIP OnActorEquip: the player equips something; check weapons (1.12).
ref rActor
ref rItem

Begin Function {rActor, rItem}
    if eval rActor != PlayerREF
        return
    endif
    if eval (GetObjectType rItem) == 40
        Call (CompileScript "CoreOut\\WeapCheck.gek") rItem
    endif
End
"""

UDF["WeapLoop.gek"] = """; Every 300 frames: the weapon in hand still allowed? Strength can drop (Buffout wears off, power armor off),
; and a save may load with a heavy weapon equipped (1.12).
ref rWeap

Begin Function {}
    if MenuMode
        return
    endif
    let rWeap := player.GetEquippedObject 5
    if eval (IsFormValid rWeap)
        Call (CompileScript "CoreOut\\WeapCheck.gek") rWeap
    endif
    Call (CompileScript "CoreOut\\Acc.gek")
    Call (CompileScript "CoreOut\\Meds.gek")
    Call (CompileScript "CoreOut\\Repair.gek")
    Call (CompileScript "CoreOut\\Pace.gek")
End
"""

UDF["Repair.gek"] = """; Repair is a Perception skill (Perception section, user 2026-11-30). The game's code ties it to Intelligence,
; so this swaps that part: Repair + (Perception - Intelligence) x 1 (1 skill point per stat point, as every skill).
; Base values, so chems don't move it. Tracked in aux COPrp, so it is applied once and follows stat changes.
int iWant
int iHave

Begin Function {}
    let iWant := (player.GetBaseAV Perception) - (player.GetBaseAV Intelligence)
    let iHave := player.AuxVarGetFlt "COPrp"
    if iHave != iWant
        player.ModAV Repair (iWant - iHave)
        player.AuxVarSetFlt "COPrp" iWant
    endif
End
"""

# Hardcore needs by the hour (Endurance section, decision c; user 2026-11-30). The engine (fnv_decomp,
# PlayerCharacter::UpdateHardcoreMode) adds 1 point every (rate x TimeScale / 60) game minutes, read live:
# higher rate = slower need (user's console test: fHCDehydrationRate 10 -> 12 H2O an hour, 5 -> 24).
# A waited or slept hour is one tick that drops the remainder, so the thirst rates below divide 60 evenly.
THIRST_HOURLY = 5          # H2O per game hour, outside the midday heat
THIRST_MIDDAY = 10         # 11:00-16:59; day total 18 x 5 + 6 x 10 = 150 = three bottles of water (-50 each)
MIDDAY = (11, 17)
NIGHT = (22, 6)            # sleep builds faster from 22:00 to 05:59
NIGHT_SLEEP = 1.5          # x sleep speed at night (not with Night Person)
SURVIVAL_HUNGER = 0.2      # hunger 20% slower at Survival 100, scaled by skill (Survival 50: 10%)
CYBORG = 0.95              # all needs 5% slower (Cyborg: TTW, Fallout3.esm 044CAB)
DEAD_MONEY = 0.5           # all needs at half speed in Dead Money's cells (it takes your food)

UDF["Needs.gek"] = f"""; Hardcore needs by the hour (Endurance c). Higher rate = slower: 1 point every rate x TimeScale / 60
; game minutes. Thirst: {THIRST_HOURLY} an hour, {THIRST_MIDDAY} from {MIDDAY[0]}:00 to {MIDDAY[1] - 1}:59 (150 a day = three bottles of water).
; Sleep: vanilla speed, x{NIGHT_SLEEP} from {NIGHT[0]}:00 to {NIGHT[1] - 1}:59 unless Night Person. Hunger: vanilla, up to {round(SURVIVAL_HUNGER * 100)}% slower by Survival.
; Cyborg x{CYBORG}, Dead Money x{DEAD_MONEY} (never starve on a quest that takes your food). Vanilla speeds assume
; TimeScale 30; all of it follows TimeScale, so a game day always costs the same. The original sleep and hunger
; rates are read once per game session (aux vars starting with * aren't saved), so a reload never compounds them.
float fTS
float fH
float fM
float fS
float fF
float fW
ref rP

Begin Function {{}}
    if eval (IsFormValid (player.GetParentCell)) == 0
        return              ; main menu or loading
    endif
    let fTS := TimeScale
    if fTS <= 0
        return
    endif
    if eval (PlayerREF.AuxVarGetFlt "*CONdS") == 0
        PlayerREF.AuxVarSetFlt "*CONdS" ((GetNumericGameSetting "fHCSleepDeprivationRate") + 0.001)
        PlayerREF.AuxVarSetFlt "*CONdF" ((GetNumericGameSetting "fHCStarvationRate") + 0.001)
    endif
    let fH := GameHour
    let fM := 1
    if IsModLoaded "Fallout3.esm"
        let rP := GetFormFromMod "Fallout3.esm" "044CAB"
        if eval (IsFormValid rP)
            if eval (player.HasPerk rP)
                let fM := {CYBORG}
            endif
        endif
    endif
    if IsModLoaded "DeadMoney.esm"
        if eval (GetSourceModIndex (player.GetParentCell)) == (GetModIndex "DeadMoney.esm")
            let fM := fM * {DEAD_MONEY}
        endif
    endif
    let fW := {THIRST_HOURLY}
    if fH >= {MIDDAY[0]} && fH < {MIDDAY[1]}
        let fW := {THIRST_MIDDAY}
    endif
    let fS := 1
    if fH >= {NIGHT[0]} || fH < {NIGHT[1]}
        let rP := GetFormFromMod "FalloutNV.esm" "094EBD"
        if eval (player.HasPerk rP) == 0
            let fS := {NIGHT_SLEEP}
        endif
    endif
    let fF := player.GetAV Survival
    if fF > 100
        let fF := 100
    endif
    let fF := 1 - {SURVIVAL_HUNGER} * fF / 100
    SetNumericGameSetting "fHCDehydrationRate" (3600 / (fW * fM * fTS))
    SetNumericGameSetting "fHCSleepDeprivationRate" ((PlayerREF.AuxVarGetFlt "*CONdS") * 30 / (fTS * fS * fM))
    SetNumericGameSetting "fHCStarvationRate" ((PlayerREF.AuxVarGetFlt "*CONdF") * 30 / (fTS * fF * fM))
End
"""

UDF["WReq.gek"] = """; MCM: weapon requirements mode picked. Keep it with the save, check the weapon in hand now.
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON
ref rWeap

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    player.AuxVarSetFlt "GOWReq" (AuxStringMapGetFlt "CoreOut" "wreq")
    let rWeap := player.GetEquippedObject 5
    if eval (IsFormValid rWeap)
        Call (CompileScript "CoreOut\\WeapCheck.gek") rWeap
    endif
End
"""


# 1.13: reading depends on Intelligence (current, so Mentats help). Tiers: 0 = INT <= 4 (can't read), 1 = 5-8 (vanilla),
# 2 = 9 (double), 3 = 10+ (double; magazines last 1.5x; books +1 more point).
MAGS = ["0EC4A4", "0EC4A6", "0EC4A7", "0EC4A8", "0EC4A9", "0EC4AA", "0EC4AB", "0EC4AC", "0EC4AD", "0EC4AE",
        "0EC4AF", "0EC4B0", "0EC4B1", "135689"]
SKILLS = [("Barter", "034042"), ("BigGuns", "034048"), ("EnergyWeapons", "034041"), ("Explosives", "06A80C"),
          ("Lockpick", "034046"), ("Medicine", "034043"), ("MeleeWeapons", "034040"), ("Repair", "03403D"),
          ("Science", "03403C"), ("Guns", "03403E"), ("Sneak", "034045"), ("Speech", "034044"),
          ("Survival", "160227"), ("Unarmed", "03403F")]      # (actor value, a FalloutNV.esm skill book for it)
MAG_MAG = [0, 1, 2, 2]     # magnitude multiplier per tier
MAG_DUR = [1, 1, 1, 1.5]   # duration multiplier per tier


def read_tier_lines(indent):
    return "\n".join([f"{indent}let iInt := player.GetAV Intelligence",
                      f"{indent}if iInt <= 4", f"{indent}    let iTier := 0",
                      f"{indent}elseif iInt <= 8", f"{indent}    let iTier := 1",
                      f"{indent}elseif iInt == 9", f"{indent}    let iTier := 2",
                      f"{indent}else", f"{indent}    let iTier := 3", f"{indent}endif"])


def mags_gek():
    out = ["; Set every skill magazine's strength from the player's Intelligence tier (1.13). Originals are read once per",
           "; session (*GOMm / *GOMd aux vars aren't saved), so it never compounds. Only acts when the tier changes.",
           "int iInt", "int iTier", "ref rMag", "", "Begin Function {}", read_tier_lines("    "),
           '    if eval iTier == (PlayerREF.AuxVarGetFlt "*GORdTier") - 1',
           "        return",
           "    endif",
           '    PlayerREF.AuxVarSetFlt "*GORdTier" (iTier + 1)']
    for i, fid in enumerate(MAGS):
        out += [f'    let rMag := GetFormFromMod "FalloutNV.esm" "{fid}"',
                "    if eval (IsFormValid rMag)",
                f'        if eval (PlayerREF.AuxVarGetFlt "*GOMm{i}") == 0',
                f'            PlayerREF.AuxVarSetFlt "*GOMm{i}" ((GetNthEffectTraitNumeric rMag 0 0) + 0.001)',
                f'            PlayerREF.AuxVarSetFlt "*GOMd{i}" ((GetNthEffectTraitNumeric rMag 0 2) + 0.001)',
                "        endif"]
        for t in range(4):
            out += [f"        {'if' if t == 0 else 'elseif'} iTier == {t}",
                    f'            SetNthEffectTraitNumeric rMag 0 0 (Floor ((PlayerREF.AuxVarGetFlt "*GOMm{i}") * {MAG_MAG[t]}))',
                    f'            SetNthEffectTraitNumeric rMag 0 2 (Floor ((PlayerREF.AuxVarGetFlt "*GOMd{i}") * {MAG_DUR[t]}))']
        out += ["        endif", "    endif"]
    out += ["End", ""]
    return "\n".join(out)


def readloop_gek():
    out = ["; Every 120 frames (1.13): magazines follow the Intelligence tier; a skill book just read (Books Read went up)",
           "; gets adjusted: INT <= 4 takes its points back and returns the book, 9 doubles them, 10 doubles them +1.",
           "int iInt", "int iTier", "float fBooks", "float fNow", "float fOld", "float fGot", "ref rBook", "",
           "Begin Function {}",
           "    if MenuMode",
           "        return",
           "    endif",
           '    Call (CompileScript "CoreOut\\Mags.gek")',
           '    set fBooks to GetPCMiscStat "Books Read"',
           '    if eval (PlayerREF.AuxVarGetFlt "*GOBooks") > 0 && fBooks > ((PlayerREF.AuxVarGetFlt "*GOBooks") - 1)',
           read_tier_lines("        ")]
    for av, book in SKILLS:
        out += [f"        let fNow := player.GetBaseAV {av}",
                f'        let fOld := PlayerREF.AuxVarGetFlt "*GOSk{av}"',
                "        let fGot := fNow - fOld",
                "        if fGot >= 3 && fGot <= 8",
                "            if iTier == 0",
                f"                player.ModBaseAV {av} (0 - fGot)",
                f'                player.AddItem (GetFormFromMod "FalloutNV.esm" "{book}") 1 1',
                '                MessageEx "The words swim on the page. You can\'t make sense of it."',
                "            elseif iTier == 2",
                f"                player.ModBaseAV {av} fGot",
                '                MessageEx "You take in every word: double the skill from that book."',
                "            elseif iTier == 3",
                f"                player.ModBaseAV {av} (fGot + 1)",
                '                MessageEx "You take in every word, and then some: double the skill from that book, +1."',
                "            endif",
                "        endif"]
    out += ["    endif",
            '    PlayerREF.AuxVarSetFlt "*GOBooks" (fBooks + 1)']
    out += [f'    PlayerREF.AuxVarSetFlt "*GOSk{av}" (player.GetBaseAV {av})' for av, _ in SKILLS]
    out += ["End", ""]
    return "\n".join(out)


UDF["PerkBook.gek"] = """; JIP: a CoreOut perk book was read (Starts package). Daddy's Lessons, Vol. 1: one rank of Daddy's Girl
; (women) or Daddy's Boy (men). AddPerk adds the next rank; at 3 ranks the book does nothing more.
; Intelligence 4 or lower: too dim to read it, like the magazines; the book is handed back.
ref rItem
ref rPerk

Begin Function {rItem}
    if eval (player.GetAV Intelligence) <= 4               ; same rule as skill magazines (user, 2026-11-29)
        player.AddItem rItem 1 1
        MessageEx "The words swim on the page. You can't make sense of it."
        return
    endif
    let rPerk := GetFormFromMod "Fallout3.esm" "044948"
    if eval (player.GetIsSex Female)
        let rPerk := GetFormFromMod "Fallout3.esm" "069310"
    endif
    if eval (player.GetPerkRank rPerk) >= 3
        MessageEx "You already know everything this book teaches."
        return
    endif
    player.AddPerk rPerk
    MessageEx "You read %n. You learned %n." rItem rPerk
End
"""

UDF["PointBook.gek"] = """; JIP: a Perk Point Book was read (perk-rework.md; built 2026-12-09): one extra perk pick, in the level-up
; perk window (ShowOff's ShowPerkMenu). Intelligence 4 or lower can't read it, like every book in CoreOut. The book
; is read in the Pip-Boy, and the perk window can't open over another menu, so it opens just after the Pip-Boy closes
; (PointBookOpen.gek, game mode only; 2026-12-10: opened at once it was always refused on NVForever).
ref rItem

Begin Function {rItem}
    if eval (player.GetAV Intelligence) <= 4
        player.AddItem rItem 1 1
        MessageEx "The words swim on the page. You can't make sense of it."
        return
    endif
    CallAfterSeconds 0.1 (CompileScript "CoreOut\\PointBookOpen.gek") 0 rItem
End
"""

UDF["PointBookOpen.gek"] = """; Back in game mode after reading a Perk Point Book (PointBook.gek): the perk window for one pick. With nothing
; left to pick, the book is handed back.
ref rItem
int iShown

Begin Function {rItem}
    let iShown := ShowPerkMenu 1
    if iShown == 0
        player.AddItem rItem 1 1
        MessageEx "There's nothing in this book you can use right now."
    endif
End
"""

UDF["VaultBooks.gek"] = """; Every 300 frames, stopgap until the Starts package (user, 2026-11-30): on a Vault 101 start, leaving the vault
; (TTW's CG04 "Escape!" completed) gives the three Daddy's Boy/Girl books at once, once per save (player aux var
; CODadV). Later the ranks come one by one: birthday party, G.O.A.T., stepping out (perk-rework.md).
ref rQ

Begin Function {}
    if MenuMode
        return
    endif
    if eval (player.AuxVarGetFlt "CODadV") == 1
        return
    endif
    if eval (IsModLoaded "TaleOfTwoWastelands.esm") == 0
        return
    endif
    let rQ := GetFormFromMod "Fallout3.esm" "014E86"           ; CG04, Escape!
    if eval (IsFormValid rQ) == 0
        return
    endif
    if eval (GetQuestCompleted rQ) == 0
        return
    endif
    player.AuxVarSetFlt "CODadV" 1
    player.AddItem (GetFormFromMod "CoreOut.esp" "000808") 3 1
    MessageBoxEx "Tucked in your pack: three copies of Daddy's Lessons, Vol. 1, in Dad's handwriting. Each one you read teaches you a little more."
End
"""

UDF["Goodsprings.gek"] = """; Every 300 frames (Starts package, New Vegas start, 2026-12-11): Daddy's Lessons, Vol. 1 copies for ranks 2 and 3
; of Daddy's Boy/Girl (perk-rework.md). Rank 1's copy is in the schoolhouse safe (CoreOut.esp).
; - Rank 2: from Ringo once Ghost Town Gunfight (VMS16) is done, or from Joe Cobb once Run Goodsprings Run (VMS16b)
;   is done. Player aux var CODad2.
; - Rank 3: on leaving Goodsprings: out in the Mojave, past Goodsprings Source (more than 24,000 units from the
;   Goodsprings map marker, FalloutNV.esm 0CDF51 at -70992, 2560), after Doc Mitchell's. Player aux var CODad3.
; Each copy gives the next rank when read, so a missed schoolhouse book still leaves the ranks reachable.
; A Vault 101 start (TTW's CG04 done) already got its ranks in the vault (VaultBooks.gek): nothing here.
ref rBook
ref rQuest
ref rPerk
float fDistX
float fDistY

Begin Function {}
    if MenuMode
        return
    endif
    if eval (player.AuxVarGetFlt "CODad2") == 1 && (player.AuxVarGetFlt "CODad3") == 1
        return
    endif
    if IsModLoaded "TaleOfTwoWastelands.esm"
        let rQuest := GetFormFromMod "Fallout3.esm" "014E86"   ; CG04, Escape!
        if eval (IsFormValid rQuest) && (GetQuestCompleted rQuest)
            player.AuxVarSetFlt "CODad2" 1
            player.AuxVarSetFlt "CODad3" 1
            return
        endif
    endif
    let rBook := GetFormFromMod "CoreOut.esp" "000808"
    let rPerk := GetFormFromMod "Fallout3.esm" "044948"
    if eval (player.GetIsSex Female)
        let rPerk := GetFormFromMod "Fallout3.esm" "069310"
    endif
    if eval (player.AuxVarGetFlt "CODad2") == 0
        let rQuest := GetFormFromMod "FalloutNV.esm" "104EAE"  ; VMS16, Ghost Town Gunfight (Ringo's side)
        if eval (GetQuestCompleted rQuest)
            player.AuxVarSetFlt "CODad2" 1
            if eval (player.GetPerkRank rPerk) < 3
                player.AddItem rBook 1 1
                MessageBoxEx "Ringo presses a worn book into your hands. 'Found it in my pack. Somebody's dad wrote it for their kid. Reckon you've earned it more than I have.'%r%rYou got Daddy's Lessons, Vol. 1."
            endif
            return
        endif
        let rQuest := GetFormFromMod "FalloutNV.esm" "15EC5B"  ; VMS16b, Run Goodsprings Run (Joe Cobb's side)
        if eval (GetQuestCompleted rQuest)
            player.AuxVarSetFlt "CODad2" 1
            if eval (player.GetPerkRank rPerk) < 3
                player.AddItem rBook 1 1
                MessageBoxEx "Joe Cobb tosses you a book with a torn cover. 'Took it off some townie. Sappy stuff, a daddy teachin' his kid. Keep it.'%r%rYou got Daddy's Lessons, Vol. 1."
            endif
            return
        endif
    endif
    if eval (player.AuxVarGetFlt "CODad3") == 0
        let rQuest := GetFormFromMod "FalloutNV.esm" "104C1C"  ; VCG01, Ain't That a Kick in the Head (Doc Mitchell's)
        if eval (GetQuestCompleted rQuest) == 0
            return
        endif
        if eval (player.GetInWorldspace (GetFormFromMod "FalloutNV.esm" "0DA726")) == 0
            return
        endif
        let fDistX := (player.GetPos X) + 70992
        let fDistY := (player.GetPos Y) - 2560
        if eval (fDistX * fDistX + fDistY * fDistY) < 576000000        ; 24,000 units
            return
        endif
        player.AuxVarSetFlt "CODad3" 1
        if eval (player.GetPerkRank rPerk) < 3
            player.AddItem rBook 1 1
            MessageBoxEx "Goodsprings is behind you now. Digging through your pack, you find a book you don't remember packing, with a note in Doc Mitchell's hand: 'Found this among the things you came in with. Whoever wrote it cared about you. Be careful out there.'%r%rYou got Daddy's Lessons, Vol. 1."
        endif
    endif
End
"""

# ---- The critical-hit chain (perk stage A5, 2026-12-11; make_coreout_esp.py CRIT_CHAIN has the challenges) ----
# XP per step (user, 2026-12-11), as raw RewardXP like the vanilla challenges' reward scripts after stage A2's x5, so
# CoreOut's quest-XP rate applies to them the same way.
CRIT_REWARDS = [  # (challenge, reward perk as GetFormFromMod, its name for the message, XP)
    ("COChalCrit1", esp_form("CODesperateMeasures"), "Desperate Measures", 250),
    ("COChalCrit2", 'GetFormFromMod "FalloutNV.esm" "094EC1"', "Finesse", 375),
    ("COChalCrit3", 'GetFormFromMod "FalloutNV.esm" "031DBB"', "Better Criticals", 500),
    ("COChalCrit4", 'GetFormFromMod "FalloutNV.esm" "099834"', "Grim Reaper's Sprint", 750),
    ("COChalSneakCrit", esp_form("COUnseenHand"), "Unseen Hand", 500),
]


def critchain_gek():
    out = ["""; Every 120 frames: the critical-hit chain (perk stage A5). When a step's challenge is done, its perk and XP are granted
; and the next step unlocked, once per save (player aux vars COCrit1-5). A perk the player already has (picked before
; CoreOut took it off the level-up screen) isn't given twice; the next step still opens.
ref rChal
ref rPerk

Begin Function {}
    if MenuMode
        return
    endif
    if eval (player.AuxVarGetFlt "COCrit5") == 1
        return
    endif"""]
    for n, (chal, perk, name, xp) in enumerate(CRIT_REWARDS, 1):
        nxt = CRIT_REWARDS[n][0] if n < len(CRIT_REWARDS) else None
        out.append(f"""    if eval (player.AuxVarGetFlt "COCrit{n}") == 0
        let rChal := {esp_form(chal)}
        if eval (GetChallengeCompleted rChal) == 0
            return
        endif
        player.AuxVarSetFlt "COCrit{n}" 1
        let rPerk := {perk}
        if eval (player.HasPerk rPerk) == 0
            player.AddPerk rPerk
        endif
        RewardXP {xp}""" + (f"""
        let rChal := {esp_form(nxt)}
        UnlockChallenge rChal
        MessageEx "Critical Path, step {n} of 5: you earned {name}. The next step is open in your Pip-Boy."
""" if nxt else f"""
        MessageEx "Critical Path complete: you earned {name}, and +1 skill point every level-up."
""") + "        return\n    endif")
    out.append("End\n")
    return "\n".join(out)


RANKED = [  # (challenge, perk, its name, aux counter, ranks): challenge perks, a rank per completion (stage A4)
    ("15EAF2", "15EADA", "Free Radical", "COFreeRad", 5),
    ("15EAEA", "15EAD6", "Tough Guy", "COTough", 5),
    ("15EAF8", "167E26", "Camel of the Wastes", "COCamel", 10),
]
RANKED_MAX = 5


def chalcount_gek():
    out = ["""; JohnnyGuitar challenge-complete event (gr_coreout.txt): counts each completion of a ranked challenge perk's
; challenge (they repeat now, stage A4), in a player aux var. Ranks.gek turns the count into ranks.
ref rChal
ref rWant

Begin Function {rChal}"""]
    for chal, _, _, aux, _ in RANKED:
        out.append(f"""    let rWant := GetFormFromMod "FalloutNV.esm" "{chal}"
    if eval (rChal == rWant)
        player.AuxVarSetFlt "{aux}" ((player.AuxVarGetFlt "{aux}") + 1)
        return
    endif""")
    out.append("End\n")
    return "\n".join(out)


def ranks_gek():
    out = [f"""; Every 120 frames: ranked challenge perks (stage A4). Their challenges repeat; each completion is a rank, up to
; their last (ChalCount.gek counts them). Their own reward scripts add the first rank (Free Radical's only that one,
; Tough Guy's one each time), so this only tops the rank up to the count, after the reward script has run. At the
; last rank the challenge stops repeating. Free Radical's rank goes to a global for RadAway's effects (Glob.gek).
ref rChal
ref rPerk
int iRank

Begin Function {{}}
    if MenuMode
        return
    endif"""]
    for chal, perk, name, aux, top in RANKED:
        out.append(f"""    let rPerk := GetFormFromMod "FalloutNV.esm" "{perk}"
    let iRank := player.GetPerkRank rPerk
    if eval (iRank < (player.AuxVarGetFlt "{aux}")) && (iRank < {top})
        player.AddPerk rPerk
        let iRank += 1
        if iRank < {top}
            MessageEx "{name}: rank %.0f of {top}." iRank
        else
            MessageEx "{name} rank {top} of {top}: +1 skill point every level-up."
        endif
    endif
    if iRank >= {top}               ; every run: whether the game saves the change isn't known (audit, 2026-12-13)
        let rChal := GetFormFromMod "FalloutNV.esm" "{chal}"
        RemoveRecurringFromChallenge rChal
    endif
    if eval (iRank != (player.AuxVarGetFlt "{aux}Seen"))
        player.AuxVarSetFlt "{aux}Seen" iRank
        Call (CompileScript "CoreOut\\Glob.gek")
    endif""")
    out.append(f"""    let rPerk := GetFormFromMod "FalloutNV.esm" "15EAD6"         ; Tough Guy rank 5: crippled limbs mend to 1 point
    if eval (player.GetPerkRank rPerk) >= {RANKED_MAX} && (player.IsInCombat == 0)
        if eval (player.GetAV PerceptionCondition) <= 0
            player.RestoreAV PerceptionCondition 1
        endif
        if eval (player.GetAV EnduranceCondition) <= 0
            player.RestoreAV EnduranceCondition 1
        endif
        if eval (player.GetAV LeftAttackCondition) <= 0
            player.RestoreAV LeftAttackCondition 1
        endif
        if eval (player.GetAV RightAttackCondition) <= 0
            player.RestoreAV RightAttackCondition 1
        endif
        if eval (player.GetAV LeftMobilityCondition) <= 0
            player.RestoreAV LeftMobilityCondition 1
        endif
        if eval (player.GetAV RightMobilityCondition) <= 0
            player.RestoreAV RightMobilityCondition 1
        endif
    endif
    ; only your sex's two speech challenges show, once the sex is final: a new character is male until the mirror
    ; closes (RaceClose.gek sets COFaceDone); past level 1 counts too, for a start without the face menu
    if eval (player.AuxVarGetFlt "COSpeechOpen") == 0 && ((player.AuxVarGetFlt "COFaceDone") == 1 || (player.GetLevel) >= 2)
        player.AuxVarSetFlt "COSpeechOpen" 1
        if player.GetIsSex Female
            let rChal := {esp_form("COChalBlackWidow")}
            UnlockChallenge rChal
            let rChal := {esp_form("COChalCherchez")}
            UnlockChallenge rChal
        else
            let rChal := {esp_form("COChalLadyKiller")}
            UnlockChallenge rChal
            let rChal := {esp_form("COChalBachelor")}
            UnlockChallenge rChal
        endif
    endif""")
    out.append("""    if eval (player.AuxVarGetFlt "COBull") == 0 && (IsModLoaded "TTW Perks Expanded.esp")   ; Wrath of the Bull
        let rPerk := GetFormFromMod "TTW Perks Expanded.esp" "02578D"
        if eval (player.HasPerk rPerk)
            player.AuxVarSetFlt "COBull" 1
            let COBullOK := 2
            let rChal := GetFormFromMod "FalloutNV.esm" "11FBC4"        ; Dale Barton, the Fort's trader
            rChal.SetAV Repair 100
            MessageEx "Wrath of the Bull: Dale Barton at the Fort sells you the Legion's full stock at 75%% off, and repairs your gear to full for free."
        endif
    endif
    if eval (player.AuxVarGetFlt "COBear") == 0 && (IsModLoaded "TTW Perks Expanded.esp")   ; Triumph of the Bear
        let rPerk := GetFormFromMod "TTW Perks Expanded.esp" "02578F"
        if eval (player.HasPerk rPerk)
            player.AuxVarSetFlt "COBear" 1
            let COBearOK := 2
            let rChal := GetFormFromMod "FalloutNV.esm" "140DA7"        ; Major Knight, the Mojave Outpost
            rChal.SetAV Repair 100
            MessageEx "Triumph of the Bear: Major Knight at the Mojave Outpost sells you the NCR's full stock at 75%% off, and repairs your gear to full for free."
        endif
    endif""")
    for n, (chal, perk, msg) in enumerate(HAGGLE_REWARDS):
        nxt = HAGGLE_REWARDS[n + 1][0] if n + 1 < len(HAGGLE_REWARDS) else None
        out.append(f"""    if eval (player.AuxVarGetFlt "{chal}") == 0
        let rChal := {esp_form(chal)}
        if eval (GetChallengeCompleted rChal)
            player.AuxVarSetFlt "{chal}" 1
            let rPerk := {perk}
            if eval (IsFormValid rPerk)            ; no Fallout3.esm in an NV-only game
                player.AddPerk rPerk
            endif""" + (f"""
            let rChal := {esp_form(nxt)}
            UnlockChallenge rChal""" if nxt else "") + f"""
            MessageEx "Haggling pays off: {msg}."
        endif
    endif""")
    for chal, perk, name in SPEECH_PERKS:
        out.append(f"""    if eval (player.AuxVarGetFlt "{chal}") == 0
        let rChal := {esp_form(chal)}
        if eval (GetChallengeCompleted rChal)
            player.AuxVarSetFlt "{chal}" 1
            let rPerk := GetFormFromMod "FalloutNV.esm" "{perk}"
            if eval (player.HasPerk rPerk) == 0
                player.AddPerk rPerk
            endif
            MessageEx "25 speech checks won: you earned {name}."
        endif
    endif""")
    out.append("End\n")
    return "\n".join(out)


HAGGLE_REWARDS = [  # (challenge, perk as GetFormFromMod, message): Economy package, the haggle chain
    ("COChalHaggle1", 'GetFormFromMod "Fallout3.esm" "044CA6"', "Scoundrel, rank 1 of 3"),
    ("COChalHaggle2", 'GetFormFromMod "Fallout3.esm" "044CA6"', "Scoundrel, rank 2 of 3"),
    ("COChalHaggle3", 'GetFormFromMod "Fallout3.esm" "044CA6"', "Scoundrel, rank 3 of 3. One more step is open"),
    ("COChalHaggle4", 'GetFormFromMod "Fallout3.esm" "031DB8"', "Master Trader, and +1 skill point every level-up"),
]
SPEECH_PERKS = [  # (challenge, perk in FalloutNV.esm, name): Skill checks package
    ("COChalBlackWidow", "094EB8", "Black Widow"),
    ("COChalLadyKiller", "094EB9", "Lady Killer"),
    ("COChalBachelor", "1361B4", "Confirmed Bachelor"),
    ("COChalCherchez", "1361B3", "Cherchez La Femme"),
]
CHECK_XP = 25


def skillcheck_gek():
    return f"""; JIP dialog-topic event, filtered to CoreOut.esp's list of passed skill checks (the pass response of every
; "skill >= N" check, Skill checks package): {CHECK_XP} XP, once per response per save. A Speech check also counts toward
; the speech-check perks, by your sex and the speaker's (GetSelf). Only your sex's two challenges are open, and the
; engine counts nothing on a locked one, so both are simply incremented.
ref rInfo
ref rSpeaker
ref rChal
ref rList

Begin Function {{rInfo}}
    if eval (AuxVarGetFlt "COChk" 0 rInfo) == 1
        return
    endif
    AuxVarSetFlt "COChk" 1 0 rInfo
    RewardXP {CHECK_XP}
    let rList := {esp_form("COSpeechCheckInfos")}
    if eval (ListGetFormIndex rList rInfo) < 0
        return
    endif
    let rSpeaker := GetSelf
    if eval (IsFormValid rSpeaker) == 0
        return
    endif
    if rSpeaker.GetIsSex Female
        let rChal := {esp_form("COChalLadyKiller")}
        IncrementScriptedChallenge rChal
        let rChal := {esp_form("COChalCherchez")}
        IncrementScriptedChallenge rChal
    else
        let rChal := {esp_form("COChalBlackWidow")}
        IncrementScriptedChallenge rChal
        let rChal := {esp_form("COChalBachelor")}
        IncrementScriptedChallenge rChal
    endif
End
"""


# ---- The faction stores (docs/mods/bear-store.md): Major Knight (NCR) and Dale Barton (Legion) ----
STORE_SIDES = (  # (side, base NPC, access global, stock box ref, stock UDF, item list)
    ("Bear", "13D6A4", "COBearOK", "COBearStockRef", "BearStock.gek", "bear-store.tsv"),
    ("Bull", "11FBC3", "COBullOK", "COBullStockRef", "BullStock.gek", "legion-store.tsv"),
)
STORE_DISCOUNT, STORE_DAYS, STORE_THROWN = 75, 7, 10   # % off with the perk; restock; grenades/mines per restock


def store_gek():
    out = ["""; Faction stores (bear-store.md): JIP dialog-topic event, filtered to the Speech 100 passes and the store lines of
; Major Knight and Dale Barton. A pass opens the store at full price (access 1; the faction perk makes it 2, Ranks.gek).
; The side's stock box becomes his merchant container, restocked every %d days, and the trade opens: %d%% off with the
; perk, full price otherwise. No haggling here (Haggle.gek skips both).
ref rInfo
ref rV
ref rB
ref rBox
ref rOld
int iLvl
int iSide

Begin Function {rInfo}
    let rV := GetSelf
    if eval (IsFormValid rV) == 0
        return
    endif
    let rB := rV.GetBaseObject""" % (STORE_DAYS, STORE_DISCOUNT)]
    for n, (side, npc, ok, box, udf, _) in enumerate(STORE_SIDES):
        out.append(f"""    {"if" if n == 0 else "elseif"} eval rB == (GetFormFromMod "FalloutNV.esm" "{npc}")
        if {ok} == 0
            let {ok} := 1
        endif
        let iLvl := {ok}
        let rBox := {esp_form(box)}
        let iSide := {n}""")
    out.append(f"""    else
        return
    endif
    if eval GameDaysPassed >= (AuxVarGetFlt "COStoreDay" 0 rBox)
        AuxVarSetFlt "COStoreDay" (GameDaysPassed + {STORE_DAYS}) 0 rBox
        rBox.RemoveAllItems""")
    for n, (side, npc, ok, box, udf, _) in enumerate(STORE_SIDES):
        out.append(f"""        {"if" if n == 0 else "elseif"} iSide == {n}
            Call (CompileScript "CoreOut\\{udf}") rBox""")
    out.append(f"""        endif
    endif
    let rOld := rV.GetMerchantContainer         ; Dale's own (his everyday trade): StoreClose.gek gives it back
    if eval (IsFormValid rOld) && rOld != rBox
        AuxVarSetRef "COOwnStock" rOld 0 rV
    endif
    player.AuxVarSetRef "*COStoreV" rV
    rV.SetMerchantContainer rBox
    if iLvl >= 2
        rV.ShowBarterMenu {STORE_DISCOUNT}
    else
        rV.ShowBarterMenu 0
    endif
End
""")
    return "\n".join(out)


def stock_gek(tsv):
    """One of each item on the store's list (docs/mods/*-store.tsv); grenades and mines {STORE_THROWN} each."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "mods", tsv)
    items = []
    for line in open(path):
        f = line.rstrip("\n").split("\t")
        if len(f) >= 6 and not line.startswith(("#", "section")):
            v = int(f[5] or 0)
            count = (100 if v <= 2 else 50 if v <= 6 else 10) if f[0] == "ammo" else 0      # 0: by weapon type
            items.append((f[1] + ".esm", f[2], f[4], count))
    out = [f"""; The weekly stock of a faction store, from docs/mods/{tsv} ({len(items)} items): one of each, grenades and mines
; {STORE_THROWN}, ammo for the guns it sells (100 cheap rounds, 50 mid-price, 10 heavy). Items from a DLC that isn't
; loaded are skipped.
ref rBox
ref rI
int iN

Begin Function {{rBox}}"""]
    for mod, fid, name, count in items:
        if count:
            out.append(f"""    let rI := GetFormFromMod "{mod}" "{fid}"      ; {name}
    if eval (IsFormValid rI)
        rBox.AddItem rI {count} 1
    endif""")
            continue
        out.append(f"""    let rI := GetFormFromMod "{mod}" "{fid}"      ; {name}
    if eval (IsFormValid rI)
        let iN := 1
        if eval (GetType rI) == 40                   ; a weapon (armor has no weapon type)
            if eval (GetWeaponType rI) >= 10
                let iN := {STORE_THROWN}
            endif
        endif
        rBox.AddItem rI iN 1
    endif""")
    out.append("End\n")
    return "\n".join(out)


def store_close_gek():
    return """; Trade screen closed (faction stores): a vendor whose trade was the store gets his own stock back (Dale
; Barton keeps his everyday trade; Major Knight has none, so nothing to give back).
int iMenuID
ref rV
ref rOld

Begin Function {iMenuID}
    let rV := player.AuxVarGetRef "*COStoreV"
    if eval (IsFormValid rV) == 0
        return
    endif
    player.AuxVarSetRef "*COStoreV" 0
    let rOld := AuxVarGetRef "COOwnStock" 0 rV
    if eval (IsFormValid rOld)
        rV.SetMerchantContainer rOld
    endif
End
"""


def repair_open_gek():
    conds = " || ".join(f'(rB == (GetFormFromMod "FalloutNV.esm" "{npc}") && {ok} == 2)'
                        for _, npc, ok, *_ in STORE_SIDES)
    return f"""; Repair menu opened (faction stores): with the faction perk, Major Knight's and Dale Barton's repairs are free. The
; menu still charges (always at least a cap), so the caps you hold now are remembered and RepairClose.gek gives back
; what the repairs took.
int iMenuID
ref rV
ref rB

Begin Function {{iMenuID}}
    player.AuxVarSetFlt "*CORepCaps" -1
    let rV := GetMenuTargetRef 1058
    if eval (IsFormValid rV) == 0
        return
    endif
    let rB := rV.GetBaseObject
    if eval {conds}
        player.AuxVarSetRef "*CORepV" rV
        player.AuxVarSetFlt "*CORepCaps" (player.GetItemCount (GetFormFromMod "FalloutNV.esm" "00000F"))
    endif
End
"""


def repair_close_gek():
    return """; Repair menu closed (faction stores): give back what free repairs cost (RepairOpen.gek), from the vendor's caps.
int iMenuID
ref rV
ref rCaps
int iPaid
float fHad

Begin Function {iMenuID}
    let fHad := player.AuxVarGetFlt "*CORepCaps"
    if fHad < 0
        return
    endif
    player.AuxVarSetFlt "*CORepCaps" -1
    let rCaps := GetFormFromMod "FalloutNV.esm" "00000F"
    let iPaid := fHad - (player.GetItemCount rCaps)
    if iPaid > 0
        player.AddItem rCaps iPaid 1
        let rV := player.AuxVarGetRef "*CORepV"
        if eval (IsFormValid rV)
            rV.RemoveItem rCaps iPaid
        endif
        MessageEx "Repairs on the house: %.0f caps back." iPaid
    endif
End
"""


HAGGLE_TEXT = ("Ask for a better price?%rHaggling is a Barter check. A good roll takes 3-5%% off this vendor's prices "
               "for today, a bad one adds 5-10%%. Once a day per vendor.|Haggle|Just trade")


def haggle_gek():
    return f"""; Trade screen opened (Economy package): once a day per vendor, offer a haggle (HagglePick.gek). After that, today's
; price change is applied by reopening the trade with ShowBarterMenu's discount (HaggleOpen.gek): the one price
; hook both the original game and NVForever honour. Our own reopen is let through (*COReopen).
int iMenuID
ref rV
ref rB
int iDay

Begin Function {{iMenuID}}
    if eval (player.AuxVarGetFlt "*COReopen") == 1
        player.AuxVarSetFlt "*COReopen" 0
        return
    endif
    let rV := GetMenuTargetRef 1053
    if eval (IsFormValid rV) == 0
        return
    endif
    let rB := rV.GetBaseObject
    if eval rB == (GetFormFromMod "FalloutNV.esm" "13D6A4") || rB == (GetFormFromMod "FalloutNV.esm" "11FBC3")
        return                                  ; the faction stores: no haggling (user, 2026-12-11)
    endif
    let iDay := GameDaysPassed + 1
    player.AuxVarSetRef "*COHaggleV" rV
    if eval (AuxVarGetFlt "COHaggleDay" 0 rV) != iDay
        CloseActiveMenu 1053
        MessageBoxExAlt (CompileScript "CoreOut\\HagglePick.gek") "{HAGGLE_TEXT}"
        return
    endif
    if eval (AuxVarGetFlt "COHagglePct" 0 rV) != 0
        CloseActiveMenu 1053
        CallAfterFrames 2 (CompileScript "CoreOut\\HaggleOpen.gek")
    endif
End
"""


def hagglepick_gek():
    return f"""; The haggle box (Economy package): 0 haggle, 1 just trade. Either uses up today's try with this vendor. The roll
; (perk-rework.md, Haggle; s = Barter / 100): critical success 33.3%*s (-5%), success 15% + 18.3%*s (-3%),
; critical fail 40% - 23.3%*s (+10%), fail the rest (+5%). Scoundrel's ranks and Barter Town move 5 points each from
; critical fail to success. A passed haggle is a skill check (25 XP); every haggle counts toward the chain.
int iButton
int iDay
int iPct
ref rV
ref rPerk
ref rChal
float fS
float fBonus
float fCS
float fSu
float fCF
float fR

Begin Function {{iButton}}
    let rV := player.AuxVarGetRef "*COHaggleV"
    if eval (IsFormValid rV) == 0
        return
    endif
    let iDay := GameDaysPassed + 1
    AuxVarSetFlt "COHaggleDay" iDay 0 rV
    AuxVarSetFlt "COHagglePct" 0 0 rV
    if iButton == 0
        let fS := (player.GetAV Barter) / 100
        if fS > 1
            let fS := 1
        endif
        let rPerk := GetFormFromMod "Fallout3.esm" "044CA6"
        let fBonus := 0.05 * (player.GetPerkRank rPerk)
        let rPerk := GetFormFromMod "TaleOfTwoWastelands.esm" "007B62"
        if eval (player.HasPerk rPerk)
            let fBonus += 0.05
        endif
        let fCS := 0.333 * fS
        let fSu := 0.15 + (0.183 * fS) + fBonus
        let fCF := 0.40 - (0.233 * fS) - fBonus
        if fCF < 0
            let fCF := 0
        endif
        let fR := (GetRandomPercent) / 100
        if fR < fCS
            let iPct := -5
            MessageEx "Critical success: 5%% off today."
        elseif fR < (fCS + fSu)
            let iPct := -3
            MessageEx "The vendor gives a little: 3%% off today."
        elseif fR < (1 - fCF)
            let iPct := 5
            MessageEx "That didn't land: prices are 5%% higher today."
        else
            let iPct := 10
            MessageEx "You insulted them: prices are 10%% higher today."
        endif
        AuxVarSetFlt "COHagglePct" iPct 0 rV
        if iPct < 0
            RewardXP 25
        endif
        let rChal := {esp_form("COChalHaggle1")}
        IncrementScriptedChallenge rChal
        let rChal := {esp_form("COChalHaggle2")}
        IncrementScriptedChallenge rChal
        let rChal := {esp_form("COChalHaggle3")}
        IncrementScriptedChallenge rChal
        let rChal := {esp_form("COChalHaggle4")}
        IncrementScriptedChallenge rChal
    endif
    Call (CompileScript "CoreOut\\HaggleOpen.gek")
End
"""


UDF["HaggleOpen.gek"] = """; Open the trade with this vendor again at today's haggle result (Economy package): ShowBarterMenu's discount
; lowers what they sell at and raises what they pay, so a markup is a negative discount.
ref rV
int iDisc

Begin Function {}
    let rV := player.AuxVarGetRef "*COHaggleV"
    if eval (IsFormValid rV) == 0
        return
    endif
    let iDisc := 0 - (AuxVarGetFlt "COHagglePct" 0 rV)
    player.AuxVarSetFlt "*COReopen" 1
    rV.ShowBarterMenu iDisc
End
"""


UDF["CheckOpen.gek"] = """; Lockpicking or hacking opened (Skill checks package): remember the lock or terminal for CheckClose.gek.
int iMenuID
ref rT

Begin Function {iMenuID}
    let rT := GetMenuTargetRef iMenuID
    if eval (IsFormValid rT)
        player.AuxVarSetRef "*COChkT" rT
    endif
End
"""

UDF["CheckClose.gek"] = """; Lockpicking or hacking closed (Skill checks package): the lock or terminal is open now, so the check passed:
; 25 XP, once per lock per save (on top of the game's own XP).
int iMenuID
ref rT

Begin Function {iMenuID}
    let rT := player.AuxVarGetRef "*COChkT"
    player.AuxVarErase "*COChkT"
    if eval (IsFormValid rT) == 0
        return
    endif
    if eval (rT.GetLocked) || (AuxVarGetFlt "COChk" 0 rT) == 1
        return
    endif
    AuxVarSetFlt "COChk" 1 0 rT
    RewardXP 25
End
"""


UDF["SneakCrit.gek"] = """; JIP critical-hit event, the player's hits only (gr_coreout.txt): a sneak attack critical (the player sneaking and the
; target not aware of them) counts toward Critical Path V once that step is open (the engine counts nothing on a
; locked challenge). GetSelf is the target.
ref rSource
ref rWeapon
ref rTarget
ref rChal

Begin Function {rSource, rWeapon}
    if eval (player.IsSneaking) == 0
        return
    endif
    let rTarget := GetSelf
    if eval (rTarget.GetDetected PlayerREF)
        return
    endif
    let rChal := {sneak}
    IncrementScriptedChallenge rChal
End
""".replace("{sneak}", esp_form("COChalSneakCrit"))


UDF["ReadUse.gek"] = """; JIP: a skill magazine was used (1.13). Too dim to read it (Intelligence 4 or lower): it's handed back.
ref rItem

Begin Function {rItem}
    if eval (player.GetAV Intelligence) <= 4
        player.AddItem rItem 1 1
        MessageEx "The words swim on the page. You can't make sense of it."
    endif
End
"""

# 1.13: sex differences. Women: Agility +1, Strength base capped at 8, a little faster (Pace +3).
# Men: Strength +1, Melee and Unarmed damage +2, Agility base capped at 8, a little slower (Pace -3).
# Carry weight: women 80, men 110 at Strength 3 (Strength section, 2026-11-30).
UDF["Sex.gek"] = """; Sex differences (1.13). Bonuses are tracked (aux GOSx: 0 none, 1 female set, 2 male set) so they never stack;
; the caps trim the base value. MCM key nosex = 1 switches it all off (and removes the bonuses).
int iWant
int iHave
float fBase

Begin Function {}
    if eval (IsFormValid (player.GetParentCell)) == 0
        return
    endif
    let iWant := 2
    if eval (player.GetIsSex Female)
        let iWant := 1
    endif
    if eval (AuxStringMapGetFlt "CoreOut" "nosex") == 1
        let iWant := 0
    endif
    let iHave := player.AuxVarGetFlt "GOSx"
    if iHave != iWant
        if iHave == 1
            player.ModAV Agility -1
        elseif iHave == 2
            player.ModAV Strength -1
            player.ModAV MeleeDamage -2
            player.ModAV UnarmedDamage -2
        endif
        if iWant == 1
            player.ModAV Agility 1
        elseif iWant == 2
            player.ModAV Strength 1
            player.ModAV MeleeDamage 2
            player.ModAV UnarmedDamage 2
        endif
        player.AuxVarSetFlt "GOSx" iWant
    endif
    if iWant == 1
        let fBase := player.GetBaseAV Strength
        if fBase > 8
            player.ModBaseAV Strength (8 - fBase)
            MessageEx "Your Strength can't go past 8."
        endif
    elseif iWant == 2
        let fBase := player.GetBaseAV Agility
        if fBase > 8
            player.ModBaseAV Agility (8 - fBase)
            MessageEx "Your Agility can't go past 8."
        endif
    endif
    ; Carry weight (Strength section, user 2026-11-30): start at 80 for women, 110 for men at Strength 3, still
    ; +10 per Strength point. Vanilla is 150 + 10 x Strength: women -100 (3 -> 80), men -80 (3 + 1 -> 110).
    ; With the sex differences off, everyone gets -100. Tracked in aux COCw so it's applied once, and changes cleanly.
    let iHave := player.AuxVarGetFlt "COCw"
    let iWant := -100
    if eval (AuxStringMapGetFlt "CoreOut" "nosex") != 1
        if eval (player.GetIsSex Female) == 0
            let iWant := -80
        endif
    endif
    if iHave != iWant
        player.ModAV CarryWeight (iWant - iHave)
        player.AuxVarSetFlt "COCw" iWant
    endif
End
"""

UDF["RaceClose.gek"] = """; The face menu (1036: Doc Mitchell's mirror, a barber, a surgeon) closed: the sex may have changed, so the sex
; differences and the walking pace are applied again (2026-12-10: a new character is male until the mirror, so a
; woman kept the men's Strength +1 in the Vit-o-Matic until the next load).
int iMenuID

Begin Function {iMenuID}
    player.AuxVarSetFlt "COFaceDone" 1            ; the sex is chosen: Ranks.gek may open the speech challenges
    Call (CompileScript "CoreOut\\Sex.gek")
    Call (CompileScript "CoreOut\\Pace.gek")
    Call (CompileScript "CoreOut\\Glob.gek")
End
"""

UDF["SexSet.gek"] = """; MCM: sex differences switched (1.13). Apply now, and the walking pace with it.
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    Call (CompileScript "CoreOut\\Sex.gek")
    Call (CompileScript "CoreOut\\Pace.gek")
    Call (CompileScript "CoreOut\\Glob.gek")
End
"""


PRESETS = [("Core: the brutal baseline", 1), ("Grim: harsher still", 2)]
PROMPTS = [("FalloutNV.esm", "11F293"), ("TaleOfTwoWastelands.esm", "01C9F3")]   # Hardcore prompt activators
MEDS = [("0CB05C", "Doctor's Bag"), ("0CCEF2", "Super Stimpak")]
ACC_SKILLS = ["Guns", "EnergyWeapons", "BigGuns", "Explosives"]


def start_gek():
    out = ["; Every 60 frames: read the start-of-game choice, keep Hardcore on. Preset aux COPreset: 0 not set, 1 Core,",
           "; 2 Grim. COPauto = 1 when the preset was set automatically (an older save), so GrimOut may switch it to Grim.",
           "ref rAct", "ref rFn", "ref rQ", "int iSet", "", "Begin Function {}",
           "    if MenuMode",
           "        return",
           "    endif",
           '    if eval (player.AuxVarGetFlt "COPreset") == 0',
           "        ; NV start (user, 2026-12-09): ask before the name screen. The game asks at Doc Mitchell's door by",
           "        ; activating this object (VCG01CasualHardcoreMessageREF); we activate it as soon as you wake up in",
           "        ; the same room, once per save (aux COAsk). Its own script reads the answer and sets bModeSet.",
           '        let rAct := GetFormFromMod "FalloutNV.esm" "11F293"',
           '        if eval (IsFormValid rAct) && (player.GetLevel) == 1 && (player.AuxVarGetFlt "COAsk") == 0',
           '            if eval (GetRefVariable "bModeSet" rAct) == 0 && (rAct.GetInSameCell player)',
           '                player.AuxVarSetFlt "COAsk" 1',
           "                rAct.Activate player 1",
           "                return",
           "            endif",
           "        endif",
           "        ; TTW start (user, 2026-12-09): ask before the \"You're SPECIAL!\" book, so Grim's 3s are there when it",
           "        ; opens. Baby Steps (Fallout3.esm 014E83) runs the book; the object is the one TTW's Vault 101 exit uses.",
           '        let rQ := GetFormFromMod "Fallout3.esm" "014E83"',
           '        let rAct := GetFormFromMod "TaleOfTwoWastelands.esm" "01C9F3"',
           '        if eval (IsFormValid rQ) && (IsFormValid rAct) && (player.AuxVarGetFlt "COAsk") == 0',
           '            if eval (GetQuestRunning rQ) && (GetStageDone rQ 50) == 0 && (GetRefVariable "bModeSet" rAct) == 0',
           '                player.AuxVarSetFlt "COAsk" 1',
           "                rAct.Activate player 1",
           "                return",
           "            endif",
           "        endif",
           "        let iSet := 0"]
    for mod, fid in PROMPTS:
        out += [f'        let rAct := GetFormFromMod "{mod}" "{fid}"',
                "        if eval (IsFormValid rAct)",
                '            if eval (GetRefVariable "bModeSet" rAct) == 1',
                "                let iSet := 1",
                "            endif",
                "        endif"]
    out += ["        if iSet",
            "            if eval (IsHardcore)",
            '                player.AuxVarSetFlt "COPreset" 2',
            '                MessageEx "CoreOut: Grim. Hardcore is always on."',
            "            else",
            '                player.AuxVarSetFlt "COPreset" 1',
            '                MessageEx "CoreOut: Core. Hardcore is always on."',
            "            endif",
            '            player.AuxVarSetFlt "COPauto" 0',
            "            ; answered early: switch the game's prompt object off so Doc's door doesn't ask again",
            '            let rAct := GetFormFromMod "FalloutNV.esm" "11F293"',
            "            if eval (IsFormValid rAct)",
            "                rAct.Disable",
            "            endif",
            '            Call (CompileScript "CoreOut\\Preset.gek")',
            "        else",
            "            ; no answer yet: an older save (level 2+) or a quick start that skipped the prompt (a game day in;",
            "            ; character creation at Doc Mitchell's takes far less)",
            '            if eval (PlayerREF.AuxVarGetFlt "*COSeen") == 0',
            '                PlayerREF.AuxVarSetFlt "*COSeen" GameDaysPassed',
            "            endif",
            '            if eval (player.GetLevel) > 1 || (GameDaysPassed - (PlayerREF.AuxVarGetFlt "*COSeen")) > 1',
            '                player.AuxVarSetFlt "COPreset" 1',
            '                player.AuxVarSetFlt "COPauto" 1',
            '                Call (CompileScript "CoreOut\\Preset.gek")',
            "            endif",
            "        endif",
            "        return",
            "    endif",
            '    if eval (player.AuxVarGetFlt "COSp3") == 0',
            '        Call (CompileScript "CoreOut\\Special3.gek")',
            "    endif",
            '    if eval (player.AuxVarGetFlt "COTag4") == 0',
            '        Call (CompileScript "CoreOut\\Tags4.gek")',
            "    endif",
            "    if eval (IsHardcore) == 0",
            "        SetHardcore 1",
            "        ; TTW's own Hardcore setup, which its prompt runs only on Yes (TTWHardcoreFunctionScript)",
            '        let rFn := GetFormFromMod "TaleOfTwoWastelands.esm" "009266"',
            "        if eval (IsFormValid rFn)",
            "            Call rFn",
            "        endif",
            '        MessageEx "CoreOut: Hardcore mode is always on."',
            "    endif",
            "End", ""]
    return "\n".join(out)


UDF["Special3.gek"] = """; Grim: every S.P.E.C.I.A.L. starts at 3 (special-sections.md part 0; Grim only; user, 2026-12-09). Runs once
; per save (aux COSp3), right after the start prompt is answered, which is before the S.P.E.C.I.A.L. menu: CoreOut asks
; as you wake up at Doc Mitchell's, or before the "You're SPECIAL!" book on TTW's Vault 101 start. Every stat drops
; by 2 (5 -> 3), and CoreOut.esp gives the menu Grim's budget, 26 instead of 40, so you see the 3s and spend the same
; 5 free points. No message: you see it in the menu. If the menu is already behind you (a quick start, an older
; save, a preset picked later in the MCM), nothing changes: lowering stats you have already spent is what used to
; ruin a build.
int iStat
int iAhead
ref rQuest

Begin Function {}
    if eval (player.AuxVarGetFlt "COPreset") == 0
        return
    endif
    player.AuxVarSetFlt "COSp3" 1
    if eval (player.AuxVarGetFlt "COPreset") != 2
        return
    endif
    let iAhead := 0
    ; NV start: the Vit-o-Matic sets VCG01 stage 65; TTW's copy skips it after the Fallout 3 start (CG04 done)
    let rQuest := GetFormFromMod "FalloutNV.esm" "104C1C"
    if eval (IsFormValid rQuest)
        if eval (GetQuestRunning rQuest) && (GetStageDone rQuest 65) == 0
            let iAhead := 1
        endif
    endif
    let rQuest := GetFormFromMod "Fallout3.esm" "014E86"
    if eval (IsFormValid rQuest)
        if eval (GetQuestCompleted rQuest)
            let iAhead := 0
        endif
    endif
    ; TTW start: the book sets Baby Steps stage 50
    let rQuest := GetFormFromMod "Fallout3.esm" "014E83"
    if eval (IsFormValid rQuest)
        if eval (GetQuestRunning rQuest) && (GetStageDone rQuest 50) == 0
            let iAhead := 1
        endif
    endif
    if iAhead == 0 || (player.GetLevel) > 1
        return
    endif
    let iStat := (player.GetBaseAV Strength) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Strength iStat
    let iStat := (player.GetBaseAV Perception) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Perception iStat
    let iStat := (player.GetBaseAV Endurance) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Endurance iStat
    let iStat := (player.GetBaseAV Charisma) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Charisma iStat
    let iStat := (player.GetBaseAV Intelligence) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Intelligence iStat
    let iStat := (player.GetBaseAV Agility) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Agility iStat
    let iStat := (player.GetBaseAV Luck) - 2
    if iStat < 1
        let iStat := 1
    endif
    player.SetAV Luck iStat
End
"""

UDF["Tags4.gek"] = """; 4 tag skills instead of 3; the Tag! perk is gone (perk-rework.md; user, 2026-12-09). CoreOut.esp already asks
; for 4 in Doc Mitchell's tag menu and at TTW's Vault 101 exit. Any other way in (the G.O.A.T.'s results, a quick
; start, a save from before) gets the missing picks here, once per save (aux COTag4), once the tag step is behind
; you: Doc Mitchell's tag menu opened (VCG01 stage 90), TTW's Escape! started, or past level 1.
int iN
ref rQuest

Begin Function {}
    let iN := 0
    if eval (player.GetLevel) > 1
        let iN := 1
    endif
    let rQuest := GetFormFromMod "FalloutNV.esm" "104C1C"
    if eval (IsFormValid rQuest)
        if eval (GetStageDone rQuest 90)
            let iN := 1
        endif
    endif
    let rQuest := GetFormFromMod "Fallout3.esm" "014E86"
    if eval (IsFormValid rQuest)
        if eval (GetQuestRunning rQuest) || (GetQuestCompleted rQuest)
            let iN := 1
        endif
    endif
    if iN == 0
        return
    endif
    let iN := (IsPlayerTagSkill Barter) + (IsPlayerTagSkill EnergyWeapons) + (IsPlayerTagSkill Explosives)
    let iN += (IsPlayerTagSkill Guns) + (IsPlayerTagSkill Lockpick) + (IsPlayerTagSkill Medicine)
    let iN += (IsPlayerTagSkill MeleeWeapons) + (IsPlayerTagSkill Repair) + (IsPlayerTagSkill Science)
    let iN += (IsPlayerTagSkill Sneak) + (IsPlayerTagSkill Speech) + (IsPlayerTagSkill Survival)
    let iN += (IsPlayerTagSkill Unarmed)
    if iN == 0
        return                            ; tags not picked yet
    endif
    player.AuxVarSetFlt "COTag4" 1
    if iN == 3
        AddTagSkills 1
    elseif iN == 2
        AddTagSkills 2
    elseif iN == 1
        AddTagSkills 3
    endif
End
"""


UDF["Preset.gek"] = """; Apply the preset (1.0): lethality and weapon requirements follow it. Core: 2x, Strength locks. Grim: 3x,
; Strength and skill lock. The MCM can still change each one afterwards.
int iP

Begin Function {}
    let iP := player.AuxVarGetFlt "COPreset"
    if iP == 2
        player.AuxVarSetFlt "GOLeth" 1
        player.AuxVarSetFlt "GOWReq" 1
    elseif iP == 1
        player.AuxVarSetFlt "GOLeth" 0
        player.AuxVarSetFlt "GOWReq" 0
    endif
    Call (CompileScript "CoreOut\\\\Apply.gek")
    Call (CompileScript "CoreOut\\\\Acc.gek")
    Call (CompileScript "CoreOut\\\\Meds.gek")
    Call (CompileScript "CoreOut\\\\Glob.gek")
End
"""

MELEE_RANGE = 150   # game units: "close enough to swing a bat at you" (same as make_coreout_esp.py)
UDF["Senses.gek"] = f"""; Stealth rework (Agility section, user 2026-11-29/30; docs/mods/special-sections.md "Detection research").
; Every 30 frames, over the actors in the player's cell and the cells around it:
; - creatures get COSensesAbility (CoreOut.esp; its conditions skip companions): Perception 10 and Night Eye, so
;   they spot you far more easily than humans do. Ghoul NPCs have it from their race. Marked per session on the
;   creature (aux *COSen) instead of HasSpell, which NVForever doesn't have yet.
; - anyone alive, awake, conscious, standing and not a companion within {MELEE_RANGE} units is close enough to swing
;   a bat at you. While anyone is, sneaking doesn't help: Sneak -100 (applied amount in aux COSnk) and the level
;   parts of the formula off (iSneakLevelBonus, iSneakStartBonus 0; the session's own values in *COSlv / *COSst,
;   +1 so 0 = not read yet). The ability puts the close actor's Perception at 10, so it detects you at once.
; In its own file: without CoreOut.esp only this one fails to compile.
ref rRef
int iNear
int iWant
int iHave

Begin Function {{}}
    if MenuMode
        return
    endif
    let iNear := 0
    let rRef := GetFirstRef 200 1
    while (IsFormValid rRef)
        if eval (rRef.GetDead) == 0 && (rRef.GetIsReference player) == 0
            if eval (rRef.GetIsCreature) && (rRef.AuxVarGetFlt "*COSen") == 0
                rRef.AddSpell COSensesAbility                  ; a second AddSpell after a reload changes nothing
                rRef.AuxVarSetFlt "*COSen" 1
            endif
            if iNear == 0
                if eval (rRef.GetPlayerTeammate) == 0 && (rRef.GetSleeping) == 0 && (rRef.GetUnconscious) == 0
                    if eval (rRef.GetKnockedState) == 0 && (rRef.GetDistance player) <= {MELEE_RANGE}
                        let iNear := 1
                    endif
                endif
            endif
        endif
        let rRef := GetNextRef
    loop
    let iWant := 0
    if iNear
        let iWant := -100
    endif
    let iHave := player.AuxVarGetFlt "COSnk"
    if iHave != iWant
        player.ModAV Sneak (iWant - iHave)
        player.AuxVarSetFlt "COSnk" iWant
    endif
    if eval (player.AuxVarGetFlt "*COSlv") == 0
        player.AuxVarSetFlt "*COSlv" ((GetNumericGameSetting "iSneakLevelBonus") + 1)
        player.AuxVarSetFlt "*COSst" ((GetNumericGameSetting "iSneakStartBonus") + 1)
    endif
    if iNear
        SetNumericGameSetting "iSneakLevelBonus" 0
        SetNumericGameSetting "iSneakStartBonus" 0
    else
        SetNumericGameSetting "iSneakLevelBonus" ((player.AuxVarGetFlt "*COSlv") - 1)
        SetNumericGameSetting "iSneakStartBonus" ((player.AuxVarGetFlt "*COSst") - 1)
    endif
End
"""

UDF["Team.gek"] = """; Every 300 frames: companions are always essential (1.0). Out of Hardcore the game treats every teammate as
; essential; in Hardcore only actors flagged essential themselves (Actor::GetEssential, 0x87F3D0). So each
; teammate's base gets the flag. SetEssential is kept in the save, so they stay essential after being dismissed.
array_var aTeam
array_var aEl
ref rRef
ref rBase

Begin Function {}
    if MenuMode
        return
    endif
    let aTeam := GetTeammates
    if eval (Ar_Size aTeam) < 1     ; no companions: GetTeammates gives no array (foreach would error each pass)
        return
    endif
    foreach aEl <- aTeam
        let rRef := *aEl
        if eval (IsFormValid rRef)
            let rBase := rRef.GetBaseObject
            SetEssential rBase 1
        endif
    loop
End
"""

UDF["Glob.gek"] = """; Keep CoreOut.esp's globals in step with this save (1.0): the NPC abilities follow them. In its own file:
; without CoreOut.esp only this one fails to compile.
ref rPerk

Begin Function {}
    let COPreset := player.AuxVarGetFlt "COPreset"
    let CONoSex := AuxStringMapGetFlt "CoreOut" "nosex"
    let COSick := player.AuxVarGetFlt "COSick"
    let rPerk := GetFormFromMod "FalloutNV.esm" "15EADA"        ; Free Radical: RadAway's per-rank effects read this
    let COFreeRadRank := player.GetPerkRank rPerk
    let rPerk := GetFormFromMod "FalloutNV.esm" "167E26"        ; Camel of the Wastes: the drinks' per-rank effects
    let COCamelRank := player.GetPerkRank rPerk
    let COMailRumor := 0                                        ; easter egg: Johnson Nash's rumor line (Mail.gek)
    if eval (player.AuxVarGetFlt "COMail") == 1
        let COMailRumor := 1
    endif
End
"""

UDF["PresetSet.gek"] = """; MCM: preset picked (0 Core, 1 Grim). Keep it with the save, apply it now.
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    player.AuxVarSetFlt "COPreset" ((AuxStringMapGetFlt "CoreOut" "preset") + 1)
    player.AuxVarSetFlt "COPauto" 0
    Call (CompileScript "CoreOut\\\\Preset.gek")
End
"""


def acc_gek():
    out = ["; Grim: Perception is accuracy (1.0). Weapon skills -3 per Perception point below 5, +2 per point above 5.",
           "; Tracked in aux GOAcc (the amount applied), so it never stacks and follows the current Perception.",
           "float fWant", "float fHave", "float fD", "int iPer", "", "Begin Function {}",
           "    let fWant := 0",
           '    if eval (player.AuxVarGetFlt "COPreset") == 2',
           "        let iPer := player.GetAV Perception",
           "        if iPer < 5",
           "            let fWant := (iPer - 5) * 3",
           "        else",
           "            let fWant := (iPer - 5) * 2",
           "        endif",
           "    endif",
           '    let fHave := player.AuxVarGetFlt "GOAcc"',
           "    if fWant == fHave",
           "        return",
           "    endif",
           "    let fD := fWant - fHave"]
    out += [f"    player.ModAV {sk} fD" for sk in ACC_SKILLS]
    out += ['    player.AuxVarSetFlt "GOAcc" fWant', "End", ""]
    return "\n".join(out)


def meds_gek():
    out = ["; Grim: Doctor's Bag and Super Stimpak need Medicine 50 (1.0). Below that their effects are set to nothing",
           "; (originals per session in *GOMe aux), and MedUse.gek hands the item back with a message.",
           "int iBlock", "int iN", "ref rMed", "", "Begin Function {}",
           "    let iBlock := 0",
           '    if eval (player.AuxVarGetFlt "COPreset") == 2 && (player.GetAV Medicine) < 50',
           "        let iBlock := 1",
           "    endif",
           '    if eval iBlock == (PlayerREF.AuxVarGetFlt "*GOMedB") - 1',
           "        return",
           "    endif",
           '    PlayerREF.AuxVarSetFlt "*GOMedB" (iBlock + 1)']
    for k, (fid, name) in enumerate(MEDS):
        out += [f"    ; {name}", f'    let rMed := GetFormFromMod "FalloutNV.esm" "{fid}"',
                "    if eval (IsFormValid rMed)",
                "        let iN := GetNumEffects rMed"]
        for e in range(4):
            a = f'"*GOMe{k}{e}"'
            out += [f"        if iN > {e}",
                    f"            if eval (PlayerREF.AuxVarGetFlt {a}) == 0",
                    f"                PlayerREF.AuxVarSetFlt {a} ((GetNthEffectTraitNumeric rMed {e} 0) + 0.001)",
                    "            endif",
                    "            if iBlock",
                    f"                SetNthEffectTraitNumeric rMed {e} 0 0",
                    "            else",
                    f"                SetNthEffectTraitNumeric rMed {e} 0 (Floor (PlayerREF.AuxVarGetFlt {a}))",
                    "            endif",
                    "        endif"]
        out += ["    endif"]
    out += ["End", ""]
    return "\n".join(out)


UDF["MedUse.gek"] = """; JIP: a Doctor's Bag or Super Stimpak was used (1.0). In Grim with Medicine below 50 it did nothing (see Meds.gek):
; hand it back.
ref rItem

Begin Function {rItem}
    if eval (player.AuxVarGetFlt "COPreset") == 2 && (player.GetAV Medicine) < 50
        player.AddItem rItem 1 1
        MessageEx "You don't know how to use this properly. (Medicine 50)"
    endif
End
"""

UDF["LockGate.gek"] = """; Lockpicking opened (1.0): Hard locks need Perception 6, Very Hard 8. You can't feel the tumblers.
int iMenuID
ref rT
int iLv
int iNeed

Begin Function {iMenuID}
    let rT := GetMenuTargetRef 1014
    if eval (IsFormValid rT) == 0
        return
    endif
    let iLv := rT.GetLockLevel
    let iNeed := 0
    if iLv >= 100
        let iNeed := 8
    elseif iLv >= 75
        let iNeed := 6
    endif
    if eval iNeed > 0 && (player.GetAV Perception) < iNeed
        CloseActiveMenu 1014
        MessageEx "You can't feel the tumblers on this lock. (Perception %g)" iNeed
    endif
End
"""

UDF["HackGate.gek"] = """; Grim: hacking opened (1.0): Hard terminals need Intelligence 6, Very Hard 8.
int iMenuID
ref rT
int iLv
int iNeed

Begin Function {iMenuID}
    if eval (player.AuxVarGetFlt "COPreset") != 2
        return
    endif
    let rT := GetMenuTargetRef 1055
    if eval (IsFormValid rT) == 0
        return
    endif
    ; JIP: the terminal's difficulty from its base form, 0 Very Easy .. 4 Very Hard
    let iLv := GetTerminalLock (rT.GetBaseObject)
    let iNeed := 0
    if iLv == 4
        let iNeed := 8
    elseif iLv == 3
        let iNeed := 6
    endif
    if eval iNeed > 0 && (player.GetAV Intelligence) < iNeed
        CloseActiveMenu 1055
        MessageEx "This system is beyond you. (Intelligence %g)" iNeed
    endif
End
"""

UDF["Perks.gek"] = """; One perk every 3 levels (user, 2026-11-28; Stewie Tweaks iPerksPerLevel = 1). Level cap 100 (TTW's GMST says
; 60, vanilla 30-50; nothing else sets it). The rest of the perks come from challenges, which grant them outright.
; No TTW names in here: without TTW this file must still compile (TTW's own global is in TTWPerks.gek).
; Strength section (2026-11-30): two hidden CoreOut.esp perks, given once per save (AddPerk is saved):
; 000809 unarmed +0.2% per Strength point (yours), 00080A companion damage +1% per Charisma point, not Nerve's 5% (the companion list).
ref rP

Begin Function {}
    let rP := GetFormFromMod "CoreOut.esp" "000809"
    if eval (IsFormValid rP)
        if eval (player.HasPerk rP) == 0
            player.AddPerk rP
        endif
    endif
    let rP := GetFormFromMod "CoreOut.esp" "00080A"
    if eval (IsFormValid rP)
        if eval (player.HasPerk rP 1) == 0
            player.AddPerk rP 1
        endif
    endif
    let rP := {DAYTRIP}           ; Day Tripper's addiction x1.25 (only while you have Day Tripper; 2026-12-11)
    if eval (IsFormValid rP)
        if eval (player.HasPerk rP) == 0
            player.AddPerk rP
        endif
    endif
    let rP := GetFormFromMod "CoreOut.esp" "00080F"           ; heavy armor by Endurance (Endurance section)
    if eval (IsFormValid rP)
        if eval (player.HasPerk rP) == 0
            player.AddPerk rP
        endif
    endif
    SetNumericGameSetting iLevelsPerPerk 3
    SetNumericGameSetting iMaxCharacterLevel 100
    ; Luck stays 1-10, its effects are halved (user, 2026-11-29; formulas from fnv_decomp aiformulas.cpp):
    ; crit chance = Luck x fAVDCritLuckMult (1.0), skill bonus = ceil(Luck x fAVDSkillLuckBonusMult (0.5)).
    ; Casinos read Luck directly: their correction comes with the Luck section.
    SetNumericGameSetting fAVDCritLuckMult 0.5
    SetNumericGameSetting fAVDSkillLuckBonusMult 0.25
    ; Each S.P.E.C.I.A.L. point gives its skills 1 point, not 2 (user, 2026-11-30): skill = 2 + stat + Luck part.
    SetNumericGameSetting fAVDSkillPrimaryBonusMult 1
    ; Agility no longer speeds reloads and weapon swaps (user, 2026-11-30: "there's perks for those").
    ; Speed = 1 + (Agility - fAgilityReloadBase) x fAgilityReloadModifier, for both; perks still apply on top.
    SetNumericGameSetting fAgilityReloadModifier 0
End
""".replace("{DAYTRIP}", esp_form("CODayTripperAddiction"))

UDF["TTWPerks.gek"] = """; TTW only (called when TaleOfTwoWastelands.esm is loaded): TTW's Hardcore handler resets iLevelsPerPerk from
; its global TTWHardcoreLevelsPerPerk, so that has to say 3 as well.
Begin Function {}
    set TTWHardcoreLevelsPerPerk to 3
End
"""

# Death screen (user, 2026-12-05): no slow motion, no death camera, no seeing your body: the moment you die the
# screen is black, the HUD is gone and a prompt says so. BlackSexISFX (FalloutNV.esm 174410) is a vanilla image space
# modifier that is not animated: full black from its first frame, held until removed. EssentialDeathReload is the
# vanilla command behind "your companion died": one button that opens the load-last-save screen (fnv_decomp
# Cmd_EssentialDeathReload_Execute -> PlayerCharacter::ForceReload). The engine's own reload after death
# (fPlayerDeathReloadTime) stays as the fallback, pushed back so the prompt comes first.
DEATH_IMOD = '"FalloutNV.esm" "174410"'
DEATH_TEXT = "You have died. Reload your save."
DEATH_FALLBACK = 60        # seconds before the engine reloads by itself, if the prompt never shows

UDF["Death.gek"] = f"""; Every frame (game mode): the player just died (health 0 or dead), once until the next load (aux *CODead).
ref rI

Begin Function {{}}
    if eval (PlayerREF.AuxVarGetFlt "*CODead")
        return
    endif
    if eval (IsFormValid (PlayerREF.GetParentCell)) == 0
        return              ; main menu or loading
    endif
    if eval (PlayerREF.GetDead) == 0 && (PlayerREF.GetAV Health) > 0
        return
    endif
    PlayerREF.AuxVarSetFlt "*CODead" 1
    ; The "reload your save" prompt is off (2026-12-09): EssentialDeathReload won't precompile in a UDF, so the game's
    ; own death and reload stay. To come back with a prompt that compiles.
End
"""

# The death prompt (DeathAsk.gek, EssentialDeathReload) is gone until it has a way that compiles: it failed to precompile
# in every test, and Death.gek's call to it logged an error on each death (2026-12-09).

UDF["DeathReset.gek"] = f"""; Every load: after a death screen (aux *CODead, kept through loads in one game session), take the black and
; the hidden HUD back off.
ref rI

Begin Function {{}}
    if eval (PlayerREF.AuxVarGetFlt "*CODead") == 0
        return
    endif
    PlayerREF.AuxVarSetFlt "*CODead" 0
    let rI := GetFormFromMod {DEATH_IMOD}
    RemoveImageSpaceModifier rI
    SetUIFloat "HUDMainMenu/visible" 1
End
"""

UDF["FreeCam.gek"] = """; Numpad 0: free camera for screenshots, with the HUD hidden; again to come back. Shift+Numpad 0 also
; freezes the world (tfc 1). Player aux var *GOCam (not saved): 1 while the free camera is on.
; Stewie Tweaks' Better Flycam adds Z/C to roll, the reload key for a smooth camera, run/scroll for speed.
int iKey
Begin Function {iKey}
    if MenuMode
        return
    endif
    if eval (PlayerREF.AuxVarGetFlt "*GOCam") == 0
        if IsKeyPressed 42 || IsKeyPressed 54
            Console "tfc 1"
        else
            Console "tfc"
        endif
        Console "tm"
        PlayerREF.AuxVarSetFlt "*GOCam" 1
    else
        Console "tfc"
        Console "tm"
        PlayerREF.AuxVarSetFlt "*GOCam" 0
    endif
End
"""

def pace_lines(indent):
    out = []
    for i, (_, v) in enumerate(PACE):
        out.append(f"{indent}{'if' if i == 0 else 'elseif'} iP == {i}")
        out.append(f"{indent}    let fWant := {v}")
    out.append(f"{indent}endif")
    return "\n".join(out)


UDF["Pace.gek"] = f"""; The player's walking/running pace from this save's choice (player aux var GOPace; 0 = Trek).
; Only touches a base SpeedMult that is one of ours or vanilla, so a mod holding the player in place is left alone.
int iP
int iE
ref rL
float fWant
float fBase

Begin Function {{}}
    let iP := player.AuxVarGetFlt "GOPace"
    let fWant := 75
{pace_lines("    ")}
    ; 1.13: women a touch faster, men a touch slower (unless sex differences are off)
    if eval (AuxStringMapGetFlt "CoreOut" "nosex") != 1
        if eval (player.GetIsSex Female)
            let fWant := fWant + 3
        else
            let fWant := fWant - 3
        endif
    endif
    ; Agility section (user, 2026-11-30): move speed +/-0.5% per point of base Agility from 5
    let fWant := fWant + ((player.GetBaseAV Agility) - 5) * 0.5
    ; Endurance section: in heavy armor (CoreOut.esp list 000810), 2% slower per Endurance point below 6,
    ; 2% faster per point above 7 (user, 2026-11-30). Current Endurance, so Buffout and the like count.
    let rL := GetFormFromMod "CoreOut.esp" "000810"
    if eval (IsFormValid rL)
        if eval (player.GetEquipped rL)
            let iE := player.GetAV Endurance
            if iE < 6
                let fWant := fWant * (1 - 0.02 * (6 - iE))
            elseif iE > 7
                let fWant := fWant * (1 + 0.02 * (iE - 7))
            endif
        endif
    endif
    let fBase := player.GetBaseAV SpeedMult
    if fBase == fWant
        return
    endif
    ; ours if it's the value this script set last (aux COPcv), or a vanilla / pre-Agility CoreOut value
    if eval fBase == (player.AuxVarGetFlt "COPcv") || fBase == 100 || fBase == 85 || fBase == 75 || fBase == 103 || fBase == 97 || fBase == 88 || fBase == 82 || fBase == 78 || fBase == 72 || fBase == 80 || fBase == 83 || fBase == 77 || fBase == 70 || fBase == 67 || fBase == 73
        player.SetAV SpeedMult fWant
        player.AuxVarSetFlt "COPcv" fWant
        ; speed is only recalculated when the inventory changes
        player.AddItem Caps001 1 1
        player.RemoveItem Caps001 1 1
    endif
End
"""

UDF["PaceSet.gek"] = """; MCM: pace picked. Keep it with the save, apply it now.
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON
int iP

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    let iP := AuxStringMapGetFlt "CoreOut" "pace"
    player.AuxVarSetFlt "GOPace" iP
    Call (CompileScript "CoreOut\\Pace.gek")
End
"""

UDF["Leth.gek"] = """; MCM: lethality picked. Keep it with the save, apply it now.
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON
int iL

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    let iL := AuxStringMapGetFlt "CoreOut" "leth"
    player.AuxVarSetFlt "GOLeth" iL
    Call (CompileScript "CoreOut\\Apply.gek")
End
"""

# The HUD compass (fnv_decomp HUDMainMenu, hud_main_menu / hudtemplates.xml): HitPoints > compass_window holds three
# sibling rects, all named compass_icon_group, made in this order: 1 map (location) markers, 2 quest targets and the
# player's custom marker, 3 NPC/enemy ticks. The engine sets each icon's own visible/alpha every frame, but never the
# groups', so hiding a group sticks. JIP's "*:N" picks the Nth child, 0-based, and in game (2026-11-30, console)
# the order is not the creation order: *:0 depth 2 (NPC ticks), *:1 depth 4 (map), *:2 depth 3 (quest). So each
# group is told apart by the depth the engine gives it (map 4, quest 3, NPCs 2), not by its position.
COMPASS = "HUDMainMenu/HitPoints/compass_window/*"
COMPASS_MODES = ["Dial only (Perception 8: quest markers, 10: map markers)", "Markers (vanilla compass)"]


def compass_gek():
    out = ["; Every 60 frames: CoreOut's compass (user, 2026-11-30). Below Perception 8 the dial only; 8 shows quest",
           "; markers (and your own map marker, same group); 10 adds map (location) markers; NPC and enemy ticks never.",
           "; Perception as it is now (chems count). MCM \"Compass\" (aux COCmp: 0 this rule, 1 markers = vanilla, all",
           "; groups shown; Stewie Tweaks' own settings still apply). Locations still get discovered with markers hidden.",
           "int iPer", "int iMap", "int iQuest", "int iNPC", "int iD", "int iWant", "",
           "Begin Function {}",
           "    if MenuMode",
           "        return",
           "    endif",
           "    let iMap := 1",
           "    let iQuest := 1",
           "    let iNPC := 1",
           '    if eval (player.AuxVarGetFlt "COCmp") == 0',
           "        let iPer := player.GetAV Perception",
           "        let iNPC := 0",
           "        if iPer < 10",
           "            let iMap := 0",
           "        endif",
           "        if iPer < 8",
           "            let iQuest := 0",
           "        endif",
           "    endif"]
    if NVF:
        # NVForever builds the compass groups itself (crates/fnv-game/src/ui_hud/copies.rs, v0.9.1): two
        # compass_icon_group copies, then compass_npc_icon_group. GetUIFloat/SetUIFloat count name:N from the first
        # child, so :0 is the place markers and :1 the quest targets and your own marker. Named, not by depth.
        # Map markers also by NVForever's own range, iMapMarkerVisibleDistance (engine/nvf-play/src/compass.rs
        # marker_range: the compass only; finding places is separate), so they stay off whichever HUD it draws.
        out += ['    if eval (player.AuxVarGetFlt "*COMapDist") <= 0',
                '        player.AuxVarSetFlt "*COMapDist" (GetNumericGameSetting "iMapMarkerVisibleDistance")',
                '        if eval (player.AuxVarGetFlt "*COMapDist") <= 0',
                f'            player.AuxVarSetFlt "*COMapDist" {NVF_MAP_RANGE}',
                "        endif",
                "    endif",
                "    if iMap",
                '        if eval (GetNumericGameSetting "iMapMarkerVisibleDistance") != (player.AuxVarGetFlt "*COMapDist")',
                '            SetNumericGameSetting "iMapMarkerVisibleDistance" (player.AuxVarGetFlt "*COMapDist")',
                "        endif",
                '    elseif eval (GetNumericGameSetting "iMapMarkerVisibleDistance") != 0',
                '        SetNumericGameSetting "iMapMarkerVisibleDistance" 0',
                "    endif"]
        for group, want in NVF_COMPASS:
            path = f"HUDMainMenu/HitPoints/compass_window/{group}/visible"
            out += [f'    if eval (GetUIFloat "{path}") != {want}',
                    f'        SetUIFloat "{path}" {want}',
                    "    endif"]
        out += ["End", ""]
        return "\n".join(out)
    for n in range(3):
        out += [f'    let iD := GetUIFloat "{COMPASS}:{n}/depth"',
                "    let iWant := iNPC",
                "    if iD == 4",
                "        let iWant := iMap",
                "    elseif iD == 3",
                "        let iWant := iQuest",
                "    endif",
                f'    if eval (GetUIFloat "{COMPASS}:{n}/visible") != iWant',
                f'        SetUIFloat "{COMPASS}:{n}/visible" iWant',
                "    endif"]
    out += ["End", ""]
    return "\n".join(out)


UDF["CompassSet.gek"] = """; MCM: compass mode picked. Keep it with the save; Compass.gek applies it within a second.
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    player.AuxVarSetFlt "COCmp" (AuxStringMapGetFlt "CoreOut" "compass")
End
"""

UDF["Open.gek"] = """; Pause menu opened: show this save's choices on the CoreOut page.
int iMenuID
string_var sLine

Begin Function {iMenuID}
    if eval (IsFormValid (player.GetParentCell)) == 0
        return
    endif
    AuxStringMapSetFlt "CoreOut" "preset" ((player.AuxVarGetFlt "COPreset") - 1)
    AuxStringMapSetFlt "CoreOut" "leth" (player.AuxVarGetFlt "GOLeth")
    AuxStringMapSetFlt "CoreOut" "pace" (player.AuxVarGetFlt "GOPace")
    AuxStringMapSetFlt "CoreOut" "wreq" (player.AuxVarGetFlt "GOWReq")
    AuxStringMapSetFlt "CoreOut" "compass" (player.AuxVarGetFlt "COCmp")
    if eval (player.AuxVarGetFlt "COWinter") > 0               ; easter egg (Winter.gek): shown once it has happened
        let sLine := sv_Construct "Times Wished for a Nuclear Winter: %.0f" (player.AuxVarGetFlt "COWinter")
        AuxStringMapSetStr "CoreOut" "winter" (sLine)
    else
        AuxStringMapSetStr "CoreOut" "winter" " "
    endif
End
"""

UDF["Diag.gek"] = """; Compile every CoreOut file with the console written to CoreOut-compile.txt in the game folder.
array_var aFiles
array_var aEl
ref rScript
int iBad
int iSkip
string_var sPath

Begin Function {}
    Console "scof CoreOut-compile.txt"
    let aFiles := GetFilesInFolder "NVSE\\user_defined_functions\\CoreOut" "*.gek"
    foreach aEl <- aFiles
        let sPath := "CoreOut\\" + (*aEl)
        let iSkip := 0
        if eval (*aEl) == "TTWPerks.gek"
            if IsModLoaded "TaleOfTwoWastelands.esm" == 0
                let iSkip := 1      ; TTW only
            endif
        endif
        if iSkip == 0
            let rScript := CompileScript (sPath)
            if eval (IsFormValid rScript) == 0
                PrintC "CoreOut: FAILED %z" sPath
                let iBad += 1
            endif
        endif
    loop
    PrintC "CoreOut: compile check done, %g failed" iBad
End
"""


# ---- Easter eggs (docs/mods/easter-eggs.md, user 2026-12-05): only with the Wild Wasteland trait ----
WILD_WASTELAND = '(GetFormFromMod "FalloutNV.esm" "0ED568")'
MAIL_CELL = "0D70E2"            # PrimmNashResidence: Johnson and Ruby Nash's house, the Mojave Express office in Primm
MAIL_HOUR = 7 + 21 / 60         # December 5, 7:21 AM: the Vault Dweller leaves Vault 13 (2161)
PURIFY_GRIM = 3                 # Grim: bottles a game day (CoreOut's thirst is about three a day); Core: no limit
WINTER_DAYS = 7                 # at most once a game week
WINTER_NEED = 400               # thirst, hunger, sleep: 400+ is the second Hardcore stage
WINTER_HEALTH = 0.25
WINTER_BAD = 3                  # this many bad things at once
WINTER_LINE = "You catch yourself wishing for a nuclear winter. At least it'd be cool."
PACKAGE_TEXT = ("A Vault-Tec water purification chip, still in its foam.%r%r"
                "ATTN: Overseer, Vault 13. URGENT: 150 DAYS.%r"
                "Status: delivery attempt failed (120 years).%r"
                "Do not open near time portals.%r%r"
                "Vault 13 got its chip in the end. The courier who carried this one never made it, "
                "and there's no one left to sign for it now.")
PACKAGE_LOW = "%r%r(With Repair 50 you could make something of this.)"
PACKAGE_BUTTONS = "|Keep it as it is|Leave it for now"
PACKAGE_REWIRE = "|Rewire it into a water purifier (Repair 50)"
MAIL_TEXT = ("On the Mojave Express counter sits the package everyone's been talking about. Under the dust the label "
             "still reads: Vault 13, URGENT. You're the only courier here. You take it.")
MOJAVE = "0DA726"               # WastelandNV: overheard only out in the Mojave
OVERHEAR_DAYS = 2               # at most every other game day until it's picked up
OVERHEAR_RANGE = 400            # a person this close (game units) talking about it
OVERHEAR_TEXT = ("You overhear someone nearby: '... a package at the Mojave Express in Primm, for some vault. "
                 "Thirteen, I think. Sat there longer than anyone can remember.'")


def mail_gek():
    return f"""; Easter egg (Wild Wasteland): from December 5, 7:21 AM (the Vault Dweller left Vault 13 on December 5, 2161, at
; 7:21 AM, with 150 days of water), the Mojave Express office in Primm holds an undelivered package for Vault 13.
; Player aux var COMail: 0 not yet, 1 the date has come, 2 delivered (once per save). Every 300 frames.
; While it waits, word gets around: Johnson Nash tells it under "What's going on in Primm?" (CoreOut.esp, global
; COMailRumor), and out in the Mojave you sometimes overhear someone nearby (at most every {OVERHEAR_DAYS} game days, COMailH).
ref rC
ref rR

Begin Function {{}}
    if MenuMode
        return
    endif
    if eval (player.AuxVarGetFlt "COMail") >= 2
        return
    endif
    if eval (player.HasPerk {WILD_WASTELAND}) == 0
        return
    endif
    if eval (player.AuxVarGetFlt "COMail") == 0
        if eval (GameYear >= 2282) || (GameMonth == 11 && (GameDay > 5 || (GameDay == 5 && GameHour >= {MAIL_HOUR:.4f})))
            player.AuxVarSetFlt "COMail" 1
            Call (CompileScript "CoreOut\\Glob.gek")          ; Johnson Nash has the news now
        endif
        return
    endif
    let rC := GetFormFromMod "FalloutNV.esm" "{MAIL_CELL}"
    if eval (player.GetParentCell) != rC
        if eval (GameDaysPassed - (player.AuxVarGetFlt "COMailH")) < {OVERHEAR_DAYS} || (player.IsInInterior)
            return
        endif
        if eval (player.GetInWorldspace (GetFormFromMod "FalloutNV.esm" "{MOJAVE}")) == 0
            return
        endif
        let rR := GetFirstRef 200 1
        while (IsFormValid rR)
            if eval (rR.GetDead) == 0 && (rR.GetIsCreature) == 0 && (rR.GetPlayerTeammate) == 0 && (rR.GetIsReference player) == 0
                if eval (rR.GetDistance player) <= {OVERHEAR_RANGE} && (rR.GetSleeping) == 0 && (rR.IsInCombat) == 0
                    player.AuxVarSetFlt "COMailH" GameDaysPassed
                    MessageEx "{OVERHEAR_TEXT}"
                    return
                endif
            endif
            let rR := GetNextRef
        loop
        return
    endif
    player.AuxVarSetFlt "COMail" 2
    Call (CompileScript "CoreOut\\Glob.gek")
    player.AddItem {co_form("COMailPackage")} 1 1
    MessageBoxEx "{MAIL_TEXT}"
End
"""


def package_gek():
    return f"""; Easter egg: the Vault 13 package was opened (used from the Pip-Boy's Aid list). Using it never uses it up: it's
; handed back, and the choice (PkgPick.gek) takes it. Repair 50 adds the rewire button (last, so the indexes hold).
ref rItem

Begin Function {{rItem}}
    player.AddItem rItem 1 1
    if eval (player.GetAV Repair) >= 50
        MessageBoxExAlt (CompileScript "CoreOut\\PkgPick.gek") "{PACKAGE_TEXT}{PACKAGE_BUTTONS}{PACKAGE_REWIRE}"
    else
        MessageBoxExAlt (CompileScript "CoreOut\\PkgPick.gek") "{PACKAGE_TEXT}{PACKAGE_LOW}{PACKAGE_BUTTONS}"
    endif
End
"""


def pkgpick_gek():
    return f"""; Easter egg: the package's choice. 0 keep the chip as it is, 1 leave it for now, 2 rewire it (Repair 50 only).
int iButton
ref rPkg

Begin Function {{iButton}}
    if iButton == 1
        return
    endif
    let rPkg := {co_form("COMailPackage")}
    if eval (player.GetItemCount rPkg) < 1
        return
    endif
    player.RemoveItem rPkg 1 1
    if iButton == 2
        player.AddItem {co_form("COWaterPurifier")} 1 1
        MessageEx "You rewire the old chip into a portable water purifier. It still hums."
    else
        player.AddItem {co_form("COWaterChip")} 1 1
        MessageEx "You keep the Vault 13 water chip, foam and all."
    endif
End
"""


def purify_gek():
    return f"""; Easter egg: the portable water purifier was used. All your Dirty Water becomes Purified Water, no campfire
; needed; on Grim only {PURIFY_GRIM} bottles a game day (player aux vars COPurD = the day, COPurN = bottles that day).
; It's handed back: using it never uses it up.
ref rItem
ref rDirty
int iN
int iDay
int iLeft

Begin Function {{rItem}}
    player.AddItem rItem 1 1
    let rDirty := GetFormFromMod "FalloutNV.esm" "0151A4"
    let iN := player.GetItemCount rDirty
    if iN < 1
        MessageEx "No Dirty Water to run through the purifier."
        return
    endif
    if eval (player.AuxVarGetFlt "COPreset") == 2
        let iDay := GameDaysPassed
        if eval (player.AuxVarGetFlt "COPurD") != iDay
            player.AuxVarSetFlt "COPurD" iDay
            player.AuxVarSetFlt "COPurN" 0
        endif
        let iLeft := {PURIFY_GRIM} - (player.AuxVarGetFlt "COPurN")
        if iLeft < 1
            MessageEx "The old chip runs hot. It needs until tomorrow before it cleans any more."
            return
        endif
        if iN > iLeft
            let iN := iLeft
        endif
        player.AuxVarSetFlt "COPurN" ((player.AuxVarGetFlt "COPurN") + iN)
    endif
    player.RemoveItem rDirty iN 1
    player.AddItem (GetFormFromMod "FalloutNV.esm" "0151A3") iN 1
    MessageEx "The Vault 13 chip hums. %g Dirty Water became Purified Water." iN
End
"""


def winter_gek():
    return f"""; Easter egg (Grim, Wild Wasteland): at night out in the open, when at least {WINTER_BAD} things are badly wrong at once
; (thirst, hunger or sleep at {WINTER_NEED}+, health at {round(WINTER_HEALTH * 100)}% or less, sickness stage 2+), a thought.
; At most once a game week (COWinterT = GameDaysPassed when it last came). Counted in COWinter: the CoreOut menu shows
; "Times Wished for a Nuclear Winter" once it's above 0. Every 300 frames.
int iBad

Begin Function {{}}
    if MenuMode
        return
    endif
    if eval (player.AuxVarGetFlt "COPreset") != 2
        return
    endif
    if eval (player.HasPerk {WILD_WASTELAND}) == 0
        return
    endif
    if eval (player.AuxVarGetFlt "COWinter") > 0 && (GameDaysPassed - (player.AuxVarGetFlt "COWinterT")) < {WINTER_DAYS}
        return
    endif
    if eval GameHour >= 5 && GameHour < 22
        return
    endif
    if player.IsInInterior
        return
    endif
    let iBad := 0
    if eval (player.GetAV Dehydration) >= {WINTER_NEED}
        let iBad += 1
    endif
    if eval (player.GetAV Hunger) >= {WINTER_NEED}
        let iBad += 1
    endif
    if eval (player.GetAV SleepDeprevation) >= {WINTER_NEED}
        let iBad += 1
    endif
    if eval (player.GetHealthPercentage) <= {WINTER_HEALTH}
        let iBad += 1
    endif
    if eval (player.AuxVarGetFlt "COSick") >= 2
        let iBad += 1
    endif
    if iBad < {WINTER_BAD}
        return
    endif
    player.AuxVarSetFlt "COWinter" ((player.AuxVarGetFlt "COWinter") + 1)
    player.AuxVarSetFlt "COWinterT" GameDaysPassed
    MessageEx "{WINTER_LINE}"
End
"""


def live(key):
    return {"auxStringMap": MAP, "key": key}


def head(title):
    return {"title": title, "type": 0, "enable": 1}


def button(title, gek, mouse=""):
    return {"title": title, "type": 5, "enable": 1, "mouse": mouse,
            "call": {"type": "file", "value": f"CoreOut\\{gek}"},
            "vars": [{"auxStringMap": MAP + "B", "key": "b", "default": 0}]}


def menu():
    pages = {
        "Preset": [
            {"title": "Preset", "type": 1, "enable": 1,
             "mouse": "Core: the brutal baseline. Grim: harsher (3x lethality, skill locks, Perception accuracy, Medicine and terminal gates). Sets lethality and weapon requirements; you can change those afterwards.",
             "call": {"type": "file", "value": "CoreOut\\PresetSet.gek"},
             "strings": [n for n, _ in PRESETS],
             "vars": [{"auxStringMap": MAP, "key": "preset", "default": 0}]},
            head("Hardcore mode is always on with CoreOut."),
            head("Locks: Hard needs Perception 6, Very Hard 8."),
            head("Grim: Hard terminals need Intelligence 6, Very Hard 8;"),
            head("Doctor's Bag and Super Stimpak need Medicine 50;"),
            head("weapon skills follow Perception (-3 per point below 5, +2 above)."),
        ],
        "Combat": [
            {"title": "Lethality", "type": 1, "enable": 1,
             "mouse": "How hard bullets hit, you and them alike, at any difficulty. Kept with each save.",
             "call": {"type": "file", "value": "CoreOut\\Leth.gek"},
             "strings": [n for n, _ in LETHAL],
             "vars": [{"auxStringMap": MAP, "key": "leth", "default": 0}]},
            {"title": "Weapon requirements", "type": 1, "enable": 1,
             "mouse": "Strength is a hard requirement: too weak and you can't use the weapon. Buffs count. Skill can be too.",
             "call": {"type": "file", "value": "CoreOut\\WReq.gek"},
             "strings": [n for n, _ in WREQ],
             "vars": [{"auxStringMap": MAP, "key": "wreq", "default": 0}]},
            head("Fast travel and enemy markers on the compass are off"),
            head("(Stewie Tweaks: Esc > Tweaks to change them)."),
        ],
        "Character": [
            {"title": "Sex differences", "type": 1, "enable": 1,
             "mouse": "Women: Agility +1, a touch faster, Strength up to 8, carry 80 at Strength 3. Men: Strength +1, Melee/Unarmed damage +2, a touch slower, Agility up to 8, carry 110 at Strength 3.",
             "call": {"type": "file", "value": "CoreOut\\SexSet.gek"},
             "strings": ["On", "Off"],
             "vars": [{"auxStringMap": MAP, "key": "nosex", "default": 0}]},
            head("Reading: Intelligence 4 or lower can't read skill books or magazines."),
            head("Intelligence 9 doubles what you get from them; 10 also makes magazines"),
            head("last longer and adds one more point per book. Mentats count."),
        ],
        "Movement": [
            {"title": "Pace", "type": 1, "enable": 1,
             "mouse": "How fast you walk and run. Kept with each save.",
             "call": {"type": "file", "value": "CoreOut\\PaceSet.gek"},
             "strings": [n for n, _ in PACE],
             "vars": [{"auxStringMap": MAP, "key": "pace", "default": 0}]},
            {"title": "Compass", "type": 1, "enable": 1,
             "mouse": "Dial only: just the dial below Perception 8; Perception 8 shows quest markers, 10 adds map markers. NPCs and enemies never show. Markers: the vanilla compass. Kept with each save.",
             "call": {"type": "file", "value": "CoreOut\\CompassSet.gek"},
             "strings": COMPASS_MODES,
             "vars": [{"auxStringMap": MAP, "key": "compass", "default": 0}]},
            head("Walking backwards is slower (50%), and so is aiming"),
            head("(Stewie Tweaks: Esc > Tweaks > Slower Backpedaling)."),
        ],
        "Economy": [
            head("Buying: weapons and armor 4x, weapon mods 3x,"),
            head("ammo and aid 2x, everything else 1.5x."),
            head("Selling anything: half price."),
            head("(Stewie Tweaks: Esc > Tweaks > Barter Prices)."),
        ],
    }
    for title, opts in merged_pages():
        assert title not in pages, title
        pages[title] = opts
    subs = {"0": {"listTitle": "", "pageTitle": "", "columns": 1, "enable": 1, "active": 1,
                  "options": {"1": head(f"CoreOut {VERSION}"),
                              "2": head("Hardcore, and far beyond Very Hard. Pick a page on the left."),
                              "3": head("Numpad 0: free camera for screenshots (Shift: freeze the world)."),
                              "4": head(live("winter"))}}}
    for n, (title, opts) in enumerate(pages.items(), 1):
        subs[str(n)] = {"listTitle": title, "pageTitle": title, "columns": 1, "enable": 1,
                        "options": {str(i): o for i, o in enumerate(opts, 1)}}
    return {"modName": MAP, "displayName": "CoreOut", "description": "A brutal, immersive wasteland. Hardcore always on.",
            "saveFile": "CoreOut.ini", "minMCMVersion": 1.00, "minModVersion": 1.00, "submenus": subs}


# ---- Endurance section: sickness (docs/mods/special-sections.md, decision b; numbers confirmed 2026-11-30) ----
# State on the player (saved): COSick = stage 0-3, COSickT = GameDaysPassed when caught, COSickW / COSickB = last
# dirty-drink / bite roll (cooldowns). Global COSick mirrors the stage for the doctor line's condition (Glob.gek).
SICK_BASE = {"source": 15, "meat": 20, "vermin": 10, "ghoul": 15, "ground": 15}
SICK_WATER = (5, 25)     # bottled dirty water: a random base each bottle, 5-25% (user, 2026-11-30)
SICK_STEP = 5            # chance points per Endurance point away from 5
SICK_DAYS = (2, 4, 10)   # stage 2 from day 2, stage 3 from day 4, dying from day 10 (user, 2026-11-30)
DYING_HP = 10            # health lost per game hour once dying (sleeping or waiting counts)
CLEAN_RADIUS = 5000     # clean town water: this close to a listed town's map marker (CoreOut.esp COCleanMarkers)
SICK_IGNORE = "Anchorage.esm"   # the Anchorage simulation: no rolls, the clock stops (user, 2026-11-30)
DRINK_COOLDOWN = 1 / 24  # one dirty-source roll per game hour
BITE_COOLDOWN = 0.5 / 24  # one bite roll per 30 game minutes
CURE_PRICE = 100
SD_DISEASE_LIST, SD_CURE = "002F01", "002F05"   # Simple Diseases 1.63: SDDiseaseList, Immuno-Boosters
DOCTOR_SUPPLIES = "0B7615"   # DoctorSupplies, "I need medical supplies."
STOCK_ANTIBIOTICS, STOCK_SD_CURE = 5, 3
CAUGHT = {1: "That water tasted wrong. Your stomach is turning.",
          2: "That water tasted wrong. Your stomach is turning.",
          3: "That meat wasn't cooked. Your stomach is turning.",
          4: "The bite is hot and swelling. You feel feverish.",
          5: "You wake up stiff and chilled from the cold ground."}
STAGE_MSG = {1: "You've caught Wasteland Fever (Queasy). A doctor or Antibiotics will cure it.",
             2: "Your Wasteland Fever is getting worse (Sick).",
             3: "Your Wasteland Fever is at its worst (Fevered). See a doctor soon.",
             4: "The fever is killing you. Find a doctor or Antibiotics now."}


def sick_udfs():
    f = esp_form
    u = {}
    u["SickReg.gek"] = f"""; Sickness (Endurance section): register the causes and cures. Called once per game start from gr_coreout.
ref rL
int i

Begin Function {{}}
    SetOnUseAidItemEventHandler (CompileScript "CoreOut\\SickFood.gek") 1 ({f("COSickWaterList")})
    SetOnUseAidItemEventHandler (CompileScript "CoreOut\\SickFood.gek") 1 ({f("COSickMeatList")})
    SetOnUseAidItemEventHandler (CompileScript "CoreOut\\SickFood.gek") 1 ({f("COSickHumanMeatList")})
    SetOnUseAidItemEventHandler (CompileScript "CoreOut\\SickCure.gek") 1 ({f("COAntibiotics")})
    SetOnHitEventHandler (CompileScript "CoreOut\\SickBite.gek") 1 PlayerREF
    SetOnDialogTopicEventHandler (CompileScript "CoreOut\\SickDoc.gek") 1 ({f("COSickCure")})
    SetOnDialogTopicEventHandler (CompileScript "CoreOut\\SickStock.gek") 1 (GetFormFromMod "FalloutNV.esm" "{DOCTOR_SUPPLIES}")
    let rL := {f("COSickHealTopics")}
    let i := 0
    while i < (ListGetCount rL)
        SetOnDialogTopicEventHandler (CompileScript "CoreOut\\SickHeal.gek") 1 (ListGetNthForm rL i)
        let i += 1
    loop
End
"""
    u["SickRoll.gek"] = f"""; Roll for sickness: base chance (percent) plus {SICK_STEP} per Endurance point below 5, minus {SICK_STEP} per point above.
; iCause: 1 water item, 2 dirty source, 3 raw meat, 4 bite, 5 sleeping on the ground. No roll while already sick.
int iBase
int iCause
int iChance

Begin Function {{iBase, iCause}}
    if eval (PlayerREF.AuxVarGetFlt "COSick") > 0
        return
    endif
    if eval (Call (CompileScript "CoreOut\\SickAway.gek"))
        return
    endif
    let iChance := iBase + {SICK_STEP} * (5 - (player.GetAV Endurance))
    if iChance <= 0
        return
    endif
    if eval (Rand 0 100) >= iChance
        return
    endif
    PlayerREF.AuxVarSetFlt "COSickT" GameDaysPassed
    PlayerREF.AuxVarSetFlt "COSickL" GameDaysPassed
    Call (CompileScript "CoreOut\\SickSet.gek") 1
""" + "".join(f"""    {'if' if k == 1 else 'elseif'} iCause == {k}
        MessageEx "{t}"
""" for k, t in CAUGHT.items()) + """    endif
End
"""
    u["SickSet.gek"] = f"""; Set the sickness stage (0 = well): swap the stage ability, keep the save's state and the global in step.
int iStage
ref r1
ref r2
ref r3

Begin Function {{iStage}}
    let r1 := {f("COSickStage1")}
    let r2 := {f("COSickStage2")}
    let r3 := {f("COSickStage3")}
    player.RemoveSpell r1
    player.RemoveSpell r2
    player.RemoveSpell r3
    if iStage == 1
        player.AddSpell r1
    elseif iStage == 2
        player.AddSpell r2
    elseif iStage >= 3
        player.AddSpell r3
    endif
    PlayerREF.AuxVarSetFlt "COSick" iStage
""" + "".join(f"""    {'if' if k == 1 else 'elseif'} iStage == {k}
        MessageEx "{t}"
""" for k, t in STAGE_MSG.items()) + """    endif
    Call (CompileScript "CoreOut\\Glob.gek")
End
"""
    u["SickAway.gek"] = f"""; Returns 1 while the player is in content sickness ignores: {SICK_IGNORE} (the simulation), by the plugin of the
; current cell or worldspace.
ref rC
ref rW
int iM

Begin Function {{}}
    SetFunctionValue 0
    let iM := GetModIndex "{SICK_IGNORE}"
    let rC := player.GetParentCell
    if eval (IsFormValid rC)
        if eval (GetSourceModIndex rC) == iM
            SetFunctionValue 1
        endif
    endif
    let rW := player.GetParentWorldspace
    if eval (IsFormValid rW)
        if eval (GetSourceModIndex rW) == iM
            SetFunctionValue 1
        endif
    endif
End
"""
    u["CleanZone.gek"] = f"""; Returns 1 in a town with clean water (user, 2026-11-30): a listed interior, a listed worldspace (the Strip,
; Freeside, the Fort), or within {CLEAN_RADIUS} units of a listed town's map marker in the same worldspace.
ref rC
ref rW
ref rL
ref rM
int i

Begin Function {{}}
    SetFunctionValue 0
    let rC := player.GetParentCell
    if eval (IsFormValid rC)
        if eval (ListGetFormIndex ({f("COCleanCells")}) rC) >= 0
            SetFunctionValue 1
            return
        endif
    endif
    let rW := player.GetParentWorldspace
    if eval (IsFormValid rW) == 0
        return
    endif
    if eval (ListGetFormIndex ({f("COCleanWorlds")}) rW) >= 0
        SetFunctionValue 1
        return
    endif
    let rL := {f("COCleanMarkers")}
    let i := 0
    while i < (ListGetCount rL)
        let rM := ListGetNthForm rL i
        if eval (rM.GetParentWorldspace) == rW
            if eval (player.GetDistance rM) < {CLEAN_RADIUS}
                SetFunctionValue 1
                break
            endif
        endif
        let i += 1
    loop
End
"""
    u["CleanWater.gek"] = f"""; Clean town water: in a clean town the dirty drink spells (COSickDrinkSpells) lose their rads (effect 0) and the
; "Dirty water" marker (last effect, duration 0), so no rads and no roll; restored on leaving. Originals per session
; in *COWr / *COWm aux, switched only when the zone changes (*COClean: 0 unknown, 1 dirty, 2 clean).
ref rL
ref rS
int iZ
int i
int iN

Begin Function {{}}
    let iZ := Call (CompileScript "CoreOut\\CleanZone.gek")
    if eval iZ == (PlayerREF.AuxVarGetFlt "*COClean") - 1
        return
    endif
    PlayerREF.AuxVarSetFlt "*COClean" (iZ + 1)
    let rL := {f("COSickDrinkSpells")}
    let i := 0
    while i < (ListGetCount rL)
        let rS := ListGetNthForm rL i
        let iN := (GetNumEffects rS) - 1
        if eval (PlayerREF.AuxVarGetFlt "*COWr" i) == 0
            PlayerREF.AuxVarSetFlt "*COWr" ((GetNthEffectTraitNumeric rS 0 0) + 0.001) i
            PlayerREF.AuxVarSetFlt "*COWm" ((GetNthEffectTraitNumeric rS iN 2) + 0.001) i
        endif
        if iZ
            SetNthEffectTraitNumeric rS 0 0 0
            SetNthEffectTraitNumeric rS iN 2 0
        else
            SetNthEffectTraitNumeric rS 0 0 (Floor (PlayerREF.AuxVarGetFlt "*COWr" i))
            SetNthEffectTraitNumeric rS iN 2 (Floor (PlayerREF.AuxVarGetFlt "*COWm" i))
        endif
        let i += 1
    loop
End
"""
    u["SickLoop.gek"] = f"""; Every 60 frames: a dirty drink from a source (the water's drink spell carries CoreOut's 2-second "Dirty water"
; marker), and the stage clock: worse at day {SICK_DAYS[0]} and {SICK_DAYS[1]}; from day {SICK_DAYS[2]} untreated you're dying ({DYING_HP} health per game hour).
; Anchorage (the simulation) is ignored: the clock stops there (SickAway.gek).
float fNow
float fDays
float fH
ref rMark
int iS

Begin Function {{}}
    if MenuMode
        return
    endif
    let fNow := GameDaysPassed
    Call (CompileScript "CoreOut\\CleanWater.gek")
    let rMark := {f("COSickDrinkMark")}
    if eval (player.HasMagicEffect rMark)
        if eval (fNow - (PlayerREF.AuxVarGetFlt "COSickW")) >= {DRINK_COOLDOWN:.4f}
            PlayerREF.AuxVarSetFlt "COSickW" fNow
            Call (CompileScript "CoreOut\\SickRoll.gek") {SICK_BASE["source"]} 2
        endif
    endif
    let iS := PlayerREF.AuxVarGetFlt "COSick"
    if iS == 0
        PlayerREF.AuxVarSetFlt "COSickL" fNow
        return
    endif
    if eval (Call (CompileScript "CoreOut\\SickAway.gek"))
        PlayerREF.AuxVarSetFlt "COSickT" ((PlayerREF.AuxVarGetFlt "COSickT") + fNow - (PlayerREF.AuxVarGetFlt "COSickL"))
        PlayerREF.AuxVarSetFlt "COSickD" ((PlayerREF.AuxVarGetFlt "COSickD") + fNow - (PlayerREF.AuxVarGetFlt "COSickL"))
        PlayerREF.AuxVarSetFlt "COSickL" fNow
        return
    endif
    PlayerREF.AuxVarSetFlt "COSickL" fNow
    let fDays := fNow - (PlayerREF.AuxVarGetFlt "COSickT")
    if fDays >= {SICK_DAYS[2]}
        if iS < 4
            Call (CompileScript "CoreOut\\SickSet.gek") 4
            PlayerREF.AuxVarSetFlt "COSickD" fNow
        endif
        let fH := Floor ((fNow - (PlayerREF.AuxVarGetFlt "COSickD")) * 24)
        if fH >= 1
            PlayerREF.AuxVarSetFlt "COSickD" ((PlayerREF.AuxVarGetFlt "COSickD") + fH / 24)
            player.DamageAV Health ({DYING_HP} * fH)
        endif
    elseif fDays >= {SICK_DAYS[1]} && iS < 3
        Call (CompileScript "CoreOut\\SickSet.gek") 3
    elseif fDays >= {SICK_DAYS[0]} && iS < 2
        Call (CompileScript "CoreOut\\SickSet.gek") 2
    endif
End
"""
    u["SickFood.gek"] = f"""; JIP: dirty water or raw meat eaten. Strange Meat and Ghost People Flesh: never with the Cannibal perk.
ref rItem
ref rL

Begin Function {{rItem}}
    if eval (this != PlayerREF)
        return
    endif
    let rL := {f("COSickWaterList")}
    if eval (ListGetFormIndex rL rItem) >= 0
        Call (CompileScript "CoreOut\\SickRoll.gek") (Rand {SICK_WATER[0]} {SICK_WATER[1] + 1}) 1
        return
    endif
    let rL := {f("COSickHumanMeatList")}
    if eval (ListGetFormIndex rL rItem) >= 0
        if eval (player.HasPerk (GetFormFromMod "FalloutNV.esm" "094EBC"))
            return
        endif
    endif
    Call (CompileScript "CoreOut\\SickRoll.gek") {SICK_BASE["meat"]} 3
End
"""
    u["SickBite.gek"] = f"""; JIP: the player was hit. Radroaches, giant rats and mole rats ({SICK_BASE["vermin"]}%), feral ghouls ({SICK_BASE["ghoul"]}%): one roll per 30 game minutes.
; Lists hold every base with those creature models (templates followed); GetBaseForm catches leveled ones.
ref rA
ref rB
ref rV
ref rG
int iBase

Begin Function {{}}
    let rA := PlayerREF.GetHitAttacker
    if eval (IsFormValid rA) == 0
        return
    endif
    if eval (GameDaysPassed - (PlayerREF.AuxVarGetFlt "COSickB")) < {BITE_COOLDOWN:.4f}
        return
    endif
    let rV := {f("COSickVerminList")}
    let rG := {f("COSickGhoulList")}
    let iBase := 0
    let rB := rA.GetBaseObject
    if eval (ListGetFormIndex rV rB) >= 0
        let iBase := {SICK_BASE["vermin"]}
    elseif eval (ListGetFormIndex rG rB) >= 0
        let iBase := {SICK_BASE["ghoul"]}
    else
        let rB := rA.GetBaseForm
        if eval (ListGetFormIndex rV rB) >= 0
            let iBase := {SICK_BASE["vermin"]}
        elseif eval (ListGetFormIndex rG rB) >= 0
            let iBase := {SICK_BASE["ghoul"]}
        endif
    endif
    if iBase == 0
        return
    endif
    PlayerREF.AuxVarSetFlt "COSickB" GameDaysPassed
    Call (CompileScript "CoreOut\\SickRoll.gek") iBase 4
End
"""
    u["SleepOpen.gek"] = f"""; Sleep/wait menu opened: lying on a floor mattress, bedroll or makeshift bedding? (session aux, read on close)
int iMenuID
ref rL

Begin Function {{iMenuID}}
    let rL := {f("COGroundBedList")}
    PlayerREF.AuxVarSetFlt "*COSlG" (player.IsCurrentFurnitureObj rL)
    PlayerREF.AuxVarSetFlt "*COSlT" GameDaysPassed
End
"""
    u["SleepClose.gek"] = f"""; Sleep/wait menu closed: slept at least an hour on the ground -> roll ({SICK_BASE["ground"]}%).
int iMenuID

Begin Function {{iMenuID}}
    if eval (PlayerREF.AuxVarGetFlt "*COSlG") == 0
        return
    endif
    PlayerREF.AuxVarSetFlt "*COSlG" 0
    if eval (GameDaysPassed - (PlayerREF.AuxVarGetFlt "*COSlT")) >= {1 / 24:.4f}
        Call (CompileScript "CoreOut\\SickRoll.gek") {SICK_BASE["ground"]} 5
    endif
End
"""
    u["SickSD.gek"] = f"""; Simple Diseases, if it's loaded: every disease of its list (SDDiseaseList) on the player is taken away
; (2026-12-10: doctors and Antibiotics cure its diseases too). Returns how many.
ref rL
ref rS
int i
int n

Begin Function {{}}
    let n := 0
    if eval (IsModLoaded "SimpleDiseases.esp")
        let rL := GetFormFromMod "SimpleDiseases.esp" "{SD_DISEASE_LIST}"
        let i := 0
        while i < (ListGetCount rL)
            let rS := ListGetNthForm rL i
            if eval (PlayerREF.IsSpellTarget rS)
                PlayerREF.RemoveSpell rS
                PlayerREF.Dispel rS
                let n += 1
            endif
            let i += 1
        loop
    endif
    SetFunctionValue n
End
"""
    u["SickStock.gek"] = f"""; JIP: "I need medical supplies." (DoctorSupplies) was said: the doctor's shop gets Antibiotics up to
; {STOCK_ANTIBIOTICS}, and Immuno-Boosters up to {STOCK_SD_CURE} with Simple Diseases loaded (2026-12-10: cures were too
; rare). Before the barter menu opens. this = the doctor.
ref rInfo
ref rC
ref rItem
int iHave

Begin Function {{rInfo}}
    let rC := this.GetMerchantContainer
    if eval (IsFormValid rC) == 0
        return
    endif
    let rItem := {esp_form("COAntibiotics")}
    let iHave := rC.GetItemCount rItem
    if iHave < {STOCK_ANTIBIOTICS}
        rC.AddItem rItem ({STOCK_ANTIBIOTICS} - iHave) 1
    endif
    if eval (IsModLoaded "SimpleDiseases.esp")
        let rItem := GetFormFromMod "SimpleDiseases.esp" "{SD_CURE}"
        let iHave := rC.GetItemCount rItem
        if iHave < {STOCK_SD_CURE}
            rC.AddItem rItem ({STOCK_SD_CURE} - iHave) 1
        endif
    endif
End
"""
    u["SickCure.gek"] = """; JIP: Antibiotics taken. Cures sickness at any stage, and Simple Diseases' diseases.
ref rItem
int iSD

Begin Function {rItem}
    if eval (this != PlayerREF)
        return
    endif
    let iSD := Call (CompileScript "CoreOut\\SickSD.gek")
    if eval (PlayerREF.AuxVarGetFlt "COSick") > 0
        Call (CompileScript "CoreOut\\SickSet.gek") 0
        MessageEx "The antibiotics take hold. The fever is gone."
    elseif iSD > 0
        MessageEx "The antibiotics take hold. You feel better."
    else
        MessageEx "You take the antibiotics. You weren't sick."
    endif
End
"""
    u["SickDoc.gek"] = f"""; JIP: a doctor's "I've been feeling sick" line was said (CoreOut.esp COSickCure; shown with the caps). The
; doctor cures CoreOut's fever and Simple Diseases' diseases, and charges only if there was something to cure.
ref rInfo
int iSD
int iFever

Begin Function {{rInfo}}
    let iFever := (PlayerREF.AuxVarGetFlt "COSick") > 0
    let iSD := Call (CompileScript "CoreOut\\SickSD.gek")
    if iFever
        Call (CompileScript "CoreOut\\SickSet.gek") 0
    endif
    if iFever || iSD > 0
        player.RemoveItem Caps001 {CURE_PRICE}
        MessageEx "The doctor treats you. You feel better already."
    else
        MessageEx "The doctor finds nothing wrong with you. No charge."
    endif
End
"""
    u["SickHeal.gek"] = """; JIP: you paid a doctor's vanilla heal service (list COSickHealTopics): the treatment cures sickness too.
ref rInfo
int iSD

Begin Function {rInfo}
    let iSD := Call (CompileScript "CoreOut\\SickSD.gek")
    if eval (PlayerREF.AuxVarGetFlt "COSick") > 0
        Call (CompileScript "CoreOut\\SickSet.gek") 0
        MessageEx "The doctor treats your fever too."
    elseif iSD > 0
        MessageEx "The doctor treats your illness too."
    endif
End
"""
    return u


TTW_LN = """if IsModLoaded "TaleOfTwoWastelands.esm"
    Call (CompileScript "CoreOut\\TTWPerks.gek")
endif
"""


# ---- Home Sweet Home and Professions: part of CoreOut since 1.1 (user, 2026-12-07: "merged into one") ----
# Each keeps its own handler folder (HSH\, PROF\), its own aux maps and its own start/load scripts, so saves from
# their separate test builds carry over and nothing in their handlers changes. What changes: their pages join
# CoreOut's menu (no MCM/HSH.json or MCM/Professions.json of their own), and one README covers all three.
MERGED = [  # (page title in CoreOut's menu, builder, the page's title in that builder)
    ("Home", hsh, "Home"), ("Home: Record", hsh, "Record"), ("Home: Hardcore", hsh, "Hardcore"),
    ("Standing", prof, "Standing"), ("Factions", prof, "Factions"), ("Renown", prof, "Renown"),
    ("Perks", prof, "Perks"), ("Professions", prof, "Settings"),
]


def merged_pages():
    for title, mod, page in MERGED:
        yield title, mod.pages()[page]


def merged_files():
    """Home Sweet Home's, Professions' and the Cheat Terminal's files, at the paths their own builds use (so saves
    and settings made with the separate mods carry over). The Cheat Terminal keeps its own menu entry, "CoreOut Cheat
    Terminal", and its Level slider goes to CoreOut's level cap of 100 (user, 2026-12-11: merged as stage A3's debug
    page, perk-stages.md)."""
    files = {f"NVSE/plugins/Scripts/{hsh.SCRIPT}": hsh.SCRIPT_TEXT + (NVF_GR_HSH if NVF else ""),
             f"NVSE/plugins/Scripts/{prof.SCRIPT}": prof.SCRIPT_TEXT,
             f"NVSE/plugins/Scripts/{prof.LOAD}": prof.LOAD_TEXT}
    for fn, text in hsh.udfs().items():
        files[f"NVSE/user_defined_functions/HSH/{fn}"] = text
    if NVF:
        files["NVSE/user_defined_functions/HSH/ArriveLoop.gek"] = ARRIVE_LOOP_GEK
    for fn, text in prof.udfs().items():
        files[f"NVSE/user_defined_functions/PROF/{fn}"] = text
    cheat.DISPLAY, cheat.LEVEL_MAX = "CoreOut Cheat Terminal", 100
    files.update(cheat.files())
    return files


MERGED_README = """

Home (was Home Sweet Home)
--------------------------
Pause menu > Mod Config > CoreOut > Home. Stand inside any place (a vanilla home, a hotel room, a home from
another mod) and make it your home. Coming back after a day or more away gives a quiet note. A night at home (4+
hours of sleep or wait there) mends crippled limbs and rests you fully. Home: Record keeps your days on the road,
longest time away, homecomings and nights at home. Home: Hardcore has two switches, both off until you turn them
on: road weariness (-30 carry weight after N days away, until you get home) and break-ins (away 10+ days: a chance
someone took a third of the caps and ammo in your home's containers; 20% at 10 days, +5% a week, at most 60%).

Professions
-----------
How the wasteland sees you. Factions drop you when you're too good or too evil for them (NCR, Brotherhood,
Goodsprings, Primm, Novac at Very Evil; the Followers at Evil; the Legion, Powder Gangers and Great Khans at Very
Good; Freeside, the Strip, the White Glove Society and the Boomers don't care), once your karma has stayed past
their limit for the grace period. Standing: Monster, Hardened, Drifter, Decent or Hero, plus Wildcard (NCR and the
Legion both like you) and Outcast (3+ factions hate you). Renown: what you're known for, from your Pip-Boy's own
stats (Mercenary, Scavenger, Trader, Doctor, Thief, Gambler, Mechanic), with XP at each rank. Perks earned, not
picked: Haggler, Hired Gun, Light Fingers, Tinker, Trusted Face, Lone Wolf; they go if you lose the rank.

Cheat Terminal
--------------
Pause menu > Mod Config > CoreOut Cheat Terminal: a debug and cheat menu, for testing or for when you just want
to. Items by game, section and category; Character (level, S.P.E.C.I.A.L., skills, heal, addictions, pause Hardcore
needs); Perks (add any, remove yours); Karma & Reputation; Quests (go to or bring the objective, complete, set stage;
risky changes need a switch, save first); World (time, weather); Teleport; Companions & Target. Nothing in it runs
unless you use it. (Was the separate FOLM Cheat Terminal: turn that one off, CoreOut has the same files.)

Before removing CoreOut: go home or switch road weariness off (Home: Hardcore), and switch "No perks" on
(Professions page), so the carry weight and skill bonuses come back off.
Compile checks: CoreOut-compile.txt, HSH-compile.txt, Professions-compile.txt and FOLMCheat-compile.txt in the game
folder.
"""


# ---- NVForever build (--nvf; docs/mods/coreout-nvforever.md, "CoreOut on NVForever: the gaps") ----
# Every command and event CoreOut calls exists in NVForever v0.9.1 (fnvtool ext report / script-runner --udf: all
# clear). What differs there, and what this build does about it (the xNVSE build is not touched):
# - Stewie's fXPMultiplier and skill-point rule are only player settings there: CoreOut.esp's NVForever build has two
#   hidden perks for them (make_coreout_esp.py --nvf), which NvfPerks.gek gives the player on every load.
# - The compass groups have no depth 2/3/4 to tell them apart by: Compass.gek names them (NVF_COMPASS).
# - No load screen ever fires a menu event (1007 is never opened as a menu there), so Home's Arrive.gek would never
#   run: ArriveLoop.gek watches the player's cell twice a second and calls it on a change.
# Usage (kept out of the module docstring, which is the README): make_coreout.py --nvf [--nv-only] OUT_DIR, paired with
# make_coreout_esp.py --nvf [...].
NVF = False
NVF_COMPASS = [("compass_icon_group:0", "iMap"), ("compass_icon_group:1", "iQuest"), ("compass_npc_icon_group", "iNPC")]
NVF_MAP_RANGE = 10000      # NVForever's compass range for map markers when the game sets none (compass.rs MARKER_RANGE)
NVF_LN = 'Call (CompileScript "CoreOut\\NvfPerks.gek")\n'
NVF_GR_HSH = 'SetGameMainLoopCallback (CompileScript "HSH\\ArriveLoop.gek") 1 30 1\n'
# Stewie settings the NVForever build carries itself (so the README doesn't send the player to set them)
NVF_DONE = {"fXPMultiplier": "CoreOut's own perk", "iSkillPointBase": "CoreOut's own perk",
            "fPointsPerInt": "CoreOut's own perk", "bModifySkillPointsEarned": "CoreOut's own perk",
            "bDistanceBasedQuestMarkerVisibilty": "Compass.gek", "fMaxExteriorQuestMarkerDistance": "Compass.gek",
            "fMaxInteriorQuestMarkerDistance": "Compass.gek"}


def nvf_perks_gek():
    return f"""; NVForever build only: the two Stewie's Tweaks rules NVForever doesn't take from CoreOut.ini, as hidden perks
; (CoreOut.esp --nvf): every XP gain x{QUEST_XP:g} (XP.gek brings the rest down to x{OTHER_XP:g}), skill points x0.5.
ref rPerk

Begin Function {{}}
    let rPerk := {esp_form("CONvfXP")}
    if eval (IsFormValid rPerk)
        if eval (PlayerREF.HasPerk rPerk) == 0
            PlayerREF.AddPerk rPerk
        endif
    endif
    let rPerk := {esp_form("CONvfSkillPoints")}
    if eval (IsFormValid rPerk)
        if eval (PlayerREF.HasPerk rPerk) == 0
            PlayerREF.AddPerk rPerk
        endif
    endif
End
"""


ARRIVE_LOOP_GEK = r"""; NVForever build only: NVForever never opens the load screen as menu 1007, so its close event (Arrive.gek's
; trigger) never comes. Watch the player's cell instead and call Arrive.gek when it changes.
ref rCell

Begin Function {}
    let rCell := player.GetParentCell
    if eval (IsFormValid rCell) == 0
        return
    endif
    if eval rCell != (player.AuxVarGetRef "*HSHCell")
        player.AuxVarSetRef "*HSHCell" rCell
        Call (CompileScript "HSH\Arrive.gek") 1007
    endif
End
"""


def use_nvf():
    """NVForever build (--nvf): see the notes above NVF."""
    global LN, NVF
    NVF = True
    esp.use_nvf()                            # CoreOut.esp's NVForever ids, for esp_form()
    LN += NVF_LN
    UDF["NvfPerks.gek"] = nvf_perks_gek()


def nvf_build_notes():
    """The NVForever build's README part: what it does itself, and what's left for the player to set."""
    ok = [NVF_READS[key] for _, key, _, _ in STEWIE if key in NVF_READS]
    lines = ["", "Playing on NVForever (the open-source engine): this is CoreOut's NVForever build.",
             f"NVForever applies these from CoreOut's Tweaks file: {', '.join(ok)}. This build does the XP rate (quests "
             f"x{QUEST_XP:g}, the rest x{OTHER_XP:g}) and half skill points with two hidden perks, and the quest markers "
             "with its own compass; don't set NVForever's XP multiplier or custom skill points as well. Set these "
             "yourself in NVForever's Tweaks settings for the full rules:"]
    for sec in dict.fromkeys(s for s, *_ in STEWIE):
        keys = [(k, v) for s, k, v, _ in STEWIE if s == sec and k not in NVF_READS and k not in NVF_DONE]
        if keys:
            lines.append(f"- {sec}: " + ", ".join(f"{k} {v:g}" for k, v in keys))
    lines.append("Home: coming home is noticed by your cell, not by the load screen (NVForever has no load-screen "
                 "event), within half a second of arriving.")
    return "\n".join(lines) + "\n"


def nv_only():
    """New Vegas-only build (--nv-only): TTWPerks.gek names a TTW global, so without TTW it can't compile;
    leave it and its call out."""
    global LN
    assert TTW_LN in LN
    LN = LN.replace(TTW_LN, "")
    UDF.pop("TTWPerks.gek")


VAR_DECL = re.compile(r"^(\s*(?:ref|int|short|long|float|string_var|array_var)\s+)([A-Za-z]\w)(\s*(?:;.*)?)$", re.M)


def long_names(text):
    """Rename every two-letter local variable (rS -> rSLoc). Two-letter names can match a console command's short
    name (rW, rS, fW...), and then the whole script fails to compile with no useful error: seven CoreOut scripts
    did that until 1.1 (CleanWater, CleanZone, Needs, SickAway, TrapHit); a one-letter suffix can still
    spell a command (iNv), so the suffix is "Loc". Strings and comments are left alone."""
    short = set(m.group(2) for m in VAR_DECL.finditer(text))
    if not short:
        return text
    taken = set(re.findall(r"\b\w+\b", text))
    names = {}
    for v in short:
        n = v + "Loc"                       # not "v": iN + v = "iNv", and that failed too (2026-12-09)
        while n in taken:
            n += "x"
        names[v] = n
    word = re.compile(r"\b(" + "|".join(map(re.escape, sorted(short))) + r")\b")
    out = []
    for line in text.split("\n"):
        parts, code = re.split(r'("[^"]*")', line), True
        for i, part in enumerate(parts):
            if part.startswith('"') or not code:
                continue
            body, sep, rest = part.partition(";")
            parts[i] = word.sub(lambda m: names[m.group(1)], body) + sep + rest
            if sep:
                code = False
        out.append("".join(parts))
    return "\n".join(out)


def lint(rel, text):
    """Mistakes the game reports only as 'Failed to precompile', found in 1.1 (user's test, 2026-12-09)."""
    assert "SleepDeprivation" not in re.sub(r'"[^"]*"', '""', text), f"{rel}: the actor value is SleepDeprevation (sic)"
    assert not VAR_DECL.search(text), f"{rel}: two-letter variable left"


def main():
    args = sys.argv[1:]
    if "--nv-only" in args:
        args.remove("--nv-only")
        nv_only()
    if "--nvf" in args:
        args.remove("--nvf")
        use_nvf()
    out = os.path.expanduser(args[0] if args else "~/FOLM-uploads/build/coreout")
    files = {"NVSE/plugins/Scripts/gr_coreout.txt": GR, "NVSE/plugins/Scripts/ln_coreout.txt": LN,
             "MCM/CoreOut.json": json.dumps(menu(), indent=1), "CoreOut README.txt": __doc__ + MERGED_README + (nvf_build_notes() if NVF else nvf_notes()),
             "NVSE/plugins/Tweaks/INIs/CoreOut.ini": stewie_ini()}
    files.update(merged_files())
    UDF["Mags.gek"] = mags_gek()
    UDF["Mail.gek"] = mail_gek()
    UDF["Package.gek"] = package_gek()
    UDF["PkgPick.gek"] = pkgpick_gek()
    UDF["Purify.gek"] = purify_gek()
    UDF["Winter.gek"] = winter_gek()
    UDF["Start.gek"] = start_gek()
    UDF["QuestWeap.gek"] = questweap_gek()
    UDF["Acc.gek"] = acc_gek()
    UDF["Meds.gek"] = meds_gek()
    UDF["ReadLoop.gek"] = readloop_gek()
    UDF["Compass.gek"] = compass_gek()
    UDF["CritChain.gek"] = critchain_gek()
    UDF["ChalCount.gek"] = chalcount_gek()
    UDF["Ranks.gek"] = ranks_gek()
    UDF["SkillCheck.gek"] = skillcheck_gek()
    UDF["Haggle.gek"] = haggle_gek()
    UDF["HagglePick.gek"] = hagglepick_gek()
    UDF["Store.gek"] = store_gek()
    UDF["RegTopics.gek"] = regtopics_gek()
    UDF["StoreClose.gek"] = store_close_gek()
    UDF["RepairOpen.gek"] = repair_open_gek()
    UDF["RepairClose.gek"] = repair_close_gek()
    for side, npc, ok, box, udf, tsv in STORE_SIDES:
        UDF[udf] = stock_gek(tsv)
    UDF["TrapHit.gek"] = traphit_gek()
    UDF["TrapNear.gek"] = trapnear_gek()
    UDF["TrapAdd.gek"] = trapadd_gek()
    UDF.update(sick_udfs())
    for fn, text in UDF.items():
        files[f"NVSE/user_defined_functions/CoreOut/{fn}"] = text
    for rel, text in list(files.items()):
        if rel.endswith((".gek", ".txt")) and "README" not in rel:
            text = files[rel] = long_names(text)
            old.check(text)
            lint(rel, text)
        path = os.path.join(out, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\r\n" if not rel.endswith(".json") else "\n") as f:
            f.write(text)
    print(f"built {out} ({len(files)} files)")


if __name__ == "__main__":
    main()
