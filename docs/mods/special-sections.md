# CoreOut by S.P.E.C.I.A.L. (the project's sections, 2026-11-29)

**How the project is split (user, 2026-11-29):** one section per stat, worked top to bottom (S, P, E, C, I, A, L,
then General). Each section holds the stat's body ties, its skills, the perks and challenges that belong to it,
and the gates that could break the story. A section is done when it is audited, decided and built.

**Per section, in order:**
1. **Audit:** what the stat, its skills and its perks really do in the engine (fnv_decomp) and game files, and
   what our plan would break, miss or double up.
2. **Decide:** settle the open questions with the user.
3. **Build** in small tested pieces (perk-table.tsv `done` column), with the system packages from perk-stages.md
   (a perk ships with its system).

**Rules that hold everywhere:** SPECIAL is who you are, skills are what you've learned. A skill leans on two stats;
the second stat slows or weakens, it never locks you out (Strength for weapons is the chosen exception). Anything
that blocks a main quest goes to the top of the list. Sources: `coreout.md`, `perk-rework.md`, `perk-stages.md`.

---

## 1. Strength  — status: decided 2026-11-30 (perk names open); all decisions built (untested in game): b, f, g, h, i, j
- **Body:** weapon requirements, guns included (built). Melee/unarmed damage by Strength (built).
- **Skills:** Melee Weapons, Unarmed; Guns' second stat (holding the gun).
- **New:** two CoreOut perks, Strength goes to melee/unarmed **damage** or **attack speed** (names to decide).
- **Perks:** Ninja, Melee Hacker, Beautiful Beatdown, the two new Strength perks.
- **Gates:** quest weapons (exempt today; confirm). Carry weight (fAVDCarryWeightMult 10, base 150).
- **Open:** perk names.

### Audit (2026-11-30: fnv_decomp formulas, TTW's FalloutNV.esm / Fallout3.esm / DLC data)

**What Strength does in the engine (vanilla):**
| Thing | Formula (game settings from FalloutNV.esm) | At Str 3 / 5 / 10 |
|---|---|---|
| Carry weight | Str x 10 + 150 (`fAVDCarryWeightMult`, `fAVDCarryWeightsBase`) | 180 / 200 / 250 |
| Melee damage (actor value) | floor(Str x 0.5) (`fAVDMeleeDamageStrengthMult`), flat add per hit | +1 / +2 / +5 |
| Unarmed damage | 0.5 + **Unarmed skill** x 0.05: Strength plays **no** part in vanilla | — |
| Under the weapon's Strength | **guns only:** spread +0.025 per missing point (`fWeapStrengthReqPenalty`), max 10 points. Melee gets no penalty at all | — |
| Thrown weapons (spears, knives, hatchets) | throw speed scales with Str minus the requirement; they also get the melee damage bonus | — |
| Weapon Handling perk | lowers every Strength requirement by 2 (spread and the red STR in the Pip-Boy both count it) | — |
| Armor | **no Strength requirement exists on armor**; only weapons have one | — |

Melee hit = (weapon damage x skill factor) **+ the flat Melee Damage value**, so the flat bonus matters most on
weak weapons (+5 on a 10-damage knife is +50%; on a 60-damage Super Sledge it's +8%).

**What CoreOut adds on top (built):** the hard lock (GetAV Strength below the requirement = unequipped), and
`CoreOutStrengthAbility`: melee **and** unarmed damage +1 per point of **base** Strength above 5, -1 below.
It stacks with vanilla's melee part: Str 10 = +10 melee, Str 3 = -1 melee, Str 1 = -4. Buffout and power armor
raise the vanilla half and unlock weapons, but not CoreOut's half (base value).

**Problems found:**
1. ~~Capital Wasteland weapons have no Strength requirement.~~ **Wrong, corrected the same day:** the original
   Fallout3.esm records read 0, but TaleOfTwoWastelands.esm overrides them with NV-style numbers (Railway Rifle 8,
   Chinese Assault Rifle 6, Auto Axe 7...), and TTW's values are what the game uses. No patch needed. TTW also gave
   numbers to **quest weapons** our exemption list missed: the whole Operation: Anchorage simulation kit
   (Minigun 10, Flamer 7...; the sim takes your gear, so a weak character couldn't finish it), the Repellent
   Stick (Wasteland Survival Guide) and Tranquility Lane's Frag Mine. Now exempt (built).
2. **Our lock ignores Weapon Handling.** WeapCheck compares plain Strength, so the perk's -2 does nothing under
   CoreOut, and the Pip-Boy can show a weapon as fine that we then unequip. Fix: count the perk's -2 (it's the
   Mercenary profession perk now, so it becomes a real reward).
3. **The section misses most Strength perks.** By skill these belong here too: Super Slam, Slayer, Unstoppable
   Force, Stonewall, Hardened Warrior, Iron Fist chain + Paralyzing Palm, Purifier, Duelist, Swing For The Fences
   (Legion), Strong Back (merged), Solar Powered (+2 Str), Weapon Handling (Mercenary). Their decisions already
   exist in perk-rework.md; this section only needs them listed for the build order.
4. **Story-break watch at Str 3:** the NV start kit is fine (Varmint Rifle 3, 9mm 2). In TTW the Vault 101 10mm
   Pistol is the NV form (Str 4): a Strength 3 Lone Wanderer can't fire it during Escape!. Not a block (the
   quest doesn't need it; the BB gun and melee are exempt), but the player should hear why.
5. **Found in passing (Charisma):** companions deal **+5% damage per point of your Charisma** (vanilla's Nerve,
   hard-coded). First written up as "per level", which was a misread (see i).

**How the two new perks can work:** damage = more Melee/Unarmed Damage per Strength point (an ability with one
effect per Strength value, like ours); speed = the perk "attack speed" entry point (what Slayer uses) with a
condition per Strength value. Both are plain data, no script.

**Decisions (user, 2026-11-30):**
- a. ~~FO3 weapon patch~~: not needed, TTW already sets them (see problem 1). The missed quest weapons are exempt (built).
- b. **Weapon Handling stays** (Mercenary profession perk; "such a useful perk") and **the lock counts its -2** (built).
- c. Melee: both bonuses stay stacked (vanilla floor(Str x 0.5) + ours).
- d. **Armor (decided 2026-11-29, earlier chat):** no armor / light / medium armor fall under **Agility**; heavy
  armor and anything tank-like under **Endurance**. Strength has no armor tie.
- e. The melee/unarmed perks (Super Slam, Slayer, Unstoppable Force, Stonewall, Hardened Warrior, Iron Fist chain +
  Paralyzing Palm, Purifier, Duelist, Swing For The Fences, Strong Back, Solar Powered, Weapon Handling) are this
  section's; their numbers stay as perk-rework.md has them.
- f. **Quest items never have restrictions**, including items a quest hands you that aren't flagged: Amata's 10mm
  Pistol in Escape! must be usable at any Strength. Built: any 10mm Pistol is allowed while Escape! (TTW's CG04)
  runs, since it's the shared NV form.
- g. **Unarmed:** Strength gives **+0.2% unarmed damage per point** (a tiny amount; replaces our flat +1/-1 per
  point for unarmed). Built (untested): hidden perk COUnarmedStrength (CoreOut.esp 000809), one entry per Strength
  value, given by Perks.gek. Player only (NPC perks need the NPC Perks plugin); the flat melee part stays on the
  race ability for everyone.
- h. **Starting carry weight: 80 for women, 110 for men** at Strength 3, still +10 per Strength point (user,
  2026-11-30). Built (untested): the player gets carry weight -100 (women) or -80 (men, whose +1 Strength already
  adds 10), in Sex.gek, tracked in aux COCw. Sex differences off: -100 for everyone. A script change on the player,
  not the game setting, so NPCs and companions keep vanilla carry weight.
- i. **Companion damage: +1%, not 5%** (user, 2026-11-30). **Correction (same day):** the engine's +5% is per
  point of the player's **Charisma** (vanilla's Nerve), not per level; the first read took actor value 8 for the
  level. Built (untested): hidden perk COTeamDamage (00080A) on the companion list (`AddPerk X 1`), damage
  x (1 + 0.01 C) / (1 + 0.05 C) per Charisma value: Charisma 10 gives +10% instead of +50%. Nerve shows up in two
  places in the code (damage calc and the hit data); if companions still hit hard in testing, it's applied twice.
- j. **The two new perks (built, untested; names and numbers are Claude's proposal, user to confirm in test):**
  **Heavy Hitter** (00080B): melee and unarmed damage +2% per Strength point (Str 10: +20%). **Quick Hands**
  (00080C): melee and unarmed attack speed +1.5% per point (Str 10: +15%; Slayer is +30%). Level-up picks from
  level 6 with Strength 5; you can have one or the other, not both.

## 2. Perception  — status: waiting
- **Body:** hard locks (built), Grim aim (built). Repair moves under Perception (vanilla: Intelligence).
- **Skills:** Lockpick, Energy Weapons, Explosives, Repair.
- **Traps:** one-hit-kill scary, no spotting bonus (trap damage numbers to set).
- **Perks:** Forced Entry, Supercharged (challenge + EW requirement), Pyromaniac (Pyrotechnics as rank 2),
  Nuke it From Orbit, I Dismember You, Jury Rigging (Fixin' Things), Gun Nut (one challenge per rank).
- **Gates:** quest-required locks (Perception gate). Moving Repair's parent stat changes every character's Repair.
- **Open:** trap numbers; Energy Weapons + Perception tie (optional).

## 3. Endurance  — status: waiting
- **Body:** heavy armor and anything tank-like. **Immune system:** each point below 5 raises the chance of
  sickness, each point above fights it (needs a sickness system). Health (fAVDHealthEnduranceMult 20).
- **Skills:** Survival (hunger drains slower with skill, 20% slower at 100), Unarmed.
- **Needs package:** sleep faster at night (not for Night Person), thirst peaks midday, hunger by Survival,
  Cyborg slows all needs 5%.
- **Perks:** Tough Guy (5 ranks), Camel of the Wastes (10 ranks), Free Radical (5 ranks), Day Tripper,
  Tribal Wisdom (creature checklist), Cyborg, Night Person.
- **Gates:** sickness must never block a quest; Hardcore needs on quest-forced travel.
- **Open:** heavy armor penalty at low Endurance (AP, speed or needs); what makes you sick; how it's treated.

## 4. Charisma  — status: waiting
- **Body:** general charm, one value everywhere; GrimOut reads it for the adult side. Companion limit (planned).
- **Skills:** Barter (haggle; Charisma +/-1% per point from 5), Speech.
- **Haggle (decided):** once a day per vendor; -5% / -3% / +5% / +10%; break-even at Barter 100.
- **Perks:** Scoundrel -> Master Trader, Barter Town, Black Widow, Lady Killer, Confirmed Bachelor,
  Cherchez La Femme, Karmic Payback, Companion's Insight: Clover; faction rewards Wrath Of The Bull,
  Triumph Of The Bear.
- **Gates:** quest purchases vs. markups (lock their prices?); haggle line on vendors in special dialogue states;
  Speech + Charisma could double-gate quest checks.
- **Open:** quest purchase prices; Speech's second stat; companion damage (Nerve) set to +1% per Charisma
  point (decided in the Strength section, item i).

## 5. Intelligence  — status: waiting
- **Body:** books are wasted on a dim mind (built), hard terminals and advanced medicine on Grim (built),
  skill points per level.
- **Skills:** Medicine, Science.
- **Perks:** Intense Training (5 ranks), Chemist, Quantum Chemist (book), Certified Tech (book),
  Daddy's Boy / Daddy's Girl (book r1 built; quests r2-3).
- **Gates:** quest terminals (Intelligence gate); Medicine 50 gate vs. quests that hand over medicine.
- **Chemistry stations (user idea, 2026-11-29):** placed through the game (clinics, the Followers, settlements,
  a few ruins), for making chems, **detoxing** (curing an addiction yourself) and making meds and medical supplies
  (trade goods). Recipes by Medicine / Science; ties to the sickness system (Endurance) and the Economy.
- **Open:** Medicine + Agility (surgery) tie; chem analysis.

## 6. Agility  — status: waiting
- **Body:** no armor, light and medium armor, sneaking (heavier armor sneaks worse). Action Points
  (fAVDActionPointsMult 3, base 65).
- **Skills:** Guns, Sneak.
- **Perks:** Gunslinger, The Professional, Gun Fu, Auto Axpert, Thief (3 ranks: pockets, items, unseen store robbery).
- **Gates:** stealth-required quest sections with heavy armor on.
- **Stealth rework (user, 2026-11-29):** creatures (animals, insects, mutants, **ghouls, friendly ones too**) detect
  you far more easily than humans: sneaking past them is a bad plan, kill them from afar. Humans can overlook you
  by mistake (by Sneak skill), but anyone close enough to swing a bat at you detects you at once.
  **Research:** with a ghoul companion, does "ghouls detect you easily" leave you constantly detected? (likely a
  bug to design around: the rule must ignore your own companions).
- **Open:** medium armor rules; how a script sees an unseen theft.

## 7. Luck  — status: audited (formulas found)
- **Body:** pure chance, tied to the world, not a skill. **Luck stays 1-10, effects halved** (decided, user; no cap; crit + skill settings built 2026-11-29, Perks.gek): crit
  `fAVDCritLuckMult` 1.0 -> 0.5, skill bonus `fAVDSkillLuckBonusMult` 0.5 -> 0.25, blackjack and roulette
  corrected while their menus are open. Table in `coreout.md`.
- **World:** capture (planned), trade-good drop chance from cleared dungeons (proposal), casinos.
- **Perks:** the critical-hit chain (Black Cat 25, Finesse 75, Better Criticals 150, Grim Reaper's Sprint 300,
  Silent Assassin 100 sneak crits). Cut: Mysterious Stranger, Miss Fortune (built).
- **Open:** `fActorLuckSkillMult` and `fWortcraftChanceLuckDenom` still to trace.

## 0. Character creation (user, 2026-11-30)
- **Every S.P.E.C.I.A.L. starts at 3** instead of 5: "this is not a cake walk". Vanilla: 5 each + 5 points = 40.
  **The 5 free points stay** (user): 3 x 7 + 5 = **26** (vanilla 40). How: the player's base stats (player record or a script at the
  vault book / the Vit-o-Matic), to research; TTW edits the player record, so check it first.
- Knock-on effects to check: Intelligence 3 can't read books or perk books (gate is 4 or lower); starting skills
  drop (2 + 2 x 3 = 8 instead of 12); Strength requirements bite harder; carry weight (150 + 10 x Strength) and health
  (Endurance) drop.

## 8. General (no single stat)  — status: partly built
- Challenge XP x5 / x3.7 (built), perk every 3 levels + cap 100 (built), 25 XP per skill check, cuts (built).
- Enemy-type challenge perks kept as they are (Lord Death, Animal Control, ...; DNAvenger raised).
- Economy: trade goods with locked prices, perk books 25-50k, perk-point books 75k, cleared dungeons.
- Bounties + Moonlighting (`bounties.md`), Professions (`professions.md`), Traits (still to list).
- **Professions stay apart from the stats** (user): earned by work; bonuses to skills only, never S.P.E.C.I.A.L.
