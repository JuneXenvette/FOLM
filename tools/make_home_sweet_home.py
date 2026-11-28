#!/usr/bin/env python3
"""Build "Home Sweet Home" (HSH): give your character a home in New Vegas or TTW, and a reason to
go back to it. No plugin, no GECK: an MCM page plus scripts, so it's safe to add to or remove from a
save (lift road weariness first: go home, or switch it off).

What it does:
  - Home: stand inside any place (a vanilla home, a room, a home from another mod) and pick it in
    Esc > Mod Config > Home Sweet Home. Coming back after a day or more away gives a quiet note
    ("Home. 4 days on the road.").
  - A night at home (sleep or wait 4+ hours there) mends crippled limbs and rests you fully. The
    first night gets its own note.
  - Record: days on the road, longest time away, homecomings, nights at home.
  - Hardcore switches (off by default): road weariness (-30 carry weight after N days away, until
    you get home) and break-ins (10+ days away: a chance someone took a third of the caps and ammo
    in your home's containers).

How it fits together:
  - MCM/HSH.json: the page (MCM Extender). Live lines and settings live in the "HSH" string map;
    each character's home and record are aux variables on the player, so they're saved with the save.
  - NVSE/user_defined_functions/HSH/*.gek: the handlers, from tools/home_sweet_home/.
  - gr_home_sweet_home.txt: once per game start, hooks the pause menu (refresh), load screens
    (coming home / leaving), the sleep/wait menu (nights at home), then runs Diag.gek, which writes
    any compile error to HSH-compile.txt in the game folder.

Requires: xNVSE, JIP LN NVSE, ShowOff NVSE, The Mod Configuration Menu, MCM Extender.
usage: tools/make_home_sweet_home.py [OUT_DIR]   (default ~/FOLM-uploads/build/home-sweet-home)
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_cheat_holotape as old  # noqa: E402  (check(): block balance + 512-char brackets)

VERSION = "0.1-test"
NAME = "Home Sweet Home"
MAP = "HSH"
TEMPLATES = os.path.join(HERE, "home_sweet_home")
SCRIPT = "gr_home_sweet_home.txt"
SCRIPT_TEXT = r"""; Home Sweet Home: hook the pause menu, load screens and sleep/wait, then check every handler compiles.
SetOnMenuOpenEventHandler (CompileScript "HSH\Open.gek") 1 1013
SetOnMenuCloseEventHandler (CompileScript "HSH\Arrive.gek") 1 1007
SetOnMenuOpenEventHandler (CompileScript "HSH\SleepOpen.gek") 1 1012
SetOnMenuCloseEventHandler (CompileScript "HSH\SleepClose.gek") 1 1012
Call (CompileScript "HSH\Diag.gek")
"""


def live(key):
    return {"auxStringMap": MAP, "key": key}


def head(title):
    return {"title": title, "type": 0, "enable": 1}


def call(name):
    return {"type": "file", "value": f"HSH\\{name}.gek"}


def button(title, gek, mouse=""):
    return {"title": title, "type": 5, "enable": 1, "mouse": mouse, "call": call(gek),
            "vars": [{"auxStringMap": MAP + "B", "key": "b", "default": 0}]}


def toggle(title, key, mouse=""):
    return {"title": title, "type": 5, "enable": 1, "mouse": mouse, "call": call("Opts"),
            "vars": [{"auxStringMap": MAP, "key": key, "default": 0}]}


def slider(title, key, lo, hi, default, mouse=""):
    return {"title": title, "type": 2, "enable": 1, "mouse": mouse, "call": call("Opts"),
            "vars": [{"auxStringMap": MAP, "key": key, "default": default}],
            "scale": {"valueDecimal": 0, "valueIncrement": 1, "valueMin": lo, "valueMax": hi}}


def pages():
    return {
        "Home": [
            head(live("hn")), head(live("ha")),
            head("A night at home (4+ hours of sleep or wait) mends limbs and rests you fully."),
            head(" "),
            button("Make this place my home", "Home",
                   "Stand inside the place: a house, a room, a shack. One home per character."),
            button("Forget my home", "Home", "Your record stays."),
        ],
        "Record": [head(live("r1")), head(live("r2")), head(live("r3"))],
        "Hardcore": [
            toggle("Road weariness", "wear",
                   "Too long away from home: -30 carry weight until you get back."),
            slider("Days before weariness", "wdays", 3, 30, 14),
            toggle("Break-ins", "brk",
                   "Away 10+ days: a chance someone got in and took a third of the caps and ammo "
                   "in your home's containers. 20% at 10 days, +5% a week, at most 60%."),
        ],
    }


def menu_json():
    subs = {"0": {"listTitle": "", "pageTitle": "", "columns": 1, "enable": 1, "active": 1,
                  "options": {"1": head(f"{NAME} {VERSION}"),
                              "2": head("Pick a home on the Home page. Everything is kept with each save."),
                              "3": head("Hardcore switches are off until you turn them on.")}}}
    for n, (title, opts) in enumerate(pages().items(), 1):
        subs[str(n)] = {"listTitle": title, "pageTitle": title, "columns": 1, "enable": 1,
                        "options": {str(i): o for i, o in enumerate(opts, 1)}}
    return {"modName": MAP, "displayName": NAME, "description": "A home for your character.",
            "saveFile": "HSH.ini", "minMCMVersion": 1.00, "minModVersion": 1.00, "submenus": subs}


def udfs():
    out = {fn: open(os.path.join(TEMPLATES, fn)).read()
           for fn in sorted(os.listdir(TEMPLATES)) if fn.endswith(".gek")}
    for fn, text in list(out.items()) + [(SCRIPT, SCRIPT_TEXT)]:
        for ref in re.findall(r'HSH\\(\w+)\.gek', text):
            assert ref + ".gek" in out, f"{fn} calls missing {ref}.gek"
    for o in json.dumps(menu_json()).split('"value": "HSH\\\\')[1:]:
        assert o.split(".gek")[0] + ".gek" in out, o[:30]
    # The Home page's button numbers are hard-coded in Home.gek.
    opts = [o.get("title") for o in pages()["Home"]]
    assert opts.index("Make this place my home") + 1 == 5 and opts.index("Forget my home") + 1 == 6
    return out


README = f"""\
{NAME} {VERSION} (FOLM Project)

Give your character a home, and a reason to go back to it. Esc > Mod Config > {NAME}.

- Home: stand inside any place (a vanilla home, a hotel room, a home from another mod) and pick it.
  Coming back after a day or more away gives a quiet note: "Home. 4 days on the road."
- A night at home (4+ hours of sleep or wait there) mends crippled limbs and rests you fully.
- Record: days on the road, longest time away, homecomings, nights at home.
- Hardcore switches, off by default:
  - Road weariness: after N days away (14 by default), -30 carry weight until you get home.
  - Break-ins: away 10+ days, a chance someone got in and took a third of the caps and ammo in
    your home's containers (20% at 10 days, +5% a week, at most 60%).

Works with New Vegas and Tale of Two Wastelands. Each character's home and record are saved with
the save. No plugin, so it's safe to add or remove mid-game; before removing it, go home or switch
road weariness off, so the carry weight comes back.

Needs: xNVSE, JIP LN NVSE, ShowOff NVSE, The Mod Configuration Menu, MCM Extender.

If something doesn't work, send HSH-compile.txt from the game folder (it lists any script the game
couldn't compile) and nvse.log.
"""


def main():
    out = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/FOLM-uploads/build/home-sweet-home")
    files = {f"NVSE/plugins/Scripts/{SCRIPT}": SCRIPT_TEXT,
             "MCM/HSH.json": json.dumps(menu_json(), indent=1),
             f"{NAME} README.txt": README}
    for fn, text in udfs().items():
        files[f"NVSE/user_defined_functions/HSH/{fn}"] = text
    for rel, text in files.items():
        if rel.endswith((".gek", ".txt")) and "README" not in rel:
            old.check(text)
        path = os.path.join(out, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\r\n" if not rel.endswith(".json") else "\n") as f:
            f.write(text)
    zpath = os.path.join(os.path.dirname(os.path.dirname(out.rstrip("/"))),
                         f"Home-Sweet-Home-{VERSION}.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            zf.write(os.path.join(out, *rel.split("/")), rel)
    print(f"built {out}\n  {zpath}  ({len(files)} files)")
    return out


if __name__ == "__main__":
    main()
