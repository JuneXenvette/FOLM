# CoreOut on NVForever: the path forward (2026-12-05)

**Decision (user, 2026-12-05):** GrimOut is no longer "CoreOut + Sexout". The Sexout layer becomes its own
project, **GrimOut: Sexout Overhaul**. CoreOut (immersive, hard, no Sexout) should also run in
[NVForever](https://github.com/LootJunkieAzza/NVForever), the open-source engine. Nothing in this plan
needs Sexout.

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
| The twelve price numbers (buy 4x weapons...) | `fBuyMult*`, `fSellMult*` | **no**: player setting only |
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

## GrimOut: Sexout Overhaul
Separate project, original engine first. Not part of this plan. Sexout's heavy NX/scripting has not been
checked against NVForever; `--check-scripts` can do that later on the Sexout set.
