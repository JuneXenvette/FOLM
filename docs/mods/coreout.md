# CoreOut (design, 2026-11-28)

**CoreOut** is the immersion and difficulty mod (no adult content, so Nexus is fine). **Hardcore mode is always
on**, and CoreOut is far beyond vanilla Very Hard. It has two presets:
- **Core:** the brutal baseline. This is what Personal plays today: 2× lethality both ways, Hardcore, slow XP,
  weapon Strength locks, reading, sex differences, pace.
- **Grim:** even harsher on top of that: 3× lethality, hard skill barriers, Perception as accuracy, the reading
  lock-out at low Intelligence, and the caps.

**GrimOut** is CoreOut's harsher version (2026-12-07): it sits on top of CoreOut and uses the Grim preset.

## The start of the game: Core or Grim instead of Casual or Hardcore

The vanilla prompt is the message `VCG01CasualHardcoreMessage` (FalloutNV.esm 11E661). It's shown by
`VCG01CasualHardcoreMessageSCRIPT` at Doc Mitchell's, and by TTW's copy `TTWCG01CasualHardcoreMessageSCRIPT` at the
Capital Wasteland start. Button 0 sets Hardcore off; button 1 sets it on.

CoreOut.esp overrides **only the message**: new text ("How do you want to survive the wasteland? Hardcore is always
on.") and the buttons **Core** (button 0) / **Grim** (button 1). Neither vanilla's script nor TTW's is touched.

How the choice is read: the prompt's activator sets its script variable `bModeSet` once you've answered. The placed
activators are FalloutNV.esm `11F293` and TaleOfTwoWastelands.esm `01C9F3`. CoreOut polls
`GetRefVariable "bModeSet"` on both until one is set. Then `IsHardcore` tells the button (on = Grim, off = Core).
CoreOut sets the preset global `COPreset` (0 Core, 1 Grim) and **turns Hardcore on** (`SetHardcore 1`) either way.

Hardcore always on: on every load, if Hardcore is off, CoreOut turns it back on, with a message.

On a save that started before CoreOut, there's no prompt. The preset defaults to Grim when GrimOut is installed,
Core otherwise. The MCM can change it.

## Test 2026-12-09: changed now, and to do (user)

**Changed after the test:** quest XP 2.3x (was 1.75x; everything else stays 0.5x), Trek pace 75% (was 85%; Slog 70%), and in the
personal Enhanced Movement INI sprint bonus +85 (was +80, so sprint itself is as fast as before and the gap to the jog is
bigger) and sprint water cost 1.35 a second (was 1). JAM's loot menu takes with F (Take) and opens with R.

**S.P.E.C.I.A.L. at 3, Grim preset only, built the same day (Special3.gek; runs after you leave Doc Mitchell's):** the Vit-o-Matic hands out points up to a fixed total
(fnv_decomp: SPECIALBookMenu compares the sum of all seven with its budget), so a lower base would only mean more free
points. Once the start prompt is answered, every stat drops by 2 (minimum 1): 3 each + 5 points. Once per save; saves
past level 5 are left alone.

**For the Starts package (Friday 2026-12-11, `perk-stages.md`):**
- The Core/Grim prompt comes up **before you wake up on Doc Mitchell's bed**, not after character creation.
- **Quest perks:** Daddy's Boy/Girl rank 2 from finishing Ringo's or Joe Cobb's side, and a perk for leaving
  Goodsprings. The first ranks of **Swift Learner** come from early quests like these. Today perks come from
  level-ups, challenges and books only.

**Ideas to weigh:** hunger cost for physical actions (Strength/Agility speech checks and the like). Possible: CoreOut
already watches dialogue for Black Widow; a passed check with a Strength or Agility condition could add hunger. Medium work.

## The same rules for NPCs: race abilities

A **CoreOut ability** (SPEL, type Ability) goes into every human race's ability list (RACE `SPLO`). Every NPC and the
player get it, and each effect switches on per actor through its conditions (the actor's own stats, its sex, and
the `COPreset` global). It reuses the game's own effects:
- `IncreaseStrength` / `ReduceStrength`;
- `IncreasePerception` / `ReducePerception`;
- `IncreaseAgility` / `ReduceAgility`;
- `IncreaseMeleeDamage` / `IncreaseUnarmedDamage`;
- `IncreaseSpeedMult`;
- `IncreaseSkill*` / `ReduceSkill*` for the weapon skills.

So there's one system for everyone, and the player's scripted bonuses move into it. The Conflict Patch learns to
merge race `SPLO` lists, so other race mods keep their abilities.

What stays player-only (scripts): weapon lock-outs (NPCs keep their loadouts, or they'd end up unarmed), reading,
XP, pace, and base caps (an ability can only push a stat down, which is how caps work for NPCs).

### Add-on: NPC Changes (user, 2026-12-07; after the 1.4.0 release)

The race edits move out of CoreOut.esp into their own plugin, released as **"Add-on: NPC Changes"**. Its page says
what it does and why it's separate: it makes NPCs play by CoreOut's rules (the abilities above), and it's the part
that touches the game's race records, which race mods also change. Players who use a race mod, or who want NPCs left
alone, skip it; everyone else installs it. With FOLM the Conflict Patch merges the race lists either way; with
other managers, skipping it is the clean way to avoid the clash.

- The abilities (SPEL, MGEF) stay in CoreOut.esp; the add-on only puts them on the 21 race records (`SPLO`) and
  has CoreOut.esp as a master. Senses.gek gives creatures `COSensesAbility` only when the add-on is loaded.
- Builder: `make_coreout_esp.py` writes both plugins; tests check CoreOut.esp has no RACE records and the add-on
  has nothing else.
- **All in One:** every add-on we make (NPC Changes first) is also shipped together with CoreOut in one "All in One"
  download, for players who want everything. CoreOut + HSH + Professions are one mod already; the Cheat Terminal
  is never part of it (the user's debug tool). GrimOut gets the same merged CoreOut.
- **Leveled lists (asked 2026-12-07):** CoreOut.esp has none today (checked the 2026-12-07 build: it overrides 21
  races, 117 challenge/achievement scripts, 4 vendor/loot containers, 8 perks, 6 water spells, 3 challenges, one
  message, one news topic). The planned "Mixed loot" pass would add them. Plan: add those entries **by script at
  load** (NVSE `AddItemToLeveledList`, the way CFWR adds its weapons) instead of overriding LVLI records, so there's
  nothing to conflict with TTW or other list mods, and no list patch to keep up to date. Its TTW part (TTW-only
  items) runs only when TTW is loaded, so the same file works for both versions (plain NV and All in One).

## The stats

| Stat | Core (everyone) | Grim (everyone) |
|---|---|---|
| **Sex** | women: Agility +1, Speed +3%, Strength capped at 8; men: Strength +1, Speed −3%, Melee/Unarmed +2, Agility capped at 8 | same |
| **Strength** | melee and unarmed damage +1 per point above 5 (−1 below 5); weapon Strength is a hard lock (player) | same |
| **Perception** | hard locks need Perception 6, very hard need 8 (player) | **accuracy**: weapon skills −3 per point below 5, +2 per point above 5 (everyone) |
| **Endurance** | — | survival needs build faster below 5 and slower above 5 (player, Hardcore) |
| **Charisma** | companions: 1 below Charisma 4, the full roster from 7 (player) | same |
| **Intelligence** | reading: can't read at 4 or lower, 9 doubles, 10 doubles + longer + 1 (player) | same, plus hard terminals need Intelligence 6 / 8 (player) |
| **Agility** | — | low Agility: sneaking in heavy armor nearly impossible (everyone, via condition) |
| **Luck** | — | — |
| **Skills** | vanilla requirements | **barriers**: weapon skill is a hard lock; Explosives 25 for grenades and mines; Medicine 50 for doctor's bags and super stimpaks; Science 50 to repair energy weapons |
| **Lethality** | 2× damage both ways, at every difficulty | 3× both ways |
| **XP** | quests 1.75×, other XP 0.5×, half skill points, 3 perks every 3 levels | the same |

## Rule: quest items skip every requirement (user, 2026-11-29)

Weapon requirements (Strength, skill) and trait locks must never block a quest item or a weapon a quest needs, or
the quest can break. Check the quest-item flag, plus a list for quest weapons that aren't flagged.
**Built 2026-11-29 (untested in game):** WeapCheck.gek skips any weapon with the quest-item flag (`IsQuestItem`)
and the 15 quest tools in `QUEST_WEAPONS` (Euclid's C-Finder, the R9000 cameras, binoculars, shovels, the Honest
Hearts and Lonesome Road detonators, the Transportalponder, Vault 101's BB gun, rolling pin and slasher knife),
found by scanning every quest script for weapons it makes the player equip.

## No compass markers (user, 2026-11-29)

Remove the **quest markers** from the compass, and the **location ticks** along the bottom of the compass. You
find your way with the map and the compass directions. How (to research): the HUD compass is the game's
hudmainmenu; Vanilla UI Plus may have settings for it, else a UI tweak (SetUIFloat on the compass markers, or an
XML override). Map markers stay.

## Our own quick start (planned, user 2026-11-28)

TTW Quick Start skips TTW's Capital/Mojave choice and the vault childhood. CoreOut gets its own quick start that
keeps the choice and still gives what the skipped scenes would. Plan: [coreout-quick-start.md](coreout-quick-start.md).

## Home Sweet Home joins CoreOut (user, 2026-11-28)

Home Sweet Home stops being its own release and becomes part of CoreOut: a **Home** page in CoreOut's MCM, its
scripts under CoreOut's folder, its record and settings kept (players who had HSH keep their home and record).
- **Break-ins are off by default and only ever on by the player's choice.** No preset turns them on, Grim
  included. Road weariness stays a switch too (off by default).
- Still no plugin needed for the home part.
- **Done 2026-12-07 (CoreOut 1.1-test), with Professions too** (user: "merged into one"). make_coreout.py takes
  HSH's and Professions' handlers from their builders (`MERGED`, `merged_files()`): they keep their folders
  (`HSH\`, `PROF\`), aux maps and start/load scripts, so saves carry over with nothing to convert. Their pages
  join CoreOut's menu (Home, Home: Record, Home: Hardcore, Standing, Factions, Renown, Perks, Professions); no
  MCM JSON of their own. Compile checks still write HSH-compile.txt and Professions-compile.txt (CoreOut's TTW
  skip isn't needed there). Test: tests/test_coreout_merged.py. The Cheat Terminal stays separate (user's
  debug tool, never released).

## Status (2026-11-28): built and installed in Personal, waiting on one full test session

- `tools/make_coreout.py`: the scripts. Presets, Hardcore always on, the start prompt reader, lethality, XP, perks,
  weapon requirements, reading, sex differences, pace, the free camera, the Perception lock gate, and for Grim the
  Perception accuracy, the Medicine 50 gate (Doctor's Bag, Super Stimpak) and the Intelligence terminal gate.
- `tools/make_coreout_esp.py`: CoreOut.esp. The reworded prompt (both starts use message 11E661), the globals
  `COPreset` / `CONoSex`, three abilities on 21 human races (sex differences for NPCs; Strength to melee/unarmed
  damage for everyone; Grim Perception accuracy for NPCs), and three "reduce" effects vanilla lacks.
  The player's sex differences stay scripted (base values), so the sex ability skips the player.
- GrimOut switches an automatic preset to Grim.
- Conflict Patch: race `SPLO` merges as a list, also when the winning race has none.

Not built yet from the table above: Endurance (survival needs), Charisma (companion bonuses, later), Agility (sneaking in
heavy armor), Luck (capture), and the Grim skill barriers for Explosives and Science.

Checks after the test session: NPC stat effects (`GetAV` in the console), the start prompt (new game), the preset
switch, the gates. If CoreOut goes public later, the race overrides need a note: without FOLM's Conflict Patch, a
race mod loading after CoreOut.esp drops the abilities.

## Needs and time of day (user idea, 2026-11-29; built 2026-11-30, untested: Needs.gek)

- **Sleep** builds faster at night, unless the player has Night Person.
- **Thirst** climbs faster in the hottest hours of the day.
- **Hunger** drains by Survival skill: the lower the skill, the faster it drains. **Survival 100: 20% slower**
  (user, 2026-11-29); the low end is still to set.
- **Cyborg** (perk) also slows all needs by 5% (user, 2026-11-29).
- **Dead Money**: all needs at half speed (it takes your food). **Thirst** totals 150 H2O a game day, three bottles
  of water (user, 2026-11-30). Details and numbers: special-sections.md, Endurance decision c.

## Story-break watch (user, 2026-11-29)

A few CoreOut gates could block a main quest. Anything that does goes to the top of the list. Candidates to
watch in testing: quest-required locks (Perception gate), quest terminals (Intelligence gate), quest weapons and
armor (Strength, exempt today), the Medicine 50 gate when a quest hands over a Doctor's Bag or Super Stimpak.

## S.P.E.C.I.A.L. on the body (user, 2026-11-29; in discussion)

Each stat ties to the player's body, and each skill leans on two stats (Guns: Agility for skill, Strength to hold
the gun). Rule: the second stat slows or weakens you, it never locks you out (Strength for weapons is the chosen
exception).
- **Strength:** weapon requirements (built); melee/unarmed **damage or attack speed**, picked by a CoreOut perk
  (two perks, one each; names to decide).
- **Agility:** light armor / no armor, **medium armor** and **sneaking** (sneaking in heavier armor).
- **Endurance:** anything tank-like: **heavy armor**. Also the **immune system**: each point below 5 raises the
  chance of getting sick, each point above 5 fights it. Sickness system built 2026-11-30 (special-sections.md, Endurance b).
- **Charisma:** general charm. Haggle odds +/-1% per point from 5; GrimOut reads the same value.
- **Perception:** locks (built), Grim aim (built). **Intelligence:** books, terminals, medicine (built, Grim).
- **Luck:** capture (planned); proposal: scales the trade-good drop from cleared dungeons.
- **Traps are deadly** (user): no Perception/Explosives spotting bonus. Traps and mines should be one-hit-kill
  scary; trap damage goes up (numbers to set).
- **Repair's parent stat: Perception** (user; vanilla uses Intelligence).
- **Luck is pure chance** and ties to the world, not a skill. **Luck stays 1-10, its effects are halved** (user, 2026-11-29;
  replaces the earlier cap at 5). Implants and Intense Training can raise it as usual.

## Luck: what the engine does with it (fnv_decomp check, 2026-11-29)

| Effect | Formula (decomp) | Can CoreOut halve it? |
|---|---|---|
| Critical chance | `fAVDCritLuckBase (0) + Luck x fAVDCritLuckMult (1.0)` (aiformulas.cpp) | Yes: `SetNumericGameSetting fAVDCritLuckMult 0.5` |
| Skill bonus | `ceil(Luck x fAVDSkillLuckBonusMult)` added to every skill (CalculateSkillValue) | Yes: the setting (0.5 today) to 0.25. Rounds up: Luck 1-4 = +1, 5-8 = +2, 9-10 = +3 |
| Blackjack | reads Luck directly (a "luck pool" when drawing cards, blackjackmenu.cpp) | Not by setting: CoreOut lowers Luck while the menu is open, puts it back on close |
| Roulette | reads Luck as a whole number when the menu opens (roulettemenu.cpp) | Same menu trick |
| Slots | no Luck read found in the slot machine menu | Nothing to do (to confirm in game) |
| Other | `fActorLuckSkillMult` (GamePlayFormulas, use not traced yet); `fWortcraftChanceLuckDenom` (Wild Wasteland/ingredients, to check) | Check during the audit |

So halving Luck is doable: two game settings plus a casino-menu correction. No engine patch needed.

## Harder combat (user idea, 2026-11-29; not built)

- **Enemies take cover more and keep firing back.** Combat styles (CSTY records) set cover use, aggression,
  dodging and how long NPCs keep shooting; CoreOut.esp can override them like the other records.
- **Powder Gangers throw far fewer explosives.** Two levers: fewer sticks of dynamite in their inventory / leveled
  lists, and their combat style's throw chance. Ammo they can't throw can't be spammed.
- Watch: tougher AI plus CoreOut's 2x / 3x lethality stacks fast; test on Core first.
- NPC leaning around cover: dropped (no animations, heavy per-frame scripting).

## Mixed loot across the wastelands (user idea, 2026-11-29; not built)

- Expand the leveled lists so Mojave weapons, armor and items turn up in the Capital Wasteland and the other way
  round (TTW keeps the two apart). CoreOut.esp overrides the leveled lists (LVLI) and adds the other side's
  entries; FOLM's Conflict Patch already merges lists, so other mods' additions survive.
- **Decided (user):** common goods mix into the loot; **faction gear crosses only through merchants**: the NCR
  caravan in the Capital Wasteland (`ncr-caravans-capital.md`) sells NCR gear there. Merchants are essential
  (travelling ones too), except those a quest needs dead. Still to set: how rare the other side's items are.
- Part of the Combat / loot package with the harder combat AI.

## Dynamic wasteland (user idea, 2026-11-29; not built)

Places change over time after the player has been there. Example: first visit to Nipton -> a week later
scavengers pick through it -> a few days after that a small raider camp settles in.
- How: groups placed in the world but switched off; a script notes the first visit (or the "cleared" state from
  the cleared-dungeons idea) and the game day, and switches the next stage on when its time comes.
- Pairs with cleared dungeons (Economy) and the factions plan (raider packs, Vipers/Jackals/Fiends).
- Watch: a stage must never land on a quest that's still running there.
- **Fiends stay in the Vegas area** (user): places there rotate between Fiends, Great Khans and NCR control.
- **Camp Nelson** (user): after its quest (either side, or both), control swaps between NCR and the Legion every
  few days.
- **Camp Searchlight** (user): after its quest, the NCR comes and clears it a week later.
- **REPCONN Test Site** (behind Novac; user): after you clear it, scavengers move in a week later and keep
  respawning there, sometimes fighting prospectors. Only after "Come Fly With Me" is done (the ghouls live there).
- **Sloan** (user): after the Quarry Junction deathclaws are dealt with, more miners and traders settle in.
- **Westside** (user): the open ground outside its entrance is where Fiend raids come from. **Side with the Fiends
  in the Westside quest and they take over Westside.** Otherwise Fiends raid from that ground now and then.
  Watch: Westside has quest NPCs; the takeover waits until their quests are done, or spares them.
  **Decided (user):** the takeover comes **a week after the quest**. Westside's merchants and every NPC a quest
  needs stay alive (essential) and wear **slave gear**: they now work for the Fiends.
- **Primm** (user): after it gets a new sheriff, the town slowly reopens (more people, a trader at Vikki and
  Vance). **Check first:** a mod in the personal collection already does something similar for Primm, and
  for Goodsprings when you side with the Powder Gangers. Read what it changes before building, so CoreOut doesn't
  double it or clash with it in the personal setup (CoreOut itself must not need it).

### Overlap with the personal setup (checked 2026-11-29)

The town-by-town table is in FOLM-personal. What it means for CoreOut: the **Westside takeover is CoreOut-only**
(decided, user) and **Nipton's stages** are suggested CoreOut-only too: each runs only when no other mod changes
that town. Primm's reopening and pro-Ganger Goodsprings step aside when another mod's questline already decides
those towns.
- **Loot: one shared pool** (user, 2026-11-29): the loot tables are spread **evenly across Fallout 3, New Vegas and
  the DLCs**: the same kinds of items can turn up on either side. One rule-based pass over the ~4,500 leveled item
  lists (FalloutNV 2,738, TTW 1,759). Faction gear still crosses only through merchants (decided above).
- **Loot as reward** (user): cheap junk is simple and everywhere; **a decent weapon comes off someone or is found
  somewhere** (carried by enemies, or placed in a spot worth reaching), not out of random containers. So tiers:
  junk in containers; ammo, chems and food moderate; good weapons and armor from enemies and placed finds.
  **Trade goods** (medical supplies, ammo boxes, gun parts; locked prices) go in the pool too: rare, from cleared
  dungeons (**35-50% chance**, rolled per clear: often, never certain), enemies and placed finds.
  **Scaled by difficulty** (user): an easy spot like REPCONN ~35%, up to the dangerous lairs; a **deathclaw nest is a
  sure thing**. Two roads to trade goods: luck in easy places, or a planned assault on the deadly ones.
- **Enemies too** (user): the creature and NPC leveled lists (LVLC / LVLN) get the same treatment, so Mojave
  creatures and gangs can show up in the Capital Wasteland and the other way round. Estimated about a week of work
  (rules per region and level, balance, quest-placed enemies left alone). Its own package.

### Enemy lists by group (user, 2026-11-29; first draft of the groups)

Work the enemy lists one group at a time. A group found in both games is one piece; small single-game groups get
merged into a neighbour to go faster.

| # | Group | Fallout 3 side | New Vegas side |
|---|---|---|---|
| 1 | Raiders and gangs | Raiders, The Pitt raiders | Fiends, Vipers, Jackals, Powder Gangers, Scorpions |
| 2 | Brotherhood | Lyons' Brotherhood, Outcasts | Mojave chapter (Hidden Valley) |
| 3 | Enclave | Enclave | Enclave Remnants |
| 4 | Super mutants | Super mutants, behemoths | Super mutants, nightkin |
| 5 | Ghouls | Feral ghouls, glowing ones | Feral ghouls, glowing ones |
| 6 | Hired guns | Talon Company, Regulators, slavers | Legion assassins, NCR hit squads, bounty hunters |
| 7 | Robots | Robots, turrets | Robots, turrets |
| 8 | Insects | Radscorpions, giant ants, bloatflies, mantises | Radscorpions, giant ants, cazadores, bloatflies, mantises |
| 9 | Animals | Mole rats, dogs, yao guai, brahmin | Mole rats, dogs, coyotes, geckos, bighorners, brahmin |
| 10 | Big threats | Deathclaws | Deathclaws |
| 11 | Water | Mirelurks | Lakelurks |
| 12 | Armies (New Vegas only, merged) | (none) | NCR, Caesar's Legion |
| 13 | Wasteland folk, Fallout 3 (user) | Wastelanders, scavengers, wandering traders and caravans, drifters, settlers | (none) |
| 14 | Wasteland folk, New Vegas (user) | (none) | Prospectors, scavengers, caravaneers, drifters, travellers, refugees |
| 15 | DLC enemies (user) | Point Lookout (tribals, swampfolk, its creatures) | Dead Money, Honest Hearts, Old World Blues, Lonesome Road |

Left alone completely: Anchorage and Zeta (user), and quest-placed enemies. Order and grouping are the user's to adjust.

### Group 15 (DLC) details and list rules (user, 2026-11-29)

- **Point Lookout:** a few minor spawns in the Capital Wasteland, plus a vendor (Punga and Point Lookout goods) in
  the closest friendly town.
- **Dead Money:** after the DLC, Sierra Madre ghost spawns (night only; daylight kills them). The player can go back
  to the Sierra Madre: the user will place a door for it in or near the Abandoned BoS Bunker (how: to work out).
- **Honest Hearts:** spawns for its NPCs after the DLC, on the ending (see factions-across-wastelands.md); the user
  picks spots that are safe for them. Also: **returning to Zion** after the DLC (check what vanilla allows first).
- **Old World Blues:** after the DLC, lobotomites spawn in the Mojave **around the Mojave Drive-In** (where the DLC
  starts), and in the wild elsewhere.
- **Lonesome Road (ideas):** after the DLC, travel to the place that was *not* nuked, for serious gear; or a small
  settlement at the DLC's start after you beat it. To decide; must be smart and **lore-friendly** (user).
- **Groups 13 / 14 (wasteland folk):** the Fallout 3 and New Vegas lists must **match** (same kinds of people on
  both sides), and their spawns get redistributed across both wastelands.
- **Item lists:** go through the DLC items **and items from installed mods** (e.g. Classic Fallout Weapons): which
  ones join the loot lists everywhere, which stay rare or DLC-only. Mod items only when that mod is loaded.

## Compass: the dial only (user, 2026-11-30)

Nothing on the compass but the dial: no quest markers, no NPCs, no locations. The dial is the only navigation tool.
- **Done in Personal:** quest markers hidden (Stewie Tweaks INI: bDistanceBasedQuestMarkerVisibilty = 1, both
  max quest marker distances 0). Enemies were already hidden (bHideEnemyMarkers = 1).
- **Done (built, see below):** friendly/neutral NPC icons and location icons, by hiding the HUD compass groups.
- **Decided (user, 2026-11-30): a switch in CoreOut's MCM page** ("Compass: dial only / markers"). How (findings):
  Stewie Tweaks has no script command to change its settings, and reads its INI only at game start, so the switch
  should hide the compass icon tiles in the HUD at runtime (JIP SetUIFloat on the HUD's compass marker tiles; tile
  names to find in the HUD menu XML, which lives in the game's BSA / Vanilla UI Plus). That covers quest, NPC and
  location icons in one place, and works without Stewie. The Stewie quest-marker setting stays as Personal's backup.
- **Perception unlocks (user, 2026-11-30; special-sections.md, Perception a):** quest markers at Perception 8,
  map/location markers at 10; enemies and NPCs never. So the tile switch is per marker type and reads Perception;
  the Stewie quest-marker INI setting has to go (it would keep quest markers hidden at 8).
- **Built (2026-11-30, untested in game):** `Compass.gek` (every 60 frames, not in menus) and the MCM entry
  Movement > **Compass** ("Dial only (Perception 8: quest markers, 10: map markers)" default / "Markers (vanilla
  compass)"; aux COCmp, kept with each save; handler `CompassSet.gek`). Perception is the current value (chems and
  gear count, as the other CoreOut gates).

### Compass research (2026-11-30)
- **Where the tiles come from:** not hud_main_menu.xml (Fallout - Misc.bsa) itself. The engine builds the compass
  from `prefabs/hudtemplates.xml` at HUD start (fnv_decomp `hudmainmenu_ctx_variant.cpp`, `HUDMainMenu_UpdateCompass`
  @0x00779070): inside the `HitPoints` rect it makes `compass_window`, then **three sibling rects, all named
  `compass_icon_group`**, in this order:
  1. map (location) markers: 10 `template_compass_icon_marker` icons (engine list "general icons");
  2. quest targets + the player's own map marker: 10 `template_compass_icon_quest` + 1 `template_compass_icon_player`
     (one list: the custom marker can't be split from quest markers; it shows with them at Perception 8);
  3. NPC ticks, friendly and enemy alike: `compass_npc_icon` (enemy = the same tile in the enemy colour).
  The icons inside can't be told apart by name (all `compass_icon`), but the groups can, by position.
- **Why hiding works:** every frame the engine sets each icon's own `visible` and alpha, but never a group's, and
  Vanilla UI Plus (deployed: `Menus/prefabs/hudtemplates.xml`, and its aHUD variant) keeps the same names and gives
  the groups no `visible` formula. So `SetUIFloat "HUDMainMenu/HitPoints/compass_window/*:N/visible" 0` hides one
  whole type and stays hidden. **Checked in game (2026-11-30, console):** `*:N` is **0-based**, and the order is
  not the creation order: `*:0` depth 2 = NPC ticks, `*:1` depth 4 = map markers, `*:2` depth 3 = quest markers
  (there is no `*:3`). The first build assumed 1-based creation order and missed the NPC group, so NPCs still
  showed; Compass.gek now reads each group's `depth` (engine-set: map 4, quest 3, NPCs 2) and picks by that.
- **Discovery still works:** location discovery (XP, "discovered" popup) runs in the same engine loop whatever the
  tiles show, so walking up to a place still discovers it with map markers hidden.
- **Stewie Tweaks change for the user (Personal; Stewie reads its INI only at game start):** in mod folder
  "Stewie Tweaks INI", `nvse/plugins/nvse_stewie_tweaks.ini`, line 583 under `[Tweaks]`:
  `bDistanceBasedQuestMarkerVisibilty = 1` -> **`bDistanceBasedQuestMarkerVisibilty = 0`**. (With it on, the
  `[Quest Marker]` distances `fMaxExteriorQuestMarkerDistance` / `fMaxInteriorQuestMarkerDistance` = 0 hide every
  quest marker, so they'd never appear at Perception 8; with it off those two lines do nothing and can stay.)
  `bHideEnemyMarkers = 1` stays: harmless, and enemies stay hidden in the MCM's "Markers" mode too.

### Compass: in-game test list
1. Start/load with Perception below 8 (or `player.setav perception 5`): the compass shows the dial only: no quest
   marker on an active quest, no location ticks, no NPC ticks near people or enemies.
2. Stewie line changed as above, `player.setav perception 8`: within a second the active quest's marker appears
   (and your own map marker if set); still no location or NPC ticks.
3. `player.setav perception 10`: location markers appear too; NPC and enemy ticks still never.
4. Back to 7: quest and location markers go again. A Perception chem/hat that lifts you to 8 shows quest markers.
5. Walk up to an undiscovered place at Perception 5: it is still discovered (popup, XP) with nothing on the compass.
6. MCM > CoreOut > Movement > Compass > "Markers": the vanilla compass returns (NPC ticks, quest and locations;
   enemies hidden by Stewie). Save, load: the choice is kept. Back to "Dial only": the rule returns.
7. Open and close the Pip-Boy, a loading screen, a save/load: the rule still holds afterwards.
8. CoreOut-compile.txt: `CoreOut: compile check done, 0 failed` (Compass.gek, CompassSet.gek compile).
