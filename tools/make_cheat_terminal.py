#!/usr/bin/env python3
"""Build "FOLM Cheat Terminal": the RobCo cheat menu as a page in the pause menu's Mod Configuration
(MCM Extender), instead of the holotape's pop-up boxes. No plugin, no item: Esc > Mod Config >
RobCo Cheat Terminal.

How it fits together (no GECK):
  - MCM/FOLMCheat.json: the page layout, written below (PAGES). MCM Extender reads it at game start
    and draws it. Every changing text (item names, page headers, quest state) and every value
    (sliders, toggles) points at a JIP string map, "FOLMCheat", so the page is live without
    rewriting the JSON.
  - NVSE/user_defined_functions/FOLMCheat/*.gek: the handlers. MCM Extender calls one per page
    ("call": file) with (value, menu, submenu, option, json); each changes the game and refreshes
    its page's string-map entries. Open.gek fills everything when the pause menu opens; Close.gek
    does what has to wait for the game (travel, opening an inventory).
  - gr_folm_cheat_terminal.txt: once per game start, hooks the pause menu's open/close and runs
    Diag.gek, which recompiles every handler with the console written to FOLMCheat-compile.txt in
    the game folder: the game prints compile errors only to the console.

Templates: tools/cheat_terminal/*.gek, plus the shared ones taken from tools/cheat_holotape/
(SHARED). Requires: xNVSE, JIP LN, JohnnyGuitar, ShowOff, UIO, MCM + MCM Extender 1.6.

usage: tools/make_cheat_terminal.py [OUT_DIR] [--family PREFIX]   (default ~/FOLM-uploads/build/cheat-terminal)
  --family PREFIX: add a fifth item source for every plugin whose name starts with PREFIX, so a big mod family's
  items don't fill "Other mods". Off by default.
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_cheat_holotape as old  # noqa: E402  (tables: SrcOf, GetStat, SetStat, StatName; check())

VERSION = "0.7-test"
NAME = "RobCo Cheat Terminal"
FAMILY = None  # --family PREFIX (see the usage above)
DISPLAY = NAME  # the menu entry's name; CoreOut ships it as "CoreOut Cheat Terminal" (make_coreout.py)
LEVEL_MAX = 50  # the Level slider's top; CoreOut raises the level cap to 100
TEMPLATES = os.path.join(HERE, "cheat_terminal")
SHARED = ["CatWeap", "CatArmo", "CatAid", "CatMisc", "IsMoney", "PrepIng", "Repair", "PerkMenu",
          "LevelTo", "KarmaSet"]
SCRIPT = "gr_folm_cheat_terminal.txt"
SECTIONS = ["Weapons", "Weapon mods", "Ammo", "Armor & Clothing", "Aid", "Misc"]
CATS = [old.CATS[0], ["Weapon mods"], ["Ammo"], old.CATS[2], old.CATS[3], old.CATS[4]]
QTYS = [1, 5, 10, 25, 50, 100, 250, 1000]
MAP = "FOLMCheat"

SCRIPT_TEXT = r"""; FOLM Cheat Terminal: hook the pause menu, then check every handler compiles.
SetOnMenuOpenEventHandler (CompileScript "FOLMCheat\Open.gek") 1 1013
SetOnMenuCloseEventHandler (CompileScript "FOLMCheat\Close.gek") 1 1013
Call (CompileScript "FOLMCheat\Diag.gek")
"""


# ---------- the page ----------
def live(key):
    return {"auxStringMap": MAP, "key": key}


def head(title):
    return {"title": title, "type": 0, "enable": 1}


def live_head(key):
    return {"title": live(key), "type": 0, "enable": 1}


def button(title, call, mouse=""):
    return {"title": title, "type": 5, "enable": 1, "mouse": mouse, "call": call,
            "vars": [{"auxStringMap": MAP + "B", "key": "b", "default": 0}]}


def choice(title, strings, key, call, mouse="", keep=True):
    """A list option. keep: the choice is a setting shown as chosen; else a one-off action."""
    return {"title": title, "type": 1, "enable": 1, "mouse": mouse, "call": call, "strings": strings,
            "vars": [{"auxStringMap": MAP if keep else MAP + "B", "key": key, "default": 0}]}


def slider(title, key, lo, hi, call, step=1, mouse=""):
    return {"title": title, "type": 2, "enable": 1, "mouse": mouse, "call": call,
            "vars": [{"auxStringMap": MAP, "key": key}],
            "scale": {"valueDecimal": 0, "valueIncrement": step, "valueMin": lo, "valueMax": hi}}


def toggle(title, key, call, mouse=""):
    return {"title": title, "type": 5, "enable": 1, "mouse": mouse, "call": call,
            "vars": [{"auxStringMap": MAP, "key": key, "default": 0}]}


def nav(hdr, call):
    """Previous / Next for a list; hidden while the list fits on one page (PageHdr.gek sets hdr + "n")."""
    out = [button("< Previous page", call), button("Next page >", call)]
    for o in out:
        o["enable"] = live(hdr + "n")
    return out


def slots(pre, n, call, kind="button", strings=None, mouse=""):
    out = []
    for k in range(n):
        if kind == "button":
            o = button(live(f"{pre}t{k}"), call, mouse)
        else:
            o = choice(live(f"{pre}t{k}"), strings, f"{pre}a{k}", call, mouse, keep=False)
        o["enable"] = live(f"{pre}e{k}")
        out.append(o)
    return out


def call(name):
    return {"type": "file", "value": f"FOLMCheat\\{name}.gek"}


def pages():
    c = {n: call(n) for n in ["Items", "Char", "Perks", "Chal", "Rep", "Quests", "World", "Tele", "Comp"]}
    p = {}
    p["Items"] = [
        choice("Source", ["Everything", "Fallout 3", "New Vegas", "Other mods"] + ([FAMILY] if FAMILY else []), "src",
               c["Items"], "Which game's items to list. 'Other mods' is everything not from the base games or DLC"
               + (f"; '{FAMILY}' is every plugin whose name starts with {FAMILY}." if FAMILY else ".")),
        choice("Section", SECTIONS, "sec", c["Items"]),
        choice("Category", [live(f"cn{j}") for j in range(13)], "cat", c["Items"]),
        choice("Quantity", [f"x{q}" for q in QTYS], "qty", c["Items"],
               "How many you get per click. Weapons also come with 50 rounds."),
        live_head("ihdr"),
        *nav("ihdr", c["Items"]),
        button("Get everything on this page", c["Items"]),
    ] + slots("i", 28, c["Items"], mouse="Click to add it to your inventory.")
    p["Character"] = [
        head("Level"),
        slider("Level", "lvl", 1, LEVEL_MAX, c["Char"], mouse="Levels only go up; capped at the game's level cap."),
        button("Add 1,000 XP", c["Char"]),
        choice("Add caps", ["100", "1,000", "10,000", "100,000"], "caps", c["Char"], keep=False),
        button("Open the level-up perk screen", c["Char"]),
        head("S.P.E.C.I.A.L."),
    ] + [slider(name, f"s{i}", 1, 10, c["Char"]) for i, (_, name) in enumerate(old.STATS[:7])] + [
        head("Skills"),
    ] + [slider(name, f"s{i + 7}", 0, 100, c["Char"]) for i, (_, name) in enumerate(old.STATS[7:])] + [
        head("Health"),
        button("Heal & repair everything", c["Char"]),
        button("Cure addictions", c["Char"]),
        toggle("Pause Hardcore needs", "hc", c["Char"],
               "Hunger, thirst and sleep stop changing. Hardcore mode itself is in Settings > Gameplay."),
    ]
    p["Perks"] = [
        choice("Show", ["Perks to add", "My perks (click to remove)"], "pmode", c["Perks"]),
        live_head("phdr"),
        *nav("phdr", c["Perks"]),
    ] + slots("p", 32, c["Perks"])
    p["Challenges"] = [
        choice("Show", ["Open challenges", "Every challenge (locked ones too)"], "chmode", c["Chal"]),
        choice("Click adds", ["Finish it", "+1", "+10"], "chadd", c["Chal"],
               "Progress a click adds. The game pays the reward as if you played it (XP, perks, CoreOut's ranks)."),
        live_head("chhdr"),
        *nav("chhdr", c["Chal"]),
    ] + slots("h", 30, c["Chal"], mouse="Click to add progress; a locked challenge is unlocked first.")
    p["Karma & Reputation"] = [
        slider("Karma", "karma", -1000, 1000, c["Rep"], 50,
               "Very Evil -1000 ... Evil -250 ... Neutral ... Good 250 ... Very Good 750+"),
        head("Reputation: pick a change for a faction"),
        live_head("rhdr"),
        *nav("rhdr", c["Rep"]),
    ] + slots("r", 31, c["Rep"], "choice",
              ["Fame +10", "Fame +50", "Infamy +10", "Infamy +50", "Clear fame", "Clear infamy"])
    p["Quests"] = [
        choice("Show", ["Quest log", "Completed", "Every quest"], "qmode", c["Quests"]),
        live_head("qsel"),
        live_head("qobj"),
        choice("Objective", ["Go to it", "Bring its target to me", "Mark it complete", "Show the next one",
                             "Make this the active quest"], "qact", c["Quests"], keep=False),
        toggle("Allow quest changes (save first!)", "qarm", c["Quests"],
               "Quests can break when steps are skipped. Save first, then turn this on."),
        choice("Quest", ["Complete it", "Fail it", "Restart it", "Stop it", "Start it"], "qrisk",
               c["Quests"], keep=False),
        slider("Set stage", "qstage", 0, 255, c["Quests"], 5, "Needs 'Allow quest changes'."),
        live_head("qhdr"),
        *nav("qhdr", c["Quests"]),
    ] + slots("q", 26, c["Quests"], mouse="Click to select it; its controls are at the top.")
    p["World"] = [
        slider("Time of day (hour)", "hour", 0, 23, c["World"]),
        head("Weather"),
        choice("Weathers from", ["Fallout 3", "New Vegas", "Mods"], "wsrc", c["World"]),
        toggle("Keep the picked weather", "wlock", c["World"], "On: it stays until 'Back to normal'."),
        button("Back to normal weather", c["World"]),
        live_head("whdr"),
        *nav("whdr", c["World"]),
    ] + slots("w", 28, c["World"])
    p["Teleport"] = [
        button("Mark here", c["Tele"], "Remembers this spot (saved with your game)."),
        button("Return to mark", c["Tele"], "Travels when you close the menu."),
        live_head("mark"),
        button("Reveal all map markers here", c["Tele"], "Shows them on the map and allows fast travel."),
        live_head("thdr"),
        *nav("thdr", c["Tele"]),
    ] + slots("t", 29, c["Tele"], mouse="Travels there when you close the menu.")
    p["Companions & Target"] = [
        live_head("tgt"),
        choice("Target", ["Unlock", "Resurrect", "Kill", "Bring to me", "Open inventory"], "tact",
               c["Comp"], "What was under your crosshair when you opened the menu.", keep=False),
        head("Companions"),
    ] + slots("c", 8, c["Comp"], "choice", ["Heal", "Call to me", "Can't die", "Can die", "Open inventory"])
    return p


def menu_json():
    subs = {"0": {"listTitle": "", "pageTitle": "", "columns": 1, "enable": 1, "active": 1, "options": {
        "1": head(f"{DISPLAY} {VERSION}"),
        "2": head("Pick a page on the left. Changes happen at once."),
        "3": head("Travel and inventories happen when you close the menu."),
        "4": head("Quest changes need 'Allow quest changes': save first."),
    }}}
    for n, (title, opts) in enumerate(pages().items(), 1):
        assert len(opts) <= 36, (title, len(opts))
        subs[str(n)] = {"listTitle": title, "pageTitle": title, "columns": 1, "enable": 1,
                        "options": {str(i): o for i, o in enumerate(opts, 1)}}
    assert len(subs) <= 11
    return {"modName": "FOLMCheat", "displayName": DISPLAY, "description": "FOLM's cheat menu.",
            "saveFile": "FOLMCheat.ini", "minMCMVersion": 1.00, "minModVersion": 1.00,
            "submenus": subs}


# ---------- handlers ----------
def cat_name():
    branch = old.chain("iB", [(i, [f'let s := "{b}"']) for i, b in enumerate(SECTIONS)], "        ")
    cases = [(i, [old.chain("iC", [(j, [f'let s := "{x}"']) for j, x in enumerate(cats)], "")])
             for i, cats in enumerate(CATS)]
    return f"""; Name of a section (iC = -1) or of one of its categories ("" past the end).
int iB
int iC
string_var s

Begin Function {{iB, iC}}
    let s := ""
    if iC < 0
{branch}
    else
{old.chain("iB", cases, "        ")}
    endif
    SetFunctionValue s
End
"""


def udfs():
    out = {}
    for fn in sorted(os.listdir(TEMPLATES)):
        if fn.endswith(".gek"):
            out[fn] = open(os.path.join(TEMPLATES, fn)).read()
    for name in SHARED:
        text = open(os.path.join(old.TEMPLATES, name + ".gek")).read()
        assert name + ".gek" not in out, name
        out[name + ".gek"] = text
    # CatAid's first check was for the holotape item, which no longer exists.
    out["CatAid.gek"] = re.sub(r'    if eval rForm == \(GetFormFromMod "@ESP@" "000800"\)\n        return\n    endif\n',
                               "", out["CatAid.gek"])
    # Two-letter ref names can clash with a command name and then fail to compile at runtime ("rW" did).
    out["CatAid.gek"] = re.sub(r"\brS\b", "rSnd", re.sub(r"\brE\b", "rEff", out["CatAid.gek"]))
    gen = old.generated()
    for name in ["SrcOf.gek", "GetStat.gek", "SetStat.gek", "StatName.gek"]:
        out[name] = gen[name]
    # --family: one mod family gets its own source (4th group) so its items don't fill "Other mods" (user, 2026-11-30).
    # New cache key: saves made with 0.7 cached those plugins as "Mods".
    src = out["SrcOf.gek"].replace('"*FCG"', '"*FCS"')
    anchor = "    endif\n    player.AuxVarSetFlt (sKey) f\n"
    assert src.count(anchor) == 1 and src.count('"*FCS"') == 1, "SrcOf layout changed"
    if FAMILY:
        assert re.fullmatch(r"[\w .'-]+", FAMILY), "--family: letters, digits, spaces, . ' - only"
        src = src.replace("0 Fallout 3, 1 New Vegas, 2 Mods", f"0 Fallout 3, 1 New Vegas, 2 Mods, 3 {FAMILY}")
        src = src.replace(anchor, f'    elseif eval (sv_Find "{FAMILY}" sN) == 0\n        let f := 4\n' + anchor)
    out["SrcOf.gek"] = src
    out["CatName.gek"] = cat_name()
    for fn, text in out.items():
        assert "@" not in text, fn
        for ref in re.findall(r'FOLMCheat\\(\w+)\.gek', text):
            assert ref + ".gek" in out, f"{fn} calls missing {ref}.gek"
    for o in json.dumps(menu_json()).split('"value": "FOLMCheat\\\\')[1:]:
        assert o.split(".gek")[0] + ".gek" in out, o[:30]
    return out


README = f"""\
{NAME} {VERSION} (FOLM Project)

A cheat menu in the pause menu: Esc > Mod Config > {NAME}. Items (by game, section and
category; one click each), Character (level, S.P.E.C.I.A.L., skills, heal, addictions, Hardcore
needs), Perks (add any, remove yours), Challenges (finish one or add progress), Karma & Reputation, Quests (go to / bring the objective,
complete, set stage; risky changes need a switch), World (time, weather), Teleport (map markers,
mark & return), Companions & Target.

Needs: xNVSE, JIP LN NVSE, JohnnyGuitar NVSE, ShowOff NVSE, UI Organizer, The Mod Configuration
Menu, MCM Extender. No plugin of its own. The Challenges page also needs itr-nvse (ModChallenge) on
the original game; NVForever has it built in.

If something doesn't work, send FOLMCheat-compile.txt from the game folder (it lists any handler
the game couldn't compile) and nvse.log.
"""


def files():
    """Every file of the build, by its path in the mod folder (CoreOut ships the same ones: make_coreout.py)."""
    out = {f"NVSE/plugins/Scripts/{SCRIPT}": SCRIPT_TEXT, "MCM/FOLMCheat.json": json.dumps(menu_json(), indent=1)}
    for fn, text in udfs().items():
        out[f"NVSE/user_defined_functions/FOLMCheat/{fn}"] = text
    return out


def main():
    global FAMILY
    args = sys.argv[1:]
    if "--family" in args:
        i = args.index("--family")
        FAMILY = args[i + 1]
        del args[i:i + 2]
    out = os.path.expanduser(args[0] if args else "~/FOLM-uploads/build/cheat-terminal")
    built = files()
    built[f"{NAME} README.txt"] = README
    for rel, text in built.items():
        if rel.endswith((".gek", ".txt")) and "README" not in rel:
            old.check(text)
        path = os.path.join(out, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\r\n" if not rel.endswith(".json") else "\n") as f:
            f.write(text)
    zpath = os.path.join(os.path.dirname(os.path.dirname(out.rstrip("/"))), f"FOLM-Cheat-Terminal-{VERSION}.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in built:
            zf.write(os.path.join(out, *rel.split("/")), rel)
    print(f"built {out}\n  {zpath}  ({len(built)} files)")


if __name__ == "__main__":
    main()
