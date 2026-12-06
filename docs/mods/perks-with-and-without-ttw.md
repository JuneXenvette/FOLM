# CoreOut's perks with TTW and without it (review, 2026-12-05)

Two builds since commit c5893bd:
- **TTW build:** `make_coreout.py`, `make_coreout_esp.py FalloutNV.esm TaleOfTwoWastelands.esm OUT`. Masters: NV + DLC,
  Fallout 3 + DLC, TTW.
- **New Vegas-only build:** `--nv-only` on both. Masters: FalloutNV.esm and its 5 DLCs. No `TTWPerks.gek`. Installed
  in FOLM's NVForever profile "CoreOut (NVF)".

How this was checked: the perk and challenge records were read from the game files. For TTW that means TTW's
own copies of the masters (`courier/mods/Tale of Two Wastelands/`, overrides in TaleOfTwoWastelands.esm and YUPTTW.esm).
For plain NV it means Steam's own FalloutNV.esm and DLCs. Both builds were rebuilt in a scratch folder.
- **The installed NV-only CoreOut.esp is byte-identical to a rebuild from Steam's vanilla FalloutNV.esm.** TTW's
  installer patches FalloutNV.esm and the DLC esms (different checksums), so this matters. The NV-only plugin copies
  vanilla records, not TTW-patched ones.
- TTW build: 117 challenge reward scripts changed, 8 perks cut, 3 challenges re-pointed (214 records).
  NV-only: 99 scripts, 2 perks cut, 3 challenges re-pointed (188 records). The 6 perks missing from the NV-only cut
  list are the Fallout 3 ones, which don't exist there.

## 1. What CoreOut does to perks today (built)

| Perk | Where it comes from (winning record) | With TTW | Without TTW (NV only) | Notes |
|---|---|---|---|---|
| Mysterious Stranger | FalloutNV.esm 031DBC (TTW doesn't override it) | **Cut** (not playable, kept in old saves) | **Cut**, same | Same record in both. Its challenge "He Moves in Mysterious Ways" pays 250 XP instead of Friendly Help, but it only counts Mysterious Stranger's own appearances, so new characters can't progress it. |
| Miss Fortune | FalloutNV.esm 137800 (not overridden) | **Cut** | **Cut**, same | Same as above for "Miss Fortunate Son (or Daughter)". |
| Friendly Help (VATSHelperChallengePerk) | FalloutNV.esm, challenge perk | **Cut**: both challenges that gave it now run ChallengeLowXPSCRIPT (50 x5 = 250 XP) | **Cut**, same | The challenge records are vanilla in both builds (TTW doesn't touch them). |
| Fast Times (TurboChallengePerk) | FalloutNV.esm, challenge perk | **Cut**: "Fast Times" (Turbo) pays 250 XP | **Cut**, same | The challenge still counts normally in both builds. |
| Puppies! | BrokenSteel.esm, **TTW override wins** (level 22, adds a condition) | **Cut**: TTW's record copied, playable off | Doesn't exist | No Dogmeat in NV anyway. Nothing lost. |
| Almost Perfect | BrokenSteel.esm, **TTW override** (level 50, 7 conditions) | **Cut** | Doesn't exist | NV has no Almost Perfect. Nothing lost. |
| No Weakness | BrokenSteel.esm, **TTW override** (level 44, 7 conditions) | **Cut** | Doesn't exist | Nothing lost. |
| Karmic Rebalance | BrokenSteel.esm, **TTW override** (level 44) | **Cut** | Doesn't exist | Nothing lost. |
| Daddy's Boy / Daddy's Girl | Fallout3.esm 044948 / 069310, **TTW override wins** (TTW adds entry-point values to all 3 ranks) | **Cut from level-up; given by a book.** "Daddy's Lessons, Vol. 1" (CODaddyBook1, 25,000 caps) is in the Goodsprings schoolhouse safe, 1 rank per read. On a Vault 101 start, leaving the vault (CG04) puts 3 copies in your pack (VaultBooks.gek, stopgap). | Doesn't exist. **The safe is not changed** (no book in it), and VaultBooks.gek stops at "no TTW". | **NV-only leftovers:** the CODaddyBook1 record is still in the NV-only CoreOut.esp (placed nowhere), and PerkBook.gek is still registered on it. If someone gets the book (console, another mod), reading it asks Fallout3.esm for the perk, which isn't there: script error, the book is used up, nothing learned. Harmless in normal play. |
| Cyborg | Fallout3.esm 044CAB, **TTW override** (level 14 to **34**) | Not edited. **The needs loop (Needs.gek) runs all needs 5% slower with Cyborg.** | Doesn't exist. Needs.gek checks `IsModLoaded "Fallout3.esm"` first, so there's no error. | Plain NV has no matching perk (Usanagi's implants are items, not this perk). |
| Weapon Handling | FalloutNV.esm 146097; **YUPTTW.esm overrides it** under TTW (entry function changed from 1 to 2, same value 2.0) | Kept. CoreOut's Strength lock (WeapCheck.gek) counts its -2. | Kept, same (vanilla record) | The lock uses `HasPerk` and subtracts 2 itself, so YUP's change doesn't affect CoreOut. |
| Cannibal | FalloutNV.esm 094EBC; TTW and YUPTTW add conditions (Fallout 3 corpses) | Kept. Strange Meat / Ghost People Flesh never make you sick with it (SickFood.gek). | Kept, same | |
| Night Person | FalloutNV.esm 094EBD | Kept. Night sleep isn't faster for you (Needs.gek). | Kept, same | |
| Wild Wasteland | FalloutNV.esm 0ED568 (trait) | Kept. Needed for the easter eggs. | Kept, same | |
| Heavy Hitter / Quick Hands (new) | CoreOut.esp | Level-up picks from level 6, Strength 5, one or the other | Same | The icons come from NV's own Unstoppable Force and Slayer perks, so both builds have them. |
| COUnarmedStrength, COTeamDamage, COHeavyArmorEnd (new, hidden) | CoreOut.esp | Given by Perks.gek on every load | Same | COHeavyArmorEnd's armor list is built from the build's own masters, so the NV-only build only lists NV armors. |
| Perk rate (system) | Perks.gek + TTWPerks.gek | iLevelsPerPerk 3, level cap 100. TTWPerks.gek also sets TTW's global TTWHardcoreLevelsPerPerk 3 (TTW's Hardcore handler would reset the rate otherwise). | iLevelsPerPerk 3, cap 100. No TTW handler, so no reset to worry about. | Vanilla cap with all DLC is 50, TTW's is 60. Both builds use 100. |
| Challenge XP (system) | reward scripts of every challenge | x5 up to 250 XP, x3.7 for 500/1000. TTW's own reward scripts (117). | Vanilla reward scripts (99) | See section 3 for TTW's different challenge counts. |

**Nothing that only makes sense under TTW is in the NV-only build, apart from the unplaced Daddy's Lessons book and
its handler.** Everything else that names Fallout 3 checks that it's there (`IsModLoaded` in Needs.gek and
VaultBooks.gek, `IsFormValid` in the Escape! 10mm exemption) or is left out (TTWPerks.gek, the safe edit, the 6 Fallout 3 cuts).

## 2. Planned perk decisions (perk-table.tsv, perk-rework.md): which ones plain NV can have

The built part is clean. The plans are not: many decided perks don't exist without TTW, or come from add-on mods
that neither build needs. Sources were checked by name against Steam's NV + DLC files and TTW's files;
the add-on sources come from `~/FOLM-personal/perk-inventory-2026-11-28.md`.

| Group | Perks (decision) | With TTW | Plain NV |
|---|---|---|---|
| In vanilla NV (works in both) | Intense Training, Gunslinger, Chemist, Ninja, The Professional, Black Widow, Lady Killer, Confirmed Bachelor, Cherchez La Femme, Jury Rigging, Tribal Wisdom (Honest Hearts), Finesse, Better Criticals, Grim Reaper's Sprint, Tough Guy, Day Tripper, Free Radical, DNAvenger, Beautiful Beatdown, Melee Hacker, Lord Death and the enemy-type perks (Animal Control, Abominable, Machine Head, Mutant Massacrer, Bug Stomper), Certified Tech (Lonesome Road), Rad Resistance | yes | yes |
| Same perk, TTW renames it | Camel of the Wastes = NV's **Camel of the Mojave** (WaterChallengePerk) | "Camel of the Wastes" | "Camel of the Mojave" |
| **Fallout 3 perks: only with TTW** | Gun Nut (challenge per rank), Thief (3-rank challenge), **Scoundrel and Master Trader (the haggle chain's steps and its final reward)**, Quantum Chemist (book), Daddy's Boy/Girl (books), Cyborg (challenge: 3 implants) | yes | **missing** |
| **Challenge perks TTW adds** (in vanilla NV these challenges only pay XP) | Barter Town (You Run Barter Town), Nuke it From Orbit, I Dismember You, Ghoul Grinder, Xenophobe, Auto Axpert (The Pitt), and TTW's Hacker, Taste of Life/Death | yes | **missing** (the challenge pays XP x5 instead) |
| **From add-on mods, in neither base** | TTW Perks Expanded: Black Cat and Silent Assassin (**crit chain steps 1 and 5**), Karmic Payback, Pyrotechnics/Pyromaniac, Gun Fu, Supercharged, Wrath Of The Bull, Triumph Of The Bear. TTW Additional Perks: Companion's Insight: Clover. B42 Bash: Forced Entry. Fatigue Overhaul: Reckless Pacifist | only if those mods are loaded (they aren't CoreOut masters) | missing |
| **Planned at Fallout 3 places** | Rad Resistance (Moira's quest, Megaton), Quantum Chemist (Citadel wake-up room), Certified Tech (option: a Capital Wasteland merchant), Infiltrator (a Loxer in the Underworld), Vault 101 Daddy ranks | yes | needs a Mojave source (Rad Resistance, Certified Tech and Infiltrator exist in NV) |

So the two big planned systems, **the haggle chain (Scoundrel to Master Trader, Barter Town)** and **the crit
chain (Black Cat to Silent Assassin)**, end in perks plain NV doesn't have. The crit chain doesn't even fully work
on TTW alone: it needs TTW Perks Expanded.

## 3. Things plain NV players get by accident

- **Easier challenges, same XP.** TTW raises most challenge targets (enemy-type 50 to 100, Lord Death 200 to 250,
  Murder Mountain 700 to 1,000, Apocalypse 1,000 to 1,500, Day Tripper / Dine and Dash / Hax 25 to 50, Free Radical
  20 to 50, the melee/unarmed damage ones 10,000 to 25,000, Barter Town 10,000 to 20,000). The NV-only build keeps
  vanilla targets, so with CoreOut's x5 XP a plain NV player earns the same challenge XP and perks for about half
  the work. (The perk-table's "Fixin' Things 30 NV / 50 TTW" note is the same effect.)
- **More XP from four challenges.** Barter Town, Nuke it From Orbit, I Dismember You and H4x pay XP in vanilla
  (now x5: 500 / 375 / 250 / 250) where TTW gives a perk instead.
- Nothing else: no Fallout 3 perk leaks into the NV-only build, and none of the NV-only cuts take away
  anything plain NV has, except what was decided for both (Mysterious Stranger, Miss Fortune, Friendly Help,
  Fast Times).

## 4. Doc mismatches noticed

- `perk-rework.md`, "Where it stands": "three perk picks every three levels" is out of date. The decided and built
  rule is one perk every three levels (33 picks to level 100).
- `coreout-nvforever.md` says "Plain New Vegas loses nothing from the Fallout 3 side". True for what's built
  today. Not true for the plans in section 2.

## Questions for the user

1. **Daddy's Lessons in the NV-only build:** leave the unplaced book record and its PerkBook.gek handler in (harmless),
   or take both out of `--nv-only` (small change)?
2. **A first perk book for plain NV?** On TTW, the Goodsprings safe teaches new players early that perk books exist.
   Plain NV has no book there. Put a different, NV perk book in the safe for the NV-only build, or skip it?
3. **Fallout 3 perks the plans need (Scoundrel, Master Trader, Gun Nut, Thief, Cyborg, Quantum Chemist, Barter
   Town...):** should the NV-only build make its own CoreOut versions of the ones a system needs (at least the haggle
   chain's Scoundrel to Master Trader), or does plain NV just go without those rewards?
4. **The crit chain's Black Cat and Silent Assassin** come from TTW Perks Expanded, which isn't a CoreOut master
   even on TTW. Should CoreOut make its own Black Cat / Silent Assassin, require TTW Perks Expanded, or rebuild the
   chain from vanilla perks only?
5. **Rewards placed in the Capital Wasteland** (Rad Resistance from Moira, Quantum Chemist in the Citadel, Infiltrator's
   Loxer, Certified Tech's CW merchant): give each a Mojave source for plain NV, or are they TTW-only extras?
6. **Challenge targets:** keep vanilla targets in the NV-only build (easier, same XP), or have CoreOut raise them to
   TTW's numbers so both builds play the same?

## Decisions (user, 2026-12-05)

- **Our own, original perks.** Where a plan needs a perk that plain NV doesn't have (Fallout 3's Scoundrel, Master
  Trader, Daddy's Boy/Girl; TTW Perks Expanded's Black Cat and Silent Assassin), CoreOut makes its own in
  CoreOut.esp. **They must be original**: own name, own text, own effect, made for CoreOut's systems. Not a copy that
  makes a TTW player think "TTW has this perk too? Weird". This goes for every perk taken from Fallout 3.
  - Scoundrel and Master Trader: added (CoreOut's own, the haggle chain's steps and its final reward).
  - Daddy's Boy/Girl: the Goodsprings book stays in plain NV too; the perk becomes CoreOut's own.
  - Black Cat and Silent Assassin (crit chain steps 1 and 5): CoreOut's own.
  - Under TTW (user, 2026-12-05): **a TTW patcher.** CoreOut's own perks are the base. What worked with TTW (its
    perks, its challenge perks, its tuning) isn't thrown away: a TTW patch carries it over and uses it fairly, with
    credit ("we gotta respect the work"). Which TTW pieces the patch keeps, and how it sits next to CoreOut's own
    versions, gets decided per perk when the patch is built.
- **Challenges first (user, 2026-12-05):** a good chunk of the perks are unlocked by challenges, so the player has
  to explore and do things besides the main story. Level-up picks stay rare (33 to level 100).
- **Daddy's Lessons in the NV-only build: keep** the book record and PerkBook.gek. PerkBook.gek will point at
  CoreOut's own perk instead of Fallout3.esm's.
- **Capital Wasteland rewards get New Vegas sources** (Rad Resistance, Quantum Chemist, Infiltrator, Certified Tech):
  places to pick, see the proposals in the reply of 2026-12-05.
- **TTW's challenge perks** (Barter Town, Nuke it From Orbit, I Dismember You, Ghoul Grinder, Xenophobe): user asked
  how hard; the estimate is below.
- **Same difficulty in both builds.** CoreOut is hard Hardcore, GrimOut's Grim is Brutal; plain NV must not be the
  easy version. Read as: the NV-only build raises the challenge targets to TTW's numbers (section 3).

### Estimate: TTW's challenge perks in plain NV
| Perk | What's there in plain NV | Work |
|---|---|---|
| Barter Town, Nuke it From Orbit, I Dismember You | The vanilla challenge exists and pays XP | Small: one new CoreOut perk each + its reward script gives the perk. Together one session. |
| Ghoul Grinder | No ghoul challenge in vanilla | Medium: a new challenge counting feral ghoul kills + the perk. |
| Xenophobe | No challenge, and almost no aliens in the Mojave (one Wild Wasteland encounter) | Not worth it as is; replace or drop (user to decide). |

## Death screen (user, 2026-12-05): built, not tested in game

When you die: **no slow motion, no death camera, no seeing your body, just a sudden black screen** with
"You have died. Reload your save." Meant as a jump scare. Both builds.

How (`tools/make_coreout.py`, Death.gek + DeathReset.gek):
- Death.gek runs every frame in game mode. The moment the player's health is 0 (or the player is dead), it:
  - applies the vanilla BlackSexISFX (FalloutNV.esm 174410), which isn't animated, so it's full black from its
    first frame and stays until removed;
  - hides the HUD (`SetUIFloat "HUDMainMenu/visible" 0`);
  - shows the prompt with the vanilla `EssentialDeathReload`, the command behind "your companion has died": one
    button that opens the load screen (fnv_decomp: Cmd_EssentialDeathReload_Execute -> PlayerCharacter::ForceReload).
- The engine's own reload after death stays as a fallback, pushed back to 60 s (`fPlayerDeathReloadTime`), in case the
  prompt never shows.
- DeathReset.gek (every load) takes the black and the HUD hiding back off.
- NVForever's fnvtool: all clear (CoreOut (NVF) profile, 93 files). Installed in both FOLM profiles
  (Courier "CoreOut 1.0-test", NVForever "CoreOut 1.0-test (New Vegas only)"); Courier redeploys on Play.

Limits to watch for in the test:
- The check runs once a frame, so one frame of the death can slip through before the black (about 1/60 s).
- The engine's death slow motion still runs underneath. You can't see it, but sounds may play slowed for a moment.
- The button's own label comes from the game (its "load last save" string), not from CoreOut.

**In-game test (both builds):**
1. Save, then die (`player.kill` in the console, or let something kill you). Expected: black at once, no HUD, the
   prompt. No death camera, no body.
2. Press the button. Expected: the load screen. Load the save: the world and HUD look normal.
3. Die again and don't press anything. Expected: after about 60 s the game reloads by itself anyway.
4. Die from a fall and from an explosion (ragdoll deaths). Expected: same as 1.
