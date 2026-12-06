# FO3 → TTW mod converter (Linux-native)

Goal: bring Fallout 3 mods to the New Vegas engine without Windows tools
(FNVEdit/xEdit under Wine), as far as conversion can be automated.

Two targets:

- **→ TTW** (optional, for players using Tale of Two Wastelands): the mod keeps its
  Fallout 3 world references, re-pointed at TTW's versions of them.
- **→ plain New Vegas**: ***<ins>only</ins>*** for item mods that don't depend on Fallout 3's
  world: **gear, weapons, items, clothes, armor and perks**. **<ins>Not</ins>** quests,
  player homes, companions, enemies/creatures/NPCs or new locations — those need TTW. Masters become New Vegas only; any leftover
  reference to a Fallout 3 record is reported so it can be replaced with a New Vegas one
  or removed. The report will say up front which target a mod can reach.

**FOLM's own converter.** It uses no TTW tools, scripts or databases: no TTW Conversion
Package, no xEdit script, no `TTWConversion.csv`. Everything is FOLM code working on the
player's own game files.

Credit: what to check for (engine differences between FO3 and FNV, and TTW's rules) was
learned from the TTW team's public *Mod Conversion Guidelines* (Roy Batty and team). This
document is our own summary of those facts; read the original for the full guidelines.

## Ground rules (from the guidelines)

- **Permission:** converting someone's mod — and especially sharing the result —
  needs the original author's permission. FOLM shows this on every report.
- **GECK pass is required:** TTW checks that converted plugins were updated in GECK.
  FOLM automates the mechanical steps and guides the GECK step; it can't replace it.
- **Never "recompile all"** scripts in GECK; recompile them one at a time.

## Stages

| # | Stage | How | Status |
|---|---|---|---|
| 0 | Plugin reader/writer | `folm_core/esp.py`, pure Python. Verified byte-identical round trips on all five FO3 DLC plugins (~213k records) | ✅ |
| 1 | **Report** (`folm.py convert-check`) | Flags everything the guidelines list: navmesh rules, scripts to recompile + risky functions in script source, record types whose layout changed, quest edits, companions, economy, leveled lists, load screens, music, model paths, meshes | ✅ |
| 2 | Masters | Add the 13 TTW masters (FalloutNV, DeadMoney, HonestHearts, OldWorldBlues, LonesomeRoad, GunRunnersArsenal, Fallout3, Anchorage, ThePitt, BrokenSteel, PointLookout, Zeta, TaleOfTwoWastelands) and sort them. Every FormID's top byte is a master index, so **every FormID field in every record must be renumbered**. Needs a map of which subrecord fields hold FormIDs per record type — planned source: xEdit's open-source definitions (MPL-2.0; credit and license terms kept) | planned |
| 3 | **FOLM remap table** (our own) | Build "FO3 record → TTW record" automatically from the player's own files: read the original `Fallout3.esm` + DLCs and TTW's versions, match by EditorID, record type and content, and work out what TTW moved, merged or replaced. Ambiguous matches are shown to the player instead of guessed. Rebuilds itself when TTW updates | planned |
| 4 | Header + validation | Mark the plugin as New Vegas format, re-read it with our parser, re-run the report | planned |
| 5 | Guided GECK pass | Checklist from the report, one item at a time; optional screen-driven help | planned |

## What the report checks (summary)

- **Navmesh:** must be in an ESM, re-finalized for FNV, never deleted; every new cell needs one.
- **Scripts:** recompile individually; flags AddAchievement, GetWeaponAmmo, deprecated TTWFunctions,
  misc stats, changed actor values (Small Guns→Guns, Throwing→Survival, Detect Life Range→Turbo, Big Guns),
  and anything touching TTW's startup/handler quests.
- **Changed record types:** FACT, ASPC, TACT, PROJ, PERK, DIAL, LSCR, MISC, SCPT, SOUN, STAT, WEAP,
  WTHR, AMMO, ALCH, ARMO, ARMA, CONT.
- **Systems:** quest edits (never the startup/handler/Followers quests), companions (companion wheel),
  economy and Hardcore, leveled lists, location-specific load screens, music via audio markers,
  TTW's "dc" model paths, MOPP and weapon sighting nodes on custom meshes.

Not automated yet (manual per guidelines): crafting → recipe system, companion rework,
weapon animations, sound/acoustic differences, collision materials.

## Plan (2026-11-23, moved from tech-debt.md)

Status 2026-12-06: `fo3convert.py` converts a plugin's own records, rebases kept overrides on TTW's
record and swaps FOSE opcodes for xNVSE twins; `folm.py convert-check PLUGIN` reports what a plugin
needs. Not yet: the "Convert Fallout 3 mod" button in the Mods tab, installing the result as a mod,
and the FOSE Bridge.

One of FOLM's goals: bring Fallout 3 mods into New Vegas and TTW. Load a Fallout 3 mod (archive,
`.esp` or `.esm`), FOLM converts it in seconds, installs the result as a new mod and reports what it
couldn't convert and why. It belongs in the Mods tab ("Convert Fallout 3 mod").

1. **Items** (armor, clothes, weapons, ammo). Header to 1.34 with TTW's master list (TTW keeps
   `Fallout3.esm` and its FormIDs, so references only get their master index renumbered); WEAP `DNAM`
   136 → 204 bytes with New Vegas defaults taken from a similar vanilla gun; ARMO gains Damage
   Threshold; Fallout 3 ammo remapped to TTW's New Vegas ammo. Meshes and textures copy as they are.
   Skip files that would overwrite something already installed. First test: Gun Runners for Fallout 3
   (Nexus fallout3 27789, in ~/Downloads): carry over only the ~9 guns TTW lacks (Lewis SMG, M1 Garand
   ±scope, Waste Sweeper, Honey Badger, Raider Carbine, M1 Thompson, B.A.R., M1911, Laser RCW GRA
   variant), and add them to Lucky Harith's stock on TTW's own record instead of carrying the mod's
   FO3-format override.
2. **Scripts with vanilla commands only.** Remap their references (`SCRO`) and keep the bytecode.
3. **FOSE commands.** A scanner reads FOSE's and xNVSE's published command tables and lists, per
   mod, which commands match. The converter swaps each FOSE opcode for its twin in place (same
   2-byte size, so no jump offsets move and no recompiling), only where the parameter lists match.
   A shared, editable mapping table says per FOSE command: `same` / `rename` (another plugin's
   command, e.g. JIP LN, added as a requirement) / `bridge` / `none` (reported).
4. **FOSE Bridge**, only for `bridge` entries real mods need: a small xNVSE plugin (DLL, like Second
   Wind) that adds the missing FOSE commands, written in New Vegas terms, under its own opcode range.
   A public release needs an opcode range from the xNVSE team; a temporary one is fine for testing.
   Not a runtime translator: FOSE and xNVSE both number from 0x1400 for different commands, so a
   runtime bridge would have to hook the script interpreter. If it works out, ship the Bridge with
   FOLM, deployed when a converted mod needs it (like the low-memory script).

Rule (decided 2026-11-16): the converter is entirely FOLM's own, with no TTW Conversion Package,
xEdit scripts or TTWConversion.csv. The FO3 → TTW FormID remap (ammo and anything else TTW moved) is
derived from the player's own original Fallout 3 masters compared with their TTW-built ones. TTW's
public guidelines may be used as a credited source of facts only.

Can't be converted: commands from a mod's own FOSE plugin (e.g. `JoshNZFOSE.dll` in Animated
Prostitution for Fallout 3). The report names them, so it's clear how much hand work is left.
