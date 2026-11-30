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

## 1. Strength  — status: next (audit)
- **Body:** weapon requirements, guns included (built). Melee/unarmed damage by Strength (built).
- **Skills:** Melee Weapons, Unarmed; Guns' second stat (holding the gun).
- **New:** two CoreOut perks, Strength goes to melee/unarmed **damage** or **attack speed** (names to decide).
- **Perks:** Ninja, Melee Hacker, Beautiful Beatdown, the two new Strength perks.
- **Gates:** quest weapons (exempt today; confirm). Carry weight (fAVDCarryWeightMult 10, base 150).
- **Open:** perk names; does heavy armor also need Strength, or only Endurance?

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
- **Open:** quest purchase prices; Speech's second stat.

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
