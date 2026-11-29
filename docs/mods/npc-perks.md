# NPC Perks (draft, 2026-11-28)

**Goal:** NPCs use the same perks as the player, real perk records with their real effects, not imitations. A
raider with Better Criticals crits like you do; an NCR Ranger with Sniper aims like you do. Our own clean-room NVSE
plugin, built from the engine's real behaviour (fnv_decomp, CC0).

## What the engine does today (fnv_decomp)

- Perk lists only exist on the player: `PlayerCharacter` +0x87C (your perks) and +0xAD4 (the "teammate" list:
  perks you hold *for your companions*, `player.AddPerk X 1`). Plain NPCs have no list; `AddPerk` on them does
  nothing.
- Every perk effect runs through one function, `BGSEntryPoint::HandleEntryPoint` (0x5E58F0), called with the actor
  doing the thing: the attacker for damage and criticals, the target for incoming damage, the shooter for spread and
  reload. It asks the actor for its entries with the virtual `GetPerkEntriesForEntryPoint(entryPoint, teammate)`
  (slot 0x12B, vtable +0x4AC). For a companion it asks the player's teammate list instead. For any other NPC it
  gets nothing, so nothing happens.
- 78 places in the engine call it. The machinery for NPCs is all there; only the list is missing.
- `GetPerkRank` (slot 0x128) is the same story: an NPC always answers 0, so a `HasPerk` condition on an NPC is
  always false.

## The plan

1. **Two vtable entries, NPC class only.** The plugin replaces `GetPerkEntriesForEntryPoint` and `GetPerkRank` in
   `Character`'s vtable (NPCs and creatures that are Characters), not `PlayerCharacter`'s. The player is untouched,
   and no game code is patched. When an NPC has no perks, the hooks answer exactly what the game does now.
2. **Loadouts, not per-NPC lists.** A loadout is a named set of perks with ranks ("NCR Ranger", "Fiend", "Legion
   Veteran"). For each loadout the plugin builds the same 74 entry lists the player has, once, from the perk
   records (each rank's entries). NPCs sharing a loadout share the lists, so memory stays tiny: it matters on this
   PC.
3. **Who gets which loadout**, from rule files (`Data\NVSE\plugins\npcperks\*.ini`), first match wins:
   - `npc:` editor ID (story bosses like Lanius and Benny, companions like Boone and Lily, our own bosses);
   - `faction:` (NCR Ranger, Legion, Fiends, Great Khans, Powder Gangers, Brotherhood, raiders...);
   - `class:` (sniper, soldier, doctor...);
   - with optional level steps (`level 10+`, `level 20+`), so veterans hit harder than recruits.
   - Each NPC's loadout is worked out on first use and cached by reference; the cache clears on load.
4. **Script commands** for mods and CoreOut: `AddNPCPerk ref perk rank`, `RemoveNPCPerk`, `GetNPCPerkRank`, and
   `GetNPCLoadout`. Hand-given perks are saved in the NVSE co-save. Rule-based loadouts need no save data, so
   changing the rules just works.
5. **Companions get their own lists too.** Today the engine swaps a companion for the player *before* asking for
   perks, so companions only ever see the shared teammate list. To give Boone his own Sniper on top, the plugin also
   wraps `HandleEntryPoint`: vanilla's pass (teammate perks) runs, then a second pass with the companion's own
   loadout. This is the one real code hook; it's milestone 2, after the vtable part works.
6. **Ability-type perk entries** (a perk that adds a spell, like Toughness's Damage Threshold) don't go through
   entry points. For those, the plugin adds the perk's spell to the NPC when its loadout is assigned (`AddSpellNS`,
   not saved). Quest-stage entries are ignored for NPCs.

## What works for NPCs, and what doesn't

- **Works:** everything combat. Weapon damage, critical chance and damage, damage taken, Damage Threshold
  ignored, spread, reload and attack speed, explosives, limb damage, poison, melee/unarmed specials.
- **Does nothing (harmless):** player-only entry points such as barter prices, V.A.T.S., XP, dialogue, activation
  choices, skill magazines, map markers.
- **The rule-file builder checks each perk:** a loadout that lists a perk with no NPC-usable entries gets a warning
  at build time, so we never hand out dead perks.

## Fits with the rest

- **CoreOut:** lethality is already 2x/3x both ways. NPC perks make fights smarter, not just harder, so the loadouts
  stay modest and level-gated. Grim can enable bigger loadouts through a preset global.
- **The perk rework** (`perk-rework.md`): perks trimmed from the *player's* picks can still serve as NPC perks
  (Entomologist for a Khan hunter, say). Nothing is wasted.
- **Professions:** a faction you're hated by could field its veterans' loadouts against you.

## Mini-bosses and bosses (user idea, 2026-11-28)

With real perks on NPCs, a fight can have **stages**: the enemy changes how it fights as it gets hurt.

**Bosses and mini-bosses are all our own NPCs** (user, 2026-11-28). The story's bosses (Lanius, Benny, Caesar...)
only get **perk loadouts** like every other NPC, plus CoreOut's usual stat changes (lethality and the race
abilities). Nothing else about them changes: no stages, no perk books, no new loot. The story ends at the Battle of
Hoover Dam and the game ends with it, so there's nothing more to build on them. Our NPCs are made by us (name, look, gear, loadout) and **added to the world by the patrol scripts**
(the spawners that already send groups across the map), so no location is changed.

- **A boss** has a stage list. Each stage starts at a health threshold and swaps the NPC's loadout, so its perks
  change mid-fight. It can also show a message, play a sound, add an ability (a spell), or call a script (call for
  help, bring in more of its group). Example, a Fiend warlord of our own:
  - **100%:** Unstoppable Force, Slayer.
  - **60%:** "The warlord shoots up Psycho and charges." Barbaric Ferocity-style speed, more damage, less Damage
    Threshold.
  - **25%:** his Fiends rally to him; he gets Hardened Warrior.

  A boss can carry a **perk book**.
- **A mini-boss** is smaller: it leads a patrol (a Fiend lieutenant, a Legion decanus), with more health (an
  ability), maybe two stages, and better loot. **No perk books.** The chance grows with level and is higher on Grim.
- **Who runs the stages:** the plugin watches the bosses' health on hits (JIP's OnHit event, or its own damage
  hook) and switches loadouts. It doesn't poll every NPC. Bosses and their stages live in the same rule files as
  loadouts (`[boss:COFiendWarlord]`, `stage 60 = ...`).
- **Rewards:** a boss or mini-boss can carry a unique item or extra loot, and CoreOut's renown (Professions) can
  count boss kills.
- **Balance:** CoreOut's lethality already makes every fight dangerous. A boss's danger comes from its stages and
  perks, not from huge health. Stage messages make each change readable, so you can react.

## Milestones

0. Read-only probe: log which entry points fire for NPCs in a normal fight (counts per entry point). This proves the
   call paths before anything changes.
1. The vtable hooks + one hard-coded loadout (raiders: Better Criticals). Test: a raider's crit damage on Sasha
   with and without it, `HasPerk` true on the raider.
2. Rule files, loadout cache, script commands, co-save.
3. Companions' own lists (the `HandleEntryPoint` wrapper), ability-type entries.
4. Loadouts for the main factions, balanced in play.
5. Our own bosses and mini-bosses, added to patrols by the patrol scripts.
6. Stages by health threshold and stage actions; the first boss.

Open question: where it lives. It's gameplay, so its own plugin (like FOLM Camera), not Second Wind.
