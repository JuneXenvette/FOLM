# NVForever bug list, with fixes (to send upstream)

Upstream: LootJunkieAzza/NVForever. Source checked at main 02c498d (our copy:
/tmp/claude-1000/s/727127755888/scratchpad/nvf-src, a scratch folder: clone again if it's gone).

**Plan (user, 2026-12-10):** on 2026-12-11, after our own updates (FOLM 1.4), send these through a fork: one branch
and one pull request per fix, each with a test, the way upstream's own PRs do. Nothing is posted without the user's
OK. Same order as below: the save bug first.

| # | Bug | Seen | Where | Fix |
|---|-----|------|-------|-----|
| 1 | A NaN script float makes the save unloadable | 2026-12-10, Save 5 on | `crates/fnv-script/src/vm.rs:25` `Value::Num(f64)` | Write non-finite floats as text and read them back |
| 2 | NVForever.ini undoes the mods' Tweaks INIs | 2026-12-10 | `engine/nvf-play/src/settings.rs` `store_now`, `apply_stored` | Keep only the switches the player changed |
| 3 | The compass ignores SetNumericGameSetting iMapMarkerVisibleDistance | 2026-12-10 | `engine/nvf-play/src/compass.rs:447` `marker_range` | Read the setting at run time |
| 4 | SetUIFloat on the HUD compass groups does nothing | 2026-12-10 | `engine/nvf-play/src/compass.rs` (no tile lookup) | Honour the groups' `visible` |
| 5 | The modular INIs can't set quest marker reach | 2026-12-10 | `crates/fnv-game/src/stewie_inis.rs` | Map `bDistanceBasedQuestMarkerVisibilty` and `fMaxExteriorQuestMarkerDistance` |
| 6 | Plugins in `--mod-layer` folders are skipped | 2026-12-09 | see [issue-mod-layer-plugins.md](issue-mod-layer-plugins.md) | there |
| 7 | Pip-Boy (Readius) Perks page: dark diagonal shade, perk text cut off | 2026-12-10 | Pip-Boy screen drawing | to find |
| 8 | Vanilla UI Plus: "Weight" label over its numbers, squashed Pip-Boy text | 2026-12-09 | tile layout | to find |
| 9 | Hardcore teammates are not essential without the tweak | 2026-12-10 | `crates/fnv-game/src/unconscious.rs` | Check against the decompilation |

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

## 3. The compass ignores iMapMarkerVisibleDistance set at run time
`marker_range` reads `forms.setting_f32("iMapMarkerVisibleDistance")`, the plugins' value. A script's
`SetNumericGameSetting` (CoreOut's Compass.gek: places by Perception) never reaches the compass.

**Fix:** read the game's live setting table, the one `SetNumericGameSetting`/`GetNumericGameSetting` use.

**Test:** SetNumericGameSetting to 0 leaves no places on the compass.

## 4. SetUIFloat on the HUD compass groups does nothing
Compass.gek hides `HUDMainMenu/HitPoints/compass_window/compass_icon_group:0`, `compass_icon_group:1` and
`compass_npc_icon_group` through `visible`. NVForever draws its own compass and never looks at those tiles. In the
original these are the documented way to hide places, quest markers and people.

**Fix:** before drawing each kind of mark, check the matching tile's `visible` (0 hides it).

## 5. The modular INIs can't set quest marker reach
`quest_marker_reach` exists (NVForever.ini `tweak-quest-marker-reach`), but `stewie_inis.rs` maps neither
`[Quest Marker] bDistanceBasedQuestMarkerVisibilty` nor `fMaxExteriorQuestMarkerDistance`.

**Fix:** add both (`bool_tweak!`/float), and add a test next to the others.

## 7–9. Still to look into
- **7. Perks page:** shown in the user's 2026-12-10 screenshot: half the Readius screen is shaded on a diagonal, and
  Night Person's text runs off the bottom.
- **8. Vanilla UI Plus overlap:** CoreOut's patcher works around it on our side for now.
- **9. Hardcore teammates:** NVForever makes a Hardcore teammate killable unless `hardcore_essential_companions` is
  on. Check the decompilation, which says flagged teammates stay essential, before calling this a bug.

## Our side until these land
- Our NVForever.ini fixes are made by hand, with a backup in ~/FOLM-personal: no fast travel, no enemies, repair any
  armour, quest marker reach 1, pips only in danger, hardcore tweaks.
- ~/FOLM-personal/tools/fix_nvf_save_nan.py repairs saves hit by bug 1.
