# CoreOut on NVForever: the path forward (2026-12-05)

**Decision (user, 2026-12-05):** CoreOut (immersive, hard) should also run in
[NVForever](https://github.com/LootJunkieAzza/NVForever), the open-source engine.

Everything below was measured against NVForever v0.9.1, from its release's `fnvtool` and its source
(`main`, 2026-12-03), and against the CoreBase profile (CoreOut's load order, 117 active plugins, 223 mod
folders). Nothing has been played in NVForever yet.

## What we measured

**Scripts: almost everything compiles there.** `folm.py --edition nvforever nvforever --check-scripts`
(new, runs NVForever's own `fnvtool ext report` + `ext script-runner --udf`) over all of CoreBase:
37 plugins with extender scripts and 220 Script Runner / function files. Only four mods call something
NVForever doesn't have:

| Mod | Function | Likely meaning |
|---|---|---|
| JAM 4.6 | `ySIGetTagTrait` (2 scripts) | real: ySI's tag lookup isn't built yet; JAM's item tags won't show |
| Hair Patcher Two | `GenericCheckForm` | check: maybe a UDF name, not an engine function |
| Animated Cigarettes 2.6 | `e` | almost surely a variable read as a call: check the script |
| Delay DLC TTW | `arHotkeys` | same: an array variable, check |

CoreOut 1.0-test itself (its plugin, 2 Script Runner files, 38 `.gek` functions), Home Sweet Home and
Professions: **all clean.**

**Stewie's Tweaks: built into NVForever, but only part of it comes from mods.** CoreOut's rules sit in the
main `nvse_stewie_tweaks.ini`, which NVForever does **not** read (its notes: "the base INI does not supply
defaults"). It does read mod-shipped `NVSE\Plugins\Tweaks\INIs\*.ini` (the same modular format the real
Stewie's Tweaks reads) and `NVSE\Plugins\Tweaks\GameSettings\*.ini`. Checked key by key in
`engine/nvf-play/src/tweaks.rs` and `crates/fnv-game/src/stewie_inis.rs`:

| CoreOut setting | Key | From a mod's INI in NVF? |
|---|---|---|
| No fast travel | `bDisableFastTravel` | yes |
| No enemies on the compass | `bHideEnemyMarkers` | yes |
| Merchants keep to their buy/sell lists (vendor types) | `bBarterCheckActorBuySellFlags` | yes |
| Barter prices by kind, on/off | `bUseCustomBarterPriceMultipliers` | yes |
| The twelve price numbers (buy 5x weapons...) | `fBuyMult*`, `fSellMult*` | **no**: player setting only |
| Movement penalties + speeds | `bMovementPenalties`, `i*SpeedPercentage` | **no**: player setting only |
| Quest markers by distance | `bDistanceBasedQuestMarkerVisibilty` | **no** |
| Skill points rule | `bModifySkillPointsEarned`, `iSkillPointBase`, `fPointsPerInt` | **no** |
| XP multiplier | `fXPMultiplier` | **no** |
| Perks per level | `iPerksPerLevel` | yes |
| Better flycam | `bBetterFlycam` | yes |
| Ammo only to weapon traders | `bAmmoRequiresWeapons` | not in NVForever at all |

## The plan

### Step 1: CoreOut ships its own rules (works in both engines)
Move CoreOut's Stewie settings out of the player's main INI and into CoreOut itself:
`NVSE\Plugins\Tweaks\INIs\CoreOut.ini` (tweaks) and `NVSE\Plugins\Tweaks\GameSettings\CoreOut.ini` (game
settings). Stewie's Tweaks reads these in the original game, NVForever reads the "yes" rows above.
`make_coreout.py` writes them; the "Stewie Tweaks INI" mod goes back to stock. Side win: CoreOut stops
depending on edits to someone else's INI, which a public release needs anyway.

**Done 2026-12-05:** `make_coreout.py` writes `NVSE/plugins/Tweaks/INIs/CoreOut.ini` (31 settings, checked
value by value against Personal's INI; test: `tests/test_coreout_tweaks.py`). No GameSettings file was needed:
CoreOut sets no game settings through Stewie. Left out on purpose: `bAmmoRequiresWeapons`, which only works
under `bBarterCheckActorBuySellFlags` (off in Personal's INI), so it never did anything; it joins the
vendor-types plan. Still to do by hand: put the "Stewie Tweaks INI" mod back to stock once the new CoreOut
build is installed (the mod freeze: the user's call).

### Step 2: the "no" rows, done by CoreOut's own scripts where it already can
- **Movement:** `Pace.gek` already sets the player's SpeedMult. Add the backward/sideways part there
  (only when the engine's own penalties are off), or leave movement penalties to the player's Tweaks tab.
- **XP:** `XP.gek` already does quests 1.75x / rest half; make it the only source (drop `fXPMultiplier`).
- **Quest markers:** `Compass.gek` hides the compass with `SetUIFloat` on HUD tile paths. NVForever draws
  its HUD with its own code, so this likely does nothing there. Fallback: `bHideEnemyMarkers` (yes) plus the
  player's quest-marker setting. Test first.
- **Prices:** until NVForever reads the numbers from mods, a one-line note in CoreOut's README for NVF
  players ("Tweaks tab > Barter Prices by Kind: these numbers"), or Step 4.

**Done 2026-12-05 (first pass):**
- CoreOut's README now ends with "Playing on NVForever": what NVForever applies from CoreOut.ini by itself, and
  every other CoreOut Tweaks value for NVForever players to set by hand (built from `STEWIE` minus `NVF_READS`
  in `make_coreout.py`, so it stays in step).
- XP and movement stay on Stewie's settings for now. Scripting them would apply twice in the original engine
  (where Stewie's Tweaks already does it), and a script can't tell which engine it's in. Until Step 4, NVForever
  players set `fXPMultiplier` 1.75 and the movement penalties themselves (the README says so). Without the XP
  setting quests give 1x and everything else about 0.29x.
- `Senses.gek` no longer uses `HasSpell` (NVForever doesn't have it yet): a per-session mark on each creature.
  The whole build is now "all clear" in NVForever's fnvtool, easter eggs included.
- Compass: `SetUIFloat` compiles there, but whether NVForever's own HUD has those tiles is a Step 3 test.

### Step 3: a CoreOut profile for NVForever in FOLM
- New NVForever-edition profile "CoreOut (NVF)" from `FNV Mod Archives/3 NVForever/1 New Vegas` (plain New
  Vegas first; TTW is "fairly buggy, occasional CTD" per NVForever's wiki).
- Run `--check-scripts`, then a new game. Test list: the Core/Grim start prompt, MCM pages (NVF draws MCM on
  the pause menu's Mods page), needs/sickness loops, compass mode, perk-per-level, barter in Goodsprings,
  Readius.
- Rebuild the load-order patches for this profile (the CoreBase Merge Fix / Conflict Patch don't fit it).
- Not needed there: NVHR and Second Wind (NVForever is 64-bit, no 4 GB limit), Enhanced Camera / FOLM
  Camera (NVF has its own first-person body and head bob), Vegas Shaders (NVF's enhanced graphics), crash
  loggers. FOLM already marks these.

**Done 2026-12-05 (first pass, not played yet):**
- A New Vegas-only CoreOut: `make_coreout.py --nv-only DIR` (leaves out `TTWPerks.gek`, which names a TTW
  global, and its call) and `make_coreout_esp.py --nv-only FalloutNV.esm DIR/CoreOut.esp` (masters: FalloutNV
  and its 5 DLCs; CoreOut's own ids keep their low 24 bits; the Fallout 3 perks it would cut aren't there).
  188 records. Tests: `tests/test_coreout_nv_only.py`.
- FOLM NVForever profile "CoreOut (NVF)": The Mod Configuration Menu (XML FOMOD), MCM BugFix 2, MCM Extender,
  "CoreOut 1.0-test (New Vegas only)". Preflight passes; `--check-scripts` is all clear.
- The Courier edition must be undeployed before playing NVF (Courier's deployed TTW mod holds its own copies
  of FalloutNV.esm and the DLC esms, which then load from the wrong place). Courier's Play redeploys it.
- No load-order patches needed for this small list.
- NVForever's "Full screen" set to borderless (`borderless=1` in NVForever.ini).
- What's built so far loses nothing on plain New Vegas: the "left out" perks (Puppies, Almost Perfect, No
  Weakness, Karmic Rebalance, Daddy's Boy/Girl) are ones CoreOut removes under TTW; Cyborg's slower needs and
  the Daddy's Lessons books only apply when TTW is loaded. The perk *plans* do lean on Fallout 3 and add-on perks
  (Scoundrel, Master Trader, Black Cat, Silent Assassin, Daddy's Boy/Girl...): the user decided (2026-12-05) that
  CoreOut makes its own original versions. Full review and decisions: `perks-with-and-without-ttw.md`.

### Step 4 (optional, upstream): let mods set the rest
The "no" rows are a small change in NVForever (`apply_modular_overrides_to_settings` in
`engine/nvf-play/src/tweaks.rs` maps more keys). For personal use we can patch and build it ourselves
(slow on the current PC); for everyone it would be a pull request to NVForever (GPL-3). The user decides
if and when anything is sent.

### Step 5: the four unknown functions
Check `e`, `arHotkeys`, `GenericCheckForm` by reading those scripts (likely false alarms). JAM's
`ySIGetTagTrait` only affects its tag display; fine to live with.

## The full CoreOut setup on NVForever (2026-12-09)

The tested Courier profile "CoreOut" (list `CoreOut 2026-12-09.folmlist`: 228 mods, 222 on, TTW 3.3.3b base) is
now a FOLM NVForever-edition profile, **"CoreOut 2026-12-09 (NVF)"**, and the active one: 186 mods, the same plugin
order (118 active plugins), with FOLM Merge Fix / Conflict Patch (CoreOut) kept (none of the mods left out has a
plugin, so the patches still fit). FOLM wrote NVForever's `plugins.txt` and `mod-order.txt` and linked the 186 folders
into `~/.local/share/nvforever/mods`, so the launcher's Mods page shows the same list.

How the mods got there: each folder is a hard-link copy of the Courier one (`cp -al`, no extra disk space), as
"Tale of Two Wastelands" already was. 13 folders the NVF edition already had (TTW, the B42 mods, MCM BugFix 2, MCM
Extender, Classic Fallout Weapons Remastered) had the same files and were reused. CoreOut itself is the new NVForever
build, "CoreOut 1.1-test (NVF)" (below), not the Courier folder. Hard links share the file: a mod changed in place in
one edition changes in the other too (FOLM's installs write new files, so they don't).

Checks (FOLM Flatpak, 2026-12-09): preflight shows only the two known warnings (the Courier edition is deployed, so
undeploy it before playing NVForever; TTW's start isn't on in the launcher's Mods page). `--check-scripts`: 32
plugins and 230 Script Runner / function files; the only problems are the four from the first check (JAM, Hair
Patcher Two, Animated Cigarettes 2.6, Delay DLC TTW). Not played yet.

How the mods were sorted:
- **works**: plugins, archives and loose files NVForever reads, and mods whose scripts all compile there. Also the
  built-in extenders whose files it reads (TTW.ini, JIP's text-input menu), and plugins NVForever has its own
  version of that reads the plugin's INI (hNVSE, MoonlightNVSE, Bullet Snap; their DLLs don't run).
- **needs**: an NVSE plugin (DLL) NVForever doesn't have, the original renderer's shaders, or an engine patch it
  doesn't need. Not moved: nothing in them would load.
- **unknown**: moved and on, but only playing shows if they do their job (a missing function, UI and HUD replacers,
  kNVSE animation sets, LOD).

Totals: 147 works, 36 needs, 39 unknown, 6 off in the Courier profile (not moved).

| # | Mod | NVForever | Why |
|---|---|---|---|
| 1 | Tale of Two Wastelands | works | loaded in NVForever on 2026-12-06 (FOLM links the mod folders); turn on TTW's start on the launcher's Mods page |
| 2 | xNVSE 6.4.9 | **needs** | built into NVForever (its loader and DLLs don't run there) |
| 3 | TTW NVSE 3.3.3b | works | built in; NVForever reads its TTW.ini |
| 4 | JIP LN NVSE 57.30 | works | built in; its text-input menu file is used |
| 5 | JIP LN Settings INI | **needs** | NVForever never reads jip_nvse.ini; JIP's game patches are its own options |
| 6 | JohnnyGuitar NVSE 5.28 | works | built in (DLL ignored) |
| 7 | ShowOff xNVSE 1.84 | **needs** | built in (DLL only) |
| 8 | ShowOff INI | **needs** | ShowOff's INI isn't read (its functions are built in) |
| 9 | Stewie Tweaks 10.05 | **needs** | built in; its own in-game menu files are for its DLL |
| 10 | Stewie Tweaks INI | **needs** | NVForever doesn't read the main Stewie INI (CoreOut ships its own Tweaks INI) |
| 11 | kNVSE 37 | **needs** | built in (DLL only) |
| 12 | NVTF INI | **needs** | NVTF's settings (DLL above) |
| 13 | Crash Logger 3.0 | **needs** | DLL; NVForever has its own logs |
| 14 | hNVSE 1.2 | works | NVForever's own version reads hNVSE.ini (region lists) |
| 15 | Enhanced Camera 1.4c | **needs** | DLL; NVForever has its own first-person body |
| 16 | (a personal-side plugin, not named here) | **needs** | DLL only; stays in the personal list |
| 17 | NVHR 4.3 | **needs** | not needed: 64-bit engine, no 4 GB heap limit |
| 18 | OneTweak (FNV) | **needs** | DLL; NVForever has its own window modes |
| 19 | Vegas Shaders 1.1.0 | **needs** | the original renderer's shaders (DLL) |
| 20 | Vegas Shaders DXVK Build | **needs** | game-folder d3d9.dll for the original renderer |
| 21 | Shader Loader 1.4 | **needs** | the original renderer's shaders (DLL) |
| 22 | Climate Control NVSE | **needs** | not needed: its script function (GetOutgoingWeather) is built into NVForever; the DLL is all the mod has |
| 23 | MoonlightNVSE | works | NVForever's own version reads MoonlightNVSE.ini |
| 24 | Engine Optimizations | **needs** | engine patch (DLL) |
| 25 | NVSE Extender (NX) 20 | **needs** | built in (DLL only) |
| 26 | SUP NVSE 8.55 | **needs** | built in (DLL only) |
| 27 | Iron Sights Aligned 5.4 | works | loose files / archives |
| 28 | Smooth True Ironsights 2.0 (Stewie menu) | **needs** | a menu entry for Stewie's own in-game menu (DLL) |
| 29 | Improved Console 3 | **needs** | DLL only; NVForever has its own console |
| 30 | KEYWORDS 1.01 | works | loose files / archives |
| 31 | B42 Inject 0.15b | works | loose files / archives |
| 32 | B42 Loot 0.16b | works | loose files / archives |
| 33 | B42 Interact 0.17b | works | loose files / archives |
| 34 | Sit Down 1.2.0 | works | loose files / archives |
| 35 | Simple Diseases 1.63 | works | plugin and files |
| 36 | Lootable Safehouse Keys 1.1 | works | Script Runner file: compiles |
| 37 | B42 True Leaning 0.20b | works | loose files / archives |
| 38 | B42 Inertia 1.5 | works | loose files / archives |
| 39 | FOLM Camera (milestone 0) | **needs** | DLL (our own; NVForever has its own camera) |
| 40 | Bullet Snap ReRedux 1.2 | works | NVForever's own version reads BulletSnap.ini; its sounds load |
| 41 | Sound Extender 1.0 | **needs** | built in: NVForever has its script functions (DLL only) |
| 42 | Second Wind 0.1.0-alpha | **needs** | DLL (memory); not needed in a 64-bit engine |
| 43 | FOLM Cheat Terminal 0.7-test | works | scripts compile |
| 44 | CoreOut 1.1-test | works | replaced by the NVForever build, CoreOut 1.1-test (NVF): see below |
| 45 | Kristinas Closet For Type 3 Breeze and Roberts | works | plugin and archives; its _root pictures are ignored |
| 46 | Character Preset Menu 1.2 | **needs** | DLL only, not in NVForever (feature lost) |
| 47 | FNV BSA Decompressor | **needs** | not needed: NVForever reads the original archives |
| 48 | FNV Mod Limit Fix 7 | **needs** | not needed (DLL) |
| 49 | YUPTTW 13.9.1 | works | plugin and files |
| 50 | NVTF 10.61 | **needs** | not needed: NVForever's own frame timing (DLL) |
| 51 | Readius TTW Patch (FOLM) | works | plugin and files |
| 52 | Goodies - Jacobstown Water Fix | works | plugin and files |
| 53 | LOD Fixes and Improvements - NVSE | **needs** | DLL for the original renderer's LOD |
| 54 | LOD Fixes and Improvements - INI | **needs** | its settings (DLL above) |
| 55 | ActorCause Save Bloat Fix | **needs** | DLL; NVForever has its own save format |
| 56 | MercWanderer - TTW Patch (FOLM personal) | works | plugin and files |
| 57 | epock - TTW Patch (FOLM personal) | not moved | off in the Courier profile |
| 58 | Forno VK Icons - TTW Patch (FOLM personal) | works | plugin and files |
| 59 | TTW Additional Perks - Functional Nuclear Anomaly Patch | works | plugin and files |
| 60 | Viewmodel Shake Fix 1.21 | **needs** | DLL only |
| 61 | Vanilla Weapon Scale Fix 1.0 | works | loose files / archives |
| 62 | Homes and Crowds - TTW Patch (FOLM personal) | works | plugin and files |
| 63 | NVWillow - TTW Patch | works | plugin and files |
| 64 | Delilah - TTW Patch (FOLM personal) | works | plugin and files |
| 65 | Imperium Radio - TTW Patch | works | plugin and files |
| 66 | RCSS Water Fix (FOLM personal) | works | plugin and files |
| 67 | TTW Creature Skeleton Fix (FOLM personal) | works | plugin and files |
| 68 | Accurate Stars - Mothership Zeta Patch | works | loose files / archives |
| 69 | Canvas Backpacks - TTW Patch | works | plugin and files |
| 70 | Roberts Courier's Stash DLC Patch 3_3 | works | loose files / archives |
| 71 | Roberts Dead Money DLC Patch 3_3 | works | loose files / archives |
| 72 | Roberts Old World Blues DLC Patch 3_3 | works | loose files / archives |
| 73 | Roberts Lonesome Road DLC Patch 3_3 | works | loose files / archives |
| 74 | Type 3 Honest Hearts - Sorrows Body Fix | works | loose files / archives |
| 75 | FaceGen Tint Fixes for TTW 1.1.1 | works | plugin and files |
| 76 | FaceGen Tint Fixes - EGT Files 1.01 | works | loose files / archives |
| 77 | FOLM Merge Fix (CoreOut) | works | plugin and files |
| 78 | FOLM Conflict Patch (CoreOut) | works | plugin and files |
| 79 | MCM 1.5.1 | unknown | NVForever draws MCM on the pause menu's Mods page; mcm.dll doesn't run |
| 80 | MCM BugFix 2 | works | already used in the NVF profiles |
| 81 | UIO 2.30 | unknown | NVForever reads UIO's include rules itself; its DLL doesn't run |
| 82 | Distributed Necklaces and Chains 4.7 | works | plugin and files |
| 83 | LootMenu 1.16 | not moved | off in the Courier profile |
| 84 | MCM Extender | works | NVForever adds its JSON menus to MCM (CoreOut's menu is one) |
| 85 | JAM 4.6 | unknown | calls ySIGetTagTrait (2 scripts), which NVForever doesn't have yet: its item tags won't show |
| 86 | Vanilla UI Plus 9.48 | unknown | menu XML replacer; NVForever draws its own HUD and menus from the XML: partly |
| 87 | Forno and VK UI 0.12 | unknown | menu XML/icons; NVForever's own menus: partly |
| 88 | Primary Needs HUD 4.1 | unknown | HUD tiles injected by scripts; NVForever draws mod tiles over its own HUD (fnvtool ui mod-tiles) |
| 89 | Flashlight NVSE 1.22 | works | plugin and files |
| 90 | ISControl 2.3 | unknown | kNVSE animation sets (NVForever's kNVSE animations are a first slice) |
| 91 | HIPControl 0.1b3 | unknown | kNVSE animation sets (first slice) |
| 92 | B42 Inspect 1.02 | works | plugin and files |
| 93 | B42 Quickthrow 3.1b | works | plugin and files |
| 94 | B42 Melee Bash 0.6b | works | plugin and files |
| 95 | B42 Recoil 0.5 | works | loose files / archives |
| 96 | Much Needed LOD | unknown | LOD (see Generated LOD) |
| 97 | Much Needed LOD - NMC Patch | unknown | LOD |
| 98 | LODIFY FNV Wall_SoGB Editon | unknown | LOD |
| 99 | Delay DLC TTW 1.1 | unknown | fnvtool reads a call to `arHotkeys` (likely an array variable) |
| 100 | EVE 1.19 | works | plugin and files |
| 101 | Two Wastelands Redesigned 1.4 | works | plugin and files |
| 102 | Waster Scarf Fixed 2.0 | works | plugin and files |
| 103 | Revealing Scarf Voice Fix | works | plugin and files |
| 104 | Readius NV 1.1 | works (size option ignored) | plugin and files; its Tiny..Huge options set fPipboy1stPersonFOV, which NVForever 0.9.1 doesn't read (fixed at 47, Readius's smallest), so the Pip-Boy sits far away on every setting |
| 105 | Enhanced Movement | works | plugin and files |
| 106 | Restored Physics Sounds 2.0 | works | plugin and files |
| 107 | Freeside Lights Imposter | works | plugin and files |
| 108 | Lucky 38 Suite Strip View 1.1 | works | plugin and files |
| 109 | VNV LOD Guide Plugins Merge | unknown | LOD |
| 110 | High Priority Core | not moved | off in the Courier profile |
| 111 | High Priority Trees - Vanilla | not moved | off in the Courier profile |
| 112 | High Priority LOD - TTW | unknown | LOD |
| 113 | Mercenary Wanderer | works | plugin and files |
| 114 | Tactical Clothing Outfits | works | plugin and files |
| 115 | Flashlight NVSE - Brighter (FOLM personal) | works | plugin and files |
| 116 | TTW Perks Expanded 5.8 | works | plugin and files |
| 117 | TTW Additional Perks 1 | works | plugin and files |
| 118 | Functional Nuclear Anomaly TTW 1.1 | works | plugin and files |
| 119 | FNV Outfits 3.0 | works | plugin and files |
| 120 | SmallerTalk 1.2.6 | works | plugin and files |
| 121 | Animated Cigarettes 2.5 | works | plugin and files |
| 122 | Animated Cigarettes 2.6 update | unknown | fnvtool reads a call to `e` (likely a variable read as a call) |
| 123 | Casino Crowds 1.2 | works | plugin and files |
| 124 | Novac Apartment Revised TTW 1.1 | works | plugin and files |
| 125 | Arroyo 88 1.0 | works | plugin and files |
| 126 | Vulpes Inculta Companion 1.6 | works | plugin and files |
| 127 | NVWillow 1.10 | works | plugin and files |
| 128 | Delilah 1.7 | works | plugin and files |
| 129 | 188 Veronica Update 02 | works | plugin and files |
| 130 | Wasteland Courier 1.2 | works | plugin and files |
| 131 | Wasteland Courier - Shoulderless | works | plugin and files |
| 132 | RCSS 2.2 | works | plugin and files |
| 133 | NCR Rearmament Lore 1.5 | works | plugin and files |
| 134 | The Living Desert 2.7.3 | works | plugin and files |
| 135 | Mojave Wildlife 2.1.0 | works | plugin and files |
| 136 | Prodlimen Creature Pack 14.02 | works | plugin and files |
| 137 | Prodlimen Creature Pack - DC Robot Voices | works | plugin and files |
| 138 | NAWEMO 1.3.3 | works | plugin and files |
| 139 | Imperium Radio 1.3 | works | plugin and files |
| 140 | Afterglow - Neon Illumination 2.02 | works | plugin and files |
| 141 | Desert Natural Weathers TTW | works | plugin and files |
| 142 | Optional FIles FOMOD Installer | works | plugin and files |
| 143 | Longer Weather Transitions | works | plugin and files |
| 144 | Atmospheric Lighting Tweaks - TTW | works | plugin and files |
| 145 | Accurate Stars | works | loose files / archives |
| 146 | Mojave Nights FOMOD | works | plugin and files |
| 147 | Epock Tactical Clothing Remix | works | plugin and files |
| 148 | The Man with No Name outfit and guns | works | plugin and files |
| 149 | The Man with No Name - No Poncho Vest | works | plugin and files |
| 150 | Canvas Backpacks | works | plugin and files |
| 151 | Canvas Backpacks - Cleaned (FOLM personal) | works | plugin and files |
| 152 | Mojave Delight For Type3 1.1 | works | plugin and files |
| 153 | Simple Hairs | works | plugin and files |
| 154 | Roberts New Vegas Main 3_4 | works | plugin and files |
| 155 | Acies YunDao Hair Pack | works | plugin and files |
| 156 | Hair Patcher Two 1.1 | unknown | calls GenericCheckForm (unknown to NVForever; maybe a UDF name) |
| 157 | Roberts Race Bodies (FOLM personal) | works | plugin and files |
| 158 | Tough Girl Outfit 5 | works | plugin and files |
| 159 | Tough Girl Outfit - Warchild Patch | works | plugin and files |
| 160 | Perk Per Level | works | Tweaks\GameSettings INI: NVForever reads it |
| 161 | Vanilla Plus Terrain Textures 1.0.2 | unknown | made for VPT's shaders (left out above) |
| 162 | Freeside Sign (animated) | works | loose files / archives |
| 163 | Much Needed LOD fixed rocks color | unknown | LOD |
| 164 | LODadditions | unknown | LOD |
| 165 | FNV LOD Supplementation | unknown | LOD |
| 166 | FNV LOD Supplementation - Optional Overpasses | unknown | LOD |
| 167 | TCM's LOD Overhaul | unknown | LOD |
| 168 | More LODs Additions and fixes | unknown | LOD |
| 169 | More LODs NMC Satellite dish lod patch | unknown | LOD |
| 170 | Curated Rock LOD | unknown | LOD |
| 171 | Different LOD mods little tweaks and additions | unknown | LOD |
| 172 | LODIFY | unknown | LOD |
| 173 | Decent LOD Kit | unknown | LOD |
| 174 | TTW Fallout 3 LOD | unknown | LOD |
| 175 | Physically Based LOD | unknown | LOD |
| 176 | Nuclear Core | unknown | LOD |
| 177 | Nuclear Core - NMC Patch | unknown | LOD |
| 178 | Nuclear Trees - Vanilla | unknown | LOD |
| 179 | Wasted LOD - Cliffs of DC | unknown | LOD |
| 180 | RubbleBlockade LOD Fixed | unknown | LOD |
| 181 | 3rd Person Animation Fixpack 1.31 | unknown | animation files (kNVSE folders) |
| 182 | Enhanced Animations - 3rd Person Movement 1.03a | unknown | kNVSE animation folders (first slice) |
| 183 | Colossus T49 - Helmet Files | works | loose files / archives |
| 184 | Prodlimen Creature Pack - Assets 14 | works | loose files / archives |
| 185 | AsukaHUD_1_1 | unknown | HUD XML; NVForever's own HUD |
| 186 | EVE Lite TTW 2.0 | works | plugin and files |
| 187 | NVAO Guns 1.1 | works | loose files / archives |
| 188 | NVAO Guns - Various Hotfixes 1.1.3 | works | loose files / archives |
| 189 | RCSS - Normal CSS Textures | works | loose files / archives |
| 190 | RCSS - Dark Red Textures | works | loose files / archives |
| 191 | RCSS - Dark Blue Textures | works | loose files / archives |
| 192 | RCSS - Default Blue Textures | works | loose files / archives |
| 193 | Colossus T49 3 (Performance) | works | plugin and files |
| 194 | Classic Fallout Weapons Remastered 1.2 | works | plugin and files |
| 195 | NMCs Texture Pack LARGE Pack SINGLE FILE FOR NMM | not moved | off in the Courier profile |
| 196 | NMCs Texture Pack Performance Pack | works | loose files / archives |
| 197 | Large Patch May 2020 | works | loose files / archives |
| 198 | NMCs Textures NV MEDIUM Pack Part 1 of 2 FOR NMM | works | loose files / archives |
| 199 | NMCs Textures NV MEDIUM Pack Part 2 of 2 FOR NMM | works | loose files / archives |
| 200 | NMC New Vegas Patch for ALL Sized packs | works | loose files / archives |
| 201 | Naval Chair Fix | works | loose files / archives |
| 202 | Water Tower Clark County Fix | works | loose files / archives |
| 203 | Enhanced Blood Textures 2.22c | works | plugin and files |
| 204 | PM's HD Legion Overhaul 2K | works | loose files / archives |
| 205 | T3 Armors and Outfits (Exeter) | works | loose files / archives |
| 206 | Generated LOD | unknown | NVForever builds its own distant terrain; object LOD from these files untested |
| 207 | BOG Body Replacer 2.0 | works | loose files / archives |
| 208 | Roberts Support for Male Outfits v8 | not moved | off in the Courier profile |
| 209 | Inked Type 3 (2048) | works | loose files / archives |
| 210 | Type 3 Honest Hearts Complete 2.5 | works | loose files / archives |
| 211 | Type 3 Honest Hearts - Graham Outfit Fix | works | loose files / archives |
| 212 | Lonesome Road Type3 Armors 1.1 | works | loose files / archives |
| 213 | NV Compatibility Skeleton 13 | works | loose files / archives |
| 214 | Megaton Hairs EGMS 2.0 | works | loose files / archives |
| 215 | Roberts Honest Hearts DLC Patch 3_3 | works | loose files / archives |
| 216 | Megaton Hairs 2.1 | works | plugin and files |
| 217 | Mojave Delight Coolhair 1.1 | works | loose files / archives |
| 218 | Parallax Shaders Terrain Optimized 1.0 | **needs** | the original renderer's shaders |
| 219 | LOD Flicker Fix 1.2.1 | **needs** | the original renderer's shaders + DLL |
| 220 | Vanilla Plus Terrain 1.0.2 | **needs** | the original renderer's shaders + DLL |
| 221 | JAM - VNV Configuration | works | loose files / archives |
| 222 | Enhanced Movement INI | works | loose files / archives |
| 223 | The Living Desert - INI | works | loose files / archives |
| 224 | Prodlimen Creature Pack - Config INI | works | loose files / archives |
| 225 | mahPresetFemale 1.0 | works | loose files / archives |
| 226 | TTW Merc Grenade Rifle Fix (FOLM personal) | works | loose files / archives |
| 227 | TTW Loading Screens Fix (FOLM personal) | works | loose files / archives |
| 228 | Roberts Male Hands Fix (FOLM personal) | works | loose files / archives |

## Fallout 3 content on NVForever (decided 2026-12-10)

TTW's Capital Wasteland side isn't expected to work in NVForever until NVForever is complete. So the NVForever
build of CoreOut brings the Fallout 3 content it uses into the Mojave: perks, guns, clothing, uniques, NPCs and the
like. Player homes and locations stay out: they belong to the Capital Wasteland. Fallout 3 and TTW stay required,
because the models, textures and sounds come from the player's own install; CoreOut ships its own records only,
never Fallout 3's files. Where each item turns up in the Mojave follows docs/mods/fo3-weapons-in-nv.md (merchants,
schematics, Wild Wasteland).

## CoreOut on NVForever: the gaps, and the NVForever build (2026-12-09)

Every command, event and function CoreOut 1.1 calls exists in NVForever v0.9.1: `fnvtool ext report` and
`ext script-runner --udf` report nothing, and `ext script-runner --run` runs `gr_coreout.txt`,
`gr_home_sweet_home.txt`, `gr_professions.txt`, `ln_coreout.txt` and `ln_professions.txt` in a headless new game
with all three compile checks at "0 failed" (New Vegas only, and TTW). NVForever's `script stubs` lists no stubbed
function CoreOut uses. What differs is how some of them behave, read in NVForever's source (main 02c498d):

| Gap | Where in NVForever | What CoreOut does there |
|---|---|---|
| `fXPMultiplier` (quests x2.3) only from the player's own Tweaks settings | `crates/fnv-game/src/experience.rs`: the XP tweak multiplies after the perks' Adjust Experience Points entry point | NVF build: hidden perk **CONvfXP**, Adjust Experience Points x2.3, given by `NvfPerks.gek` on every load. XP.gek's settings x0.2174 stay, so kills, locks, hacking, speech and discoveries come to x0.5, as in the original. |
| Skill points rule (`iSkillPointBase` 5, `fPointsPerInt` 0.25) only from the player's settings | `levelup.rs`: `points_for` runs the Adjust Gained Skill Points entry point | NVF build: hidden perk **CONvfSkillPoints**, x0.5 of the vanilla 10 + Int/2 (Int 5: 6 points; Stewie's rule gives 7) |
| Compass groups: no depth 2/3/4 to tell them apart | `ui_hud/copies.rs` makes two `compass_icon_group` copies, then `compass_npc_icon_group`; script paths count `name:N` from the first child | NVF build: `Compass.gek` names the groups (`compass_icon_group:0` places, `:1` quest and your own marker, `compass_npc_icon_group`). Whether hiding a group hides its icons in NVForever's HUD: test in game (NVForever works the marks out in its own code, `compass.rs`, and writes them into these groups when it draws the game's HUD files; its hand-built HUD ignores them). Map markers also by NVForever's own range: below Perception 10 Compass.gek sets `iMapMarkerVisibleDistance` to 0 (compass only; finding places is separate), and puts the game's value back at 10 or in the Markers mode. The dial and its letters are never hidden. Enemy ticks: `bHideEnemyMarkers` from CoreOut.ini. Quest markers and friendly NPC ticks have no setting a mod can change, so they rely on the groups. |
| Quest markers by distance (`bDistanceBasedQuestMarkerVisibilty`, distances 0) not read from mods | tweaks.rs | Covered by Compass.gek (Perception 8 shows the quest group). |
| A load screen never fires menu events (1007 is a side menu, `Game::side_menu`) | `game.rs` | Home's `Arrive.gek` would never run. NVF build: `HSH\ArriveLoop.gek` (main loop, every 30 frames) watches the player's cell and calls Arrive.gek on a change (and once after each load, as a load screen did). |
| Pause menu (1013) open fires only when the Mods page opens | `tiles/mods.rs`, `page_menu_event` | Nothing to do: CoreOut's, Home's and Professions' Open.gek fill their MCM values, and MCM is on that page. |
| Movement penalties (backpedal/strafe speeds) only from the player's settings | tweaks.rs | Left to the player (the NVF build's README lists them). A script can't see which way the player moves without fighting the engine's own speed every frame. |
| Barter price numbers (`fBuyMult*`, `fSellMult*`) only from the player's settings | tweaks.rs | Left to the player (README). No per-kind price setting exists outside Stewie's. |
| `bAmmoRequiresWeapons` not in NVForever | | Not used (it never worked in the original either; vendor-types plan). |

Checked and fine: lockpick (1014), hacking (1055) and sleep/wait (1012) menu events, `SetOnUseAidItemEventHandler`,
`SetOnHitEventHandler`, `SetOnHealthDamageEventHandler`, `SetOnDialogTopicEventHandler`, `OnActorEquip`,
`SetGameMainLoopCallback`, `CallAfterFrames`, the free camera (`Console "tfc"` / `"tm"` go to ToggleFlyCam /
ToggleMenus), `scof`, and every game setting CoreOut sets (`fDiffMultHP*`, `fHC*Rate`, `iSneak*Bonus`,
`iXPReward*`): NVForever reads each one.

**The build:** `make_coreout.py --nvf [--nv-only] OUT_DIR` and `make_coreout_esp.py --nvf FalloutNV.esm
TaleOfTwoWastelands.esm OUT_DIR/CoreOut.esp` (or `--nvf --nv-only FalloutNV.esm ...`). The perks get the two ids
after all of CoreOut.esp's own (000835, 000836) only in this build. Without `--nvf` both builders' output is byte for
byte what it was (checked against the installed CoreOut 1.1-test and a build from the previous commit).
Tests: `tests/test_coreout_nvf.py`. Same plugin name and ids as the xNVSE build, so a save can move between them;
on the original engine the NVF build would apply the XP rate and the half skill points twice (Stewie's Tweaks and the perks), so don't play it there.

Still open: the compass test in game (quest markers at Perception 8, map markers at 10, no NPC ticks, letters always), and the four mods' unknown calls (Step 5).

## Asked for next (user, 2026-12-10)

- **Repair by skill:** Repair 50 or below needs a workbench; 75 repairs anywhere; 100 repairs anywhere and repairing
  at a workbench gives Master Repair (equipment stays in perfect condition for four hours). 51 to 74 still to decide.
- **S.P.E.C.I.A.L. books next to Intense Training (back at 5 ranks, user 2026-12-10):** guaranteed drops in high-risk areas and main plot places,
  and as main quest rewards.
- **Needs HUD on NVForever:** only the "H2O" label shows.
- **Patcher item:** Vanilla UI Plus's container and Pip-Boy text overlaps on NVForever (the "Weight" label over the
  numbers, squashed Pip-Boy text).

## Why fast travel and enemy markers came back (2026-12-10)

NVForever applies the mods' Tweaks INIs first and then every switch in NVForever.ini on top. Once NVForever has
written its settings file, every switch is in it, defaults included, so `tweak-disable-fast-travel=0` and
`tweak-hide-enemy-markers=0` there undo CoreOut.ini. Fixed by hand in the user's NVForever.ini (backup in
~/FOLM-personal). To do:
- **FOLM:** a profile names the NVForever switches it needs (CoreOut: disable-fast-travel, hide-enemy-markers,
  hardcore-tweaks, hardcore-essential-companions) and FOLM sets them on deploy while NVForever is closed, keeping
  the old values to put back when the profile changes.
- **Upstream (NVForever):** only switches the player changed should override a mod's INI. And its compass reads
  iMapMarkerVisibleDistance from the plugins, not the value SetNumericGameSetting gives it, so Compass.gek's map and
  quest markers by Perception don't reach NVForever's compass.

## Notes from play (2026-12-10)
- After the NVForever.ini fix: map markers and location ticks still showed, enemies no longer did. The user wants
  only the compass itself (no places, ticks, quest markers or people), so on NVForever:
  - CoreOut.esp (NVF build) sets iMapMarkerVisibleDistance to 0: no places or ticks.
  - NVForever.ini: tweak-quest-marker-reach=1.00 (no quest markers) and tweak-compass-pips-danger=1 (people only in
    a fight; NVForever has no switch to leave friendly people off entirely: upstream ask). Both are NVForever.ini
    only, so they belong in FOLM's per-profile NVForever switches too.
  - Compass.gek's Perception rules (quest markers at 8, places at 10) can't work on NVForever until its compass
    takes the setting at run time.
- Pip-Boy (Readius) STATS > Perks on NVForever: a dark diagonal shade over half the screen and the perk's text
  cut off at the bottom (Night Person). An NVForever drawing bug to report with the Readius/VUI+ notes.
- Repairers now take clothing too (Stewie's bShowQuestAndNoDRDTItemsInRepairMenu in CoreOut.ini, also set in
  NVForever.ini as tweak-repair-any-armor=1); NVForever's repair menu has Repair All for stacks. Repairers still
  only reach their own Repair skill.

## S.P.E.C.I.A.L. book (next)
One book; reading it asks which stat gets +1 (up to 10). Only at the 14 approved spots and rewards. The test build
(--test-stock) gives Chet 14 of them (user, 2026-12-10).

## Ours to fix, not NVForever's (user, 2026-12-10)
Taken off the upstream bug list (docs/nvforever/bug-list.md) because they come from CoreOut's own design:
- **Compass by Perception:** NVForever's compass takes iMapMarkerVisibleDistance from the plugins and has no
  quest-marker or people switches a mod INI can reach. CoreOut finds its own way (for now: the NVF build's GMST and
  FOLM-set NVForever switches).
- **Companions in Hardcore:** CoreOut detects that a teammate isn't essential on NVForever and makes it essential
  itself, without relying on NVForever's Hardcore Tweaks switch.
- **Pip-Boy Perks page** (shaded half, text cut off): the user says the earlier description was wrong. It may be a
  Readius problem, which we fix in our Readius patch.
- **Vanilla UI Plus overlap:** a CoreOut patcher item, as decided on 2026-12-09.
- **Cheat Terminal sliders don't slide on NVForever** (user, 2026-12-11). Not known yet whether CoreOut's own sliders
  (Home: Hardcore "Days before weariness", Factions "Grace period") do. Both menus' sliders run through the same MCM
  scripts (MCM Extender's MenuShowScale.gek sets the value and limits, MCM 1.5.1's MCMScaleScript moves it), and the
  JSON differs only in CoreOut's sliders having a "default". If CoreOut's don't slide either, it's NVForever's own
  (bug-list.md, likely near the MCMScaleScript NaN of issue-save-nan.md); if only the Cheat Terminal's, it's ours.
