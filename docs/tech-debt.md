# Tech debt

Known weak spots in FOLM's own code: things that work today but will bite later. Fix one, then move it
to "Paid off" with a line on what changed. (Problems *other* managers have are in
[known-issues.md](known-issues.md).)

## Open

### Speed with big mod setups
Found November 2026: with TTW plus a full generated LOD (about 120,000 mod files), every refresh of the
window took about 17 seconds. The worst part is fixed (see "Paid off"), but the design that caused it is still there:

- **Every refresh re-reads every mod's files.** The conflict scan, `pending_changes` (`_mod_signature`
  walks each mod) and `game_view` all walk the disk from scratch. Together about 1.3 s on that setup, and
  it grows with every mod. Better: remember each mod's file list (mods only change through FOLM, or
  through Catch new files) and rescan only a mod whose folder changed.
- **The refresh runs on the window's own thread**, so the window freezes while it works. Move the scans
  to a background job (like Deploy already is) and fill the lists in when they're done.
- **No speed test.** The tests use tiny fake mods, so a slow-down like the one above can't show up in
  them. Add a test that builds a few thousand dummy files and fails if a conflict scan takes too long.
- **`Manager.reusing_conflicts()` is only used by the window's refresh.** The health check, pre-Play
  checks and the CLI each still scan on their own; anything that calls `conflicts()` more than once
  should use it.

### Requirement checks are guesses from names
`folm_core/requires.py` decides what to ignore on a mod's Nexus "Requirements" list by matching words:
GECK/xEdit (modding tools), "lodgen" (LOD generators), "guide", "soft requirement", "recommended". A
requirement with an unusual name slips through as a false warning, or a real one could be skipped.
`NOT_NEEDED` is a hand-kept list of tested exceptions (one entry so far). Better: let the player mark
a requirement "not needed" in the app, saved per mod, like "handled" messages already are.

### Project: convert Fallout 3 mods to New Vegas / TTW (planned 2026-11-23)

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

### Smaller items
- **Updating a mod keeps its old name and on/off state, but says "enabled".** Installing
  FOLM-Cheat-Holotape-0.2-test.zip with `--name "… 0.2-test"` over a disabled 0.1 chose "Update",
  kept the name "… 0.1-test" and left it disabled, while printing "staged as '… 0.1-test' (enabled)".
  Fix: when `--name` is given on an update, rename the staged mod; print the real enabled state.
- **An interrupted deploy can sweep the game's own files into Overwrite.** Seen 2026-11-23: a deploy
  was stopped after undeploy had put the 21 original game files (FalloutNV.esm, DLC esms, BSAs) back
  in Data but before deployed.json was written. The next deploy's catch step took them for files the
  game had made, moved them into "Overwrite [profile]", and that mod then won over TTW's patched
  copies (vanilla FalloutNV.esm loading under TTW). Fixed by hand: undeploy, move the 21 back to Data,
  deploy. Fix in code: write the manifest after each phase (journal), and make catch skip any file
  that is in the backups folder or in Steam's depot manifest; `preflight` could also flag a vanilla
  master that is smaller than TTW's.
- **A file renamed inside a staged mod folder is left behind in Data.** Deploy only removes a deployed
  file it can still match to its source path; after a rename the old copy stays in Data, and the next
  deploy treats it as a game file and backs it up (seen 2026-11-23 with a patch's README-FOLM.txt).
  Fix: on undeploy, also match by inode (the copy is a hard link to the renamed file), and never back
  up a file that is a hard link into the mods folder.
- **Second Wind's "game exited" line never appears with NVTF's fast exit.** NVTF's `bFastExit = 1`
  ends the game with TerminateProcess, which skips DllMain, so v4's clean-quit line isn't written and
  FOLM falls back to guessing (crash logger, memory log). Fix: hook the game's exit (its call to
  TerminateProcess / ExitProcess, or NVTF's) in v5, or have FOLM count "crash logger empty and the game
  closed" as a clean quit.
- **The memory gauge's warning levels are first guesses.** It now runs beside the real game (first
  reading: 1247 MB in use, with the Heap Replacer holding nearly all of the 4 GB in reserve). Warnings go
  by room left (4096 − in use): 600 MB "save soon", 300 MB "save now". Tune them on a session that gets
  close to a crash.
- **Update check needs the download's original name.** It finds which file you installed from the upload
  time in the name; renamed or hand-made archives (20 of 97 mods on the test setup) can't be checked.
- **Mod list installs print every Nexus requirement note**, many of them noise (e.g. "needs FNVLODGen"
  for every LOD resource). Hide requirement notes during a list install, or show them once at the end.
- **Which game color is "the" HUD color isn't confirmed.** New Vegas keeps the Pip-Boy and HUD colors
  twice in `FalloutPrefs.ini` (three numbers, and one packed number); on the test setup they differ for
  the HUD (green and blue). `look.game_colors` offers both, the packed one under the plain name. Check
  in game which one the HUD really shows, and name them after that.
- **The low-memory save hasn't run in the real game yet.** Tested with a fake game; the script uses
  JIP LN's `SetGameMainLoopCallback` and `FileExists`, and xNVSE's `con_Save`, in a `gr_` text script
  with a lambda. Confirm in game that it saves (and only once), and that the renamed save loads. Also find out which folder JIP's `FileExists` starts from (the script asks for both `Data\FOLM\…` and `FOLM\…` until then), and whether the memory warning can fire at all with NVHR (see the gauge item below).
- **The help text is written by hand.** The FAQ describes buttons and menus by name; when one is
  renamed, `folm_core/help/faq.md` must change too. No test catches a stale answer.
- **Mod lists can pick a browser's duplicate download** ("file (1).7z") when the original is also there.
  Prefer the name without the "(1)".
- **The sound fix's value (60 ms) is a first guess, and only helps the PulseAudio path.** One player's
  crackle on a 2-core PC; not yet confirmed it's gone. Update 2026-11-22: with 60 ms in place (checked in Steam's launch
  options), Skipper still hears "sound tearing" when a lot of gunfire goes off at once. Next tries, one at a
  time: 120 ms; GameMode (the account isn't in the gamemode group); then the game's own audio settings. It only reaches the game through Steam's launch
  options, which FOLM can only edit while Steam is closed, so with Steam always open it waits. The
  Windows edition won't need it.
- **A deployed file whose mod copy disappears is taken for a game file.** If a mod's file is removed or
  replaced (an editor that saves to a new file, `sed -i`) while deployed, the next deploy catches the game's
  copy into Overwrite (which then wins), or backs it up as an original game file that Undeploy puts back.
  Fix: remember each link's inode on deploy and treat a link FOLM made as FOLM's even when its source is
  gone. Found 2026-11-21 editing NVTF.ini by hand.
- **Archives with "Optional …" folders next to the real files get them installed into Data.** Vegas
  Shaders ships `Optional - Author's settings/` and `Optional - macintroll's settings (D3D9)/`; they're
  harmless there (the game never reads them) but shouldn't be deployed. Fix: ask, or skip folders whose
  name starts with "Optional" when the archive also has real game folders.
- **The memory gauge is blind with NVHR.** It warns by committed memory (4096 − commit), but with NVHR the
  game crashes when NVHR's dheap can't get another 16 MB block, at ~1.4 GB committed. Fix: read the dheap
  block addresses from `hr.log`, measure how full those blocks are (committed pages, via the helper), and
  warn by that; or warn when the largest free block stays under 16 MB and the dheap is nearly full.
- **`secondwind/nvhr-src` is a git clone inside FOLM's repo.** Before committing, turn it into plain files
  (upstream commit 4e1ec8b noted, our changes kept as `second-wind-changes.diff`) or a submodule, so git
  doesn't record it as an empty link.
- **Updating a mod to a new version keeps its old name** ("My Mod v2" holding v3's files). Renaming the
  mod's folder would leave the deploy record pointing at files that are gone, and undeploy then keeps
  them in the game as the user's own. Fix: rename and rewrite `deployed.json`'s sources in one step (also
  check `_replace` while deployed: the old files it removes are the deployed sources). Found 2026-11-22.

- **Planned: Settings > Controller** (remap buttons, hand the controller to Steam Input, or the game's
  default). Requested 2026-11-22. To find out first: which of these live in the game's INI files
  (`bGamepadEnable`, the control map in FalloutPrefs.ini) and which only in Steam's per-game controller
  config, which, like the launch options, Steam owns and rewrites while it runs.
- **Planned: choose FOLM's folders in Settings** (mods, downloads, profiles; and the game folder when
  detection misses it). Requested 2026-11-22. Today: `FOLM_HOME` and `folm.py init --game-dir` only.
  Mind: deploy uses hard links, which only work on the same drive as the game; across drives `place`
  already falls back to copying, which costs the disk space twice and makes deploys slow. Say so in
  the folder picker, and move an existing mods folder (and rewrite `deployed.json`) rather than
  starting empty.

- **Planned: GOG copies** (decided 2026-11-22: Steam and GOG only, no store menu). FOLM detects where
  the game is and launches it the matching way. Today everything assumes Steam: detection reads Steam's
  library folders, ▶ Play runs `steam -applaunch` (`manager.play_watched`), the prefix is Steam's
  `compatdata/<app id>`, and the sound/GameMode fixes go into Steam's launch options (`steamopts`).
  For GOG on Linux: find the install and its Wine prefix in Heroic's installed-games list (and Lutris,
  if cheap), launch through Heroic's command line or the prefix's Wine directly, and hand the fixes to
  the game as environment variables instead of Steam launch options. Check first that xNVSE / FOSE, the
  4GB patchers and the BSA decompressors support the GOG executables (TTW does).

## Paid off

- **Per-profile saves didn't reach the game** (`SLocalSavePath` in Fallout.ini, overridden by
  FalloutPrefs.ini). Dropped in 1.2.0: all profiles share the game's Saves folder, and the Saves tab checks
  each save against the selected profile. `save_dir` reads the folder the way the game does. (1.2.0)
- **Conflict scan rebuilt the game-file list once per mod file** (`deploy.conflicts`), so its time grew
  with mod files × game files. Now built once per scan; one refresh shares one scan
  (`Manager.reusing_conflicts`); the LOOT masterlist is parsed with libyaml and kept in memory until the
  file changes. 17 s → 1.3 s per refresh on TTW + generated LOD, same results. (1.2.0)

## Cheat Terminal: perk page QoL (user request, 2026-11-26, later)
- Sort perks into groups: Companion, Challenge, Fallout 3 (TTW), New Vegas, DLC, Mods (by the perk's plugin), etc.
- Show each perk's description, and if possible its icon, like the game's perk window. JIP's GetDescription gives the
  text; the icon path is on the perk record (check what MCM Extender can draw: text for sure, images maybe).
- FOLM memwatch can miss a whole run: session 20261126-010329 logged game=down throughout while the game ran 01:04-02:09 (check the attach/PID logic).
- Reputation page: add "Make friendly / Make hostile" per faction (SetAlly/SetEnemy PlayerFaction <faction> 1 1, then
  StopCombat on nearby members). Fame/infamy alone doesn't change hostility: Powder Gangers outside NCRCF are hostile
  by faction (PowderGangerFactionNV, GoodspringsPowderGangFaction, NCRCF*, Vault19PowderGangerFaction). User report 2026-11-26.
- FOLM crash report false alarm: session 20261126-125532 (2 h, clean 'exit to Windows' in the Vegas Shaders log, empty crash logger) reported CRASH because memory.log's last line was still game=up. Treat a clean exit seen in other logs as a normal end.

## Lessons from the 2026-11-27 batch install (30 mods)
- **Critical shared files:** B42 Quickthrow silently replaced SexoutNG's skeleton.nif (1st and 3rd person); nothing
  warned. Preflight should flag when a mod overrides character skeletons (and other shared base files: body meshes,
  1st-person hands), naming who loses, and point to NV Compatibility Skeleton (Nexus 68776) as the usual fix.
- **"Used by your saves" guard is too strict for override-only patches:** disabling "Subjugation - Merge Fix" needed
  --force although it adds no new forms (only overrides). Check: a plugin with no records of its own (every form id
  belongs to a master) is safe to remove from a running save; say so instead of refusing.
- **Nested data folders:** Delilah's archive has Data/ and an older Data/data/ copy; FOLM kept both, so the mod got a
  stray data/ subfolder (Data/data in game). Detect a second-level data/ folder with plugins and warn / keep the top one.
- **Mods shipping copies of other mods' files:** Colossus T49 carries two EVE textures (Textures/EVE/...) that beat
  EVE's own. Conflicts could flag a mod overriding files under another mod's own folder name.
- **Patches that depend on the load order:** FOLM Merge Fix (and the other FOLM personal patches) must be rebuilt
  after plugins change. Let FOLM register builder scripts and rerun them after deploy (then deploy again).
- **Conflict noise:** readme files (Readme.txt) show up as file conflicts; skip them.
- `folm.py move` has --after only; add --before.
- Worked well: requires flagged B42 Inertia -> NVCS from its Nexus page; installs of RAR5 archives and wrapped
  "Name/data/..." layouts; LOOT sorting placed every new plugin sensibly.
- New tools 2026-11-27: the NIF block reader/writer and skeleton merger live outside FOLM, with the FOLM Skeleton
  (~/FOLM-personal/skeleton; the skeleton and FOLM Camera are separate projects). Candidates for FOLM proper: a generic per-part conflict patch (FOLM-personal/patches/make_conflict_patch.py, make_merge_fix.py) as a FOLM feature ("FOLM Patch"), with record schemas for NPC_/ARMO/CREA/WEAP next.
- Done 2026-11-27: crash report false "frozen PC" (memory.log read only 200 KB; now whole + waits for the watcher), watcher waits through Steam fossilize_replay shader step, memwatch prints a "map" block every 120 samples to sessions/*/memmap.log (top 40 allocations with owner names; untested in game).

- **LOD generation should check its own brightness (2026-11-27).** xLODGen's FNV terrain LOD came out about 35% darker
  than the game's own (Mojave 0.66 of vanilla LOD, while close-up NMC/VPT ground was 0.88), which shows in game as
  dark distant terrain. Fixed by hand with `tools/lod_brightness.py` (measure) and `tools/dxt1_brighten.c` (scale
  DXT1 end colors per world). FOLM's LOD step should do this after every generation: measure each world against
  the game's LOD, and offer to rebalance it.

- **Cheat Terminal: find other mods' items quickly (user, 2026-11-28).** Item lists are one long sequence: scroll to
  the bottom, not there, scroll up, Next, repeat. Group items by the plugin that adds them (a "From mod" page
  listing mods, then that mod's items by category), plus a sort by name, so a mod's items are two clicks away.

- **Done 2026-11-28:** ~~Installer doesn't recognize `RaceMenuPresets/`~~ (added to DATA_DIRS, test_race_menu_presets_install).
  Was: mahPresetFemale (presets for Character Preset Menu,
  read from Data\RaceMenuPresets) was refused as "not a New Vegas mod". Add RaceMenuPresets to the known Data
  folders in detect.py.

- **Lock the load order (user idea, 2026-11-28).** Today every deploy re-sorts with LOOT's rules: stable while nothing
  changes, but a LOOT masterlist update could move plugins that were placed on purpose. A per-profile "locked
  order": deploy keeps the saved order exactly, new plugins are slotted in by LOOT's rules and listed, and the lock
  can be refreshed on purpose. Snapshot so far: ~/FOLM-personal/modlists/Personal 2026-11-28 plugins.txt.

- **Readius: problems in the Vault 101 start (user, 2026-11-30).** Readius problems came back during the Vault 101
  childhood start (TTW 3.4). The installed Readius TTW Patch already matches the current builder and already waits
  until CG04 "Escape!" is completed (checked 2026-11-30), so "wait until you leave the vault" is in place; the bug is
  something else. Waiting on the user's description of what goes wrong. Still to test: the escape, the Tranquility
  Lane exit. Doc Mitchell start (user 2026-11-30: no issues there, it swaps once).

- **Fixed 2026-11-30 (not yet confirmed in game):** ~~Loot menu drawn in the top-left corner~~. Cause: GrimOut's
  LootKey.gek set LootMenu's TakeKey before LootMenu's first run, so LootMenu never wrote its defaults (x/y 0,
  width 0). LootKey now writes LootMenu's own defaults when Width is 0 (~/FOLM-personal/grimout/make_grimout.py).
  Was: **Loot menu drawn in the top-left corner (user, 2026-11-30).** In Vault 101 the container loot menu (title +
  "F) Take") was drawn at screen 0,0 with its title cut off, not next to the crosshair. User is checking whether
  it keeps happening or only right after a load. Screenshot sent in the Vesktop side session.

- **Done 2026-11-30:** ~~LUST meter overlapping the XP bar~~. User: keep it off in every game, no replacement
  needed (Spunk's start-up messages are enough). Sexout Spunk's SpunkLustHud.xml now has <visible>&false;</visible>;
  original in ~/FOLM-personal/removed-from-mods/SpunkLustHud.before-hidden.xml.

- **Friday 2026-12-04: Cheat Terminal rework (user, 2026-11-30).** Separate content fully (base games, DLC, each
  mod family; Sexout on its own until GrimOut and CoreOut are split) and rethink how it loads items: today every
  page rescans every loaded form, and broken outfits from mods that aren't installed (missing meshes/textures)
  show up like any other. Stopgap 2026-11-30: Source = "Sexout" (plugins starting with "Sexout"), no longer in
  "Other mods". List of broken Sexout outfits: ~/FOLM-personal/sexout-broken-outfits-2026-11-30.txt.

- **Reach: four gaps vs. what Linux FNV/FO3 players expect (user, 2026-11-30; from an outside review). In order:**
  1. **Flatpak build** (user wants it first; scheduled for the FOLM update in the cycle that starts Friday
     2026-12-04, not before). A Flathub package is how Steam Deck and many desktop users install
     apps. Needs a manifest (python + Qt runtime, AppRun equivalent), permissions for Steam's game folder,
     compatdata, ~/Games/FOLM, the Downloads folder, and both Steam installs (native and Flatpak Steam).
     Publishing to Flathub is an outward step: the user submits/approves it.
     **Done 2026-12-04:** manifest, local build and run (packaging/flatpak/, FLATHUB.md); not submitted.
     Left: the Flathub submission (owner), a build with flatpak-builder + the 26.08 Sdk.
     **Same cycle: BAIN wizard scripts (wizard.txt)** (user, 2026-11-30: FOLM says it installs every type of
     mod, so this can't wait). **Done 2026-12-04** (folm_core/bainwizard.py); left: try it on a real
     wizard package (none among the owner's downloads).
     **Same cycle, also done 2026-12-04:** NVForever as its own edition (own mods, `--mod-layer`; started from FOLM on the base game with v0.9.1, not yet with mods),
     and the distro check (docs/linux-distros.md).
  2. **Steam Deck test pass.** README says "not tested" (also Flatpak Steam). Game Mode vs Desktop Mode, the
     Deck's Proton paths, SD-card libraries, controller-only use of the window. Needs a Deck or a tester.
     Reports from Deck users only come if FOLM asks for them: an opt-in "send a report" (what was found, no
     personal data) would be its own feature.
  3. **Nexus "Mod Manager Download" (nxm://) links.** FOLM 1.0 had a handler; today's code only removes it
     and restores the previous handler. Find out why it was dropped (git log, folm_core/desktop.py) before
     bringing it back.

- **Crash 2026-12-02 23:00 after ~2 h (Personal profile, Mojave): address space ran out.** Empty crash-logger call
  trace; FOLM's map says 4063 of 4096 MB reserved (heap + everything), Second Wind's 22:59 line va_free=40 MB
  (largest free block 155-171 MB), bigfail=0 and poolsfull=0, RAM and swap fine. So nothing failed inside Second
  Wind's own heap: the allocation that failed came from outside it (D3D/driver, DLLs, a mapped file) with the heap
  sitting on almost all the room. For the Second Wind work: give reserved-but-unused heap blocks back sooner when
  va_free drops under ~200 MB, and log which allocator asked last. Report:
  ~/Games/FOLM/courier/sessions/20261202-205713/report.txt.

- **Second Wind ideas from the 2026-12-02 crash (user, 2026-12-04):**
  1. **GPU requests on the GPU.** What the graphics side asks for (textures, buffers) should live on the GPU / in
     the 64-bit helper, not in the game's 4 GB. Check first what DXVK already keeps outside the process and what
     still lands inside it (the 12-02 map: graphics and mapped files only 18 MB at the fullest point).
  2. **No warning before the crash.** The user got no low-memory warning: room fell from ~600 MB to ~155-171 MB in
     the last hour and va_free hit 40 MB at 22:59, with no message. Find out why the warning didn't fire (does it
     watch "room"/largest block only, or the heap's own counters?) and make it watch total free address space too.
  3. **Catch it like a sneeze.** The 64-bit helper watches the trend (free space falling, largest block shrinking,
     reserved-but-unused heap growing) and acts before the cliff: give heap reserves back, flush caches, force a
     cell/texture cleanup, then warn and offer a save. Data to train the thresholds on: the 12-02 report.

- **Crash 2026-12-03 12:56 right after trading with Chet (Personal, Goodsprings): stale item in the barter menu.**
  Memory fine (largest free 596 MB). Call stack: BarterMenu::CompleteTransaction (0x72FD10) -> Script::SetActionFlag
  -> ExtraDataList::GetScriptLocals -> BaseExtraList::GetExtraData (EIP 0x410286): one traded item's extra-data
  list was already freed. Usual cause: a script changes the player's or the vendor's inventory while the barter
  menu is open (equip/unequip, AddItem/RemoveItem in MenuMode). Suspects to check, in order: Readius' MenuMode
  block (equips BIDEpipReadius and re-reads armor in menus), CoreOut's equip/aid handlers (WeapEquip on
  OnActorEquip), Sexout/NX scripts that run in menus. Reproduce: same save, trade the same items with Chet.
  Report: ~/Games/FOLM/courier/sessions/20261203-114836/report.txt.
