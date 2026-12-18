# Tech debt

Known weak spots in FOLM's own code: things that work today but will bite later. Fix one, then move it
to "Paid off" with a line on what changed. (Problems *other* managers have are in
[known-issues.md](known-issues.md); crashes and mod problems seen in game are in
[game-issues.md](game-issues.md).)

## Open

### FOLM bugs

None open (2026-12-11).

### Speed with big mod setups
Found November 2026: with TTW plus a full generated LOD (about 120,000 mod files), every refresh of the
window took about 17 seconds. The worst part is fixed (see "Paid off"), but the design that caused it is still there:

- **Every refresh re-reads every mod's files.** The conflict scan, `pending_changes` (`_mod_signature`
  walks each mod) and `game_view` all walk the disk from scratch. Together about 1.3 s on that setup
  (CoreBase, 223 mods, not deployed, 2026-12-06: conflicts 0.4 s, the rest under 0.1 s), and
  it grows with every mod. Better: remember each mod's file list (mods only change through FOLM, or
  through Catch new files) and rescan only a mod whose folder changed.


### Rules that live only in notes, not in checks
Added 2026-12-16 with the working rules ("corrections become checks"). The no-GECK script rules (512
characters inside one pair of brackets, real handlers in `.gek` UDFs, `ln_` for items on load) are only
checked by `check()` in tools/make_cheat_holotape.py. Legion Expedition still has an inline-lambda
handler. Better: one shared check that every script-mod builder runs (and `folm --check-scripts`), with
error messages that say the fix.

### Not tried in the real game yet / first guesses

- **The memory gauge's warning levels are first guesses.** It now runs beside the real game (first
  reading: 1247 MB in use, with the Heap Replacer holding nearly all of the 4 GB in reserve). Warnings go
  by room left (4096 − in use): 600 MB "save soon", 300 MB "save now". Tune them on a session that gets
  close to a crash.
- **The memory gauge is blind with NVHR.** It warns by committed memory (4096 − commit), but with NVHR the
  game crashes when NVHR's dheap can't get another 16 MB block, at ~1.4 GB committed. Fix: read the dheap
  block addresses from `hr.log`, measure how full those blocks are (committed pages, via the helper), and
  warn by that; or warn when the largest free block stays under 16 MB and the dheap is nearly full.
- **Which game color is "the" HUD color isn't confirmed.** New Vegas keeps the Pip-Boy and HUD colors
  twice in `FalloutPrefs.ini` (three numbers, and one packed number); on the test setup they differ for
  the HUD (green and blue). `look.game_colors` offers both, the packed one under the plain name. Check
  in game which one the HUD really shows, and name them after that.
- **The low-memory save hasn't run in the real game yet.** Tested with a fake game; the script uses
  JIP LN's `SetGameMainLoopCallback` and `FileExists`, and xNVSE's `con_Save`, in a `gr_` text script
  with a lambda. Confirm in game that it saves (and only once), and that the renamed save loads. Also find out which folder JIP's `FileExists` starts from (the script asks for both `Data\FOLM\…` and `FOLM\…` until then), and whether the memory warning can fire at all with NVHR (see the gauge item below).
- **The sound fix's value (60 ms) is a first guess, and only helps the PulseAudio path.** One player's
  crackle on a 2-core PC; not yet confirmed it's gone. Update 2026-11-22: with 60 ms in place (checked in Steam's launch
  options), Skipper still hears "sound tearing" when a lot of gunfire goes off at once. Next tries, one at a
  time: 120 ms; GameMode (the account isn't in the gamemode group); then the game's own audio settings. It only reaches the game through Steam's launch
  options, which FOLM can only edit while Steam is closed, so with Steam always open it waits. The
  Windows edition won't need it.


### Smaller design debt

- **Critical shared files:** B42 Quickthrow silently replaced another mod's skeleton.nif (1st and 3rd person); nothing
  warned. Looked into 2026-12-06: on CoreBase the skeletons are right now (FOLM Skeleton wins over NVCS and
  B42), and every skeleton or body file that changes hands there is on purpose (the merged builds). A rule
  that's always right isn't possible from file names alone: which skeleton or body should win is a choice.
  Done 2026-12-06 (user picked it): Health's "Shared files" lines say whose skeleton (1st and 3rd person) and
  body meshes win, over which mods; info only. Not done: a warning when an animation or weapon mod's skeleton
  beats a skeleton-only mod.
- **Mods shipping copies of other mods' files:** Colossus T49 carried two EVE textures that beat EVE's own. Not
  in CoreBase any more (2026-12-06). Same limit as above: whether a mod's copy should win is the player's call,
  and big texture packs do it on purpose thousands of times. A related check that IS always right, "this mod
  loses every file it has, so it does nothing", would name 3 merged-on-purpose mods on CoreBase every time.
- **4GB patch after a Steam verify (2026-12-07):** FOLM detects the missing patch but can't re-apply it. The pre-Play
  error and the FAQ now walk the player through running the Linux patcher (Nexus 62552) by hand (user's call).
  Later, maybe: a "Re-run the 4GB patcher" button (point it at the download, check its sha256, run it in the
  game folder).
- **Mod list from a profile loses "plugins off" when a mod's folder is gone (2026-12-07):** `from_profile` reads
  each mod's plugins from its folder, so a profile whose files were deleted saves no `plugins_off` (Lucky 38's
  Curtains/Open Strip came back on in the fresh CoreOut). Fall back to the profile's `disabled_plugins` names.
- **Patches that depend on the load order:** FOLM Merge Fix (and the other FOLM personal patches) must be rebuilt
  after plugins change. Let FOLM register builder scripts and rerun them after deploy (then deploy again).

### CoreOut

- **Casino Luck isn't halved yet (2026-12-11; user: "we will cross that bridge when we get there").** CoreOut halves
  Luck's crit and skill effects, but blackjack and roulette still use full Luck. Both read Luck once, while their
  menu is being created, so a menu-open event may come too late; and at the tables Luck works around 5, so the
  fix is "half as far from 5" (10 plays as 8, 1 as 3). Options a/b/c and the details: `mods/special-sections.md`,
  Luck > Casinos.

- **Later plugins undo CoreOut's records (2026-12-11).** VK's Extra Icons DLC plugin loads after CoreOut.esp and
  carries Day Tripper's vanilla record, so CoreOut's change to it is lost (worked around with a hidden CoreOut perk).
  To build (user): a patch that corrects these, **CoreOut always wins** unless the other change is super important;
  keep the later mod's harmless parts (an icon) on top of CoreOut's record. Likely in the Conflict Patch builder.
  BUILT 2026-12-11 for the NVF profile: tools/make_coreout_priority.py -> "FOLM CoreOut Priority.esp" (FOLM
  CoreOut Priority mod, loads last, after the Conflict Patch; log in work/patches-coreout/priority.log). For each record
  CoreOut overrides that another plugin also overrides, part by part (subrecord type; a perk entry or an item effect
  each by position): CoreOut's part where CoreOut changed it, else the last plugin's change, else the base. Lists
  parts both changed (CoreOut kept). Leaves the Conflict Patch's and Merge Fix's types to them. First build fixed:
  the 5 water spells (TTW Additional Perks loaded after CoreOut and dropped CoreOut's water effect), and kept VK's
  icons on Day Tripper, Free Radical and Tough Guy.  Rebuild (NVF profile), from the folder the .esp goes in, then copy it into the mod and zip it to work/patches-coreout:
    python3 tools/make_coreout_priority.py --mod-order ~/.local/share/nvforever/mod-order.txt \
      ~/Games/FOLM/nvforever/mods ~/.local/share/nvforever/plugins.txt "FOLM CoreOut Priority.esp"
  Still to do:
  - Courier profile: build it there with the Courier CoreOut rebuild.
  - FOLM should rebuild it by itself when the load order changes (with the Merge Fix / Conflict Patch, recipes).
  - Players without FOLM (Windows, the Nexus page) don't get it: say "load CoreOut after icon mods" there, or ship
    an xEdit-made patch for the common icon mods. Day Tripper keeps its hidden-perk workaround for them.

## Planned features

- **Convert Fallout 3 mods to New Vegas / TTW.** Plugin conversion is in (`fo3convert.py`,
  `folm.py convert-check`); the Mods tab button, installing the result and the FOSE Bridge are not. Plan
  and rules: [fo3-converter.md](fo3-converter.md).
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

- **LOD generation should check its own brightness (2026-11-27).** xLODGen's FNV terrain LOD came out about 35% darker
  than the game's own (Mojave 0.66 of vanilla LOD, while close-up NMC/VPT ground was 0.88), which shows in game as
  dark distant terrain. Fixed by hand with `tools/lod_brightness.py` (measure) and `tools/dxt1_brighten.c` (scale
  DXT1 end colors per world). FOLM's LOD step should do this after every generation: measure each world against
  the game's LOD, and offer to rebalance it.

- **Lock the load order (user idea, 2026-11-28).** Today every deploy re-sorts with LOOT's rules: stable while nothing
  changes, but a LOOT masterlist update could move plugins that were placed on purpose. A per-profile "locked
  order": deploy keeps the saved order exactly, new plugins are slotted in by LOOT's rules and listed, and the lock
  can be refreshed on purpose. Snapshot so far: ~/FOLM-personal/modlists/Personal 2026-11-28 plugins.txt.

- **Universal skeleton (user idea, 2026-12-07).** FOLM spots mods that ship a skeleton (meshes/characters/_male/
  skeleton.nif) or list one as required (NVCS and others), and builds one skeleton that has every bone all of them
  need, so every body and animation mod finds its bones. The merger exists (tools/merge_skeleton.py, used for the
  FOLM Skeleton); this generalizes it to N skeletons, with a FOLM-made mod that wins last. The
  popular ones are few: NVCS (the standard most body/animation mods target) and a few older ones.
- **FOLM Patch (idea, 2026-11-27).** New tools 2026-11-27: the NIF block reader/writer and skeleton merger live outside FOLM, with the FOLM Skeleton
  (~/FOLM-personal/skeleton; the skeleton and FOLM Camera are separate projects). Candidates for FOLM proper: a generic per-part conflict patch (FOLM-personal/patches/make_conflict_patch.py, make_merge_fix.py) as a FOLM feature ("FOLM Patch"), with record schemas for NPC_/ARMO/CREA/WEAP next.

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
  3. **Nexus "Mod Manager Download" (nxm://) links.** Built for 1.5 (2026-12-18) with OAuth sign-in, waiting
     for Nexus to register FOLM: docs/nexus/1.5-nexus-downloads-plan.md.

## Paid off

- **Mod names and BAIN renames could point outside the mods folder (paid off 2026-12-18).** `Manager.install`
  refuses a name with `/` or `\`, or `.`/`..` (CLI, window and mod lists alike; the same rule as renaming), and a
  BAIN wizard's `RenameEspm` can't put a folder in the new name. Tests for both.
- **Builds carried GitHub-only pictures (paid off 2026-12-18).** The AppImage and the Flatpak copied all of
  `assets/` (README logo 2.3 MB, screenshots ~2 MB); they now take only the icons the app shows and the credit.
- **NVForever releases ranked by folder name (paid off 2026-12-14, aa4517f).** NVForever's `installed.json` wins
  over the folder name, and a half-finished update (`*.nvf-new`) gets a Play warning.

- **The refresh ran on the window's own thread (paid off 2026-12-11).** `Main.refresh()` now does the light part at
  once and reads the disk in a background job (`_gather`), then fills the lists (`_fill`). A refresh asked for
  during a read runs once more afterwards; the conflict scan's shared cache is per thread. Offscreen test, 300 mods
  and 120,000 files: refresh() returns in 1 ms, the read takes about 1 s. Still open: every read walks every mod.
- **A removed mod's plugins stayed in NVForever's plugins.txt (paid off 2026-12-11).** FOLM now keeps the list of
  plugins it wrote last time (`plugins.txt.folm-written`) and drops those that left the profile, unless a mod
  installed with NVForever's launcher has that plugin.
- **Windows installers and tools in the Flatpak (paid off 2026-12-11).** They had only run test programs. The
  Flatpak test week (2026-12-07 to 12-11) ran the TTW installer end to end, BOG's FOMM script installer, the BSA
  decompressor and FNVEdit from the installed Flatpak; see [flatpak-windows-tools.md](flatpak-windows-tools.md).
  Still open: on ext4 the game copy for patchers is a real copy (several GB); a patcher that only touches a few
  files could copy just those.
- **xEdit runs stalled with nobody at the PC (paid off 2026-12-08).** Not the locked screen: xEdit's
  "message from the developer" window waits for a click. Before a Quick Auto Clean FOLM marks it shown today
  in xEdit's own settings file beside plugins.txt (`tools.skip_developer_message`); xEdit opened by hand
  still shows it.
- **`test_low_memory_save` failed now and then under load (paid off 2026-12-08).** Not the test: the low-memory
  save watcher noted the existing saves only once its thread ran, so a game that saved first was missed. It now
  notes them before asking for the save.
- **Stopped installs left `tmp*` folders (paid off 2026-12-08).** Unpack folders are named `folm-unpack-…`;
  FOLM removes ones (and the old `tmpXXXXXXXX` ones) that are a day old when it starts.

- **Stale copies in Overwrite beat newer builds.** Catch took a deployed file whose MOD copy had been
  rebuilt (a new file in the mod's folder) for a tool's edit and moved the old build into Overwrite, which
  always wins. CoreBase had 15 old CoreOut files (CoreOut.esp from 11-28) and an old Conflict Patch beating
  the 12-05 builds. Catch now checks the game file's own inode, like undeploy already did. Deploy sets aside
  copies identical to a mod's own; Health names older ones; Overwrite tab → Set aside old copies, or
  `folm.py overwrite --set-aside-old`, moves them to backups (nothing deleted). CoreBase cleaned. (2026-12-06)
- **Update check needed the download's original name.** A renamed download is now matched by its exact
  size (Nexus lists each file's size in bytes), else by Nexus's own name for the file; two files of one
  size don't guess. Sizes are saved at install, and learned whenever the archive is seen. CoreBase: 20
  unplaceable → 12, all 12 with the archive moved or on the unplugged drive. (2026-12-06)
- **Requirement checks were guesses from names.** A wrong guess can now be put right per mod: right-click
  it in Health check → "Not needed for this mod", or `folm requires MOD --not-needed REQ` (`--needed`
  undoes it); saved as the mod's `not_needed` list. (2026-12-06)
- **No test caught a stale help answer.** `HelpText.test_faq_names_what_the_app_has`: every **bold** name
  in faq.md (buttons, tabs, menus; "A → B" split) must still be in FOLM's own text. (2026-12-06)
- **A conflict scan with nothing deployed looked up every mod file in the game folder on its own**
  (`exists_ci` re-listed the folders each time: 12,000 listings for 4,000 files). The game folder is now
  listed once per scan: CoreBase 3.2 s -> 0.4 s, same 5,170 conflicts. A test counts the listings and
  times a 4,000-file scan, so a slow-down shows up in the tests. The health check, pre-Play checks and the
  CLI each scan at most once, so they don't need `reusing_conflicts`. (2026-12-06)
- **The memory watcher missed a whole run** (session 20261126-010329: it stopped at 01:06, the game ran
  01:04-02:09). Steam's "Processing Vulkan shaders" step (`fossilize_replay`) ran past the watcher's 3
  minutes; `crash._launching` now counts it as Steam still launching the game. (2026-11-27)
- **Second Wind's "game exited" line never appeared with NVTF's fast exit.** The xNVSE plugin logs the
  quit when xNVSE announces it (menu, `qqq`), before NVTF ends the process, and `crash.plugin_log` reads
  it. Sessions 2026-12-01 to 12-03 that quit from the menu all say "no crash detected". (before 1.3.0)
- **The "used by your saves" guard refused override-only patches** (a mod's Merge Fix needed
  `--force`). `esp.adds_forms` reads record headers only; a plugin whose every record belongs to a master
  is left out of `saves_needing`, in the app and the CLI. On the test setup 56 of 178 plugins are
  override-only (the FOLM patches, TTW patches, LOD plugins), checked in 0.1 s. (2026-12-06)
- **Mod list installs printed every Nexus requirement note.** The list now checks once, after its last
  mod: what's still missing, each said once; "may need, for some setups" notes are only counted. (2026-12-06)
- **Readme files showed up as file conflicts.** `deploy.is_doc` leaves out readme files anywhere and
  documents at the top of Data / the game folder. (2026-12-06)
- **`folm.py move` had `--after` only.** `--before` added (`Manager.move_before`). (2026-12-06)
- **An interrupted deploy could sweep the game's own files into Overwrite** (seen 2026-11-23: vanilla
  FalloutNV.esm caught into Overwrite, winning over TTW's). Cause: an undeploy cut off after it put the
  originals back but before it removed `deployed.json`; the next run took each original for a linked file
  a tool had changed. Now undeploy saves the manifest after each phase, the catcher skips originals whose
  backup is back in place, and a deploy writes a journal (`deployed.json.journal`) as it goes, so a deploy
  killed half-way is recovered on the next run. (2026-12-06)
- **Updating a mod kept its old name and always printed "enabled".** An update with a new name
  (`--name`, a mod list's name) now renames the mod (`Manager.rename_mod`: folder, every profile, the
  deploy record and "handled by" notes in one step, so undeploy still knows the files); the CLI prints the
  real on/off state. (2026-12-06)
- **A deployed file whose mod copy disappeared, or was renamed, was taken for a game file.** Each link's
  inode is recorded on deploy and undeploy matches by it. (before 1.3.0)
- **"Optional …" folders and a second `Data/data/` were installed into Data** (Vegas Shaders, Delilah).
  `detect` lists them as `skip` and the install leaves them out, with a warning naming each. (2026-12-06)
- **Mod lists picked a browser's second copy** ("file (1).7z") over the original. The original wins when
  both are there. (2026-12-06)
- **`secondwind/nvhr-src` was a git clone inside FOLM's repo.** It's in `.gitignore`; our changes are
  kept as `second-wind-changes.diff`.
- **Crash report false "frozen PC" / CRASH after a clean quit** (memory.log read only 200 KB, report
  written before the watcher's last sample). Now read whole, and the report waits for the watcher.
  (2026-11-27)
- **Installer didn't know `RaceMenuPresets/`** (mahPresetFemale). Added to `DATA_DIRS`. (2026-11-28)
- **Per-profile saves didn't reach the game** (`SLocalSavePath` in Fallout.ini, overridden by
  FalloutPrefs.ini). Dropped in 1.2.0: all profiles share the game's Saves folder, and the Saves tab checks
  each save against the selected profile. `save_dir` reads the folder the way the game does. (1.2.0)
- **Conflict scan rebuilt the game-file list once per mod file** (`deploy.conflicts`), so its time grew
  with mod files × game files. Now built once per scan; one refresh shares one scan
  (`Manager.reusing_conflicts`); the LOOT masterlist is parsed with libyaml and kept in memory until the
  file changes. 17 s → 1.3 s per refresh on TTW + generated LOD, same results. (1.2.0)

## CoreOut Economy package leftovers (2026-12-11)
- Master Trader: +10% more off with your best-reputation faction (needs a vendor -> reputation faction map).
- Barter Town: vendors carry 10% more caps (needs the vendor's merchant container from a script).
- Haggle: Fallout 3 percent-style speech checks aren't counted as skill checks either (Mojave first).
- NVForever: the trade screen ignores "Calculate Buy Price" perk entries and SetBarterPriceMult (bug list).

## CoreOut: later design items (user, 2026-12-11)
- Faction stores built 2026-12-13 (bear-store.md), not yet tested in game.
- Vendors refusing the other side's money (faction vendor lists), and the fake Sunset Sarsaparilla caps raider hole.
- NCR bills 500/2,000/10,000 caps, Legion coins matching (mangled 500, denarius 2,000, aureus 10,000), a Strip currency later, NCR and Legion quests paying 50-500 in their money, the Sunset Sarsaparilla plant
  as the endgame hook (docs/mods/currency.md).


## Audit 2026-12-13: open items (confirmed bugs were fixed; these weren't confirmed or are small)
- FOLM core: Fallout.ini read as UTF-8 (cp1252 bytes could be changed on rewrite); undeploy's folder tidy may
  remove empty folders that existed before; no warning past 255 active plugins; non-FolmError errors end the CLI
  in a traceback. (Order for 1.5: docs/cleanup-1.5.md.)
- GUI: `_refresh_done`'s fallback read runs on the window's thread and loses queued callbacks if it fails; the
  download Install button looks enabled during a job (it now refuses).
- Packaging: PySide6/shiboken6 6.8.1 wheels say Python < 3.14, runtime 26.08 has 3.14 (local build unpacks them;
  Flathub's pip may refuse); PyYAML 6.0.3 in the Flatpak vs 6.0.2 in requirements.txt.
- NVForever edition: the old sandbox home `~/.var/app/io.github.JuneXenvette.FOLM/data/nvforever` is unused now.
- CoreOut: haggling also offers at casino cashiers (barter menu); `ShowBarterMenu` with a negative value (markup)
  is untested in the original game; if HaggleOpen's reopen fails, `*COReopen` skips one haggle box.
