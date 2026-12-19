# CoreOut code mod for NVForever (plan, 2026-12-18)

**Waits for:** an NVForever release with code mods (likely **0.10**; 0.9.2 has none: no `codemod` strings in the
binary). Background on code mods: `docs/nvforever/code-mods.md` (API 0.1, read from upstream main 65b5166).

## The rule
CoreOut stays a normal plugin that runs on the original game. The code mod is an **NVForever-only extra layer**
("CoreOut Engine", id `coreout`, Lua on NVForever's script host, API 0.1 only), shipped inside the NVF build at
`NVForever/CodeMods/coreout/`. Everything it does must have a plugin/script fallback or be NVF-only by design.
Same numbers in both: the code mod reads them from the same tables the builder uses (no second copy to drift).

## What it can replace (the NVF workarounds today)
| CoreOut piece | Today on NVF | With the code mod (hook / API) |
|---|---|---|
| Haggle result, faction stores 75% off | reopen trade with `ShowBarterMenu <discount>` | **barter price hook**: apply the day's haggle and store discount directly |
| Master Trader 10% off | NVF ignores perk buy-price entries (upstream bug list) | barter price hook |
| Quest XP rate, challenge XP x5, skill-check 25 XP | XP and skill points as hidden perks (`NvfPerks.gek`) | **XP reward hook** |
| Desperate Measures, Unseen Hand, DNAvenger, Tough Guy limb damage | perk entries + scripts | **damage / hit chance hooks** (only where the perk entry doesn't already work) |
| Book and magazine prices "very expensive" (user, 2026-12-11) | not built | game writes at load, NVF only |
| Random Daddy's Lessons copies in loot (decided, not built) | not built | **loot roll hook** |
| Aux-var counters (haggles, checks, crit chain flags) | xNVSE aux vars in the save | **save storage** (only if aux vars turn out unreliable on NVF) |

## Stages (one session each, each with an in-game "done" test)
0. **When the release is out:** re-read upstream `docs/codemods/` for the shipped API; run the `hello-script`
   example in our NVF profile. Done: its message shows in game. FOLM side: install + show code mods
   (`docs/nvforever/code-mods.md`, "What FOLM needs").
1. **Barter hook** (smallest real win, fixes a known NVF gap): haggle result, faction-store discount, Master Trader
   10%. Done: the same vendor shows the expected prices without the trade screen reopening.
2. **XP hook:** quest XP rate, challenge x5, skill checks; drop the matching hidden-perk workaround from the NVF
   build. Done: a lock pays exactly its XP + 25, the level-up still works.
3. **Book/magazine prices + Daddy's Lessons loot.** Done: prices visible at a vendor; a loot copy turns up (debug
   chance raised for the test).
4. **Damage/hit chance** only for perks whose plain perk entries fail on NVF (test first, build second).

5. **Compatibility pack (later, after CoreOut's own stages).** One fix per function NVF lacks, written once and
   used by every mod that calls it: a replacement command, a small UDF doing the same job, or a safe "do nothing"
   stub. FOLM's `--check-scripts` already finds the calls. Before code mods can add script functions: FOLM applies
   the fixes as a patch layer over the mod (mod files untouched). If 0.10 code mods can register functions: one
   code mod that gives NVF the missing functions for all mods. Known cases (2026-12-18):
   - JAM `ySIGetTagTrait` (inventory-sorting plugin): a stub returning "no tag" is likely enough.
   - Hair Patcher Two `GenericCheckForm`: look at the script first.
   - Animated Cigarettes `e`, Delay DLC TTW `arHotkeys`: probably NVF compiler gaps, not missing functions
     (see docs/nvforever/bug-list.md); upstream, not ours to convert.
   Done: `--check-scripts` no longer flags the fixed functions, and the mod's feature works in game.

## Not in scope
- Anything the plugin already does right on NVF (no rewrites for their own sake).
- API 0.2/0.3 (unstable). No filesystem/network (the sandbox forbids it anyway).
- Courier/Wanderer: the code mod does nothing there; CoreOut must keep working without it.
