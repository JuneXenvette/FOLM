# Faction stores: Major Knight (NCR, Triumph of the Bear) and Dale Barton (Legion, Wrath of the Bull)

Decided 2026-12-11, built 2026-12-13 (not yet tested in game). The NCR store is described below; **the Legion store
is its exact twin for the Legion** (user): everything Legion (armor, NPC gear, Lonesome Road, cut content such as the
DamWar Legion and Centurion outfits; quest items out), same rules, list in `legion-store.tsv`.

NCR max-reputation reward (perk-rework.md). Major Knight is at the Mojave Outpost (FalloutNV.esm NPC 13D6A4, ref
140DA7). Triumph of the Bear is TTW Perks Expanded's perk, so the rewards are CoreOut scripts keyed on having it
(like Wrath of the Bull, `Ranks.gek`).

## Decisions (user, 2026-12-11)
- **He sells everything NCR:** all NCR armor and clothing, the gear NCR soldiers carry (leveled lists, generic
  pieces included), Lonesome Road's NCR gear and **cut content** (the unused DamWar trooper/ranger outfits, the dead
  trooper armor copies). **Quest items stay out** (Boone's Beret and the like).
- **The item list is `bear-store.tsv`** (114 lines: 15 uniques, the rest armor/clothing and weapons). Generated from
  the TTW masters: NCR/Ranger/riot-gear/DamWar names, plus everything on the leveled lists of NCR NPCs whose editor
  id names a soldier (trooper, ranger, MP, sergeant, ...). Edit it by hand; the builder will read it.
- **Everything is 75% off** with the perk, standard stock and uniques alike.
- **Total restock of everything once a week.** One of each item (uniques included) per restock; stack sizes for
  explosives to set at build time.
- **Free repairs:** Major Knight repairs the player's gear at no charge, up to 100% (his Repair 100, like Dale
  Barton's).
- **No haggling with these two** (user): the haggle box doesn't appear for Major Knight or Dale Barton. They give
  the huge discount, free repairs and the best gear instead.
- **"Grey" uniques are sold by the Legion's store too** (All-American, This Machine, Thump-Thump, Survivalist's
  Rifle, Elite Riot Gear + helmet, Courier Duster): Wrath of the Bull's side gets a matching Legion store (its list
  to draw up the same way; the cut DamWar Legion/Centurion outfits go there).

## Left out, say if wanted
- Quest-tied: Boone's Beret, the 1st Recon Beret, Boone's two 1st Recon armors, the Ranger Battle Armor + helmet (a
  quest's unique).
- Quest-tied items stay out of both stores.

## Extra uniques in both stores (user, 2026-12-11)
Not NCR or Legion, but both stores sell them too: Lucky, La Longue Carabine, Paciencia, Medicine Stick, Big Boomer,
Old Glory, the Mysterious Stranger's gear (.44 Magnum, outfit, hat), the DamWar Enclave and Khan outfits.

## Speech 100 route (user, 2026-12-13)
Without the faction perk: a **[SPEECH 100]** line with Major Knight or Dale Barton opens his store **at full price**
(no discount; Dale's repairs too, at his own skill). Below 100 he turns you down, and you can ask again later. The
perk later upgrades the same store to 75% off with free repairs. A passed check is a skill check like the others
(25 XP, counts toward the speech-check perks).

## How it's built (2026-12-13; not yet tested in game)
- **Lists:** `tools/make_store_lists.py` writes `bear-store.tsv` (NCR, 121 items) and `legion-store.tsv` (Legion,
  101 items) from the TTW masters. Rerun it when the rules change; `make_coreout.py` turns each list into a stock
  script (`BearStock.gek`, `BullStock.gek`): one of each item, 10 of each grenade/mine, DLC items skipped when that
  DLC isn't loaded. Ammo: the standard kind for every gun on the list (100 cheap rounds, 50 mid-price, 10 heavy such as missiles), user 2026-12-13.
- **Stock boxes:** CoreOut.esp has its own interior cell (`COStoreCell`) with two persistent boxes
  (`COBearStockRef`, `COBullStockRef`). Major Knight has no merchant container; Dale Barton has his own (his everyday
  trade, on his placed reference): the store swaps his for the stock box only for the store's trade, and
  `StoreClose.gek` gives his own back when it closes. CoreOut.esp turns on Dale's Repair service (his skill stays his
  own until Wrath of the Bull).
- **Access:** globals `COBearOK` / `COBullOK`: 0 none, 1 Speech 100 (full price), 2 the faction perk (`Ranks.gek`:
  TTW Perks Expanded's Triumph of the Bear 02578F / Wrath of the Bull 02578D; also sets his Repair to 100).
- **Lines** (in vMojave / VFreeformTheFort): `COStoreSpeech` (pass/fail per NPC, shown until access),
  `COStoreTrade` "Let me see the full stock." (shown with access), `CODaleRepair` (Dale's repair line, with access).
- **Store.gek** (dialog-topic event on `COStoreInfos`): sets access 1 on a pass, restocks the box if 7 days have
  passed (empties it first), makes it his merchant container, and opens the trade with `ShowBarterMenu 75` or `0`.
  `Haggle.gek` skips both vendors.
- **Free repairs:** the repair menu always charges at least a cap, so `RepairOpen.gek` / `RepairClose.gek`
  (menu 1058) give back what the repairs took, from the vendor's caps, when the perk is owned.
