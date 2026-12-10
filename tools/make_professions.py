#!/usr/bin/env python3
"""Build "Professions" 0.1 "Standing": the foundation of the Professions mod (docs/mods/professions.md).
No plugin, no GECK: an MCM page plus scripts, so it's safe to add to or remove from a save.

The rule (from the design): you start neutral and stay neutral for most of the game; karma doesn't lock you out,
behaviour does. 0.1 adds the first half of "kicked out": a faction drops you when you're TOO GOOD or TOO EVIL for
it. Acting against a faction (killing its people) already costs reputation in vanilla.

What 0.1 does:
  - Karma windows: each faction has a limit (NCR: Very Evil; Followers: Evil; Legion: Very Good; ...). When your
    karma stays past it for the grace period (3 in-game days by default), that faction cools on you once: 20
    infamy and a message ("The Followers of the Apocalypse won't work with someone like you anymore."). Coming back
    inside the window doesn't undo it: you earn them back the normal way. Freeside, the Strip, the White Glove
    Society and the Boomers don't care about karma.
  - Standing: what people take you for, from karma (Monster, Hardened, Drifter, Decent, Hero) plus "Wildcard"
    (liked by both NCR and the Legion) and "Outcast" (hated by 3+ factions). A corner message when it changes.
  - MCM page: your standing, karma, and every faction's fame, infamy and karma limit; a switch and the grace period.

Later layers on top of this: professions and job-based renown, contracts, endgame loyalty, Life Path perks.
Works with New Vegas and TTW (the Capital Wasteland has no reputations: karma only).
Requires: xNVSE, JIP LN NVSE, The Mod Configuration Menu, MCM Extender.
usage: tools/make_professions.py [OUT_DIR]   (default ~/FOLM-uploads/build/professions)
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_cheat_holotape as old  # noqa: E402  (check(): block balance + 512-char brackets)

VERSION = "0.4-test"
NAME = "Professions"
MAP = "PROF"

# karma tiers (vanilla): Very Evil <= -750 < Evil <= -250 < Neutral < 250 <= Good < 750 <= Very Good
TIERS = [("Monster", -750), ("Hardened", -250), ("Drifter", 250), ("Decent", 750), ("Hero", None)]

# (code, FalloutNV.esm id, name, rule): rule = ("below", karma) drops you when karma <= value,
# ("above", karma) when karma >= value, None = karma doesn't matter to them
FACTIONS = [
    ("NCR", "0F43DE", "NCR", ("below", -750)),
    ("CL", "0F43DD", "Caesar's Legion", ("above", 750)),
    ("FOA", "124AD1", "Followers of the Apocalypse", ("below", -250)),
    ("BOS", "11E662", "Brotherhood of Steel", ("below", -750)),
    ("PG", "1558E6", "Powder Gangers", ("above", 750)),
    ("GK", "11989B", "Great Khans", ("above", 750)),
    ("GS", "104C22", "Goodsprings", ("below", -750)),
    ("PRM", "0F2406", "Primm", ("below", -750)),
    ("NOV", "129A79", "Novac", ("below", -750)),
    ("FRS", "129A7A", "Freeside", None),
    ("STR", "118F61", "The Strip", None),
    ("WGS", "116F16", "White Glove Society", None),
    ("BMR", "0FFAE8", "Boomers", None),
]
DROP_INFAMY = 20

# 0.2: job-based renown, from the game's own misc stats (the Pip-Boy's General Stats), history included:
# (code, profession, [(stat name, weight)])
PROFESSIONS = [
    ("MRC", "Mercenary", [("People Killed", 1)]),
    ("SCV", "Scavenger", [("Locations Discovered", 2)]),
    ("TRD", "Trader", [("Barter Amount Traded", 0.01)]),
    ("DOC", "Doctor", [("Doctor Bags Used", 5)]),
    ("THF", "Thief", [("Pockets Picked", 2), ("Locks Picked", 1), ("Computers Hacked", 1)]),
    ("GMB", "Gambler", [("Blackjack Games Played", 0.5), ("Roulette Games Played", 0.5),
                        ("Slots Games Played", 0.25), ("Caravan Games Won", 2)]),
    ("MCH", "Mechanic", [("Items Repaired", 1), ("Weapon Modifications", 2), ("Weapons Created", 1),
                         ("Items Crafted", 0.5)]),
]
# 0.3: perks a script can do: tracked skill bonuses, on while the condition holds (never stacked).
# (id, name, condition (gek expression), what people get, [(actor value, amount)])
BOONS = [
    ("HAG", "Haggler", '(player.AuxVarGetFlt "PRkTRD") >= 2', "Trader, Known", [("Barter", 5)]),
    ("HGN", "Hired Gun", '(player.AuxVarGetFlt "PRkMRC") >= 2', "Mercenary, Known", [("Guns", 5), ("MeleeWeapons", 5)]),
    ("LFN", "Light Fingers", '(player.AuxVarGetFlt "PRkTHF") >= 2', "Thief, Known", [("Sneak", 5)]),
    ("TNK", "Tinker", '(player.AuxVarGetFlt "PRkMCH") >= 2', "Mechanic, Known", [("Repair", 5)]),
    ("TFC", "Trusted Face", '(player.GetAV Karma) >= 750', "standing: Hero", [("Speech", 10)]),
    ("LWF", "Lone Wolf", '(player.AuxVarGetFlt "PRhated") >= 3', "standing: Outcast", [("Survival", 10)]),
]

# 0.4: renown pays XP (a lot): per renown point, and big at each rank. Scripted RewardXP gets GrimOut's quest rate
# (Stewie fXPMultiplier 1.75), so the player sees 1.75x these.
XP_PER_RENOWN = 4
# The per-point XP stops at Legend (user, 2026-12-10: 330,000 caps traded paid 60,558 XP in one go): renown keeps
# counting, but only the points up to the last rank pay.
XP_RENOWN_CAP = 300
RANK_XP = [150, 350, 700, 1400, 2800]

# renown needed for each rank, and what people say when you reach it
RANKS = [(10, "Green", "You're starting to get work as a {p}."),
         (30, "Known", "Word is getting around: you're a {p} people have heard of."),
         (75, "Respected", "{p} work comes to you now. People ask for you by name."),
         (150, "Renowned", "Your name carries weight as a {p}."),
         (300, "Legend", "The wasteland tells stories about you, the {p}.")]
LIMIT_WORDS = {-750: "Very Evil", -250: "Evil", 750: "Very Good", 250: "Good"}

SCRIPT = "gr_professions.txt"
SCRIPT_TEXT = r"""; Professions: hook the pause menu, check standing every few seconds (acts once per game hour), check compiles.
SetOnMenuOpenEventHandler (CompileScript "PROF\Open.gek") 1 1013
SetGameMainLoopCallback (CompileScript "PROF\Tick.gek") 1 600 1
Call (CompileScript "PROF\Diag.gek")
"""
LOAD = "ln_professions.txt"
LOAD_TEXT = r"""; Professions: on every load and new game, start the hour clock from now (no catch-up for time not played).
Call (CompileScript "PROF\Load.gek")
"""


def rules_gek():
    out = ["; Once a game hour (from Tick.gek): karma windows. fEl = game days since the last check.",
           "float fEl", "float fKarma", "float fGrace", "float fOut", "ref rRep", "",
           "Begin Function {fEl}",
           '    if eval (AuxStringMapGetFlt "PROF" "off") == 1',
           "        return",
           "    endif",
           '    let fGrace := AuxStringMapGetFlt "PROF" "grace"',
           "    if fGrace < 1",
           "        let fGrace := 3",
           "    endif",
           "    let fKarma := player.GetAV Karma"]
    for code, fid, name, rule in FACTIONS:
        if rule is None:
            continue
        side, k = rule
        cond = f"fKarma <= {k}" if side == "below" else f"fKarma >= {k}"
        out += [f"    ; {name}: drops you at {LIMIT_WORDS[k]}",
                f'    let rRep := GetFormFromMod "FalloutNV.esm" "{fid}"',
                f"    if {cond}",
                f'        let fOut := (player.AuxVarGetFlt "PRo{code}") + fEl',
                f'        player.AuxVarSetFlt "PRo{code}" fOut',
                f'        if eval fOut >= fGrace && (player.AuxVarGetFlt "PRd{code}") == 0',
                f"            AddReputation rRep 1 {DROP_INFAMY}",
                f'            player.AuxVarSetFlt "PRd{code}" 1',
                f'            MessageEx "%n won\'t work with someone like you anymore." rRep',
                "        endif",
                "    else",
                f'        player.AuxVarSetFlt "PRo{code}" 0',
                f'        player.AuxVarSetFlt "PRd{code}" 0',
                "    endif"]
    out += ["End", ""]
    return "\n".join(out)


def standing_gek():
    out = ["; What people take you for: karma tier + Wildcard / Outcast. Message when it changes; fills the MCM lines.",
           "float fKarma", "int iTier", "int iHated", "int iWild", "ref rRep", "ref rNCR", "ref rCL",
           "string_var sStand", "string_var sOld", "string_var sLine", "",
           "Begin Function {}",
           "    if eval (IsFormValid (player.GetParentCell)) == 0",
           "        return",
           "    endif",
           "    let fKarma := player.GetAV Karma"]
    # vanilla: Very Evil <= -750, Evil <= -250, Neutral below 250, Good below 750, Very Good from 750
    out += ["    if fKarma <= -750", '        let sStand := "Monster"',
            "    elseif fKarma <= -250", '        let sStand := "Hardened"',
            "    elseif fKarma < 250", '        let sStand := "Drifter"',
            "    elseif fKarma < 750", '        let sStand := "Decent"',
            "    else", '        let sStand := "Hero"', "    endif"]
    out += ['    let rNCR := GetFormFromMod "FalloutNV.esm" "0F43DE"',
            '    let rCL := GetFormFromMod "FalloutNV.esm" "0F43DD"',
            "    let iWild := 0",
            "    if eval (GetReputation rNCR 0) >= 20 && (GetReputation rCL 0) >= 20",
            "        let iWild := 1",
            "    endif",
            "    let iHated := 0"]
    for n, (code, fid, name, rule) in enumerate(FACTIONS, 1):
        limit = "karma doesn't matter" if rule is None else f"drops you at {LIMIT_WORDS[rule[1]]}"
        out += [f'    let rRep := GetFormFromMod "FalloutNV.esm" "{fid}"',
                f"    if eval (GetReputation rRep 1) >= {DROP_INFAMY}",
                "        let iHated += 1",
                "    endif",
                f'    let sLine := sv_Construct "%n: fame %g, infamy %g ({limit})" rRep (GetReputation rRep 0) (GetReputation rRep 1)',
                f'    AuxStringMapSetStr "PROF" "f{n}" (sLine)']
    out += ["    if iWild",
            '        let sStand := sStand + ", Wildcard"',
            "    endif",
            "    if iHated >= 3",
            '        let sStand := sStand + ", Outcast"',
            "    endif",
            '    player.AuxVarSetFlt "PRhated" iHated',
            '    let sLine := sv_Construct "Standing: %z" sStand',
            '    AuxStringMapSetStr "PROF" "s1" (sLine)',
            '    let sLine := sv_Construct "Karma: %.0f" fKarma',
            '    AuxStringMapSetStr "PROF" "s2" (sLine)',
            '    let sOld := player.AuxVarGetStr "PRStand"',
            "    if eval (sv_Length sOld) > 0 && (sv_Compare sOld sStand) != 0",
            '        MessageEx "People are starting to see you as: %z." sStand',
            "    endif",
            '    player.AuxVarSetStr "PRStand" (sStand)',
            "End", ""]
    return "\n".join(out)


def boons_gek():
    out = ["; 0.3 perks a script can do: skill bonuses that are on while you qualify. Each is applied once and removed",
           "; exactly (player aux var PRb<id> = 1 while applied), so they never stack.",
           "int iOn", "int iOff", "", "Begin Function {}",
           "    if eval (IsFormValid (player.GetParentCell)) == 0",
           "        return",
           "    endif",
           '    let iOff := AuxStringMapGetFlt "PROF" "noboon"']
    for n, (bid, name, cond, who, avs) in enumerate(BOONS, 1):
        gives = ", ".join(f"{av.replace('MeleeWeapons', 'Melee Weapons')} +{amt}" for av, amt in avs)
        out += [f"    ; {name} ({who}): {gives}",
                "    let iOn := 0",
                f"    if eval {cond}",
                "        let iOn := 1",
                "    endif",
                "    if iOff",
                "        let iOn := 0",
                "    endif",
                f'    if eval iOn && (player.AuxVarGetFlt "PRb{bid}") == 0']
        out += [f"        player.ModAV {av} {amt}" for av, amt in avs]
        out += [f'        player.AuxVarSetFlt "PRb{bid}" 1',
                f'        MessageEx "Perk: {name} ({who}). {gives}."',
                f'    elseif eval iOn == 0 && (player.AuxVarGetFlt "PRb{bid}") == 1']
        out += [f"        player.ModAV {av} {-amt}" for av, amt in avs]
        out += [f'        player.AuxVarSetFlt "PRb{bid}" 0',
                f'        MessageEx "Perk lost: {name}."',
                "    endif",
                "    if iOn",
                f'        AuxStringMapSetStr "PROF" "p{n}" "{name} ({who}): {gives}. Active."',
                "    else",
                f'        AuxStringMapSetStr "PROF" "p{n}" "{name} ({who}): {gives}. Not yet."',
                "    endif"]
    out += ["End", ""]
    return "\n".join(out)


def renown_gek():
    out = ["; Job-based renown from the game's misc stats; rank-up messages; the Renown page and the 'known as' line.",
           "float fR", "float fS", "float fBest", "float fWas", "float fX", "int iRank", "int iOld", "int iQuiet", "int iXP",
           "string_var sLine", "string_var sBest", "string_var sProf", "",
           "Begin Function {}",
           "    if eval (IsFormValid (player.GetParentCell)) == 0",
           "        return",
           "    endif",
           "    let fBest := 0",
           '    let sBest := ""',
           "    ; the first check on a save sets the ranks quietly (your history), then says once what you're known for",
           "    let iQuiet := 0",
           '    if eval (player.AuxVarGetFlt "PRinit") == 0',
           "        let iQuiet := 1",
           "    endif"]
    for n, (code, prof, stats) in enumerate(PROFESSIONS, 1):
        out += [f"    ; {prof}", "    let fR := 0"]
        for st, w in stats:                     # vanilla 'set' parses the stat name natively
            out += [f'    set fS to GetPCMiscStat "{st}"', f"    let fR := fR + fS * {w}"]
        out += ["    let fR := Floor fR", "    let iRank := 0"]
        for i, (need, word, _) in enumerate(RANKS, 1):
            out += [f"    if fR >= {need}", f"        let iRank := {i}", "    endif"]
        out += [f'    let fWas := player.AuxVarGetFlt "PRv{code}"',
                "    let fX := fR",
                f"    if fX > {XP_RENOWN_CAP}",
                f"        let fX := {XP_RENOWN_CAP}",
                "    endif",
                f"    if fWas > {XP_RENOWN_CAP}",
                f"        let fWas := {XP_RENOWN_CAP}",
                "    endif",
                "    if fX > fWas && iQuiet == 0",
                f"        let iXP := Floor ((fX - fWas) * {XP_PER_RENOWN})",
                "        RewardXP iXP",
                "    endif",
                f'    player.AuxVarSetFlt "PRv{code}" fR',
                f'    let iOld := player.AuxVarGetFlt "PRk{code}"',
                "    if iRank > iOld && iQuiet == 0"]
        for i, (need, word, says) in enumerate(RANKS, 1):
            out += [f"        {'if' if i == 1 else 'elseif'} iRank == {i}",
                    f'            MessageEx "{says.format(p=prof)}"',
                    f"            RewardXP {RANK_XP[i - 1]}"]
        out += ["        endif",
                "    endif",
                f'    player.AuxVarSetFlt "PRk{code}" iRank']
        words = ["Unknown"] + [w for _, w, _ in RANKS]
        out += [f'    let sLine := sv_Construct "{prof}: %.0f" fR']
        for i, w in enumerate(words):
            out += [f"    {'if' if i == 0 else 'elseif'} iRank == {i}",
                    f'        let sLine := sLine + " ({w})"']
        out += ["    endif",
                f'    AuxStringMapSetStr "PROF" "r{n}" (sLine)',
                "    if fR > fBest",
                "        let fBest := fR",
                '        let sBest := "Known as: " + sLine',
                f'        let sProf := "{prof}"',
                "    endif"]
    out += ["    if fBest < 10",
            '        let sBest := "Known as: nobody in particular yet"',
            "    elseif iQuiet",
            '        MessageEx "Professions: around the wasteland, people know you as a %z." sProf',
            "    endif",
            '    player.AuxVarSetFlt "PRinit" 1',
            '    AuxStringMapSetStr "PROF" "s3" (sBest)',
            "End", ""]
    return "\n".join(out)


UDF = {
    "Tick.gek": """; Every 600 frames (gr_professions): once a game hour has passed, run the karma windows and the standing.
float fNow
float fLast
float fEl

Begin Function {}
    if eval (IsFormValid (player.GetParentCell)) == 0
        return
    endif
    let fNow := GameDaysPassed
    let fLast := PlayerREF.AuxVarGetFlt "*PRLast"
    if fLast <= 0
        PlayerREF.AuxVarSetFlt "*PRLast" fNow
        return
    endif
    let fEl := fNow - fLast
    if fEl < 0.0416
        return
    endif
    if fEl > 30
        let fEl := 30
    endif
    PlayerREF.AuxVarSetFlt "*PRLast" fNow
    Call (CompileScript "PROF\\Rules.gek") fEl
    Call (CompileScript "PROF\\Standing.gek")
    Call (CompileScript "PROF\\Renown.gek")
    Call (CompileScript "PROF\\Boons.gek")
End
""",
    "Load.gek": """; Loaded or new game: the hour clock starts from now (the *PRLast aux var isn't saved).
Begin Function {}
    PlayerREF.AuxVarSetFlt "*PRLast" GameDaysPassed
    Call (CompileScript "PROF\\Standing.gek")
    Call (CompileScript "PROF\\Renown.gek")
    Call (CompileScript "PROF\\Boons.gek")
End
""",
    "Open.gek": """; Pause menu opened: refresh the MCM page.
int iMenuID

Begin Function {iMenuID}
    if eval (IsFormValid (player.GetParentCell)) == 0
        return
    endif
    Call (CompileScript "PROF\\Standing.gek")
    Call (CompileScript "PROF\\Renown.gek")
    Call (CompileScript "PROF\\Boons.gek")
End
""",
    "Opts.gek": """; MCM setting changed: nothing to apply right away (the next hourly check uses it).
float fValue
int iMenu
int iSubmenu
int iOption
array_var aJSON

Begin Function {fValue, iMenu, iSubmenu, iOption, aJSON}
    Call (CompileScript "PROF\\Standing.gek")
End
""",
    "Diag.gek": """; Compile every Professions file with the console written to Professions-compile.txt in the game folder.
array_var aFiles
array_var aEl
ref rScript
int iBad
string_var sPath

Begin Function {}
    Console "scof Professions-compile.txt"
    let aFiles := GetFilesInFolder "NVSE\\user_defined_functions\\PROF" "*.gek"
    foreach aEl <- aFiles
        let sPath := "PROF\\" + (*aEl)
        let rScript := CompileScript (sPath)
        if eval (IsFormValid rScript) == 0
            PrintC "Professions: FAILED %z" sPath
            let iBad += 1
        endif
    loop
    PrintC "Professions: compile check done, %g failed" iBad
End
""",
}


def live(key):
    return {"auxStringMap": MAP, "key": key}


def head(title):
    return {"title": title, "type": 0, "enable": 1}


def call(name):
    return {"type": "file", "value": f"PROF\\{name}.gek"}


def pages():
    return {
        "Standing": [head(live("s1")), head(live("s3")), head(live("s2")), head(" "),
                     head("Factions drop you when you're too good or too evil for them,"),
                     head("after your karma has stayed past their limit for the grace period.")],
        "Factions": [head(live(f"f{n}")) for n in range(1, len(FACTIONS) + 1)],
        "Renown": [head(live(f"r{n}")) for n in range(1, len(PROFESSIONS) + 1)] +
                  [head(" "), head("Renown comes from the work you've done (your Pip-Boy's stats, your whole history)."),
                   head("Ranks: Green 10, Known 30, Respected 75, Renowned 150, Legend 300.")],
        "Perks": [head(live(f"p{n}")) for n in range(1, len(BOONS) + 1)] +
                 [head(" "), head("Perks come with your renown and standing, and go if you lose them."),
                  head("More perks (Master Merchant and others) come with the next version.")],
        "Settings": [
            {"title": "Factions ignore karma", "type": 5, "enable": 1, "call": call("Opts"),
             "mouse": "Turn the karma windows off: factions only react to what you do to them, like vanilla.",
             "vars": [{"auxStringMap": MAP, "key": "off", "default": 0}]},
            {"title": "No perks", "type": 5, "enable": 1, "call": call("Opts"),
             "mouse": "Switch the Professions perks off (their bonuses are removed right away). Do this before removing the mod.",
             "vars": [{"auxStringMap": MAP, "key": "noboon", "default": 0}]},
            {"title": "Grace period (game days)", "type": 2, "enable": 1, "call": call("Opts"),
             "mouse": "How long your karma can stay past a faction's limit before they drop you.",
             "vars": [{"auxStringMap": MAP, "key": "grace", "default": 3}],
             "scale": {"valueDecimal": 0, "valueIncrement": 1, "valueMin": 1, "valueMax": 14}},
        ],
    }


def menu_json():
    subs = {"0": {"listTitle": "", "pageTitle": "", "columns": 1, "enable": 1, "active": 1,
                  "options": {"1": head(f"{NAME} {VERSION}"),
                              "2": head("What you do for a living, and how the wasteland sees you."),
                              "3": head("0.4: standing, karma limits, job renown (with XP), first perks.")}}}
    for n, (title, opts) in enumerate(pages().items(), 1):
        subs[str(n)] = {"listTitle": title, "pageTitle": title, "columns": 1, "enable": 1,
                        "options": {str(i): o for i, o in enumerate(opts, 1)}}
    return {"modName": MAP, "displayName": NAME, "description": "How the wasteland sees you.",
            "saveFile": "Professions.ini", "minMCMVersion": 1.00, "minModVersion": 1.00, "submenus": subs}


README = f"""\
{NAME} {VERSION} (FOLM Project)

How the wasteland sees you. Esc > Mod Config > {NAME}.

- Factions drop you when you're too good or too evil for them. Karma limits: NCR, Brotherhood, Goodsprings,
  Primm and Novac at Very Evil; the Followers at Evil; Caesar's Legion, the Powder Gangers and the Great Khans at
  Very Good. Freeside, the Strip, the White Glove Society and the Boomers don't care about karma. When your karma
  stays past a limit for the grace period (3 game days), that faction cools on you once ({DROP_INFAMY} infamy)
  and you get a message. You win them back the normal way.
- Standing: Monster, Hardened, Drifter, Decent or Hero, plus Wildcard (both NCR and the Legion like you) and
  Outcast (3+ factions hate you). You get a message when it changes.
- Renown (0.2): what you're known for, from the work you've actually done (your Pip-Boy's General Stats, your
  whole history): Mercenary (people killed), Scavenger (places discovered), Trader (caps traded), Doctor (doctor's
  bags used), Thief (pockets and locks picked, terminals hacked), Gambler (casino games, Caravan wins), Mechanic
  (repairs, weapon mods, things built). Ranks Green, Known, Respected, Renowned, Legend, with a message as word
  gets around. Your best-known line of work shows with your standing.
- Renown pays XP (0.4): a little for every renown point up to Legend (300) and a lot at each rank (with GrimOut's quest rate:
  about 7 per point, and 262 / 612 / 1,225 / 2,450 / 4,900 at Green / Known / Respected / Renowned / Legend). The
  first check on a save is quiet, so your history sets your ranks without paying out.
- Perks (0.3), earned not picked: Haggler (Trader, Known: Barter +5), Hired Gun (Mercenary, Known: Guns and
  Melee +5), Light Fingers (Thief, Known: Sneak +5), Tinker (Mechanic, Known: Repair +5), Trusted Face (Hero:
  Speech +10), Lone Wolf (Outcast: Survival +10). They go if you lose the rank or the standing.
- The MCM shows your standing, karma and every faction's fame, infamy and karma limit, your renown and perks.

Before removing the mod: switch "No perks" on in its Settings page, so the skill bonuses come off.

No plugin: safe to add to or remove from a save. Needs: xNVSE, JIP LN NVSE, The Mod Configuration Menu,
MCM Extender. If something doesn't work, send Professions-compile.txt and nvse.log from the game folder.
"""


def udfs():
    """Every handler, by file name (CoreOut's builder takes these too: Professions is part of CoreOut)."""
    udf = dict(UDF)
    udf["Rules.gek"] = rules_gek()
    udf["Standing.gek"] = standing_gek()
    udf["Renown.gek"] = renown_gek()
    udf["Boons.gek"] = boons_gek()
    return udf


def main():
    out = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/FOLM-uploads/build/professions")
    udf = udfs()
    files = {f"NVSE/plugins/Scripts/{SCRIPT}": SCRIPT_TEXT, f"NVSE/plugins/Scripts/{LOAD}": LOAD_TEXT,
             "MCM/Professions.json": json.dumps(menu_json(), indent=1), f"{NAME} README.txt": README}
    for fn, text in udf.items():
        files[f"NVSE/user_defined_functions/PROF/{fn}"] = text
    for fn, text in files.items():
        for ref in re.findall(r'PROF\\\\?(\w+)\.gek', text):
            assert ref + ".gek" in udf, f"{fn} calls missing {ref}.gek"
    for rel, text in files.items():
        if rel.endswith((".gek", ".txt")) and "README" not in rel:
            old.check(text)
        path = os.path.join(out, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\r\n" if not rel.endswith(".json") else "\n") as f:
            f.write(text)
    zpath = os.path.join(os.path.dirname(out.rstrip("/")), f"Professions-{VERSION}.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            zf.write(os.path.join(out, *rel.split("/")), rel)
    print(f"built {out}\n  {zpath}  ({len(files)} files)")


if __name__ == "__main__":
    main()
