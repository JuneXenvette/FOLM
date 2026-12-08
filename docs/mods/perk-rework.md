# Perk rework (draft, 2026-11-28)

The full list, every perk with its level, ranks and text, is in `~/FOLM-personal/perk-inventory-2026-11-28.md`
(generated from Personal's deployed plugins).

## Where it stands

**268 perks (329 ranks) and 58 traits** to pick from, plus **28 perks that 38 challenges give** (Lord Death, Tough Guy,
Barter Town...). By category: `~/FOLM-personal/perks-by-category-2026-11-28.md`.

| Source | Perks | Traits |
|---|---|---|
| New Vegas | 90 | 10 |
| TTW Perks Expanded | 62 | 40 |
| TTW Additional Perks | 28 | — |
| Fallout 3 + its DLC (Broken Steel, Point Lookout, Zeta) | 28 | — |
| New Vegas DLC (Lonesome Road, Dead Money, Honest Hearts, Old World Blues, Gun Runners') | 31 | 6 |
| B42 Bash | 11 | — |
| Sexout plugins | 15 | — |
| Others (Fatigue, Quick Throw, RCSS) | 3 | 1 |

With CoreOut's rules (one perk every three levels, level cap 100: 33 level-up picks in a whole game; decided
2026-11-28, see below), you'll only ever take a small slice of 329 ranks. A long list is mostly noise: too many small perks that do 5%, too many that
do the same thing twice (TTW brings Fallout 3's and New Vegas's versions of the same idea).

## How it would work

- **A list, not hand edits.** One file says, perk by perk: keep, cut, or merge into another. A builder makes a
  "CoreOut Perks" plugin from it.
  - **Cut** perks get their playable flag off: they leave the level-up screen, but anyone who already has one
    keeps it (no save breakage).
  - **Merge**: one perk takes over the other's effects and ranks (e.g. the four "+10% damage against men/women"
    perks become one).
  - Our own Professions perks join the same list.
- **Cuts are rule-based first, then by hand.** Rules that would do most of the work:
  1. Duplicates and near-duplicates across Fallout 3 and New Vegas: one survives, the best version.
  2. Perks that fight CoreOut. Candidates: Swift Learner (XP), Here and Now (a free level), Fortune Finder and
     Scrounger (the economy pass), Explorer (fast travel is off anyway), Grim Reaper's Sprint, Bloody Mess
     (cosmetic). Each one is your call.
  3. Small per-enemy damage perks (Entomologist, Hunter, Mister Sandman style) folded into fewer, ranked perks.
  4. Keep what defines a build: weapon-type perks, Toughness, Better Criticals, the reading perks that tie into
     CoreOut (Comprehension, Retention), the survival and Hardcore perks.
- **Nothing is wasted.** Perks cut from your picks can still be NPC perks (`npc-perks.md`).

## Perks from challenges and from leveling (user plan, 2026-11-28)

Some perks come from leveling up as today. Others are **earned through challenges**: you do the thing, the perk
opens up. Example: a woman wins 25 speech checks against men and gets Black Widow.

The engine already has everything (fnv_decomp, and the NVSE functions in this install):
- **Challenges are real Pip-Boy challenges** (CHAL records, the "Scripted" type). You see each one and its
  progress in the Pip-Boy (12/25). CoreOut's scripts count the progress with `IncrementScriptedChallenge`.
- **Hidden until they apply:** a challenge can start locked (`ChallengeLocked`) and be opened with `UnlockChallenge`.
  So a female character only ever sees Black Widow's and Cherchez La Femme's challenges; a male character sees Lady
  Killer's and Confirmed Bachelor's.
- **The perk checks the challenge:** a perk's requirements can include `GetChallengeCompleted`. So it either shows up
  on the level-up screen once the challenge is done, or a script grants it right away when it completes.
- **Speech checks against men:** the game counts every won speech check (the "Speech Successes" stat). While a
  conversation is open, CoreOut watches that count. When it goes up, it checks who you're talking to (their sex,
  faction or race), then counts it toward the right challenge. The same pattern works for other "do X to Y"
  challenges: kills of a kind, crippled limbs, lockpicks, hacks, chems used, distance walked.

Examples to fill in together (the user has ideas):
| Perk | Challenge |
|---|---|
| Black Widow | woman: win 25 speech checks against men |
| Lady Killer | man: win 25 speech checks against women |
| Confirmed Bachelor / Cherchez La Femme | the same, same sex |

**Decided (user, 2026-11-28):**
- A completed challenge **grants the perk outright**: the script adds it the moment the challenge completes, with a
  message.
- **One perk point every three levels**, and the **level cap is 100**: 33 level-up perks over a whole game. Built
  into CoreOut 1.0-test (Perks.gek sets the cap on every load; TTW's GMST said 60) and the Stewie Tweaks INI
  (`iPerksPerLevel = 1`).
- **Intense Training: 5 ranks instead of 10** (half the S.P.E.C.I.A.L. points from it).
- **Challenges can give ranks one at a time.** Example (numbers not final): Thief rank 1 for picking 15 pockets,
  rank 2 for stealing 100 items, rank 3 for robbing a store at night without being seen, worth a set value in caps
  (5,000 caps, user). The perk's rank count stays; each rank has its own challenge. To check when we build it:
  how a script sees an unseen theft (stolen items that never raised a crime) and adds up their value.

- **Gun Nut** becomes a challenge perk (one challenge per rank).
- **Daddy's Boy / Daddy's Girl: three perk books, all in Goodsprings**, one rank each (the book gives the Boy or
  Girl version by the player's sex). Rank 1: in the schoolhouse safe. Rank 2: a reward from Ringo or from Joe Cobb,
  whichever side you take in the Powder Ganger fight. Rank 3: **on leaving Goodsprings** (user, 2026-11-29; was Trudy's radio, a side quest many skip). Only the book can be missed, and the safe stays there to recover it.
  **Vault 101 start (TTW's Fallout 3 start)**: the ranks come from growing up in the vault instead, as a thank-you for
  playing that start: rank 1 at the 10th birthday party, rank 2 when you take the G.O.A.T., rank 3 when you step out
  of the vault. What happens with the Goodsprings books on that start (when the player gets there later): to decide
  when we build it.

**Perk-by-perk decisions (user, 2026-11-28, first batch of ten):**
| Perk | Decision |
|---|---|
| Karmic Payback | Reworked: good karma gives +4 Damage Threshold against evil NPCs; evil karma gives +10 damage against good NPCs. (The old heal-on-hit / faster everything was too strong.) |
| Pyrotechnics | Becomes Pyromaniac's rank 2 (see Energy weapons, big guns & fire). |
| Karmic Rebalance | Cut. |
| Master Trader | Gets a **haggle**: a Barter skill check with the vendor (see below). Exact discount to set. |
| Companion's Insight: Clover | Keep as is (earned by travelling with Clover). |
| Supercharged | Becomes a **challenge** perk, with an **Energy Weapons skill requirement** too. Before adding challenges, check the whole list so no two perks share the same challenge (merge them instead). |
| Wrath Of The Bull | Legion max-reputation reward, to match the NCR one (user, 2026-11-29): the trader at the Fort's entrance (Dale Barton, before the steps) **repairs to 100%** (his Repair set to 100). Replaces the earlier +10% melee speed / deflection idea. |
| Gunslinger, Chemist | Not discussed yet (plan: keep). |
| Bounty Hunter | Becomes **Moonlighting** (user, 2026-11-29): with Lawbringer and Contract Killer, one perk that makes NPCs drop fingers (evil) and ears (good); turn in for caps + karma + 25 XP each. Bounty givers at Cottonwood Cove and Camp Golf, named targets with their own finger/ear as proof. Earned by completing **25 bounties**. Plan: `bounties.md`. |

**Challenge perks with 4+ ranks or steps give +1 skill point every level-up once maxed (user, 2026-12-07):** "to help
grind out the challenges and make it even more worth it to get out and do other things in the game". The +1 comes
once, when the last rank is done ("once you max it out you get +1 skill point"), not per rank. Chains count too
(user): finishing the last step gives it. Today: Tough Guy (5 ranks), Camel of the Wastes (10), Free Radical (5),
Scoundrel -> Master Trader (4 steps: on Master Trader), the crit chain (5 steps: on Silent Assassin); any later one
with 4+ ranks or steps too. Built as a record, no script: one perk entry on the LAST rank (or the chain's last perk),
entry point **Adjust Gained Skill Points** (10), Add Value 1. That's the entry point the level-up menu runs when it
counts your points (fnv_decomp levelupmenu.cpp: GetLevelUpSkillPoints, then the perks' entry point 10; Educated works
the same way).

**Perk-pick challenge chain (user, 2026-12-05):** picking a perk at level-up counts toward a challenge in three
steps: **11, 22 and 33 picks** (33 is every level-up pick to level 100). Each step gives **two perk-point books**
(each read = one extra perk pick), so **six extra perks** in a whole game. Name and book look: to decide. In
perk-table.tsv as "Seasoned (perk-pick chain)" (working name).

**Every skill check gives 25 XP** (user, 2026-11-28): flat, for every passed skill check. Easy for locks and
terminals (CoreOut already hooks both menus); dialogue checks need a way to see a passed check (to research: the
dialogue's skill-check conditions, or a response event).

**Haggle (user, 2026-11-28/29): a dialogue skill check with four results.** Every vendor gets a new dialogue
line ("Can you do better on the price?", [Barter]). The roll's result sets that vendor's prices for the day,
starting from today's prices (0%):

| Result | Price change |
|---|---|
| Critical success | 5% discount |
| Success | 3% discount |
| Fail | 5% markup (was 10%; user, 2026-11-29) |
| Critical fail | 10% markup (was 20%; user, 2026-11-29) |

The odds scale with Barter (first formula, user's targets at 100; s = Barter/100):
critical success 33.3%*s; success 15% + 18.3%*s; critical fail 40% - 23.3%*s; fail = the rest.

| Barter | Crit success | Success | Fail | Crit fail | Average price change |
|---|---|---|---|---|---|
| 0 | 0% | 15% | 45% | 40% | +5.8% |
| 50 | 16.7% | 24.2% | 30.8% | 28.3% | +2.8% |
| 100 | 33.3% | 33.3% | 16.7% | 16.7% | -0.2% |

With the softer markups (2026-11-29) a haggle breaks even at Barter 100, and Scoundrel's ranks push it into profit; the grind pays off. Earlier note: with the old numbers a haggle cost money on average even at Barter 100 (the markups are bigger than the
discounts). Haggling is mainly the road to **Master Trader**, earned by grinding haggles (a challenge perk now):
a flat **10% discount at every vendor**, whatever the haggle does, plus **10% more with your favourite faction**
(the one you have the best reputation with). A passed haggle gives the flat 25 XP like any skill check.
**Once a day per vendor** (user): the haggle line disappears for that vendor after one try, whatever the result,
until the next day, so a stray click can't stack markups.
**Scoundrel is the road to Master Trader** (user, 2026-11-29). Each of its 3 ranks: **+5 Barter** and **+5% on
the haggle roll** (5 points moved from the bad results to the good ones). Then a 4th challenge appears (shown as
4/4) whose reward is Master Trader. All four steps are haggle challenges (confirmed): 10, 25, 50, then 100
haggles (first numbers). Players see a handy 3-rank perk and then find out it leads somewhere.
(TTW's Scoundrel gave 10% off at every vendor per rank, up to 30% at level 4: too strong; replaced.)
How: one dialogue topic in CoreOut.esp for any vendor; the result script rolls and stores the vendor's price
change for the day; the trade screen applies it (CoreOut already hooks menus).

**Second batch (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Puppies! | Pointless: companions are always essential, so Dogmeat can't die (cut unless it gets a new job). |
| Black Cat | Becomes **1 of 5 critical-hit challenges**: 25 critical hits. The other four steps: to decide. |
| Certified Tech | **Perk book**: a RobCo location, or a Capital Wasteland merchant. Also: make the Capital Wasteland merchants essential, like companions. |
| Triumph Of The Bear | NCR max-reputation reward, redone: **free repairs at the Mojave Outpost** and **access to Major Knight's full store** (all NCR gear, NPC gear and weapons too). |
| Forced Entry | Keep as a level-up perk. |
| Quantum Chemist | **Perk book where every Capital Wasteland player sees it**: the room you wake up in at the start of Broken Steel (cell DLC03CitadelStart, the Citadel, after two weeks in a coma). |
| Almost Perfect | Cut. **No Weakness** (raises every stat below 5 to 5) cut too. |
| Tribal Wisdom | Challenge: **hunt one of every kind of creature**, shown as a checklist like quest objectives. |
| Gun Fu | Keep as is. |
| Jury Rigging | Challenge, tied to the game's own repair challenge "Fixin' Things" (repair items yourself: 30 times in NV, 50 in TTW). |

**Critical-hit chain (draft, 2026-11-29; numbers to tune):** five challenges in a row, each unlocking the next.
| Step | Challenge | Reward |
|---|---|---|
| 1/5 | 25 critical hits | Black Cat (enemies suffer bad luck as you lose health) |
| 2/5 | 75 critical hits | Finesse (crit chance as if +5 Luck) |
| 3/5 | 150 critical hits | Better Criticals (+50% crit damage) |
| 4/5 | 300 critical hits | Grim Reaper's Sprint (AP back after a V.A.T.S. kill) (draft: replaces Mysterious Stranger) |
| 5/5 | 100 sneak-attack criticals | Silent Assassin (+100% sneak crit damage) |
Ninja (melee) and The Professional (pistols) stay level-up perks: they're about one weapon style.
Mysterious Stranger and Miss Fortune: **cut** (user, 2026-11-29).

**Challenges: 5x XP, almost all of them** (user, 2026-11-29; first written as only the seven crit challenges).
Challenges become a **second source of XP** next to CoreOut's slowed kill/quest XP. Example: the weapon crit
challenges go from 50 / 75 XP to 250 / 375 XP. How: most challenges pay through a few shared reward scripts
(ChallengeLowXPSCRIPT 50, ChallengeMediumXPSCRIPT 75, and others), so raising those raises them all at once;
challenges with their own script (like Lethal Weapons, which also unlocks two more) get edited one by one.
**The big ones stay as they are** (user: don't launch the player into the air for one kill). Today's payouts
across the load order: 25 XP (13 challenges), 50 (58), 51/64 (2), 75 (55), 100 (64), 125 (1), 150 (3), 200 (6),
250 (9), 500 (32), 1000 (7); 47 give a perk or nothing instead of XP. **x5 for everything up to 250 XP** (212 challenges): 25 -> 125, 50 -> 250, 75 -> 375, 100 -> 500,
125 -> 625, 150 -> 750, 200 -> 1,000, 250 -> 1,250. **x3.7 for the 500 and 1,000 XP ones** (39: DLC endings and
the Gun Runners' Arsenal "kill X with weapon Y" ones): 500 -> 1,850, 1,000 -> 3,700 (user, 2026-11-29).
Reckless Pacifist I-V (Fatigue Overhaul knockouts) is in the 500 group: x3.7 makes it 9,250 XP over the chain
(confirmed by the user).

**Challenge perks (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Barter Town | Redone: **+5% on the haggle roll** and **vendors carry 10% more caps**. (Was 10% off per rank.) |
| Friendly Help | Cut with Mysterious Stranger and Miss Fortune. |
| Nuke it From Orbit, Beautiful Beatdown, Melee Hacker, I Dismember You, Auto Axpert, Reckless Pacifist | Keep as they are. |
| Camel of the Wastes | **10 ranks, the last at 1,000 drinks**; each rank **+2% hydration** from drinks. The Vault 13 canteen counts as drinking. |
| Tough Guy | **5 ranks**: ranks 1-4 limbs about 1.5% tougher each; **rank 5: crippled limbs come back to 1 point outside combat** (saves a stimpak). |
| Day Tripper | Chems last longer, **and addiction comes easier** too. |
| Fast Times | Cut. |
| Free Radical | **5 ranks, +5% RadAway effect each, 25% at rank 5.** |
| Enemy-type perks (Lord Death, Animal Control, Abominable, Machine Head, Mutant Massacrer, Bug Stomper, Ghoul Grinder, Xenophobe) | Keep as they are (values below). |
| DNAvenger | **+20% / +40% / +60%** against cazadores (another +10% per rank: "everyone hates these"). |

Today's values (weapon damage multiplier per rank, from the plugins): Animal Control, Abominable, Machine Head,
Mutant Massacrer, Bug Stomper, Ghoul Grinder: +3% / +6% / +10% against their kind. Lord Death: +1% / +2% / +4%
against everything. DNAvenger: +10% / +20% / +30% against cazadores. Xenophobe: +20% against aliens (1 rank).

## Traits (user, 2026-11-29)

| Trait | Decision |
|---|---|
| Logan's Loophole | Remade as **Logan's Run** (user loved it, below). |
| Experienced Learner, Juggernaut, Regenerator, Armadillo, Road Runner | Cut. |
| Thou Shalt Not Kill | Rework for the level-100 cap (confirmed: +15% DR, +1% per 10 levels instead of per 2, so +25% at 100). |
| Stopping Power | +10% gun and energy damage (was 50%); weapons still break twice as fast. |
| Bunker Buster | Ignore 5 DT, your own DT -5 (was 25 / 25). |
| Anger Point | +5% damage for every 30% of health missing (was 25% per 25%). Its DR penalty to match (confirmed: -5% DR per 30%). |
| Explosives Operative | Immune to explosive damage, **and can't use explosives: Explosives skill set to 0 and can't be raised**. The description must say so. |
| Dead Eye | +40% V.A.T.S. accuracy (was 50%), +85% AP cost (was 50%). |
| Rocketeer, Skirmisher, Explosive Fists, Acrobat, Deflection, One Hit Wonder, Slow Start | Cut. |
| Tech Merlin, Incapacitater, Relentless, Toxiphile | Keep as they are. |
| Duelist | Rework (confirmed: +10% melee/unarmed attack speed and +15% DR while blocking; bad: -25% crit damage with them, and -10% gun/energy accuracy). |
| Dragoon Training | No longer a trait: a **perk book in the Dragoon chest** where the armor is (RCSS's Mysterious Nook, container 3NVrcssContainer01f). |
| Drunkard | Keep the flask; new bad side: **you may black out drunk and wake up somewhere random** (locations: to discuss). Replaces "twice as likely to get addicted". |
| Grenadier, Focused Nerves, Four Leaf Clover, Opportunist, Pessimist | Cut. |
| Gun Guru | Keep as is (guns +25% damage and crit chance, energy weapons -25%). |
| Already marked cut | Robobuddy, Naturalist, Terminator, Sonar, Escape Artist, Moody, Slippery Bastard, Sixth Sense, FEV Reject, Vampirism, What Rads?. |
| New (GrimOut) | Submissive, Dominant, Frigid (`~/FOLM-personal/grimout/adult-perks.md`). |

**Survival, food & radiation (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Cannibal | **Eating corpses is open to everyone** (no perk needed to do it). The perk gives the bonuses, **makes it known** (people react: karma / reputation), and **you no longer get sick from it** (Simple Diseases). **Cannibal chain by corpses eaten: Cannibal at 50, Ghastly Scavenger at 75, Man Eater at 100, Dine and Dash at 150.** |
| Ghastly Scavenger | Cannibal chain: 75 corpses. |
| Man Eater (2) | Cannibal chain: 100 corpses. Dine and Dash comes last, at 150. |
| Old World Gourmet | Challenge: 100 snack foods and drinks. Reworked: **+15% addiction resistance, never get sick from food or drink, +25% healing from food and drink** (scotch/vodka/wine healing kept). |
| Rad Resistance | **Quest reward from Moira's Wasteland Survival Guide** (Megaton; fits its radiation chapter). An extra carrot on top of the quest's own perk, because the game is hard. Mojave starts reach it by TTW's train. |
| Rad Tolerance (3), Rad Absorption, Radiosynthesis | **Radiation challenge chain**, counted **over the whole game, not at once**: survive minor -> advanced -> critical rad sickness; 5,000 rads absorbed in total; 10,000 in total. |
| Ghoulification | **"Die" of radiation poisoning**: instead of dying, you turn into a ghoul (once). |
| Nuclear Anomaly | Cut (confirmed). |
| Mile in Their Shoes | Challenge: drink 10 Nightstalker Squeezin's, **or (GrimOut) a scene with a nightstalker**. |
| Them's Good Eatin' | **Trainer: a prospector or a hunter.** |
| Deep Sleep, Irradiated Beauty | Challenges: sleep in 25 different beds; sleep while irradiated 20 times (confirmed). |
| Tunnel Runner | Challenge: **distance sneaked in light armor** (a script adds up the distance while you sneak). |
| Implant GRX (2) | **Bought at the New Vegas Medical Clinic**, like the other implants. |
| Aqua Boy / Aqua Girl | One perk, two names (male/female). Challenge: **total time spent swimming**. |

**Melee & unarmed (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Iron Fist (3) | **Unarmed challenge chain** (defeat enemies unarmed), finished by **75 unarmed kills** at most. Draft ranks: 15 / 35 / 55. |
| Paralyzing Palm | **The chain's final reward, at 75 unarmed kills.** Paralysis down to about 10 s (was 30). |
| Stonewall | +5 DT vs melee/unarmed; instead of "can't be knocked down", **knockdowns become harder** (more Fatigue / less fatigue damage taken: the engine knocks an actor down when its Fatigue runs out, so this also covers Fatigue Overhaul). |
| Hardened Warrior | **+8 DT** (was +25) while using melee/unarmed; the 5% knockback kept. |
| Piercing Strike | Ignore 10 DT (was 15), to match Gun Fu. |
| Purifier | Challenge: kill 100 centaurs / nightstalkers / spore plants and carriers / deathclaws / super mutants / feral ghouls in melee. |
| Super Slam, Designated Bodyguard, Unstoppable Force, Slayer, Ninja | Keep as level-up perks (Swing For The Fences moved to the Legion rewards). |

**Health, armor & defense (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Travel Light | **+5%** move speed in light/no armor (was 10%; other movement perks exist). |
| Life Giver | **Challenge, 5 ranks: +30 HP per 50 stimpaks used** (250 for rank 5). |
| Adamantium Skeleton | **Final reward of the Tough Guy chain** (limbs take 50% damage). |
| Solar Powered | +2 Strength in sunlight and **+1 health regen**, nothing more. (+2 can take a Strength 8 character to 10.) |
| Cyborg | **Challenge: get 3 implants installed** (confirmed). |
| Junk Shield | +1 DT per 50 lbs carried, max +10 (was +5 per 50, max +50). |
| Barbaric Ferocity + Adrenaline Rush | **Merged** into one "crippled" perk at +15% (attack and move speed when crippled; the other crippled bonuses to pick when building). |
| Light Touch, Toughness, Nerd Rage!, Eye For Eye | Keep as level-up perks. |

**Guns (user, 2026-11-29: "all good"):**
| Perk | Decision |
|---|---|
| Run 'n Gun, Gunslinger, Commando, Shotgun Surgeon, Sniper, Center of Mass, Concentrated Fire | Keep as level-up perks. |
| And Stay Back | Challenge: 100 shotgun kills (pairs with Shotgun Surgeon). |
| Cowboy | **Quest reward: "Can You Find It in Your Heart?"** (Ranger Jackson, Mojave Outpost: clear the critters on the road to Ivanpah Lake). +15% damage (was +25%) with revolvers, lever-actions, dynamite, knives, hatchets. |
| Gun Fu, The Professional | Already decided: keep. |

**Bashing, companions, skills & XP (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Basher (4, merged) | Challenge chain by bash hits. |
| Judicious Whipper, Knock-Out Bash, Wild Swings, Brutal Beatdown | Keep. |
| Piercing Bash | Ignore 25% of DT (was 50%). |
| Executor | Cut. |
| Ferocious Loyalty | Keep the effect; **a challenge involving a companion** (confirmed: a companion goes down and gets back up 25 times). |
| Animal Friend (2) | Keep. **GrimOut: rank 2 also lets you start a scene with a friendly animal.** |
| Inspirational | **Halved**: companions get +10 DT, +25% DR, +250 HP while you wear no armor. |
| Loyal Companion | Cut (companion pathing into the DLC areas would be a mess). |
| Beast of Burden | **+35 carry weight per companion** (was 75). |
| Mechanical Healer | Cut. |
| Team Player | **+1 health regen with one companion, +2 with two or more** (a bone for the player). Challenge: **7 game days** travelling with any companion (30 was a whole playthrough). |
| Retention | **Challenge: read 25 magazines.** |
| Comprehension | **Challenge: find 3 perk books** (Perk Point books count too). |
| Educated | **Challenge chain, 5 ranks, counting perk books and Perk Point books read** (our own books; there will be fewer than 100 of them). Extra skill points per level-up by rank: **+2 / +3 / +5 / +6 / +8**, at **5 / 10 / 25 / 40 / 55** books. The game's normal skill books stay as they are. |
| Lessons Learned | **Special perk, unlocked when Luck reaches 10.** +1% XP per level, **not capped** (a big end-game boost, with little left to spend it on). |
| Swift Learner, Knowledge Is Power | Keep as level-up perks. |
| Tag! | **Removed**: every character gets a **4th tag skill at creation** instead. |

**Starting skills (user, 2026-11-29):** low starts, so skills are earned. (User's aim: level-1 skills low, so the player grinds them up; the draft below is confirmed. Side effect: S.P.E.C.I.A.L. counts half as much toward skills for the whole game, so reaching 100 takes more skill points; that fits the grind.)
- **Four tag skills** at creation (was three), each **+10** (was +15).
- **Every skill starts under 20.** A character is near 0 in their weak skills and near 20 in their strong ones;
  **at most four skills (the tags) start above 20.**
- How: the game works each skill out from S.P.E.C.I.A.L.: start 2, + 2 x the governing stat, + half of Luck
  (15 at all-5s, 27 with a 10). Draft: + 1 x the stat instead of 2 (2 + 10 + 5 = 17 at most, 4 at the lowest),
  tags +10 (game setting fAVDTagSkillBonus, in FalloutNV.esm), the 4th tag via SetTagSkills 4 (TTW Quick Start
  already uses SetTagSkills 3). The stat multiplier is an engine game setting (to verify its name and that
  changing it at runtime recalculates skills).

**Perk Point books (idea, user 2026-11-29):** with only one perk point every three levels, rare **Perk Point
books** drop from difficult creatures across the wasteland and from bosses. Using one opens the perk window (one
extra pick). Doable: ShowOff has `ShowPerkMenu` and JIP has `ShowLevelUpMenuEx` (both in this game's NVSE log).

**Stealth, movement & carrying, speech (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Friend of the Night | **Challenge: take Cateye 25 times.** |
| Alertness, Walker Instinct | Keep. |
| Silent Running | **Challenge: sneak attacks.** |
| Broad Daylight | Cut. |
| Pack Rat | **Challenge: pick up 200 junk items / crafting components.** |
| Strong Back + Burden to Bear | **Merged: one 2-rank perk, +25 carry weight per rank.** |
| Long Haul | **Level-up perk, reworked:** over-encumbered you can only walk; with Long Haul you can **jog** (run) but not sprint. (No fast-travel part.) |
| Goat Legs | Cut. |
| Child at Heart, Terrifying Presence | Keep. |
| Impartial Mediation | +15 Speech at neutral karma (was +30). |
| Lone Wanderer | **Halved** (+5 DT, +12% damage, +12% carry weight, -12% AP costs with no companion) and a **challenge: 7 days without a companion** (the opposite of Team Player). |

**Chems, crafting, loot, criticals & V.A.T.S. (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| In Shining Armor | Cut (the perk is bugged). |
| Voracious Reader | **Perk book at a library** (Arlington or the Mojave's). |
| Fortune Finder | **3 ranks, challenge chain: find 2,500 / 5,000 / 10,000 caps** (confirmed again; it stays a challenge). |
| Scrounger | **3 ranks, challenge chain: loot 250 / 500 / 750 containers.** |
| Fight the Power! | **Reputation/quest perk for siding with Yes Man (independent Vegas)**: fits a perk against the NCR, Legion, Enclave and Brotherhood. **Given when you officially commit to Yes Man** (user): draft step, completing "Wild Card: Change in Management" (exact stage to check). |
| Sneering Imperialist | **Reward for siding with Mr. House** (user, 2026-11-29); **given when you officially commit to House** (user): draft step, agreeing to work for him in "The House Always Wins, I" (exact stage to check). (Replaces the earlier kill-50-raiders challenge idea.) |
| V.A.T.S. Mastery | Cut. |
| Not discussed (suggestions stand until said otherwise) | Chemist keep; Chem Junkie challenge (3 addictions at once), +25% per addiction; Junkie +5% damage per addiction; Math Wrath, Action Boy/Girl, Nerves of Steel keep; Atomic! joins the radiation chain; Technogeek cut; Just Lucky I'm Alive challenge (win 25 fights under 25% health). |

**Energy weapons, big guns & fire (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Supercharged | Challenge, **Energy Weapons 75 required**. **Rank 2 = Meltdown** (energy-weapon kills give off a corona that can chain-react), at a higher kill count. |
| Plasma Spaz, Laser Commander, Splash Damage | Keep as level-up perks. |
| High Voltage (with System Shock) | Challenge: kills with electric weapons. |
| Stay Frosty (with Stay Cool) | Challenge: kills with cryo weapons. |
| Size Matters (3) | Challenge chain: heavy-weapon kills, one rank per tier. |
| Pyromaniac (with Fuel to the Fire) | Challenge: kills with fire weapons. **Rank 2 = Pyrotechnics** at more fire kills, its resistance toned to +25%. |

**Explosives, combat tricks, weapons in general, flavor (user, 2026-11-29):**
| Perk | Decision |
|---|---|
| Rapid Reload, Quick Draw, Return to Sender, Goreologist | Cut. |
| Fearmonger, First Impression, Shell Shock, Defeatist, Baneful Resentment | Cut (suggestions not objected to). |
| Equipment Artisan | **Repair challenge**, keeps its full effect (equipment lasts twice as long), since it takes a huge number of repairs. Separate from Jury Rigging's. |
| Intimidation | **Profession perk** (draft: Mercenary). |
| Weapon Handling | **Profession perk: Mercenary**, earned by merc work (certain quests: e.g. Ranger Jackson's ant job at the Mojave Outpost counts as merc work). |
| Grunt | **NCR reward.** |
| Heave, Ho! | **Legion quest reward, like Cowboy** (confirmed). |
| Swing For The Fences | **Legion reward** (user, 2026-11-29): +20% damage with any melee weapon; the Legion's counterpart to the NCR's Grunt. No longer a level-up pick. |
| Little Leaguer | Keep as a level-up perk. |
| Demolition Expert (3) | Challenge chain: explosive kills, one rank per tier. |
| Hit the Deck | **+7 DT** against explosives (was +25). |
| Splash Damage | Cut. |
| Bloody Mess | **Keep as a level-up perk, with a warning in its description** (checked: no quest breaks, but blown-off heads pay less in Three-Card Bounty, robots missing a limb can't be reactivated in Moira's RobCo step, giant mantises drop no leg from a lost limb). |

**Infiltrator** (user, 2026-11-29): its perk book (when a lock breaks, you get one last try to pick it) is
**sold by a Loxer, a thief of the Thieves' Circle, in the Underworld** (Capital Wasteland). Our own NPC, added
like the bosses, no location edits.

**Perk trainers (idea, user 2026-11-29):** some NPCs can teach perks, a fourth way to get them besides level-ups,
challenges and books. Fits the "earn it in the world" idea: e.g. a doctor teaches a medical perk, a hunter a
survival one, for caps, a favour, or a skill requirement. Who teaches what: to decide per perk.

**Traits pay a perk point** (user, 2026-11-29): every two traits you take give 1 extra perk point to spend at
your next level-up. **Up to six traits** (user): two traits = 1 point, four = 2, six = 3, all
given at the next level-up only; after that it's back to one perk point every three levels.
(Six in the trait menu: the game setting iTraitMenuMaxNumTraits, which CoreOut can set like it sets the level cap; to verify
when building.) (The trait menu and the level-up menu are both engine menus; the point is added by script
after the trait choice.)

**Rule: quest items are never blocked by requirements** (user). CoreOut's weapon requirements (Strength / skill)
and any trait lock (Explosives Operative) must skip quest items and anything a quest needs the player to use, or
quests can break. To check when building: the quest-item flag on the item, plus a list for quest-needed weapons
that aren't flagged.

**Logan's Run (confirmed, replaces Logan's Loophole):** in the film, everyone's life ends at 30 and Sandmen hunt the
runners. Good: chems never addict and last twice as long, and +1 to all S.P.E.C.I.A.L. while you're under level 30.
Bad: from level 30 you're a runner: Sandmen (our own hit squad, sent like the bosses) hunt you now and then for
the rest of the game.

Review sheet with a suggestion for every perk: `~/FOLM-personal/perk-review-2026-11-28.md`.

So a perk comes from one of three places: a **level-up pick** (rare, 33 in all), a **challenge** (earned by playing),
or a **perk book** (found).

## Perk books (idea, 2026-11-28)

Rare books that teach one perk when read, outright, like a challenge.
- **Items:** aid items like the skill magazines, so CoreOut's reading code handles them (proven: JIP's use-item
  event). Reading gives the perk and a message; the book is used up.
- **Intelligence matters**, like the rest of CoreOut's reading: 4 or lower can't read any; each book has its own
  minimum (a Guns manual 5, a science text 7 or 8). Too dim: you keep the book, with a message.
- **Where they come from (user, 2026-11-28).** No drastic changes to locations: nothing new is built or placed in
  the world. A book goes into something that's already there:
  - **Special vendors** sell a few each, at a steep price (who sells what is part of the economy pass's vendor
    types).
  - **Existing containers**: a safe or footlocker already at the end of a dungeon gets the book added to its
    contents. Example: Computer Whiz (try a locked-out terminal again) in the safe at the end of a place full of
    terminals. Only the container's inventory changes, so the location stays as it is.
  - **The first books** (user, 2026-11-28): Goodsprings has all three Daddy's Boy/Girl books (see above), so a new
    player learns early that perk books exist. Only Daddy's Boy/Girl go there. Before building: check the
    schoolhouse safe is an existing container, and find where Ringo's, Joe Cobb's and Trudy's rewards are given
    (their quest/dialogue scripts) so the book is added there and nothing else changes.
  - **Bosses** carry them: our own boss NPCs, added by the patrol scripts (`npc-perks.md`). Never mini-bosses,
    and never story characters (the game ends at Hoover Dam).
- **Which perks:** mostly ones taken out of the level-up list, so trimming doesn't delete them; they become
  things to find. Knowledge perks fit best (Hand Loader, Computer Whiz, Infiltrator, Jury Rigging).
- **NPC Perks tie-in:** a boss can carry the book for the perk it fought you with.

## Decisions for you

1. **Target size**: about 100 perks and 25 traits? Or tighter?
2. **Sexout perks**: in this rework, or left to GrimOut?
3. Go through the cut candidates one by one, or let me draft the whole keep/cut/merge list for you to correct?
4. Which perks come from which source: level-up, challenge, or book (after the categories are trimmed).

## Done along the way

**Companions are always essential** (CoreOut 1.0-test, installed): the engine treats teammates as essential only
outside Hardcore (`Actor::GetEssential`, 0x87F3D0). With Hardcore always on, CoreOut flags each companion
essential. The flag stays in the save, so dismissed companions stay essential too.
