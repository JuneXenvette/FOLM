# NVForever bug list, with fixes (to send upstream)

Upstream: LootJunkieAzza/NVForever. Source checked at main 02c498d (our copy:
/tmp/claude-1000/s/727127755888/scratchpad/nvf-src, a scratch folder: clone again if it's gone).

**Plan (user, 2026-12-10):** on 2026-12-11, after our own updates (FOLM 1.4), send these through a fork: one branch
and one pull request per fix, each with a test, the way upstream's own PRs do. Nothing is posted without the user's
OK. Same order as below: the save bug first.

**Only general NVForever bugs go here (user, 2026-12-10):** anything that comes from our own design (CoreOut's
compass rules, companions, our UI and Pip-Boy patches) is fixed on our side and kept out of the upstream report.
Those are in [../mods/coreout-nvforever.md](../mods/coreout-nvforever.md).

| # | Bug | Seen | Where | Fix |
|---|-----|------|-------|-----|
| 1 | A NaN script float makes the save unloadable | 2026-12-10, Save 5 on | `crates/fnv-script/src/vm.rs:25` `Value::Num(f64)` | Write non-finite floats as text and read them back |
| 2 | NVForever.ini undoes the mods' Tweaks INIs | 2026-12-10 | `engine/nvf-play/src/settings.rs` `store_now`, `apply_stored` | Keep only the switches the player changed |
| 3 | Plugins in `--mod-layer` folders are skipped | 2026-12-09 | see [issue-mod-layer-plugins.md](issue-mod-layer-plugins.md) | there |

## 1. A NaN script float makes the save unloadable
The full write-up is [issue-save-nan.md](issue-save-nan.md). MCM 1.5.1's `MCMScaleScript` does
`fmod fVTemp2 fVInc2` with a 0 step, so four of its floats are NaN (the original game does the same). serde_json
writes NaN as `null`, and loading then fails with `invalid type: null, expected f64`. The game drops back to the main
menu, which looks like a crash.

**Fix:** give `Value::Num` a `serde(with = ...)` that writes NaN and ±inf as the strings `"NaN"`, `"inf"`, `"-inf"`,
and reads those strings and `null` back as NaN. Reading `null` keeps the saves already written loadable.

**Test:** a script var NaN goes through save and load unchanged.

**Also:** one bad field shouldn't lose the whole save. Name the script and variable in the error.

## 2. NVForever.ini undoes the mods' Tweaks INIs
`apply_modular_stewie_inis` puts the mods' `Tweaks\INIs\*.ini` into the tweaks first, then `apply_stored` puts every
NVForever.ini switch on top. `store_now` writes every switch, defaults included. So once the file exists,
`tweak-disable-fast-travel=0` beats a mod's `bDisableFastTravel=1`, and a mod's tweaks only work on a first run.

**Fix:** write a switch only if the player changed it from the default (or mark those rows as explicit choices), and
let a mod INI win over a default.

**Test:** with an INI written at defaults, a modular INI's `bDisableFastTravel=1` still applies.

## To reproduce first (not ready to send)
- **Whole-PC lock-up, 2026-12-10 18:47** (run log nvforever-20261210-212413-906739.log): waiting 5 hours, then an
  autosave, then B42 Bash (melee bash). The last line is `FireWeapon: 0x22000806 fires B42BashAttackRayWeapon`.
  After that the log says nothing for two minutes, and the PC had to be powered off. The same bash worked twice in an
  earlier run (20:44), so it isn't every time. Earlier in the run RAM was at 90 %, and NVForever used 5 GB of GPU
  memory. Most likely the game thread got stuck and kept taking memory until the system swapped itself solid. Need a
  repeat (bash right after a wait) before it goes upstream.

- **Killing an attacker counted as a crime, 2026-12-10 21:55** (same run log): the player fought a Mojave Wildlife
  creature (MoWildSpawnWastelandValleyRoad 0x14002B01). A The Living Desert Travelers Mr. Handy (0x1802003C) "helps"
  the creature against the player (`provocation:` line), opens fire, and is killed. The kill then gives
  `crime: infamy with NCR 0 -> 30`, so NCR goes to Distrusted. Two questions:
  - Should a traveler side with a wild creature at all? Check the provocation rule against the decompilation.
  - Should killing an actor who is already fighting the player count as murder?
  Repeat it before sending.

- **Script compiler: two names read as unknown functions (found 2026-12-18, check first).** fnvtool's
  script-runner reports `e` (Animated Cigarettes.esp) and `arHotkeys` (Delay DLC - TTW.esp) as functions NVF
  doesn't have. Neither looks like a function: `arHotkeys` reads like an array variable, `e` like part of a
  number such as `1e5`. Before sending: find the exact lines and confirm the original game's compiler accepts
  them. General bug only (any mod using that syntax).

## Our side until these land
- Our NVForever.ini fixes are made by hand, with a backup in ~/FOLM-personal: no fast travel, no enemies, repair any
  armour, quest marker reach 1, pips only in danger, hardcore tweaks.
- ~/FOLM-personal/tools/fix_nvf_save_nan.py repairs saves hit by bug 1.

## Barter menu ignores perk and script price changes (found 2026-12-11)
- **What:** the trade screen's prices (engine/nvf-play/src/menu/barter.rs) come only from the four fBarter*
  settings and ShowBarterMenu's discount. Two price sources the original game applies are missing:
  1. Perk entry point "Calculate Buy Price" (0x11), e.g. Master Trader (x0.75 vanilla), Fallout 3's Scoundrel,
     TTW's Barter Town: the multiplier never reaches the menu (only GetCalculatedItemValue mentions it).
  2. JIP's SetBarterPriceMult: stored in jip12.price_mults and read by GetCalculatedItemValue, but the menu's own
     prices don't use it.
- **Expected:** both change what the player pays/gets in the open trade, as in the original game.
- **Seen with:** any vendor after taking Master Trader (console: player.addperk MasterTrader); a script calling
  SetBarterPriceMult 0 1.0 during a trade.
