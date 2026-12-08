# Professions (design, 2026-11-27)

A mod about **what your courier does for a living**, and how the Mojave (and the Capital Wasteland, with TTW) reacts
to it. Core mod: any setup, Nexus. Adult professions live in the separate GrimOut add-on (LoversLab, FOLM-personal).


## Status

- **2026-12-07: merged into CoreOut 1.1-test** (user: CoreOut, Home Sweet Home and Professions become one mod). `tools/make_coreout.py` builds it in: same handlers and aux maps (saves carry over), its pages join CoreOut's menu. This builder stays as the source of those parts; its own zip is no longer released.

## The rule everything follows

- **You start neutral, and stay neutral for most of the game.** Factions hire whoever gets the job done. A Legion
  contract and an NCR contract in the same week is normal; that's the Mojave.
- **Karma doesn't lock you out; behaviour does.** A faction drops you when you're *too good* or *too evil for them*
  (the Fiends won't keep a saint, the Followers won't keep a butcher), or when you **act against them** (kill their
  people, sabotage their jobs, side with their enemies in their face).
- **The endgame is where you pick sides.** Near the main quest's end, factions demand loyalty: take a final contract,
  and the other side remembers. Before that, you're a free agent.
- **Job-based renown** per profession, separate from karma: earned by finishing jobs, it decides pay, special
  contracts and how the world sees you. High renown has costs as well as perks.

## How it works (no new engine work needed)

| Piece | How | Tool |
|---|---|---|
| Profession choice | Pick at a job board / guild, or earned by doing the work | script + MCM |
| Jobs | Small "radiant" system: a pool of target locations and NPCs, a map marker, payout when done (camp cleared, item delivered, target dead) | scripts; new NPCs need a plugin |
| Renown | Per-profession counter, thresholds change pay, offers and reactions | scripts (aux vars, saved) |
| Faction standing | Vanilla reputation + faction relations (`AddReputation`, `SetAlly/SetEnemy`) | scripts |
| Kicked out | Rules per faction: karma window + "acted against us" flags | scripts |
| Endgame loyalty | Final contract per faction, hooked to main-quest stages | plugin + scripts |
| New factions, hideouts, dialogue | Faction records, interiors, NPCs, dialogue | plugin (GECK-style; FOLM's esp tools or GECK) |

**Script only** = no plugin, like GrimOut/Home Sweet Home. **Plugin** = new records (factions, NPCs, cells, dialogue).

## Professions

| Profession | Jobs | Who hires | Renown effects | Needs |
|---|---|---|---|---|
| **Mercenary** | clear camps, escort caravans, hits, defend outposts | everyone: NCR, Legion, Kings, Omertas, caravans, towns | high: a *wildcard*, both sides hire you, neither trusts you; rivals target you | scripts (vanilla camps/NPCs); contract givers = plugin |
| **Scavenger** | salvage runs (parts, chems, tech), clear and loot ruins, sell finds | Gun Runners, Crimson Caravan, Mick & Ralph, Rivet City, Boomers | better prices, rare-item tips, vault keys | scripts |
| **Trader / Courier** | deliveries, caravan runs, price arbitrage between towns | Mojave Express, Crimson Caravan, Cass's outfit, Rivet City, Canterbury Commons | discounts, caravan escorts, shop stock | scripts; ties into the harsh economy |
| **Doctor** | treat camps, deliver medicine, cure addiction, field surgery | Followers, NCR medics, Freeside, Megaton, Rivet City | protected status in towns; raiders still hunt you for supplies | scripts + a few perks |
| **Thief** | burglary, pickpocket contracts, fencing, heists | **Mojave Swipers** (new), Omertas, the Kings | fence prices, safehouses; Swipers rob each other outside the hideout | plugin (faction, hideout) |
| **Bounty Hunter** | wanted targets, dead or alive | NCR, Regulators / Talon Company (TTW add-on), Legion frumentarii | target lists, gear; outlaws hunt you back | plugin for new targets; TTW add-on |
| **Gambler / Hustler** | card games, casino scams, debt collection | the Strip casinos, Chairmen, Omertas, Gomorrah | comps, credit lines, casino bans if you win too much | scripts |
| **Mechanic / Tinkerer** | repair jobs, robot fixes, weapon mods | Gun Runners, Van Graffs, Boomers, Rivet City, Brotherhood | custom work orders, better repair prices | scripts |

## GrimOut add-on professions (adult, LoversLab)

| Profession | Jobs | Who hires | Notes |
|---|---|---|---|
| **Whore** | clients, private parties, information gathering | Gomorrah, the Atomic Wrangler, Freeside, Soliciting's clients | uses Sexout Soliciting; ties into Life Path perks |
| **Slaver** | captures and sales | Legion, Powder Gangers, Fiends, Paradise Falls (TTW) | uses Subjugation; NCR and towns hunt you |
| **Enslaved (forced)** | not chosen: the capture system's jobs, forced quests | your captor | Vulpes collar, Powder Ganger camp |

## Existing factions and how they fit

| Faction | Hires for | Kicks you out when |
|---|---|---|
| **NCR** | Mercenary, Bounty Hunter, Doctor, Scavenger | Very Evil, or you kill troopers / take Legion contracts openly near the end |
| **Caesar's Legion** | Mercenary, Slaver, Bounty Hunter | Very Good, or you kill legionaries / free slaves |
| **Mr. House / the Strip** | Gambler, Courier, Mercenary | you cheat the casinos or attack Securitrons |
| **Brotherhood of Steel (NV, Lyons, Outcasts)** | Scavenger (tech), Mechanic, Mercenary | you sell tech to others or kill their members |
| **Followers of the Apocalypse** | Doctor, Courier | Evil, or you hurt the people they treat |
| **Great Khans** | Mercenary, chem running | you side with the NCR against them |
| **Boomers** | Scavenger, Mechanic | you attack Nellis |
| **Kings / Omertas / Chairmen / White Glove** | Thief, Gambler, Mercenary | you cross them, or break their rules |
| **Crimson Caravan / Gun Runners / Van Graffs** | Trader, Scavenger, Mechanic | you rob caravans, or undercut them too hard |
| **Powder Gangers** | Mercenary, Slaver (and the betrayal storyline) | Very Good, or you side with the NCR prison guards |
| **Fiends** | chem runs, Slaver | Good, or you kill Fiends (then Kidnapped by Fiends knows your name) |
| **Jacobstown / Nightkin** | Doctor, Mercenary (protection) | you hunt super mutants |
| **TTW: Regulators / Talon Company** | Bounty Hunter | Regulators drop Evil, Talon drops Good |
| **TTW: Paradise Falls** | Slaver | you free slaves |
| **TTW: Rivet City, Megaton, Tenpenny, Underworld** | Trader, Doctor, Scavenger, Mercenary | you prey on their people |

## New factions (plugin work)

- **Mojave Swipers:** the thieves' guild. "No honor among thieves": the hideout is neutral ground (combat is switched
  off for everyone inside), outside it's open season.
- **A mercenary company:** contracts board, rank by renown, rivals from other companies.
- **A doctors' network:** clinics across the Mojave, a "doctor's protection" pact that raiders don't always respect.
- **A slavers' ring** (GrimOut): links Legion, Powder Gangers, Fiends and Paradise Falls into one trade.

## Status

- **0.1 "Standing" (built 2026-11-28, not installed or tested):** `tools/make_professions.py`.
  - Karma limits per faction: NCR, Brotherhood, Goodsprings, Primm and Novac drop you at Very Evil, the Followers
    at Evil, the Legion, Powder Gangers and Great Khans at Very Good. Freeside, the Strip, White Glove and the
    Boomers don't care.
  - A faction cools on you once (20 infamy plus a message) after your karma stays past its limit for the grace
    period (3 game days).
  - Standing: Monster, Hardened, Drifter, Decent or Hero, plus Wildcard / Outcast, with a message when it changes.
  - MCM pages: Standing, Factions (fame / infamy / limit for all 13 reputations), Settings.
- **0.2 (built and installed 2026-11-28):** job-based renown from the game's misc stats (your whole history), ranks
  and rank-up messages, and "Known as" with your standing. The first check on a save is quiet.
- **0.3 (built and installed 2026-11-28):** the first perks a script can do (tracked skill bonuses): Haggler, Hired
  Gun, Light Fingers, Tinker, Trusted Face, Lone Wolf. There's a "No perks" switch.
- **Next:** Mercenary contracts on vanilla camps, then plugin perks. **Master Merchant** ships with the economy
  pass: it's the perk Stewie Tweaks' buy/sell check lets through (`sPerkEditorID`), and that check is switched on
  with the vendor types.

**Rule (user, 2026-11-29): professions sit apart from S.P.E.C.I.A.L.** They are earned by work (jobs, renown),
not by stats. Their stat-like bonuses go to **skills only, never to S.P.E.C.I.A.L.** To fix: Gambler's Lucky Streak
(Luck +1 in casinos) becomes a skill bonus or a casino effect. Stacking with the stat sections: a profession's skill
bonus adds on top of the skill; the stat ties (special-sections.md) still decide how well that skill works.

**Unlocking (user idea, 2026-11-29):** a profession's first rank opens by doing its work, counted like a
challenge (e.g. 5 merc quests unlock Mercenary). Uses the challenge machinery (perk-stages.md A5). Triggers per
profession to decide.
**Jack of All Trades (user, 2026-11-29):** a perk that unlocks the first rank of every profession. How it's earned
is to decide.
  **Decided (user):** a **level-up perk**, part way through the game, needing **S.P.E.C.I.A.L. requirements across
  the board** (numbers to set; first idea: every stat at 5 or more, mid-game level).

## Perks (draft, 2026-11-28)

Earned, not picked: each one switches on when your renown in that line of work reaches its rank (Life Path's
"earned by doing"), and every perk carries a cost as well as a benefit. Two ways to build them:
- **Script boons** (no plugin): skill bonuses applied and removed by script as ranks change (tracked, so they
  never stack). Ready in 0.3.
- **Plugin perks:** real PERK records with entry points (buy price, healing, pickpocket, damage), for effects
  scripts can't do. Built with FOLM's esp tools; GECK-checked before release.

| Line of work | Rank | Perk | Benefit | Cost / catch |
|---|---|---|---|---|
| Trader | Known | **Haggler** | Barter +5 | — |
| Trader | Respected | **Regular** | 10% off buying from vendors you've traded with often | caravans expect you to keep coming back |
| Trader | Renowned | **Master Merchant** | every vendor buys and sells everything with you (Stewie's buy/sell perk hook) | raiders know a trader carries caps: more ambushes on the road |
| Mercenary | Known | **Hired Gun** | Guns / Melee +5 | towns are wary: guards keep an eye on you |
| Mercenary | Respected | **Contract Work** | +10% damage against people | your karma moves half as much: killers for hire are hard to read |
| Mercenary | Renowned | **Wildcard** | NCR and Legion both still hire you past their karma limits | neither side fully trusts you: no top ranks with either |
| Scavenger | Known | **Rat's Nose** | more ammo and caps in containers | — |
| Scavenger | Respected | **Salvager** | break junk weapons down into parts and ammo at a workbench | junk dealers pay you less (they know you strip things) |
| Scavenger | Renowned | **Ruin Runner** | less damage from traps and falls in ruins | — |
| Doctor | Known | **Field Medic** | stimpaks and doctor's bags heal 25% more | — |
| Doctor | Respected | **Bedside Manner** | Speech +10 with the wounded and the sick (Followers, clinics) | raiders hunt doctors for their supplies |
| Doctor | Renowned | **Pact of the Healer** | most towns won't turn hostile while you're unarmed | you lose it for a week if you kill someone you treated |
| Thief | Known | **Light Fingers** | Sneak +5, pickpocket chance up | — |
| Thief | Respected | **Fence** | sell stolen goods to any vendor | caught stealing: double the bounty |
| Thief | Renowned | **Ghost** | locked doors and terminals feel easier (Lockpick / Science +10 for the attempt) | guards recognise you in towns where you've been caught |
| Gambler | Known | **Lucky Streak** | Luck +1 in casinos | — |
| Gambler | Respected | **Comped** | free room and food on the Strip | win too much and they still throw you out |
| Gambler | Renowned | **House Odds** | the casinos' winnings limit is higher before they ban you | the Omertas and Chairmen watch you |
| Mechanic | Known | **Tinker** | Repair +5 | — |
| Mechanic | Respected | **Jury-Rigger** | repairs with fewer parts, items repaired keep more condition | — |
| Mechanic | Renowned | **Gunsmith** | gun vendors pay full price for your repaired and modded weapons | — |

Standing perks, from karma and reputation (one at a time):
- **Hero:** *Trusted Face*: Speech +10 with good factions; evil factions target you first.
- **Monster:** *Dread*: weaker enemies may flee; good towns shut their doors (no trading in Goodsprings / Primm /
  Novac).
- **Wildcard standing:** *Two Masters*: more pay for contracts from both sides; endgame loyalty costs more.
- **Outcast:** *Lone Wolf*: Survival +10, more XP alone; companions' affinity drops faster.

## Professions use the reworked perks (user, 2026-11-29)

Professions don't carry their own copies of perks: their ranks hand out perks from the perk rework
(`perk-rework.md`). One set of perks, two ways to earn them (level-up / challenge, or doing the work).
- **Names:** Thief -> **Swiper** (fits the Mojave Swipers); Mechanic / Jury-Rigger -> **Handy Man / Handy Woman**.
- **Scavenger:** Rat's Nose dropped (it was Scrounger + Fortune Finder). Fortune Finder (3-rank caps challenge) and
  Scrounger stay challenges.
- **New lines of work** (user): Tech, Energy, Courier (with the light-armor perks), Paladin (power armor), and on
  the GrimOut side, sex work. Draft mapping below.

| Profession | Perks its ranks can give (draft) |
|---|---|
| Mercenary | Weapon Handling, Intimidation, Hit the Deck, Grunt (NCR) / the Legion perk |
| Scavenger | Scrounger, Pack Rat, Lead Belly / survival perks |
| Trader | the Scoundrel -> Master Trader chain, Barter Town |
| Swiper | the Thief chain, Silent Running, Mister Sandman, Infiltrator |
| Handy Man / Woman | Jury Rigging, Equipment Artisan, Hand Loader |
| Doctor | Chemist, Living Anatomy, Medicine perks |
| Bounty Hunter | Moonlighting |
| Gambler | Luck perks |
| **Tech** (new) | Computer Whiz, l337 H@cK3r, Certified Tech, Robotics Expert |
| **Energy** (new) | Laser Commander, Plasma Spaz, Supercharged -> Meltdown, Vigilant Recycler, High Voltage, Stay Frosty |
| **Courier** (new) | Travel Light, Light Touch, Long Haul, Strong Back |
| **Paladin** (new) | power armor perks: Power Armor Training and new ones (none in the current list: to design) |
| **Sex work** (GrimOut) | Insatiable, Working Girl, Passed Around Party, Horndog |

### Fallout names (user, 2026-11-29)

| Line of work | Name | Notes |
|---|---|---|
| Mercenary | **Merc** | what the wasteland calls them |
| Scavenger | **Scav** | same |
| Trader | **Caravaneer** | |
| Thief | **Thieves' Circle** (user, 2026-11-29), top rank **Loxley's Heir** (Fallout 1: Loxley's Thieves' Circle in the Hub, rob the rich and give to the poor). Members may be called **Loxers** (user idea). In the **Underworld** (Capital Wasteland) you meet a Loxer, a thief who **sells the Infiltrator perk book**. | |
| Mechanic | **Handy Man / Handy Woman** | |
| Doctor | **Sawbones** (draft) | |
| Bounty Hunter | **Bounty Hunter** with good karma, **Contract Killer** with evil karma (the name follows your karma, like Regulators vs Talon) | |
| Gambler | **High Roller** (draft) | |
| Tech | **RobCo Certified** | |
| Energy | **Wattz Specialist** | |
| Courier | **Courier** | no "Courier Six" rank: everyone already knows you're Six |
| Paladin | **Brotherhood ranks that follow your Brotherhood reputation** (Initiate, Knight, Paladin, ...). Lose their trust and you end up an **Outcast**: in the Mojave chapter if you're careless, and in the Capital Wasteland after Broken Steel the Brotherhood can throw you out if they come to hate you (which makes the Capital start matter more). | |
| Sex work (GrimOut) | **Porn Star** / **Gigolo** (draft) | Fallout 2's titles |
| Slaver (GrimOut) | **Slaver** (draft) | |

### Ranks and their bonuses (draft, 2026-11-29)

Three ranks per line of work, "nobody, somebody, top of the class". Each rank adds a small bonus on top of the
perks the work unlocks (table above); the top rank adds one signature trait, most with a catch. Earlier
"Known / Respected / Renowned" perk drafts are folded in here.

| Line of work | Rank 1 | Rank 2 | Rank 3 (signature) |
|---|---|---|---|
| Merc | **Hired Gun**: Guns or Melee +5 | **Sellsword**: +5% damage against people | **Wildcard** (user): fights and contracts pay more, and **very good discounts at the Gun Runners and the Van Graffs** |
| Scav | **Scrapper**: Repair +5 | **Picker**: junk sells for 10% more | (user) **salvage robots for more scrap metal and scrap electronics** (name to pick; replaces Ruin Runner) |
| Caravaneer | **Drover**: Barter +5 | **Trail Boss**: travel with caravans | **Merchant Prince** (user: liked): any vendor buys anything; raiders know you carry caps |
| Thieves' Circle | **Loxer** | | **Loxley's Heir** | 
| Handy Man / Woman | **Tinker**: Repair +5 | **Fixer**: repairs keep more condition | (user) **another extended-condition bonus**: weapons and armor degrade much slower (they wear fast now). No Gunsmith. |
| **Doctor** (user: not Sawbones) | **Medic**: Medicine +5 | **Field Surgeon**: Doctor's Bag fixes limbs even under Medicine 50 | (user) **Doctor's Bags restore limbs completely and stimpaks heal faster** |
| Bounty Hunter / Contract Killer | **Tracker**: Survival +5 | **Man Hunter**: taken targets show on the map | **Legend**: +25% bounty pay. Hunters sent after you: **carefully limited** (see the hunter rule below) |
| High Roller | **Lucky Streak**: Luck +1 in casinos | **Comped**: free room and food on the Strip | (user) **never banned from casinos, free stuff, VIP access**: places a quest normally makes you sneak into become open, a second way through quests like the White Glove Society's |
| RobCo Certified | **Operator**: Science +5 | **Override**: one free retry on a locked-out terminal a day | (user) **the terminal-lockout perk (Computer Whiz) comes from here**; Very Easy and Easy terminals open instantly; Average, Hard and Very Hard become easier |
| Wattz Specialist | **Technician**: Energy Weapons +5 | **Recycler**: more drained cells back | **Overcharge**: +10% energy damage, **no extra wear** (user: these are meant to be good perks) |
| Courier | **Runner**: +5% speed in light armor | **Express Rider**: +15 carry weight | (user) **Dead Drop: one stash reachable only through the Mojave Express dropboxes** (below) |
| Paladin | follows Brotherhood rank: **Initiate** (Power Armor Training) | **Knight**: power armor costs less AP and speed | (user) **Paladin: every power armor you wear degrades slower and gets bonus DT**; lose Brotherhood trust and you're an Outcast |
| Porn Star / Gigolo (GrimOut) | **Amateur**: +1 Charisma in scenes | **Regular**: clients pay 25% more | (user) **+150% pay**, but **more likely to be enslaved when captured** |
| Slaver (GrimOut) | Catcher | Handler | Slave Master: a lot of work, designed later with Subjugation |

**Thieves' Circle, to rethink** (user): "Fence" and stolen goods would mean a lot of scripts for stolen-item
tracking. Keep it lore-friendly and in Loxley's direction (rob the rich, help the poor) instead. To redo.

**Hunter rule** (user): be careful with NPCs hunting the player. Too many and it's chaos (the user's Xbox save: NCR
and Legion hit squads arrived at once mid-fight with a radscorpion and super mutants). Usually one hunting group at a time; **two at once can happen but is staged to be rare** (user),
never on top of another fight, with a long cooldown.

### Courier: Dead Drop, the dropbox stash (idea, user 2026-11-29)

The Courier's top rank: **one stash only the player can use, reached through the Mojave Express dropboxes**.
- **Which boxes:** the vanilla game has **5 Mojave Express dropboxes** (the Mojave Express office in Primm,
  Goodsprings, Novac, Freeside and the Strip). The 22 blue "Mail Dropbox" boxes in the Mojave and the 69 in the
  Capital Wasteland are a different container (junk loot).
- **Decided (user, 2026-11-29):** the Mojave side is the 5 Mojave Express dropboxes; the **Capital Wasteland
  side is its ordinary mailboxes** (https://fallout.fandom.com/wiki/Mailbox_(Fallout_3); about 133 placed:
  MailboxDestroyedDC 130, MailboxCleanDC 2, MailboxNeighborlyLetter 1, in Fallout3.esm). **One stash, shared
  between both wastelands.** Opening a Capital mailbox with the perk asks "Search the mailbox / Open your stash".
- **Better (user, same night):** instead of the Capital's ordinary mailboxes, **place Mojave Express dropboxes in
  the Capital Wasteland, one in every city and town the player can enter** (the Express followed TTW's train east).
  Draft list: Megaton, Rivet City, Underworld, Tenpenny Tower, Canterbury Commons, Arefu, Big Town, the Citadel,
  Girdershade, Republic of Dave, Point Lookout's Ferry dock, **Paradise Falls and Little Lamplight too** (user: a player can have more than one profession).
  One small placement per town (a box by the entrance), like the perk-book placements. Same look on both sides.
- **Precedent:** the game already has 5 "Mojave Express Dropboxes" that ship items between each other.
- **How:** no box is moved or edited. A script catches activating a dropbox base form (JIP activation event)
  and, with the perk, asks "Search the dropbox / Open your stash". The stash is one hidden container (CoreOut.esp
  places it in a dummy cell); its contents travel with the save. Without the perk, dropboxes stay ordinary loot.
- Rank: Courier rank 2 or 3 (with or instead of "Mojave Express"). Name idea: **Dead Drop**.

## What can build on what



1. **Script-only first:** profession choice, renown counters, faction reactions, Mercenary jobs on vanilla camps.
2. **Plugin next:** contract givers, the Swipers' hideout, new NPCs and dialogue.
3. **Endgame loyalty** last, once the main-quest hooks are mapped.
4. With the matching decompilation (`fnv_decomp`, CC0) the engine's own job, faction and reputation code can be read
   directly, instead of guessed at.

Related: GrimOut (Life Path perks, capture system), Home Sweet Home, the harsh economy.
