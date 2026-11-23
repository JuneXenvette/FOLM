#!/usr/bin/env python3
"""Build "Legion Expedition": Caesar's Legion slave-buying parties in the Capital Wasteland (TTW).

Three camps, each placed once beside a map marker: Paradise Falls, the Pitt's train yard and Point
Lookout's pier. Six Legionaries per camp from FalloutNV.esm's own Legion patrol lists, hostile to the
player whatever their Legion reputation, and killing them changes no reputation (lore: a party sent that
far east is written off). The Decanus and Veterans carry deactivated slave collars.

No plugin: a JIP LN `gr_` text script (xNVSE + JIP LN), so it adds nothing to the load order. Every 300
frames of play (about 5 seconds) it checks each camp; a camp is placed when the player, armed (in the
Pitt you arrive with no gear), is in the marker's worldspace within 4000 units of it, and only once: a
JIP aux variable on the player, saved in the co-save, remembers it. Forms are found with GetFormFromMod,
so load order doesn't matter. Design: docs/mods/legion-expedition.md.

Usage: make_legion_expedition.py OUTPUT_DIR   (writes NVSE/plugins/Scripts/gr_folm_legion_expedition.txt)
"""

import os
import sys

VERSION = "1.0"
SCRIPT_NAME = "gr_folm_legion_expedition.txt"
NEAR = 4000                       # units; a cell is 4096, so the marker's cell is loaded

#        flag (aux variable on the player)   plugin              marker   what it is
CAMPS = [("FOLMLegionParadiseFalls",         "Fallout3.esm",     "00310E", "Paradise Falls"),
         ("FOLMLegionPittTrainYard",         "ThePitt.esm",      "0054DB", "Pitt Train Yard"),
         ("FOLMLegionPointLookoutPier",      "PointLookout.esm", "00C5D7", "Point Lookout Pier")]

# FalloutNV.esm forms
DECANUS = "166594"                # VarLegionWastelandDecanusT2 (leveled list)
VETERAN = "165807"                # VarLegionWastelandVeteran
RECRUIT = "1657F9"                # VarLegionWastelandRecruit
HOSTILE = "0FF697"                # GeneralHostileToPlayerFaction: Enemy to PlayerFaction, no reputation
COLLAR = "022FF0"                 # MS13CollarMiscObj "Slave Collar": misc item, not wearable, no effect

#          who      list           distance  direction (0 front, 1 back, 2 left, 3 right)  collars
PARTY = [("rDec", "Decanus",        300,      0,                                              3),
         ("rVet", "Veteran",        500,      2,                                              2),
         ("rVet", "Veteran",        500,      3,                                              2),
         ("rRec", "Recruit",        450,      1,                                              0),
         ("rRec", "Recruit",        700,      0,                                              0),
         ("rRec", "Recruit",        700,      1,                                              0)]


def camp_block(flag, plugin, marker, label):
    lines = [f"    ; {label}",
             f'    let rM := GetFormFromMod "{plugin}" "{marker}"',
             "    if IsFormValid rM",
             f'        if eval (player.AuxVarGetFlt "{flag}") == 0',
             "            let rW := rM.GetParentWorldspace",
             "            if eval (player.GetParentWorldspace) == rW",
             f"                if eval (player.GetDistance rM) < {NEAR}"]
    for var, _, dist, direction, collars in PARTY:
        lines += [f"                    let rA := rM.PlaceAtMe {var} 1 {dist} {direction}",
                  "                    rA.RemoveFromAllFactions",
                  "                    rA.AddToFaction rHostile 0",
                  "                    rA.SetAV Aggression 1"]
        if collars:
            lines.append(f"                    rA.AddItem rCollar {collars}")
    lines += [f'                    player.AuxVarSetFlt "{flag}" 1',
              "                endif",
              "            endif",
              "        endif",
              "    endif"]
    return lines


def script():
    head = [f"; Legion Expedition {VERSION} by the FOLM Team (https://github.com/JuneXenvette/FOLM).",
            "; Caesar's Legion slave buyers in the Capital Wasteland: one camp each at Paradise Falls, the Pitt's",
            "; train yard and Point Lookout's pier, placed once when you come near, armed. Hostile whatever your",
            "; Legion reputation; killing them changes no reputation. Needs xNVSE and JIP LN NVSE.",
            "SetGameMainLoopCallback (begin function {}",
            "    ref rM",
            "    ref rW",
            "    ref rA",
            "    ref rDec",
            "    ref rVet",
            "    ref rRec",
            "    ref rHostile",
            "    ref rCollar",
            "    if player.GetDead",
            "        return",
            "    endif",
            "    if player.IsInInterior",
            "        return",
            "    endif",
            "    let rA := player.GetEquippedObject 5",
            "    if IsFormValid rA == 0",
            "        return",
            "    endif",
            f'    let rDec := GetFormFromMod "FalloutNV.esm" "{DECANUS}"',
            f'    let rVet := GetFormFromMod "FalloutNV.esm" "{VETERAN}"',
            f'    let rRec := GetFormFromMod "FalloutNV.esm" "{RECRUIT}"',
            f'    let rHostile := GetFormFromMod "FalloutNV.esm" "{HOSTILE}"',
            f'    let rCollar := GetFormFromMod "FalloutNV.esm" "{COLLAR}"']
    body = []
    for camp in CAMPS:
        body += camp_block(*camp)
    return "\n".join(head + body + ["end) 1 300 1", ""])


def check(text):
    """The blocks balance (a missing endif makes the whole script fail to compile in game)."""
    depth = 0
    for ln in text.splitlines():
        w = ln.split(";", 1)[0].split()
        if not w:
            continue
        if w[0] == "if":
            depth += 1
        elif w[0] == "endif":
            depth -= 1
            assert depth >= 0, ln
    assert depth == 0, "unbalanced if/endif"
    assert text.count("begin function") == 1 and text.rstrip().endswith("end) 1 300 1")
    assert "%" not in text


def main(out_dir):
    text = script()
    check(text)
    dst = os.path.join(out_dir, "NVSE", "plugins", "Scripts", SCRIPT_NAME)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", newline="\r\n") as f:
        f.write(text)
    print(f"Wrote {dst}: {len(CAMPS)} camps of {len(PARTY)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
