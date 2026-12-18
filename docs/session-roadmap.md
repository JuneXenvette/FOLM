# Session roadmap (Claude's work order, written 2026-11-29)

Claude follows this top to bottom. One row = one fresh session. Paste the row's start line to begin.
Weekly reset is Friday; the heavy rows go right after it. Sizes are % of a Pro week (rough guesses).

**Rules for every session**
- Start fresh; read only the docs the row names. Stop when the row's exit test is ready for the user.
- Sonnet for mechanical rows, Opus for research/design rows (column "model").
- Nothing moves on until the user has tested the row in game. Results come back in one message.
- At the end: tick `done` in `docs/mods/perk-table.tsv` and the row here, commit, note anything new in `docs/tech-debt.md`.
- Second Wind's deadline (2026-12-31) wins over perks if a week runs short.

| # | Week | Work | Start line | Model | Size | Exit test (user) | Done |
|---|---|---|---|---|---|---|---|
| 1 | Dec 4 | **Second Wind alpha:** finish and commit the uncommitted alpha work | "Finish the Second Wind alpha from docs/memory-project/second-wind-alpha-plan.md" | Opus | 5-10% | Stress test + one game session | no |
| 2 | Dec 4 | **Perks A0-A2:** builder reads the table, script/plugin split, cuts, challenge XP into 1.0-test | "Do stages A0-A2 from docs/mods/perk-stages.md" | Opus for A0, then Sonnet | 3-6% | Cut perks gone; a 50 XP challenge pays 250 | built (+ Daddy book r1), testing |
| — | | *User tests CoreOut 1.0-test with rows 1-2* | | | 0% | | |
| 2b | Dec 4 on | **S.P.E.C.I.A.L. sections (immediate, user 2026-11-29):** work `docs/mods/special-sections.md` top to bottom, one stat per session: audit, decide, then build its perks/challenges. Strength first | "Do the next section in docs/mods/special-sections.md" | Opus for audits, Sonnet for builds | 5-10% per stat | User reads the audit, then tests each build | no |
| 3 | Dec 11 | **Starts package:** perk books + quest rewards (Daddy's Boy/Girl) **+ our Vault 101 skip** (coreout-quick-start.md) | "Build the Starts package from docs/mods/perk-stages.md" | Opus | 8-15% | The three tests in perk-stages.md (NV, FO3 life path, FO3 quick start) | no |
| 4 | Dec 11 | **Second Wind:** fixes from the alpha test | "Fix what the Second Wind alpha test found: <results>" | Opus | 5-10% | Re-test | no |
| 5 | Dec 18 | **Second Wind release prep:** README, Nexus page text, package | "Prepare the Second Wind soft launch (release-map.md)" | Sonnet | 3-5% | User reads the page | no |
| 6 | Dec 18 | **Perks A3 (Cheat Terminal merged 2026-12-11; challenge button built 2026-12-18; storage box left):** debug MCM page = **FOLM Cheat Terminal merged into CoreOut** (user, 2026-11-30: a debug tool for players; cheating is their choice) **+ a storage box** it can open | "Do stage A3 from docs/mods/perk-stages.md" | Sonnet | 3-5% | Each button works | no |
| 7 | Dec 25 | **Second Wind launch** (by Dec 31) + launch fixes | "Second Wind launch: <status>" | Opus | as needed | Released | no |
| 8 | Dec 25 | **Perks A4:** simple number changes (if budget left) | "Do stage A4 from docs/mods/perk-stages.md" | Sonnet | 3-5% | Spot-check with the debug page | no |
| 9 | Jan 1 | **Perks A5:** challenge machinery + crit chain | "Do stage A5 from docs/mods/perk-stages.md" | Opus | 10-15% | 25 crits grant Black Cat | no |
| 10 | Jan | **Perks A6:** standalone challenge perks, one group per session | "Do stage A6 group <a/b/c>" | Sonnet | 3-5% each | Each group | no |
| 11 | Jan | **Package: Skill checks** (+ speech-check perks) | "Build the Skill checks package" | Opus | 8-12% | 25 XP per lock; Black Widow counts | no |
| 12 | Jan-Feb | **Package: Economy/haggle** (+ Scoundrel, Master Trader, Barter Town) | "Build the Economy package" | Opus | 10-15% | Haggle + chain | no |
| 13 | Feb | **Package: Factions** (Bull, Bear) | "Build the Factions package" | Sonnet | 5-8% | Max rep rewards | no |
| 14 | Feb | **Package: Bounties** (+ Moonlighting), own plan `bounties.md` | "Build the Bounties package, stage 1" | Opus | 15-25% over several | 25 bounties grant Moonlighting | no |
| 15 | later | **Packages: Stealth/Thief, Professions, Traits** | per package | mixed | ? | per package | no |
| 16 | later | **CoreOut release on Nexus** (release-map.md), then GrimOut | — | — | — | — | no |

After the whole project (user): bounty hunter mod patch, look for a contract-killing mod.

## User decisions, 2026-12-11 (evening)
- **Tough Guy rank 5** (crippled limbs back to 1 point outside combat): build it if cheap, else the debt list.
- **Skill checks package: go** (25 XP per passed lock, terminal and dialogue check; Black Widow, Lady Killer,
  Confirmed Bachelor, Cherchez La Femme).
- **Economy/haggle: most of the next session**, haggling included unless it turns out huge (then the debt list).
- **Moonlighting: Mojave first** (our focus): fingers and ears turned in at the Mojave givers (Cottonwood Cove,
  Camp Golf); the Capital Wasteland turn-ins come later.
- **Stealth/Thief, Professions, Traits (Certified Tech, Quantum Chemist, Seasoned, Pyrotechnics -> Pyromaniac):
  must get done**, not dropped.
- **The CoreOut Priority patch is ours only for now** (it needs this exact build and load order); FOLM rebuilding
  it and players without FOLM are not goals.
- **CoreOut release on Nexus, then GrimOut: later down the line.**
- **CoreOut's changes are for CoreOut alone** (with TTW and FO3): before release, a full playthrough on a plain game
  with only CoreOut's requirements (NVSE, Classic Weapons, ...) to prove it runs on a regular setup.
- **Courier CoreOut rebuild: when we can.**
- **More earned perks (user wish):** about 65 perks on the level-up screen and a LOT of earned/discovered ones,
  e.g. kill with revolvers / cowboy weapons -> a cowboy perk. The "keep" perks are candidates for new challenges.
