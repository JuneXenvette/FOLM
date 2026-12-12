# Faction stores: Major Knight (NCR, Triumph of the Bear) and Dale Barton (Legion, Wrath of the Bull)

Decided 2026-12-11; not built. The NCR store is described below; **the Legion store is its exact twin for the
Legion** (user): everything Legion (armor, NPC gear, Lonesome Road, cut content such as the DamWar Legion and
Centurion outfits; quest items out), same rules. Its list (`legion-store.tsv`) is still to generate the same way.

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

## How it will be built (plan)
- A CoreOut.esp container (Major Knight's extra stock) holding the list; a script swaps it in as his merchant
  container (or adds the items to his) while the player has the perk, and refills it every 7 days.
- 75% off: the trade with him reopens with `ShowBarterMenu 75` (the haggle code's route); `Haggle.gek` skips
  these two vendors.
- Free repairs: while his repair menu is open, the repair price setting goes to 0, then back.
