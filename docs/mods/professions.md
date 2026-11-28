# Professions (design, 2026-11-27)

A mod about **what your courier does for a living**, and how the Mojave (and the Capital Wasteland, with TTW) reacts
to it. Core mod: any setup, Nexus. Adult professions live in the separate GrimOut add-on (LoversLab, FOLM-personal).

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

## What can build on what

1. **Script-only first:** profession choice, renown counters, faction reactions, Mercenary jobs on vanilla camps.
2. **Plugin next:** contract givers, the Swipers' hideout, new NPCs and dialogue.
3. **Endgame loyalty** last, once the main-quest hooks are mapped.
4. With the matching decompilation (`fnv_decomp`, CC0) the engine's own job, faction and reputation code can be read
   directly, instead of guessed at.

Related: GrimOut (Life Path perks, capture system), Home Sweet Home, the harsh economy.
