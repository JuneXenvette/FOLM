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
- k. **To do (user, 2026-12-09): go over every weapon's Strength and skill requirement.** Example: the 10mm Pistol
  should need **Strength 3 and a skill of 20** (Guns). The skill part is new: CoreOut's lock is Strength only today.
  Not started; needs a list per weapon class first (pistols, rifles, energy, big guns, melee, unarmed).

## 2. Perception  — status: all decided; Repair + 1 point per stat, compass and harder traps built (untested); perks not built yet
- **Body:** hard locks (built), Grim aim (built). Repair moves under Perception (vanilla: Intelligence).
- **Skills:** Lockpick, Energy Weapons, Explosives, Repair.
- **Traps:** 50% more damage, no spotting bonus (built, untested: decision c).
- **Perks:** Forced Entry, Supercharged (challenge + EW requirement), Pyromaniac (Pyrotechnics as rank 2),
  Nuke it From Orbit, I Dismember You, Jury Rigging (Fixin' Things), Gun Nut (one challenge per rank).
- **Gates:** quest-required locks (Perception gate). Moving Repair's parent stat changes every character's Repair.
- **Open:** Energy Weapons + Perception tie (optional).


### Audit (2026-11-30: fnv_decomp, TTW's game data)
**What Perception does in the engine:** governs **Lockpick, Energy Weapons, Explosives** (skill = 2 + 2 x stat +
Luck part; which stat feeds which skill is a table **inside the game's code**, not in the data). Its other vanilla
job is **how far away enemies show up on the compass**. NPC Perception also feeds how well they spot a sneaker.

**Problems found:**
1. **Dial-only compass takes Perception's main job away.** With no NPC markers (coreout.md, 2026-11-30), Perception
   no longer warns you of anything. Proposal: Perception gets a replacement, e.g. a short "you hear something"
   message when a hostile comes within Perception x N metres (script), or the compass keeps hostile markers only
   at high Perception (8+).
2. **Repair can't just "move" to Perception.** The skill-to-stat table is hard-coded. Doable by script: CoreOut
   adds (Perception - Intelligence) x 2 to Repair and re-applies it when either stat changes (tracked like the
   carry weight). Every character's Repair changes, as the plan says.
3. **Start at 3:** Lockpick, Energy Weapons and Explosives start 4 lower than vanilla (8 instead of 12), and the
   built hard-lock gate (Perception for hard locks) bites from the first hour. Quest-required locks still need the
   story-break check in testing.
4. **Traps:** no engine formula ties traps to Perception (trap damage is each trap's weapon/explosion). "One-hit
   scary, no spotting bonus" = raising trap weapon damage in data; numbers still open.

**Decisions (user, 2026-11-30):**
- b. **Repair is a Perception skill only**, and **every stat gives its skills 1 point per stat point** (vanilla 2).
  Built (untested): CoreOut sets `fAVDSkillPrimaryBonusMult` 1 (Perks.gek), so skill = 2 + stat + Luck part, for
  everyone; Repair.gek swaps Repair's Intelligence part for Perception (base values, aux COPrp). Knock-on: a new
  character's untagged skills start at about 6 (2 + 3 + 1; vanilla 15 at stat 5, Luck 5); tagged +15 as before.
- a. **Compass by Perception** (user, 2026-11-30): below 8 the dial only; **Perception 8 shows quest markers**;
  **Perception 10 adds map (location) markers**. Enemy and NPC markers stay hidden at any Perception. **Built
  (2026-11-30, untested):** Compass.gek hides the HUD compass groups by Perception, MCM Movement > Compass switch;
  research, the Stewie INI line to change (bDistanceBasedQuestMarkerVisibilty = 0) and the test list in coreout.md
  ("Compass: the dial only").
- c. **Traps hit 50% harder** (user, 2026-11-30; first decided as one-hit kills, changed the same day after a
  vanilla trap at CoreOut lethality "almost killed me": "up the damage a bit"), both presets, no spotting bonus.
  **Finding (2026-11-30):** traps are mostly scripted activators that fire shared explosions (the same ones your
  own explosives and many quest scripts use: GrenadeFragExplosion, MediumExplosion...), scripted damage (bear
  traps, the electrified toilet) and the engine's trap hit (swinging logs), so no trap record is changed.
  **Built (untested), 2026-11-30:** two JIP handlers on the player add 50% of a trap's damage (at most 500) one
  frame after it hurts you, on top of CoreOut's lethality (`TRAP_EXTRA` in make_coreout.py; one number to tune).
  TrapHit.gek (OnHit, after a hit): a trap-only weapon (TrapBaseball, Point Lookout's grenade pitcher), a
  projectile fired by a trap (shotgun traps fire an ordinary shotgun, so the source ref decides), a trap as the
  attacker, a mine with no actor behind it (one placed in the world; yours have you as attacker), or an explosion
  with no actor behind it next to a trap that just exploded (destruction stage above 0) or places explosions.
  TrapDmg.gek (OnHealthDamage: every health loss, script DamageAV included): with no attacker, a bear trap whose
  trapVictim is you (each bear trap once), a swinging trap in motion (fTrapDamage above 0), or the toilet within 300 units.
  CoreOut.esp lists them from the game data (`trap_lists()`): 42 trap activators (an activator or its script named
  "trap", not "trapped", that fires, damages, explodes or places explosions; tripwires and plates only set off
  their trap; Freeside's alley, the Neon factory and Arefu's sniper triggers hurt through actors), 2 trap
  weapons, 20 mines and placed charges. A disarmed trap never fires, so it is always safe; Light Step still
  keeps mines and bear traps from going off.
  **Story-break check (2026-11-30):** no quest forces you into one. Bear traps go off safely when shot, tripwires
  fire their trap when shot, any mine can be disarmed by hand, Vault 22's door busters only go off with fire
  weapons out, Dead Money's kitchen gas and Vault 87's gas cell already kill in vanilla, and the Honest Hearts
  and Legion-camp bear traps are ordinary, avoidable traps. Radiation traps (Broken Steel) add rads, not damage:
  unchanged. Open: whether a mine you placed keeps you as its owner after a save and reload (if not, it hurts
  50% more); an in-game test settles it.
- d. **Perception perks stay as perk-rework.md decided** (user, 2026-11-30); each ships with its system package.

## 3. Endurance  — status: decided 2026-11-30; heavy armor and needs by the hour built (untested)
- **Body:** heavy armor and anything tank-like. **Immune system:** each point below 5 raises the chance of
  sickness, each point above fights it (needs a sickness system). Health (fAVDHealthEnduranceMult 20).
- **Skills:** Survival (hunger drains slower with skill, 20% slower at 100), Unarmed.
- **Needs package:** sleep faster at night (not for Night Person), thirst peaks midday, hunger by Survival,
  Cyborg slows all needs 5%.
- **Perks:** Tough Guy (5 ranks), Camel of the Wastes (10 ranks), Free Radical (5 ranks), Day Tripper,
  Tribal Wisdom (creature checklist), Cyborg, Night Person.
- **Gates:** sickness must never block a quest; Hardcore needs on quest-forced travel.
- **Open:** heavy armor penalty at low Endurance (AP, speed or needs); what makes you sick; how it's treated.


### Audit (2026-11-30)
**Engine:** health = base + Endurance x 20 + level x 5 (`fAVDHealthEnduranceMult` 20, `fAVDHealthLevelMult` 5;
NPCs x5). Healing rate bonus at Endurance 6-10 (+5, +5, +5, +10, +10). Governs **Survival and Unarmed** (Unarmed is
an Endurance skill in NV, even though the Strength section owns its perks). Implants: Doc Usanagi allows one per
Endurance point (dialogue condition). Hardcore needs are game settings: `fHCStarvationRate` 25,
`fHCSleepDeprivationRate` 50 (thirst's is the game's built-in default), so a script **can** change them by the hour.

**Problems found:**
1. **Start at 3: 40 less health** at every level (Endurance 3 = 60 vs 100), and only **3 implants**.
   Intended ("not a cake walk"); note it for the README.
2. **No sickness system exists** in the engine. The immune-system idea needs our own (causes, chance by Endurance,
   cure). Biggest design job in this section.
3. **Heavy armor:** to check which field of the armor record holds light / medium / heavy (the Pip-Boy shows it).
   If a condition can read it, the Endurance penalty is a plain ability; otherwise a script on equip.
4. **Needs package:** sleep/thirst/hunger by time of day is a script that sets the three rates every game hour.
   Quest-forced travel (Dead Money takes your gear and food) must not starve you: proposal, rates halve there.

**Decisions (user, 2026-11-30):**
- a. **Heavy armor is for tanky characters.** By Endurance, while wearing heavy armor: **2% worse per point below
  6, nothing at 6-7, 2% better per point above 7**, applied to three things: **move speed**, **AP drain** (attack
  and sprint costs / regen), and **armor wear** (how fast its condition drops). Endurance 3 = -6% each,
  Endurance 10 = +6% each. (The 2% scale is read as applying to all three; user to correct if speed only.)
  Built (untested): armor class comes from the record's flags (0x08 medium, 0x80 heavy); CoreOut.esp lists
  COHeavyArmorList (64) / COMediumArmorList (79). Hidden perk COHeavyArmorEnd (00080F): AP costs, AP regen and
  wear. The wear hook covers all your equipment, so your weapon wears at the same rate while in heavy armor.
  Move speed in Pace.gek. Helmets are in the lists too: a heavy helmet alone counts.
- b. **Sickness (our own system; the game has none):** causes = dirty water, raw meat, bites from ghouls,
  radroaches and rats, sleeping on the ground. Chance **+5% per Endurance point below 5, -5% per point above**
  (Endurance 3: +10%, Endurance 10: -25%). Cures: **any doctor** (for caps) or a new **Antibiotics** item (sold by
  the Followers, made at the chemistry stations). Never blocks a quest. Not built; base chances per cause and the
  sickness effects themselves are to set when building. **Built (untested), design below; numbers confirmed by the
  user 2026-11-30** (open points taken as proposed: chance in percentage points, mole rats count as rats, Antibiotics
  sold by the Followers only).

**Sickness design (confirmed 2026-11-30; built, untested).** One illness, "Wasteland Fever". Each cause rolls once; the chance is the
cause's base **plus 5 points per Endurance point below 5, minus 5 per point above** (never below 0). While sick, no
new rolls.

| Cause | Base (Endurance 5) | End. 3 | End. 10 | How it's caught |
|---|---|---|---|---|
| Dirty Water / Irradiated Water (bottles) | random 5-25% each bottle (user, 2026-11-30) | 15-35% | 0% | JIP aid-use event on a CoreOut list of the two items |
| Drinking from a dirty source (sinks, toilets, fountains, rivers, puddles: any water with rads) | 15%, one roll per game hour | 25% | 0% | the game casts the water's drink spell; CoreOut adds a 2-second "Dirty water" marker effect to every drink spell that gives rads, and a loop sees it |
| Raw meat (20 meats: gecko, coyote, brahmin, bighorner, rat, radroach, mole rat, ant, mirelurk...) | 20% | 30% | 0% | aid-use event on a list; cooked food, steaks and canned meat are safe |
| Strange Meat, Ghost People Flesh | 20%, **0% with Cannibal** | | | same list; the Cannibal perk skips it (perk-rework: cannibals don't get sick from people) |
| Bites: radroaches, giant rats and mole rats | 10%, one roll per 30 game minutes | 20% | 0% | JIP hit event on the player; attacker's base is on a CoreOut list (by creature model, templates followed) |
| Bites: feral ghouls (glowing ones too) | 15%, same cooldown | 25% | 0% | same |
| Sleeping on the ground (floor mattresses, bedrolls, makeshift and hide bedding) | 15% per sleep | 25% | 0% | sleep menu open: `IsCurrentFurnitureObj` on a CoreOut bed list; close: rolls if at least an hour passed |

At Endurance 10 every cause is 0% (the -25 cancels the highest base): the immune-system reward the stat promises.

**Boiling (user, 2026-11-30):** campfire recipe "Boiled Water", 1 Dirty Water -> 1 Purified Water, Survival 25
(CoreOut.esp CORecipeBoilWater, Campfire / Aid). Irradiated Water can't be boiled clean.

**Clean water in towns (user, 2026-11-30; built, untested):** drinking from sinks, fountains, pumps and open water
in these places gives **no rads and no sickness roll**: Goodsprings, Vegas (the Strip, Freeside with the Old Mormon
Fort, Westside), Red Rock Canyon (Great Khans), the Fort, Cottonwood Cove, plus Novac, Primm, Jacobstown, Camp
McCarran and Camp Golf; in the Capital Wasteland the insides of Rivet City and Tenpenny Tower (the Potomac outside
stays dirty). Megaton left out (its water is the story's problem). How: no placed objects are changed (that would
fight TTW's cell edits). CleanZone.gek says whether you're in a clean place: a listed worldspace (the Strip, Freeside,
the Fort), one of 114 listed interiors (by editor id: GS*, Gomorrah, UL*, TOPS, Lucky38, Freeside*, Westside*,
4BRRC*, CottonwoodCove*, Novac*, Primm*, Jacobstown*, CampMC*, 2CCampGolf*, RC*, Tenpenny*), or within 5000 units
of a listed town's map marker. CleanWater.gek (from SickLoop, every 60 frames) then sets the dirty drink spells'
rads (effect 0) to 0 and the "Dirty water" marker's duration to 0, and puts both back when you leave. Lists:
COSickDrinkSpells, COCleanCells, COCleanWorlds, COCleanMarkers.

**Stages** (abilities on the player; it worsens at day 2 and day 4, and **from day 10 untreated you're dying**
(user, 2026-11-30): 10 health per game hour, sleep and waiting included, until a doctor or Antibiotics cure it):

| Stage | Days | Effects |
|---|---|---|
| 1 Queasy | 0-2 | Endurance -1, AP -10 |
| 2 Sick | 2-4 | Endurance -2, Strength -1, Agility -1, AP -15 |
| 3 Fevered | 4-10 | Endurance -3, Strength -2, Agility -2, Perception -1, AP -20 |
| 4 Dying | 10+ | as Fevered, and -10 health per game hour |

Only stage 4 kills; Endurance down means less max health (20 per point). The stage shows in the Pip-Boy effects list, with
a message when it starts, worsens and ends.

**Cures:**
- **Any doctor:** a new top-level line, "I've been feeling sick. Can you treat it? (100 caps)", on every doctor with a
  paid heal service (19 in NV + TTW: Doc Mitchell, Julie Farkas, Usanagi, Ada Straus, Markland, Hannigan, Alex
  Richards, Kemp, Daniel, Church, Banfield, Barrows, Preston, Lucy, Cutter, Red, Nola, ...). Shown only while sick and with the caps.
  JIP's dialog-topic event takes the caps and cures. **Also: paying for any doctor's vanilla heal service cures it** (21 paid heal topics)
  (the same JIP event on those topics), so it never costs twice. The topic lives in the vanilla Doctors / VDoctors
  quests (no new quest); no voice, subtitles only.
- **Antibiotics** (new aid item, 75 caps, a pill bottle copied from Rad-X with its effects removed): cures on use.
  Sold by the Followers: Julie Farkas's and Doc Usanagi's vendor stock (3 each, restocks with their stock). Made at
  the chemistry stations once those exist (recipe then).

**Never blocks a quest:** stat drops only, never dialogue or travel; the doctor line and Antibiotics are always on
offer. **Anchorage is ignored** (user, 2026-11-30: it's a simulation): no rolls and the clock stops while the
cell's or worldspace's plugin is Anchorage.esm (SickAway.gek). **Dead Money and Old World Blues count in full**
(user): both have cooking stations for Boiled Water, and the Sierra Madre vending machine sells **Purified Water (5
chips)** and **Antibiotics (20 chips)** (CORecipeVendWater / CORecipeVendAntibiotics; its own prices are food 5,
RadAway 20). Old World Blues has no cure inside yet: a sickness caught there can reach day 10 if you stay that long. Old World Gourmet's "never sick from food or drink" (perk-rework) plugs into the same
check once the rework builds that perk (it isn't in NV + TTW's data). Corpse eating (perk-rework: open to everyone)
calls the same roll with the Cannibal exemption when it's built.

**How it's built (2026-11-30):** CoreOut.esp (`sickness()` in `tools/make_coreout_esp.py`): global COSick, the
"Dirty water" marker MGEF, abilities COSickStage1-3 (stage 4 keeps 3's), the Boiled Water recipe, Antibiotics (COAntibiotics), lists COSickWaterList,
COSickMeatList, COSickHumanMeatList, COSickVerminList (195 bases), COSickGhoulList (181), COGroundBedList (16),
COSickHealTopics (21), the doctor topic COSickCure + its INFO, the six dirty drink spells (WaterHeal2Good to
5Terrible, Rads500, the Pitt's) with the marker added, and 3 Antibiotics in Julie Farkas's and Usanagi's vendor
containers. Scripts (`sick_udfs()` in `tools/make_coreout.py`): SickReg (registers the JIP aid-use, hit and
dialog-topic events), SickRoll, SickSet, SickLoop (60 frames: drink marker, stage clock), SickFood, SickBite,
SleepOpen/SleepClose (menu 1012), SickCure, SickDoc, SickHeal. Script form ids come from the plugin builder's `ID`
list, so they follow it when branches merge.

**In-game test list (sickness):**
1. `player.setav endurance 1`, drink a Dirty Water a few times (25-45% each): "That water tasted wrong", then the
   Pip-Boy effects show Wasteland Fever: Queasy (End -1, AP -10). `player.setav endurance 10`: never.
2. Drink from a sink or river: "Dirty water" shows briefly in effects; at most one roll per game hour. A clean
   (purified) fountain: no marker.
3. Eat raw Gecko Meat (roll) and a Gecko Steak (none). With the Cannibal perk, Strange Meat never rolls.
4. Get bitten by radroaches / giant rats / feral ghouls: at most one roll per 30 game minutes; a human hitting you
   never rolls.
5. Sleep on a floor mattress or bedroll (roll on waking), then in a proper bed (none); waiting without sleeping in a
   bed: none.
6. While sick: wait or `set gamedayspassed to gamedayspassed + 2`: Sick, then Fevered at day 4, then at day 10 "The
   fever is killing you" and 10 health lost per game hour (wait 3 hours: -30). Antibiotics then: all gone.
6b. In the Anchorage simulation: no rolls (drink dirty water there), and a sickness you bring in doesn't advance.
6e. Clean water: drink from Goodsprings' pump or a sink in the Prospector Saloon, the Strip, Freeside: no rads, no
   "Dirty water" effect. Walk a little out of Goodsprings (past 5000 units) and drink from a puddle: rads and the
   marker are back. Rivet City inside: clean; the Potomac beside it: dirty.
6d. Sierra Madre vending machine: Purified Water for 5 chips, Antibiotics for 20 (no vending code needed).
6c. At a campfire with Survival 25 and a Dirty Water: Boiled Water makes a Purified Water; Survival 24: not listed.
7. Talk to Doc Mitchell while sick with 100+ caps: "I've been feeling sick..." appears; it takes 100 caps and cures.
   Not sick, or under 100 caps: the line is hidden.
8. Pay a doctor's normal heal service while sick: "The doctor treats your fever too."
9. Julie Farkas sells Antibiotics (3); using one cures; using one while well says so.
10. Save while sick, reload: same stage, same day count; CoreOut-compile.txt shows no errors in Sick*.gek /
    Sleep*.gek.
- c. **Needs by the hour:** sleep builds faster at night (not with Night Person), thirst climbs faster at midday,
  hunger drains 20% slower at Survival 100, Cyborg slows all needs 5%, needs run at half rate in Dead Money (it
  takes your food). **Built (untested), Needs.gek**, every 30 frames in game and in menus (so waiting and sleeping
  follow the clock), and on every load. How the engine uses the rates (fnv_decomp
  `PlayerCharacter::UpdateHardcoreMode`, read live): 1 point every **rate x TimeScale / 60** game minutes, so
  **higher = slower**. The user's console test agreed: `fHCDehydrationRate` 10 = 12 H2O a game hour, 5 = 24.
  A waited hour is one tick that drops the remainder, so the thirst numbers divide 60 evenly.
  - **Thirst** (user, 2026-11-30: three bottles a day should just cover it, and that's taxing): 5 H2O an hour,
    10 from 11:00 to 16:59. Day total 150 = three Purified Waters (-50 H2O each in Hardcore). Vanilla is 288.
  - **Sleep:** vanilla speed, x1.5 from 22:00 to 05:59 unless Night Person (FalloutNV.esm 094EBD).
  - **Hunger:** vanilla speed, 0.2% slower per Survival point (20% at 100).
  - **Cyborg** (TTW, Fallout3.esm 044CAB) x0.95 and **Dead Money** (any cell from DeadMoney.esm) x0.5 on all three.
  - Everything follows TimeScale (vanilla speeds are taken at 30), so a game day costs the same at any game speed.
    The original sleep and hunger rates are read once per game session, so a reload never compounds them.
  - The 1.5x night, the midday hours and the hour ranges are first guesses: tune after playing.
- d. **Implants:** Doc Usanagi keeps one per Endurance point (3 at the start). Nothing to build.
## 4. Charisma  — status: decided 2026-11-30 (companion bonuses: later)
- **Body:** general charm, one value everywhere. Companion bonuses (later; no limit).
- **Skills:** Barter (haggle; Charisma +/-1% per point from 5), Speech.
- **Haggle (decided):** once a day per vendor; -5% / -3% / +5% / +10%; break-even at Barter 100.
- **Perks:** Scoundrel -> Master Trader, Barter Town, Black Widow, Lady Killer, Confirmed Bachelor,
  Cherchez La Femme, Karmic Payback, Companion's Insight: Clover; faction rewards Wrath Of The Bull,
  Triumph Of The Bear.
- **Gates:** quest purchases vs. markups (lock their prices?); haggle line on vendors in special dialogue states;
  Speech + Charisma could double-gate quest checks.
- **Open:** quest purchase prices; Speech's second stat; companion damage (Nerve) set to +1% per Charisma
  point (decided in the Strength section, item i).


### Audit (2026-11-30)
**Engine:** governs **Barter and Speech** (skill table, hard-coded). **Prices use the Barter skill only:** buy =
1.55 - 0.45 x Barter/100, sell = 0.45 + 0.45 x Barter/100 (`fBarterBuyBase`... in FalloutNV.esm); Charisma itself
never touches prices. **Nerve:** companions get +5% damage per point of your Charisma (hard-coded; CoreOut now
cuts it to +1%, built in the Strength section). Speech checks are plain dialogue conditions (Speech >= N), so
Charisma is not in them either. No companion-limit setting exists: NV's one-human-one-animal rule is in its
follower quest scripts.

**Problems found:**
1. **Start at 3:** Barter and Speech start at 8 (vanilla 12), so early haggles and speech checks fail more.
   Fine, but the haggle formula's "+/-1% per Charisma point from 5" makes Charisma 3 = -2%.
2. **Nerve was Charisma's strongest vanilla effect;** at +1% (decided) Charisma's combat value nearly vanishes.
   Haggle + GrimOut + companions are now its job: worth one more Charisma tie (see c).
3. **Companion limit:** must be built on NV's follower scripts (VNPCFollowers); can't be a setting.
4. **Quest purchases vs. markups** (open): any quest that makes you buy an item breaks if our prices push it out of
   reach. Which quests do is still to list (game data search: quest items sold by vendors).

**Decisions (user, 2026-11-30):**
- a. **Haggle** as already decided (once a day per vendor, odds +/-1% per Charisma point from 5).
- b. **No companion limit by Charisma**: the game already runs two kinds of companion (one human, one non-human),
  and a limit would fight its follower scripts. Instead, **Charisma gives bonuses while companions are in your
  party**; what they are is for later (user: "tackle later down the line"). Ties in with Nerve (+1% damage per
  Charisma point, built) and the companion perks.
- c. **Speech checks:** Charisma adds nothing; Speech alone decides them.
- d. **Quest purchases keep vanilla prices**, so our markups never block a quest (list of such items to find
  when building the Economy package).
## 5. Intelligence  — status: decided 2026-11-30; nothing new to build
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


### Audit (2026-11-30)
**Engine:** skill points per level = floor(10 + Intelligence x 0.5), +1 on even levels when Intelligence is odd
(the 10 is in the code; TTW's `iLevelUpSkillPointsBase` 8 is likely unused, to verify in game). Governs **Medicine,
Science, Repair** (Repair moving to Perception, see Perception 2). **Dumb dialogue:** at Intelligence **4 or
lower** (`iDialogueDummySpeakThisIntOrBelow` 4) the game shows the "dumb" prompts where a line has one (mostly
Fallout 3 lines, some NV).

**Problems found:**
1. **Start at 3 hits Intelligence hardest:** dumb dialogue on, **can't read any book or magazine** (our gate is
   Intelligence 4 or lower), 11-12 skill points a level, and the Int terminal gate on Grim. A new character must
   spend 2 of their 5 points on Intelligence to read at all. Intended? (It makes Intelligence 5 a soft must.)
2. Perk books are books: the Daddy's Boy/Girl book can't be read at Intelligence 3-4 (built reading gate).
3. Medicine 50 gate vs quests that hand over Doctor's Bags / Super Stimpaks (story-break watch, unchanged).

**Decisions (user, 2026-11-30):**
- a. **The reading gate stays at Intelligence 4 or lower for everything, perk books included** (user: perk books
  are affected by "can't read"). A starting character (Intelligence 3) must raise Intelligence to 5 to read
  Daddy's Lessons or any perk book. Already built that way.
- b. **Dumb dialogue stays** at Intelligence 4 or lower (vanilla `iDialogueDummySpeakThisIntOrBelow` 4).
- c. Chemistry stations as planned, built later with the Economy package.
- d. **Test:** level up once at Intelligence 3 and count the skill points (11 or 12 expected; TTW's
  `iLevelUpSkillPointsBase` 8 may be ignored by the code).
## 6. Agility  — status: decided 2026-11-30; reload, move speed, stealth rework built (untested)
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


### Audit (2026-11-30)
**Engine:** action points = 65 + Agility x 3. **Reload and weapon-swap speed already scale with Agility** (1 +
(Agility - base) x mult, two game settings with built-in defaults; perk entry points 37/38 on top). Knockback also
reads Agility. Governs **Guns and Sneak**. Sneak: armor matters only through boot weight in the engine
(`fSneakBootWeightMult` 0.5); our "low Agility can't sneak in heavy armor" condition is built.

**Problems found:**
1. **Start at 3:** 74 AP (vanilla 80), slower reloads and swaps than vanilla's 5, Guns and Sneak start at 8.
2. **Medium armor:** same question as Endurance 3 (where the record keeps light / medium / heavy); the engine's
   own sneak penalty only looks at boot weight.
3. **Stealth rework (creatures detect easily):** must skip your own companions, or a ghoul companion means
   always detected (research item, unchanged). Doable as a detection boost on creature/ghoul races with a
   "not a teammate" condition.
4. **Unseen store robbery (Thief 3):** a script sees the theft via the crime event; "unseen" = no crime reported.

**Decisions (user, 2026-11-30):**
- a. **Reload and weapon-swap speed no longer scale with Agility** ("hard no, there's perks for those"). Built
  (untested): CoreOut sets `fAgilityReloadModifier` 0 (Perks.gek); the perks' entry points still apply. Global,
  so NPCs lose the Agility part too.
- b. **Move speed +/-0.5% per point of base Agility from 5** (Agility 3: -1%, Agility 10: +2.5%). Built
  (untested), player only: Pace.gek adds it on top of the pace and sex differences, remembers the value it set
  (aux COPcv), and runs in the regular loop so level-ups count. NPCs: not yet (ability magnitudes are whole
  numbers; would need rounding).
- c. Medium armor: sneak -10 at Agility below 5; light/no armor never penalised (proposal, not objected to).
  **Heavy armor at Agility below 5: sneak -50** (coreout.md's "nearly impossible"; it was listed as built but
  wasn't). Built (untested): CoreOutArmorAbility on every human race, so NPCs too.
- d. Creatures, mutants and ghouls detect you easily, your own companions excluded (proposal, not objected to).
  Not built. Creatures aren't races, so no race ability reaches them; the engine's detection formula
  (Actor::GetDetectionLevelAgainstActor: detector Perception, light, distance, armor, boot weight, two perk hooks)
  needs a careful read to find the right lever before building. **Researched 2026-11-30, see below.**
- e. **Melee range: Sneak is cut near anyone awake** (user, 2026-11-30: "would suck if someone detected you while
  they slept"). Sleeping, unconscious, knocked-down and dead actors and companions don't count. Accepted cost: no
  pickpocketing or melee sneak criticals on awake people; sleepers stay fair game.
  **Built (untested), with d:** COSensesAbility (CoreOut.esp, on every human race; Senses.gek adds it to creatures
  near you) and Senses.gek (every 30 frames). Details at the end of the research below.

### Detection research (2026-11-30)
Source: `Actor::GetDetectionLevelAgainstActor` (0x008A0D10) and `AiFormulas::GetActorDetectedTarget` (0x00642ED0,
named ComputeDamageResult in the decomp). Values: FalloutNV.esm GMSTs where it sets them, otherwise the defaults
read out of Geck.exe (the Steam FalloutNV.exe is DRM-wrapped). A score above 0 means detected.

```
score = fSneakBaseValue (-35)
      + sound  : only when moving: (12 + 0.5 x boot weight) x 1.5 running, x 0.1 with no line of sight, x dist
      + sight  : only when you're in the detector's 190-degree view cone, in line of sight, not invisible:
                 dist x light (0-100) x 1.4 x detector size (x1.01 moving, x1.2 running)
      + skill  : 0.5 x (P x dist - S)        (S subtracted only while you sneak)
  P    = 10 + 8 x detector Perception (Perception clamped 1-10: 18 to 90), x 0.6 if it's fighting someone else
         (fSneakCombatMod); sleeping and in-combat detectors have their own modifiers
  S    = your Sneak + 5 x (your level - detector level) + max(50 - 10 x your level, 0) - armor penalty
  dist = ((max - distance) / max)^2,  max 2500 units indoors, 5000 outdoors
```

What a mod can change per detector, and what it can't:
- **Perception** works (ability on the detector) but is **clamped to 10** before the formula: at most P 90, so at
  point blank +20 score over a Perception 5 human, less with distance.
- **Night Eye** on the detector (actor value 50) multiplies the light at your position by 3 (fDetectionNightEyeBonus,
  capped 100). Only the sight term, so only when they're facing you. This is the strong lever: a creature looking
  your way sees you in the dark.
- **Level** is per detector but no ability changes it: every level you are above the detector is +5 Sneak
  (iSneakLevelBonus). At level 20 against a level 10 creature that's +50, more than any Perception boost.
- **Perk hooks don't reach creatures.** Has Improved Detection (entry point 69, detector side: forces line of sight,
  ignores your sneaking, distance x 0.25) only ever reads the **player's** perk list, used for the player and their
  companions (BGSEntryPoint::HandleEntryPoint swaps any teammate for the player). Ignore Running During Detection
  (31) is player side (Silent Running).
- **Game settings** are global: they change humans and creatures alike.
- **Your Sneak** is one value used by every detector at once.

**Companions:** the engine already skips teammates for [DETECTED] (PlayerCharacter::IsPlayerDetectedByNonTeammates),
so a ghoul companion never leaves you flagged. CoreOut's abilities still get a "not a teammate" condition so a
companion's own fights aren't changed.

**Creatures detect easily: buildable cleanly.** One ability (Perception +10, so the cap of 10; Night Eye),
conditions: not the player, not a teammate, creature or Ghoul race. Ghoul-race NPCs get it as a race ability like
CoreOut's others. Creatures (super mutants, nightkin and feral ghouls are creature records in New Vegas) aren't
races, so a CoreOut script adds it to creatures near the player (AddSpell if not HasSpell); no creature record is
overridden. Worked numbers (indoors, sneaking, standing still, same level, the detector facing you; score > 0 =
  detected):

  | Sneak | distance | light | human (Perception 5) | creature (Perception 10 + Night Eye) |
  |---|---|---|---|---|
  | 50 | 300 | 15 (dark) | -24 | **+24** |
  | 50 | 700 | 40 | -18 | **+36** |
  | 100 | 300 | 40 | -22 | **+58** |
  | 100 | 700 | 15 (dark) | -61 | -29 |
  | 100 | 1200 | 40 | -63 | -35 |

  So: close in, or in any light, creatures facing you spot you where humans don't; far off in the dark a
  master sneak still slips by. From behind, only the Perception part helps (about +10 to +20). Optional global lever: lower iSneakLevelBonus (5) so a high
level doesn't make you invisible to everything (humans too).

**Melee range = detected at once: no clean per-detector lever.** Perception is clamped, Night Eye needs them facing
you, the perk hook doesn't reach NPCs. At point blank a Perception 10 creature still misses a level 20 player with
Sneak 80 standing behind it (score about -55). The only working route is player side: a script cuts your Sneak to 0
while any awake, non-teammate actor is within about 150 units. That raises **every** detector's chance at once, not
only the close one, and it **breaks pickpocketing, sneak attacks on sleepers (Mister Sandman) and melee sneak
criticals**, which the Thief / Swiper plans need. **User's call: do it, near anyone awake (decision e).**

**One more catch, found while building:** Sneak 0 alone isn't enough. The level parts of S stay (a level 20 player
next to a level 10 actor still has S 50), and a Perception 5 human at point blank scores only -35 + 0.5 x 50 = -10.
So while someone is that close, Senses.gek also sets iSneakLevelBonus and iSneakStartBonus to 0, and the ability
gives anyone awake within 150 units Perception +10: at 150 units the close actor scores about -35 + 0.5 x 90 x 0.88
= **+5** from behind, more facing you. A thin margin: an actor fighting someone else (x 0.6) can still miss you.

**Built (2026-11-30, untested):**
- `COSensesAbility` (CoreOut.esp, on all 21 human races, ghouls included): Perception +10 and `CO Night Eye`
  (a copy of IncreasePerception on actor value 50) for creatures and the Ghoul race; Perception +10 for anyone awake
  within 150 units (GetDistance to the player). Every effect: not the player, not a teammate (GetPlayerTeammate 0).
- `Senses.gek` (every 30 frames, the player's cell and the cells around it): adds the ability to creatures that
  lack it (AddSpell, kept in the save; no creature record overridden). If any actor alive, awake, conscious, standing
  and not a companion is within 150 units: player Sneak -100 (aux COSnk, removed as soon as no one is), and
  iSneakLevelBonus / iSneakStartBonus 0 (restored to the session's own values afterwards). Game settings aren't
  saved, so a reload never keeps them at 0.
- Side effect, accepted with e: while someone is that close, every other detector also sees you as unsneaking.
## 7. Luck  — status: audited; crit + skill halving built (Perks.gek); casinos parked on the tech debt list (2026-12-11)
- **Body:** pure chance, tied to the world, not a skill. **Luck stays 1-10, effects halved** (decided, user; no cap; crit + skill settings built 2026-11-29, Perks.gek): crit
  `fAVDCritLuckMult` 1.0 -> 0.5, skill bonus `fAVDSkillLuckBonusMult` 0.5 -> 0.25, blackjack and roulette
  corrected while their menus are open (not built yet: see Casinos below). Table in `coreout.md`.
- **World:** capture (planned), trade-good drop chance from cleared dungeons (proposal), casinos.
- **Perks:** the critical-hit chain (Black Cat 25, Finesse 75, Better Criticals 150, Grim Reaper's Sprint 300,
  Silent Assassin 100 sneak crits). Cut: Mysterious Stranger, Miss Fortune (built).
- ~~**Open:** `fActorLuckSkillMult` and `fWortcraftChanceLuckDenom` still to trace.~~ Traced 2026-12-11 (fnv_decomp):
  both settings exist but nothing in the engine reads them (left over from Oblivion's formulas: GamePlayFormulas and
  Oblivion-style ingredients). Nothing to do.

### Casinos (traced 2026-12-11; not built: needs a decision)
The decision said "blackjack and roulette corrected while their menus are open". Two things the trace changed:
1. **Both menus read Luck once, while the menu is being created** (`BlackJackMenu::Create`, `RouletteMenu::Create`),
   not later. A script's menu-open event may come too late. Whether it does can only be seen in game.
2. **Luck works around 5 there, not from 0.** Blackjack draws extra cards to pick from by Luck minus 5 (above 5 helps
   you, below 5 hurts you); roulette checks Luck minus 5 the same way. So "halved" means half as far from 5:
   Luck 10 plays as 8 (7.5 rounded up), Luck 1 as 3, Luck 5 stays 5. Plain halving (10 -> 5) would make every
   character unlucky at the tables.
Ways to do it:
- a. **Menu-open event** (as decided): lower Luck by (Luck - 5) / 2 when the menu opens, restore it when it closes
  (and on load, in case the game quit mid-game). Smallest; one game test shows whether it's in time.
- b. **Table activation:** do the same when the player activates one of the casino tables (6 blackjack, 6 roulette
  tables in FalloutNV.esm, plus the stools and dealer markers), restore on menu close. Sure to be in time; more
  pieces to list and keep up with.
- c. **Inside the casinos:** apply it while the player is in a casino cell. Simple, but crits and skills inside the
  casino are halved twice (the Tops shootout, for one).
Proposal: a, with b as the fallback if the game test shows it comes too late.
**Parked (user, 2026-12-11):** on the tech debt list (`tech-debt.md`, CoreOut); "we will cross that bridge when we get there".

## 0. Character creation (user, 2026-11-30)
- **Grim preset only (user, 2026-12-09): every S.P.E.C.I.A.L. starts at 3** instead of 5; Core keeps 5: "this is not a cake walk". Vanilla: 5 each + 5 points = 40.
  **The 5 free points stay** (user): 3 x 7 + 5 = **26** (vanilla 40). First build (2026-12-09) lowered every stat by
  2 *after* the menu with a message box: in game that spoiled the build you had just picked (weapons you then
  couldn't use). **Rebuilt the same day (user: "see it take effect, no message"):** the start prompt comes before
  the menu (at Doc Mitchell's as you wake up; on TTW's start before the "You're SPECIAL!" book), `Special3.gek`
  lowers the stats right after it, and CoreOut.esp gives the menus a budget of 26 on Grim (the Vit-o-Matic, the
  book, TTW's Vault 101 exit re-spec). No message. A save past the menu (quick start, preset changed later) is left
  alone. Not changed: Old World Blues' re-spec (it resets every stat to 5 with 40).
- **The start prompt asks once** (2026-12-09): its own script showed the box on every activation, so Doc Mitchell's
  door asked again after CoreOut's early question and ignored the answer. CoreOut.esp makes it show only while
  unanswered. (User's fallback idea if it couldn't be removed: a "last chance" box at the door with Grim / Core /
  plain Hardcore / normal game. Not needed now; a "plain game, CoreOut off" choice is an idea for later.)
- **4 tag skills, Tag! perk cut** (perk-rework.md; user, 2026-12-09: "a here's-a-bone moment"). Built: Doc
  Mitchell's tag menu, TTW's Vault 101 exit and Old World Blues' re-spec ask for 4 (CoreOut.esp); `Tags4.gek` gives
  any other path (the G.O.A.T., quick starts, older saves) the missing picks once. The engine counts at most 4 tags.
- Knock-on effects to check: Intelligence 3 can't read books or perk books (gate is 4 or lower); starting skills
  drop (2 + 2 x 3 = 8 instead of 12); Strength requirements bite harder; carry weight (150 + 10 x Strength) and health
  (Endurance) drop.

## 8. General (no single stat)  — status: partly built
- Challenge XP x5 / x3.7 (built), perk every 3 levels + cap 100 (built), 25 XP per skill check, cuts (built).
- Enemy-type challenge perks kept as they are (Lord Death, Animal Control, ...; DNAvenger raised).
- Economy: trade goods with locked prices, perk books 25-50k, perk-point books 75k, cleared dungeons.
- Bounties + Moonlighting (`bounties.md`), Professions (`professions.md`), Traits (still to list).
- **Professions stay apart from the stats** (user): earned by work; bonuses to skills only, never S.P.E.C.I.A.L.
