# TTW on NVForever: deep dive (2026-12-06)

NVForever v0.9.1, Linux, FOLM NVForever profile with Tale of Two Wastelands, YUPTTW, CoreOut (TTW build),
Classic Fallout Weapons Remastered, MCM, B42 mods.

## Where we are

After FOLM's mod-folder links (commit 946164c), TTW really loads. The run of 2026-12-06 02:12 UTC
(`~/.local/share/nvforever/logs/nvforever-20261206-021222-200451.log`) had all TTW archives mounted, 488 loading
screens (plain NV: 283), TTW's own scripts running (TTWGenericHandler, the pre-order pack menu), 9 minutes in Doc
Mitchell's house and Goodsprings, and the game exited normally. Scripts: 532 quests running, **0 unhandled and 0
stubbed calls**. The earlier runs (01:48 UTC) were plain New Vegas, the plugin-skip bug.

## Problems found on our side

1. **TTW's start isn't set.** NVForever.ini has no `[General] sCharGenQuest`, so the log says
   `sCharGenQuest=VCG00`: New Game plays the New Vegas opening and skips TTW's start menu. NVForever reads the
   start only from its own NVForever.ini, never from `FalloutCustom.ini` (where FOLM's Courier setup put TTW's
   `SCharGenQuest=001FFFF8`; upstream #1394). Fix for the player: NVForever's launcher, Mods page, "New game
   start", TTW on (upstream #3482). FOLM keeps its rule of never changing an existing NVForever.ini;
   **the NVForever preflight now warns** when TTW is on and the start isn't TTW's.
2. **GrimOut script runners left in the game's Data folder.** `Data/NVSE/plugins/Scripts/gr_grimout.txt` and
   `ln_grimout.txt` are hard links to the Courier mod "GrimOut (FOLM personal)", made 2026-12-05 19:53, while
   Courier has nothing deployed. NVForever reads Data too, so it ran them: the 5 `GrimOut\*.gek not found`
   warnings and both `cannot register zero callable token` warnings in the log come from these (their UDFs
   aren't there, so the callbacks they register are empty). Not an NVForever bug. Where they came from isn't
   known (no manifest lists them; Courier's undeploy would have removed them). **The preflight now names such
   leftovers.** Removing them from Data keeps GrimOut's own copy.
3. **Memory is tight but held.** RAM 7.6 GB with 1.5 GB free at start, 19.4 s before the window; GPU budget 8 GB
   (RX 580). Upstream #5439 is GPU out-of-memory a few seconds after a worldspace travel with TTW on 6-8 GB cards:
   watch for it on the first trip to the Capital Wasteland.
4. Harmless: MCM's own XML typos (`<_KeyInut>`, `_hightlightHeight`), MCM Extender's `startmenu.xml` target
   missing (NVForever draws MCM on the pause menu's Mods page), cursor-grab errors (X11, window not focused).

## Known TTW issues upstream (open as of 2026-12-06; 65 open issues mention TTW)

Ones that matter for a playthrough:
- [#5334](https://github.com/LootJunkieAzza/NVForever/issues/5334) The Pitt: the Ashur meeting doesn't go on; the cure can't be reached (quest blocker).
- [#6146](https://github.com/LootJunkieAzza/NVForever/issues/6146) A script's Activate on a locked door doesn't open lockpicking: Vault 101 Overseer's office door.
- [#6148](https://github.com/LootJunkieAzza/NVForever/issues/6148) TTW birth scene: the wheel-out idle keeps playing after "One Year Later".
- [#5439](https://github.com/LootJunkieAzza/NVForever/issues/5439) GPU out of memory after worldspace travel on 6-8 GB cards.
- [#6139](https://github.com/LootJunkieAzza/NVForever/issues/6139) Base-game meshes "not in any archive" with TTW (error markers in Doc Mitchell's house). Not seen here.
- [#6065](https://github.com/LootJunkieAzza/NVForever/issues/6065) Point Lookout, Calvert Mansion: final-wave tribals stuck behind a locked door.
- [#2603](https://github.com/LootJunkieAzza/NVForever/issues/2603) A JIP main-loop callback dispatched as form zero (same message as ours, other cause).

Visual or small: [#6147](https://github.com/LootJunkieAzza/NVForever/issues/6147) (terminal images),
[#3407](https://github.com/LootJunkieAzza/NVForever/issues/3407) (Burke fires early),
[#5449](https://github.com/LootJunkieAzza/NVForever/issues/5449) / [#5450](https://github.com/LootJunkieAzza/NVForever/issues/5450) (Citadel courtyard),
[#5797](https://github.com/LootJunkieAzza/NVForever/issues/5797) (stairs need a jump),
[#5799](https://github.com/LootJunkieAzza/NVForever/issues/5799), [#3035](https://github.com/LootJunkieAzza/NVForever/issues/3035), [#5841](https://github.com/LootJunkieAzza/NVForever/issues/5841).

Fixed lately (closed): the Capital Wasteland sky (#1395) and lighting (#1420), Fallout 3 speech checks always
passing (#3406), Fallout 3 script functions (#1408), TTW frag mines (#5625), Butch's fight (#6084), Paradise
Falls escape (#5452), the Pitt furniture idles (#5796), the Vigor Tester guard (#3637).

## Next test

1. Remove the two GrimOut files from Data (asks the user first).
2. NVForever Mods page: TTW start on. New Game: Vault 101 birth, toddler, birthday party (Butch), G.O.A.T.,
   the escape (Overseer's door, #6146).
3. Travel to the Capital Wasteland and watch GPU memory (#5439).
4. CoreOut (TTW) on NVForever: run `folm.py --edition nvforever nvforever --check-scripts` for the TTW build.
