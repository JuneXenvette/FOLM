# Perk rework: build stages (2026-11-29)

The decisions are in `perk-rework.md`; the per-perk rows are in `perk-table.tsv` (its `done` column tracks progress).
One stage per session, started fresh. Each stage ends with an in-game test before the next one starts.
Sizes are rough: S = a small part of a session, M = most of a session, L = maybe more than one session.

**Rule (user, 2026-11-29): a perk that belongs to an overhaul system ships with that system, not on its own.**
So the perk work splits in two: perk-only stages (A) that touch nothing else, and system packages (B) where
the system and its perks are built and tested together.

## A0 answer (2026-11-29)

**Record edits go in CoreOut.esp** (`tools/make_coreout_esp.py`, `perk_pass`): it already has every base master
(NV, its DLC, FO3 + DLC, TTW), so it can override any of their records. The pass loads all 13 masters, keeps the
winning copy of each record (last master wins), and remaps form ids from DLC files. Load-time scripts stay for
what records can't do. Mod-added perks/challenges (plugins that aren't masters, e.g. Fatigue Overhaul's Reckless
Pacifist) are not covered: they need their own patch or a script.
- A1 built: 6 perks lose the playable flag; Friendly Help and Fast Times (challenge perks) are cut by pointing
  their 3 challenges (NVChallengeFast, NVChallengeMysterious, NVChallengeMissFort) at ChallengeLowXPSCRIPT.
- A2 built: 117 reward scripts patched in the compiled bytecode (RewardXP's int) and in the source text.
  Not covered: challenges in non-master plugins (Reckless Pacifist).

## A. Perk-only stages

| Stage | What | Size | Done when (in game) |
|---|---|---|---|
| A0 | **Groundwork.** Builder reads `perk-table.tsv`. Check which changes a script can make at load (xNVSE/JIP) and which need a generated "CoreOut Perks" plugin. Write the answer here. | S | Builder prints the table back; script/plugin split written down |
| A1 | **Cuts.** The 8 cut perks lose the playable flag. | S | Gone from the level-up screen; an old save keeps one it had |
| A2 | **Challenge XP.** x5 up to 250 XP, x3.7 for 500/1000. Goes into the CoreOut 1.0-test build. | S-M | A 50 XP challenge pays 250 |
| A3 | **Debug MCM page = the Cheat Terminal, merged into CoreOut** (user, 2026-11-30). Give a perk, add XP, complete a challenge, set a stat; plus a **storage box** (a CoreOut.esp container in a hidden cell) the terminal opens from anywhere. **Merged 2026-12-11** (user; reverses the 12-07 "stays separate"): CoreOut ships the Cheat Terminal's files as its own menu entry, "CoreOut Cheat Terminal" (same paths and save keys; Level slider to 100). Still to add: complete a challenge (needs A5), the storage box. | M | Each button works |
| A4 | **Simple number changes.** Intense Training 5 ranks, Free Radical, DNAvenger, Karmic Payback, Tough Guy r1-4, Camel of the Wastes, Day Tripper. | M | Spot-check 3-4 with the debug page |
| A5 | **Challenge machinery + crit chain.** New Pip-Boy challenge, counter script, grant-on-complete; first user is the 5-step crit chain. Every package below reuses it. | L | 25 crits -> Black Cat with a message; step 2 appears |
| A6 | **Standalone challenge perks, in groups.** a) Gun Nut, Jury Rigging, Supercharged; b) Tribal Wisdom checklist; c) Tough Guy r5. | M each | Each group tested before the next |

**A4 progress (2026-12-11):** Intense Training (5 ranks) was already in the A1-A2 pass. **DNAvenger built**: x1.2 /
x1.4 / x1.6 against cazadores and its description says +20% per rank (CoreOut.esp, `DNAVENGER_MULTS`; installed in
the NVF CoreOut; no other plugin there overrides it, so the patches stay as they are). What's left isn't a plain
number change after all:
- **Free Radical and Tough Guy (built 2026-12-11, untested):** 5 ranks each, one per completion of their challenge,
  which now repeats every 10 (10 RadAways / 10 crippled limbs a rank: the old 50 over five ranks). Free Radical:
  RadAway removes 5% more per rank (2.5 rads a rank, rounded: +3/5/8/10/13 at once, or 1/s for 3/5/8/10/13 s on
  Hardcore), written into RadAway itself on the new global `COFreeRadRank`. Tough Guy: limb damage x0.985 / 0.97 /
  0.955 / 0.94 / 0.94 by rank (vanilla was x0.8 at once; rank 5's crippled-limb recovery is A6c). Rank 5 of each: +1
  skill point every level-up. Scripts: `ChalCount.gek` (JohnnyGuitar challenge-complete event) counts completions,
  `Ranks.gek` (every 120 frames) tops the rank up to the count after the reward script ran (Free Radical's TTW script
  adds only rank 1, Tough Guy's adds one each time), stops the repeating at rank 5 and keeps the global in step.
  Old saves that already finished the 1-rank challenge stay at rank 1.
- **Tough Guy rank 5 (A6c, built 2026-12-11, untested):** in `Ranks.gek`: out of combat, any crippled limb (condition
  0) gets 1 point back, enough to work again.
- **Skill checks package (built 2026-12-11, untested):** 25 XP per passed check, once per lock, terminal or
  response per save (on top of the game's own lock/hack XP).
  - Dialogue: CoreOut.esp lists every pass response (a condition "player's skill >= N" on the response: 735 in the
    TTW masters, 336 of them Speech) in `COSkillCheckInfos` / `COSpeechCheckInfos`; `SkillCheck.gek` runs on JIP's
    dialog-topic event filtered to that list. Fallout 3's percent speech challenges aren't counted (Mojave first).
  - Locks and terminals: `CheckOpen.gek` remembers the target when the lockpick (1014) or hacking (1055) menu opens;
    `CheckClose.gek` pays if it's unlocked when the menu closes.
  - Black Widow, Lady Killer, Confirmed Bachelor, Cherchez La Femme leave the level-up screen; each is a challenge of
    25 Speech checks won (by your sex and the speaker's). Only your sex's two challenges are unlocked; `Ranks.gek`
    grants the perk when one completes.
- **Camel of the Wastes (built 2026-12-11, untested):** FalloutNV.esm's `WaterChallengePerk` 167E26 at 10 ranks, one
  per 100 drinks ("Not a Drop" repeats; 1000 in all), +2% hydration a rank (20% at rank 10; vanilla ~15% at once),
  rank 10 +1 skill point every level-up. Its HasPerk-gated effect on each of the 14 drinks becomes rank 1 in place
  (global `COCamelRank`), ranks 2-10 go at the end (`camel_pass`). The Vault 13 canteen isn't counted yet. Each
  completion still pays the challenge's 500 XP (100 x5).
- **Karmic Payback:** comes from TTW Perks Expanded, not from CoreOut's masters, so CoreOut.esp can't override it
  (same limit as Black Cat and Silent Assassin): it waits for the master patch or a CoreOut-own perk.
- **Economy package (built 2026-12-11, untested):**
  - Haggling: when a trade screen opens, once a day per vendor, a box offers "Haggle / Just trade" (either uses up
    the day's try). The roll is perk-rework.md's (crit success -5%, success -3%, fail +5%, crit fail +10%; Scoundrel's
    ranks and Barter Town each move 5 points from crit fail to success). A passed haggle is a skill check (25 XP).
    The day's result is applied by reopening the trade with `ShowBarterMenu <discount>` (markup = negative
    discount): the one price hook both engines honour (`Haggle.gek`, `HagglePick.gek`, `HaggleOpen.gek`).
  - The chain: every haggle counts; Scoundrel I-III at 10 / 25 / 50 haggles in all (one rank each), then Master
    Trader at 100 (challenges `COChalHaggle1-4`, rewards in `Ranks.gek`). Cumulative totals are Claude's reading of
    "10, 25, 50, then 100".
  - Scoundrel: 3 ranks of +5 Barter (abilities `COScoundrel1-3`; TTW's 10/20/30% off gone, its quest-stage entries
    kept), off the level-up screen. Master Trader: 10% off at every vendor (was 25%), +1 skill point every level-up,
    off the level-up screen. Barter Town: 1 rank, better haggle odds (TTW's 10/20/30% off gone).
  - Not built (debt list): Master Trader's extra 10% with your best-reputation faction; Barter Town's 10% more vendor
    caps. Thief moves to the Stealth package. NVForever's trade screen doesn't apply perk "buy price" entries yet
    (Master Trader's 10%): upstream bug list.
- **Factions package (started 2026-12-11):** Wrath of the Bull and Triumph of the Bear are TTW Perks Expanded's
  records (not a CoreOut master), so their rewards are scripts keyed on having the perk. Built: Bull, Dale Barton
  (Fort trader, ref 11FBC4) gets Repair 100 (`Ranks.gek`). Open: Bear's free repairs at the Mojave Outpost and Major
  Knight's (ref 140DA7) full store need the item list and the repair-cost route decided.
- **CoreOut wins over later plugins (built 2026-12-11):** `tools/make_coreout_priority.py` builds "FOLM CoreOut
  Priority.esp" from a load order (installed last in the NVF profile); see docs/tech-debt.md, CoreOut.
- **Day Tripper (built 2026-12-11, untested):** chems still last x1.33, and addiction chance x1.25 (user's numbers).
  The addiction part is CoreOut's own hidden perk `CODayTripperAddiction` (Perks.gek gives it on load; it works
  only while you have Day Tripper), because VK's Extra Icons DLC plugin overrides Day Tripper and loads after
  CoreOut, which would undo an entry added to Day Tripper itself. Day Tripper's description gets the line too (shown
  when no icon mod replaces it).

**A5 built (2026-12-11, untested): the challenge machinery and the critical-hit chain, "Critical Path" I-V.**
- **Counting:** steps 1-4 are the game's own "hit an enemy" challenge type with critical hits only, any body part and
  any weapon (vanilla's weapon crit challenges use the same type), so the engine counts them, in both the original
  game and NVForever. Step 5 (sneak attack criticals) is a scripted challenge: JIP's critical-hit event on the
  player's hits (`SneakCrit.gek`) counts a crit while the player sneaks and the target hasn't detected them.
- **Locks and rewards:** steps 2-5 start locked (out of the Pip-Boy). `CritChain.gek` (every 120 frames) sees a step
  done, grants its perk, unlocks the next and says so; once per save (aux `COCrit1`-`5`). A perk already owned isn't
  given twice. Reusable for every later challenge package: a CHAL record + a reward row.
- **Counts per step** (each from zero once unlocked): 25, 75 more, 150 more, 300 more crits, then 100 sneak crits.
- **Rewards:** 1 **Desperate Measures** (CoreOut's own in place of Black Cat: crit chance x1.5 below half health, x2
  below a quarter), 2 Finesse, 3 Better Criticals, 4 Grim Reaper's Sprint, 5 **Unseen Hand** (CoreOut's own in place
  of Silent Assassin: sneak attack crits x2 damage, and the 4+ steps rule's +1 skill point every level-up). Names and
  text are Claude's proposal, for the user to confirm in test. Finesse, Better Criticals and Grim Reaper's Sprint
  left the level-up screen (saves that have one keep it).
- **XP per step (user, 2026-12-11):** 250 / 375 / 500 / 750 / 500, raw `RewardXP` like the vanilla challenges after
  A2's x5, so CoreOut's quest-XP rate applies to them the same way.
- **Test:** 25 crits -> Desperate Measures with a message, Critical Path II appears in the Pip-Boy.
- A3's "complete a challenge" button: **built 2026-12-18, untested**: Cheat Terminal → Challenges (open / every
  challenge, Click adds: Finish it / +1 / +10; `ModChallenge`, so the game pays the reward). Needs itr-nvse on the
  original game; NVForever has it. Compiles in NVF's fnvtool. Test: `coreout-nvf-test-list.md` row 0.

## B. System packages (system + its perks together)

Each package gets its own plan doc and its own stages; the perk rows are part of its "done".

| Package | System | Perks that ship with it | Plan |
|---|---|---|---|
| Bounties | Bounty quests built on NPCs already in each wasteland (Mojave: Cottonwood Cove, Camp Golf; Capital Wasteland: to pick); named targets, finger/ear drops and turn-ins | Moonlighting (25 bounties; merges Bounty Hunter, Lawbringer, Contract Killer) | `bounties.md` |
| Economy / haggle | Vendor haggle line, daily roll, trade-screen prices, vendor caps; **trade goods** (below) | Scoundrel -> Master Trader chain, Barter Town | `perk-rework.md` (Haggle) |
| Skill checks | 25 XP per passed check: locks, terminals, then dialogue | Black Widow, Lady Killer, Confirmed Bachelor, Cherchez La Femme (speech checks vs sex) | `perk-rework.md` |
| Stealth / theft | Seeing unseen thefts and their value | Thief (3 ranks) | `perk-rework.md` |
| Factions / reputation | Max-reputation rewards | Wrath Of The Bull, Triumph Of The Bear | `perk-rework.md` |
| Starts / Goodsprings | Perk books placed in the world, Vault 101 start ranks | Daddy's Boy/Girl, Certified Tech, Quantum Chemist | `perk-rework.md`, `coreout-quick-start.md` |
| Professions | 14 professions x 3 ranks | Profession perks | `professions.md` |
| Traits | Add traits to the table first | Traits | `perk-rework.md` (Traits) |

### Where packages cross

- **Everything** uses the challenge machinery (A5).
- **Skill checks -> Economy:** a haggle is a Barter dialogue check, so it needs the "saw a passed dialogue check"
  detection from Skill checks (and pays its 25 XP). Build Skill checks first.
- **Skill checks -> speech-check perks:** same detection, plus who you're talking to.
- **Economy <-> Factions:** Master Trader's +10% with your best-reputation faction and Bear's Major Knight store
  both go through the trade-screen price hook.
- **Bounties <-> Factions:** givers at Cottonwood Cove (Legion) and Camp Golf (NCR); turn-ins pay karma.
  Fingers/ears use the same good/evil NPC test as Karmic Payback (A4), so write that test once.
- **Stealth/theft <-> Economy:** Thief rank 3 needs item values in caps; Barter Town changes vendor caps.
- **Starts <-> quests:** Daddy's Boy/Girl rank 2 hooks the Powder Ganger outcome, rank 3 Trudy's radio.
- **Tribal Wisdom (A6) <-> Bounties:** both count kills by kind; one kill counter can serve both.

**Starts goes first (user, 2026-11-29), right after A0-A2:** it needs no challenge machinery, and it proves
two systems every later package uses: **perk books** and **perk rewards from quests**. Its tests:
1. **New Vegas start:** rank 1 from the book in the Goodsprings schoolhouse safe; rank 2 from Ringo or Joe Cobb
   after the Powder Ganger fight; rank 3 on leaving Goodsprings (was Trudy's radio; user, 2026-11-29).
2. **Fallout 3 life path (TTW Vault 101 start):** rank 1 at the 10th birthday, rank 2 at the G.O.A.T., rank 3
   stepping out of the vault.
3. **Fallout 3 quick start:** all 3 ranks given before leaving the vault.
Still to decide while building: what the Goodsprings books do on a Vault 101 start (the player already has all 3
ranks).

Suggested package order after Starts: Skill checks -> Economy -> Factions -> Bounties; Stealth, Professions and
Traits fit anywhere after A5.

**After the whole project (user, 2026-11-29):** a compatibility patch for a bounty hunter mod, and looking for a
contract-killing mod. Third-party mods stay frozen until then.

Order: A0-A2 first (one session), then A3, A5 (packages need the challenge machinery), then packages by
release priority. A4 and A6 can slot in anywhere after A3.

## Prices and trade goods (user, 2026-11-29)

- **Perk books cost 25,000-50,000 caps; perk-point books 75,000.** Deliberately out of reach of plain loot: buying
  one takes trade goods.
- **Trade goods (to add):** items worth caps and nothing else, such as medical supplies, ammo boxes, gun parts.
  **Locked prices (user):** a trade good sells and buys at its set value everywhere. Barter skill, haggle results,
  Master Trader and faction discounts don't touch it, so it works like a steady second currency.
- **Cleared dungeons:** clearing a location (like Skyrim's "Cleared") gives a **35-50% chance** of a trade good
  (user, 2026-11-29; was 10%): a random roll per clear, so it pays often but is never certain. Needs a
  "cleared" check for chosen locations first. Part of the Economy package.

## Starts package, piece 1 built (2026-11-29)

"Daddy's Lessons, Vol. 1" (CoreOut.esp ALCH CODaddyBook1, 25,000 caps) is in the Goodsprings schoolhouse safe
(base container LootSafeGoodspringsSchoolhouse). Reading it gives one rank of Daddy's Girl (women) or Daddy's Boy
(men) (`PerkBook.gek`). Both perks are off the level-up screen now. Only a safe the save hasn't opened yet gets the
book: test on a new game or a save that hasn't been in the schoolhouse. Ranks 2-3 and the Vault 101 start: Friday.

Stopgap (user, 2026-11-30): on a Vault 101 start, finishing CG04 "Escape!" gives all three copies of Vol. 1 at once
(`VaultBooks.gek`, every 300 frames, once per save via aux var CODadV). Replace it with the one-by-one vault ranks
when the Starts package is built.

## Starts package, piece 2: New Vegas start ranks 2 and 3 (2026-12-11, built, untested)

`Goodsprings.gek` (every 300 frames) hands over another copy of Daddy's Lessons, Vol. 1 (each copy teaches the next
rank, so a missed schoolhouse book never locks a rank away):
- **Rank 2:** from Ringo when Ghost Town Gunfight (VMS16, FalloutNV.esm 104EAE) is done, or from Joe Cobb when Run
  Goodsprings Run (VMS16b, 15EC5B) is done. Player aux var `CODad2`.
- **Rank 3:** on leaving Goodsprings: out in the Mojave more than 24,000 units from the Goodsprings map marker
  (0CDF51, at -70992, 2560), which is past Goodsprings Source where Back in the Saddle ends, after Doc Mitchell's
  (VCG01 done). The book is in the pack with a note from Doc Mitchell. Player aux var `CODad3`.
- No book once the perk is at rank 3. A Vault 101 start (CG04 done) gets nothing here: its ranks come from the vault.
- Installed in "CoreOut 1.1-test (NVF)" (NVForever's script check: clean). The Courier folder is behind (the 12-09 and
  12-10 work isn't in it either) and gets everything with the Courier CoreOut rebuild.

**Test (NVForever, new game):** read the schoolhouse book (rank 1); finish either side of the Powder Ganger fight
(book from Ringo or Joe Cobb, rank 2 when read); walk out past Goodsprings Source (book with Doc's note, rank 3).
If both Ringo and Joe Cobb die, there's no rank 2 copy from them: that's on the player (user, 2026-12-11).
**Decided (user, 2026-12-11):** a few copies of Daddy's Lessons also turn up in loot at random, at a small chance
("an easy 5k caps" if you sell one). Books and magazines should be extremely expensive; adjust their prices when
the NVForever CoreOut becomes a code mod (`docs/nvforever/code-mods.md`). Not built.
