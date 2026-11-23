#!/usr/bin/env python3
"""Build "FOLM Cheat Holotape": a weightless holotape in Aid that opens a RobCo terminal-style
cheat menu (Items, Character) when used, and comes straight back.

No GECK: the plugin holds the item (an ALCH with a do-nothing effect, so the Pip-Boy lets you use
it) and a container for "Open whole category". The logic is JIP script-runner files plus xNVSE
user-defined functions (.gek), compiled by the game at start-up:
  - gr_: register the use handlers; ln_: give the holotape on every load / new game;
  - tools/cheat_holotape/*.gek: the menus, hand-written (see the README there);
  - generated() below: the tables (file groups, category names, quantities, stats).
The name starts with "[" (Skipper's tip): the Pip-Boy sorts names in lower case and "[" comes
before every letter, so it sits at the top of Aid without looking as loud as "!".

usage: tools/make_cheat_holotape.py [OUT_DIR]   (default ~/FOLM-uploads/build/cheat-holotape)
"""
import os
import re
import struct
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from folm_core.esp import Plugin, Record, Group, Subrecord, build_subrecords  # noqa: E402

VERSION = "0.6-test"
ESP = "FOLM Cheat Holotape.esp"
TAPE_ID = 0x01000800
BOX_ID = 0x01000801                  # CONT for "Open whole category"
NAME = "[RobCo Cheat Holotape]"
RESTORE_HEALTH = 0x0000014E          # FalloutNV.esm MGEF; used with magnitude 0 = no effect
SCRIPT = "gr_folm_cheat_holotape.txt"        # once per game start: the use handler
LOAD_SCRIPT = "ln_folm_cheat_holotape.txt"   # every save load and new game: hand out the holotape


def z(s):
    return s.encode("cp1252") + b"\0"


def build_plugin(path):
    subs = [
        Subrecord(b"EDID", z("FOLMCheatHolotape")),
        Subrecord(b"OBND", struct.pack("<6h", -3, -4, 0, 3, 4, 1)),
        Subrecord(b"FULL", z(NAME)),
        Subrecord(b"MODL", z("Clutter\\Holodisk\\Holodisk01.NIF")),
        Subrecord(b"ICON", z("Interface\\Icons\\PipboyImages\\Items\\item_holotap.dds")),
        Subrecord(b"ETYP", struct.pack("<i", -1)),
        Subrecord(b"DATA", struct.pack("<f", 0.0)),                     # weight
        # value, flags (No Auto-Calc), withdrawal effect, addiction chance, consume sound
        Subrecord(b"ENIT", struct.pack("<iB3sIfI", 0, 0x01, b"\0" * 3, 0, 0.0, 0)),
        Subrecord(b"EFID", struct.pack("<I", RESTORE_HEALTH)),
        # magnitude, area, duration, type (self), actor value (none)
        Subrecord(b"EFIT", struct.pack("<IIIIi", 0, 0, 0, 0, -1)),
    ]
    g = Group(b"ALCH", 0, 0, 0, 0, 0)
    g.children.append(Record(b"ALCH", 0, TAPE_ID, 0, 15, 0, build_subrecords(subs)))
    # "Open whole category": a temporary footlocker placed at the player, filled, opened, deleted.
    box = [
        Subrecord(b"EDID", z("FOLMCheatSupplyCache")),
        Subrecord(b"OBND", b"\0" * 12),
        Subrecord(b"FULL", z("RobCo Supply Cache")),
        Subrecord(b"MODL", z("Clutter\\Footlocker\\Footlocker01.NIF")),
        Subrecord(b"DATA", struct.pack("<Bf", 0, 0.0)),               # flags, weight
    ]
    c = Group(b"CONT", 0, 0, 0, 0, 0)
    c.children.append(Record(b"CONT", 0, BOX_ID, 0, 15, 0, build_subrecords(box)))
    hdr = [Subrecord(b"HEDR", struct.pack("<fII", 1.34, 2, 0x802)), Subrecord(b"CNAM", b"FOLM\0"),
           Subrecord(b"SNAM", z(f"FOLM Cheat Holotape {VERSION}: a holotape that opens a cheat terminal.")),
           Subrecord(b"MAST", z("FalloutNV.esm")), Subrecord(b"DATA", b"\0" * 8)]
    Plugin(Record(b"TES4", 0, 0, 0, 15, 0, build_subrecords(hdr)), [g, c]).save(path)


UDF_DIR = "FOLMCheat"            # Data/NVSE/user_defined_functions/FOLMCheat/*.gek
# The game's compiler allows at most 512 characters inside one pair of brackets, so an inline
# lambda can't hold a real handler. Each handler is its own .gek file, compiled by xNVSE at
# start-up and fetched with CompileScript (the way MCM Extender does it).

SCRIPT_TEXT = f"""\
; FOLM Cheat Holotape {VERSION} by the FOLM Team (https://github.com/JuneXenvette/FOLM).
; Use "{NAME}" in Aid to open the cheat terminal. Needs xNVSE and JIP LN NVSE.
; The handlers live in NVSE\\user_defined_functions\\{UDF_DIR}\\.
ref rTape
let rTape := GetFormFromMod "{ESP}" "000800"
if IsFormValid rTape
    ; Two ways to hear the holotape being used; Trigger.gek makes sure the menu opens once.
    SetOnUseAidItemEventHandler (CompileScript "{UDF_DIR}\\OnUseAid.gek") 1 rTape
    SetEventHandler "OnActorEquip" (CompileScript "{UDF_DIR}\\OnUse.gek") "first"::PlayerRef "second"::rTape
    ; Container menu (1008) closed: if it was our supply cache, delete it and go back to the list.
    SetOnMenuCloseEventHandler (CompileScript "{UDF_DIR}\\BoxClosed.gek") 1 1008
    print "FOLM Cheat Holotape: ready"
else
    print "FOLM Cheat Holotape: {ESP} is not loaded"
endif
"""

LOAD_TEXT = f"""\
; FOLM Cheat Holotape {VERSION}: on every save load and new game, give the holotape if it's missing.
CallAfterSeconds 1 (CompileScript "{UDF_DIR}\\GiveTape.gek")
print "FOLM Cheat Holotape: checking for the holotape"
"""

TEMPLATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cheat_holotape")

FO3_FILES = ["Fallout3.esm", "Anchorage.esm", "ThePitt.esm", "BrokenSteel.esm", "PointLookout.esm",
             "Zeta.esm", "TaleOfTwoWastelands.esm"]
NV_FILES = ["FalloutNV.esm", "DeadMoney.esm", "HonestHearts.esm", "OldWorldBlues.esm",
            "LonesomeRoad.esm", "GunRunnersArsenal.esm", "CaravanPack.esm", "ClassicPack.esm",
            "MercenaryPack.esm", "TribalPack.esm"]
BRANCHES = ["Weapons", "Ammo", "Armor & Clothing", "Aid", "Misc"]
CATS = [
    ["Pistols", "Rifles", "Automatic", "Energy Pistols", "Energy Rifles", "Big Guns", "Launchers",
     "Grenades", "Mines", "Melee (one-handed)", "Melee (two-handed)", "Unarmed", "Thrown"],
    ["Ammo"],
    ["Light Armor", "Medium Armor", "Heavy Armor", "Power Armor", "Clothing", "Headwear", "Eyewear",
     "Masks & Mouth", "Gloves", "Backpacks & Extras"],
    ["Healing", "Chems", "Radiation", "Food", "Drinks", "Alcohol", "Magazines"],
    ["Junk & Crafting", "Keys & Passwords", "Notes & Holotapes", "Skill Books", "Currency",
     "Collectibles", "Quest Items", "Other"],
]
# Starting quantity per category (key = branch * 20 + category; Character = 100). Default 1.
QTY = {20: 100, 60: 5, 61: 5, 62: 5, 63: 10, 64: 10, 65: 10, 66: 10, 80: 25, 84: 1000, 100: 100}
STATS = [("Strength",) * 2, ("Perception",) * 2, ("Endurance",) * 2, ("Charisma",) * 2,
         ("Intelligence",) * 2, ("Agility",) * 2, ("Luck",) * 2,
         ("Barter",) * 2, ("EnergyWeapons", "Energy Weapons"), ("Explosives",) * 2, ("Guns",) * 2,
         ("Lockpick",) * 2, ("Medicine",) * 2, ("MeleeWeapons", "Melee Weapons"), ("Repair",) * 2,
         ("Science",) * 2, ("Sneak",) * 2, ("Speech",) * 2, ("Survival",) * 2, ("Unarmed",) * 2]


def chain(var, cases, indent="    "):
    """if var == k ... elseif ... endif, from [(k, [lines])]."""
    out = []
    for n, (k, lines) in enumerate(cases):
        out.append(f"{indent}{'if' if n == 0 else 'elseif'} {var} == {k}")
        out += [f"{indent}    {part}" for line in lines for part in line.split("\n")]
    out.append(f"{indent}endif")
    return "\n".join(out)


def generated():
    """The .gek files that are tables: written from the lists above."""
    g = {}
    fo3 = " || ".join(f'sN == "{m}"' for m in FO3_FILES)
    nv = " || ".join(f'sN == "{m}"' for m in NV_FILES)
    g["SrcOf.gek"] = f"""\
; Which group a form's file is in: 0 Fallout 3, 1 New Vegas, 2 Mods (cached per file).
ref rForm
int iIdx
float f
string_var sKey
string_var sN

Begin Function {{rForm}}
    let iIdx := GetSourceModIndex rForm
    let sKey := "*FCG" + $iIdx
    let f := player.AuxVarGetFlt (sKey)
    if f > 0
        SetFunctionValue (f - 1)
        return
    endif
    let sN := GetNthModName iIdx
    let f := 3
    if eval ({fo3})
        let f := 1
    elseif eval ({nv})
        let f := 2
    endif
    player.AuxVarSetFlt (sKey) f
    SetFunctionValue (f - 1)
End
"""
    branch_lines = chain("iB", [(i, [f'let s := "{b}"']) for i, b in enumerate(BRANCHES)], "        ")
    cat_cases = [(i, [chain("iC", [(j, [f'let s := "{c}"']) for j, c in enumerate(cats)], "")])
                 for i, cats in enumerate(CATS)]
    g["CatName.gek"] = f"""\
; Name of a branch (iC = -1) or of a category.
int iB
int iC
string_var s

Begin Function {{iB, iC}}
    let s := ""
    if iC < 0
{branch_lines}
    else
{chain("iB", cat_cases, "        ")}
    endif
    SetFunctionValue s
End
"""
    g["QtyDefault.gek"] = f"""\
; Starting quantity for a category key (branch * 20 + category; Character = 100).
int iKey
float f

Begin Function {{iKey}}
    let f := 1
{chain("iKey", [(k, [f"let f := {v}"]) for k, v in sorted(QTY.items())])}
    SetFunctionValue f
End
"""
    g["GetStat.gek"] = f"""\
; A SPECIAL stat (0..6) or skill (7..19), base value.
int i
float f

Begin Function {{i}}
    let f := 0
{chain("i", [(n, [f"let f := player.GetBaseAV {av}"]) for n, (av, _) in enumerate(STATS)])}
    SetFunctionValue f
End
"""
    g["SetStat.gek"] = f"""\
; Set a SPECIAL stat (0..6) or skill (7..19).
int i
float f

Begin Function {{i, f}}
{chain("i", [(n, [f"player.SetAV {av} f"]) for n, (av, _) in enumerate(STATS)])}
End
"""
    g["StatName.gek"] = f"""\
int i
string_var s

Begin Function {{i}}
    let s := ""
{chain("i", [(n, [f'let s := "{name}"']) for n, (_, name) in enumerate(STATS)])}
    SetFunctionValue s
End
"""
    return g


def udfs():
    """Every handler: the hand-written templates in tools/cheat_holotape/, plus the tables."""
    out = {}
    for fn in sorted(os.listdir(TEMPLATES)):
        if fn.endswith(".gek"):
            with open(os.path.join(TEMPLATES, fn)) as f:
                out[fn] = f.read().replace("@ESP@", ESP).replace("@VER@", VERSION)
    for fn, text in generated().items():
        assert fn not in out, fn
        out[fn] = text
    for fn, text in out.items():
        assert "@ESP@" not in text and "@VER@" not in text and "@T@" not in text, fn
        for ref in re.findall(r'FOLMCheat\\(\w+)\.gek', text):
            assert ref + ".gek" in out, f"{fn} calls missing {ref}.gek"
    return out


README = f"""\
FOLM Cheat Holotape {VERSION} (test build) - by the FOLM Team
https://github.com/JuneXenvette/FOLM

A weightless holotape at the top of your Aid items ("{NAME}"). Use it and a RobCo terminal opens;
the holotape comes straight back.

  Items      Fallout 3 / New Vegas / Mods (then which mod)
             -> Weapons / Ammo / Armor & Clothing / Aid / Misc -> category -> item
             Every item list has a Quantity button (kept per category, saved with the game) and
             "Open whole category", a box holding everything in the list: take what you want and
             close it, the box disappears.
             Weapons: take the weapon, weapon + ammo, ammo only, or its weapon mods.
             Ammo: shows which weapons use it. Armor: DT, "goes with" (same set), the full set,
             and Power Armor Training for power armor.
  Character  level +1 / +5, perk picker, caps, XP, SPECIAL, skills, heal & repair.

Needs: xNVSE, JIP LN NVSE (ShowOff xNVSE for the perk picker). Works with New Vegas and Tale of
Two Wastelands. Quest items are listed with a warning: adding one early can confuse its quest.

If something doesn't open: open the console (~) and look for "FOLM Cheat Holotape" lines, and
check nvse.log in the game folder for errors mentioning FOLMCheat.
"""


def main():
    out = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/FOLM-uploads/build/cheat-holotape")
    files = {}                                     # path inside the zip -> text (the plugin is bytes)
    files[f"NVSE/plugins/Scripts/{SCRIPT}"] = SCRIPT_TEXT
    files[f"NVSE/plugins/Scripts/{LOAD_SCRIPT}"] = LOAD_TEXT
    for fn, text in udfs().items():
        files[f"NVSE/user_defined_functions/{UDF_DIR}/{fn}"] = text
    files["FOLM Cheat Holotape README.txt"] = README
    for rel, text in files.items():
        check(text) if rel.endswith((".gek", ".txt")) and "README" not in rel else None
        path = os.path.join(out, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\r\n") as f:
            f.write(text)
    build_plugin(os.path.join(out, ESP))
    # ~/FOLM-uploads/build/cheat-holotape -> ~/FOLM-uploads/FOLM-Cheat-Holotape-<version>.zip
    zpath = os.path.join(os.path.dirname(os.path.dirname(out.rstrip("/"))), f"FOLM-Cheat-Holotape-{VERSION}.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:    # only what this build wrote
        for rel in list(files) + [ESP]:
            zf.write(os.path.join(out, *rel.split("/")), rel)
    print(f"built {out}\n  {zpath}")


def check(text):
    """Blocks must balance (if/endif, begin/end), and no bracket may hold more than the game's
    512-character limit (that limit is what broke 0.1: a whole handler inside one lambda)."""
    ifs = begins = 0
    for line in text.splitlines():
        s = line.split(";", 1)[0].strip().lower()
        if s.startswith("if ") or s.startswith("if("):
            ifs += 1
        elif s == "endif":
            ifs -= 1
        begins += s.count("begin function")
        if s.startswith("end)") or s == "end":
            begins -= 1
        assert ifs >= 0 and begins >= 0, line
    assert ifs == 0 and begins == 0, (ifs, begins)
    depth, start = 0, []
    for i, ch in enumerate(text):
        if ch == "(":
            start.append(i)
        elif ch == ")" and start:
            j = start.pop()
            assert i - j - 1 <= 512, f"bracket over 512 characters at: {text[j:j + 60]!r}"


if __name__ == "__main__":
    main()
