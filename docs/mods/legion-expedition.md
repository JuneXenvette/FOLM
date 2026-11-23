# Legion Expedition (design, 2026-11-22)

Caesar's Legion sends parties east into the Capital Wasteland. Picked by Skipper: three camps.

| Camp | Where (map marker it spawns beside) | Story |
|---|---|---|
| Paradise Falls | Fallout3.esm `00310E` "Paradise Falls" (outside the gate) | Legion slave buyers at the slavers' capital |
| The Pitt | ThePitt.esm `0054DB` "Pitt Train Yard" (outskirts, where the player arrives) | a slave-buying expedition haggling with Ashur's raiders |
| Point Lookout | PointLookout.esm `00C5D7` "Point Lookout Pier" (the landing dock) | a scouting party come to "recruit" the swamp tribes |

FormIDs above are each plugin's own (looked up with `GetFormFromMod`, so load order doesn't matter).

## Who spawns

FalloutNV.esm's own Legion patrol lists, so they look, fight and talk like the Mojave's Legion:
`VarLegionWastelandRecruit` (165 7F9), `VarLegionWastelandVeteran` (165 807),
`VarLegionWastelandDecanusT1` / `T2` (166 593 / 166 594). A camp: one Decanus, two Veterans, three
Recruits. Their base AI is a patrol (needs a linked route, which placed actors lack) then
`DefaultSandboxEditorLocation256`, so they sandbox where they're placed.

## Hostile, and no reputation for killing them

Lore: a party sent that far east is written off. Caesar expects it to die, so nobody in the Legion
counts what happens to it.

In FalloutNV.esm these NPCs are in `VCaesarsLegionFaction` (linked to the `RepNVCaesarsLegion`
reputation, which is what makes killing them give Legion infamy), `ArmorVCaesarsLegionFaction` and
`vCaesarsLegionMilitaryDialogueFaction`. Right after placing each one, the script:

- `RemoveFromAllFactions`: drops all three, so no reputation link and no Legion dialogue;
- `AddToFaction` FalloutNV.esm `0FF697` `GeneralHostileToPlayerFaction` rank 0: the game's own
  "enemy of the player" faction (relation Enemy to `PlayerFaction`, no reputation link);
- `SetAV Aggression 1` (aggressive): they attack the player on sight.

So they're hostile whatever your Legion fame, and their deaths change no reputation. They have no
relation to the Capital Wasteland's factions (slavers, the Pitt's raiders), so they stay neutral to
them, which fits buyers. Their only script (`LegionEarDeathScript`) just adds a Legion ear during an
NCR quest in the Mojave; harmless here.

## What they carry: deactivated slave collars

They're slave buyers, so they carry the collars they mean to use: FalloutNV.esm MISC `022FF0`
`MS13CollarMiscObj` "Slave Collar". It's a misc item, not wearable and with no script or effect, so it
really is a dead collar: loot, sell or keep. It's in TTW's master too. After placing each camp the
script `AddItem`s them: the Decanus 3, each Veteran 2, Recruits none (they're there to carry the
spears). About 7 per camp.

Not used: ARMO `03D1FE` MS13Collar (wearable, has an effect: the live Paradise Falls collar), ARMO
`02F563` SlaveCollar (wearable, no effect; a fallback if a wearable one is wanted), the explosive and
destroyed collars (quest items for other stories).

## How (no GECK, no map edits)

A `gr_` text script (xNVSE + JIP LN, like FOLM's low-memory save) registers a check every few
seconds of play: when the player is in that worldspace and near the marker, and the camp hasn't been
placed (JIP aux variable on the player, saved in the cosave: `player.AuxVarGetFlt "_FOLMLegionPitt"`),
it `PlaceAtMe`s the camp next to the marker, spread out, and sets the flag. Placed actors are saved in
the save like any other; the script never places a camp twice.

A small plugin is still needed only if we want our own leveled list or names ("Legion Slave Buyer");
the first version can use FalloutNV.esm's lists directly and ship as a script alone.

## Built

`tools/make_legion_expedition.py` writes the script (`gr_folm_legion_expedition.txt`). A camp is
placed only while the player has a weapon equipped (in the Pitt you arrive with no gear), outdoors,
in the marker's worldspace and within 4000 units of it.

## To test in game before release

- They don't walk off: their base packages are Mojave patrols; check they stand or sandbox at the
  camp rather than trying to path to the Mojave. If not, give them a sandbox package after placing.
- Spawning out of sight (not on top of the player), on the ground, not inside rocks.
- The flag survives save/load (no second camp).
- They attack on sight even with Legion fame (Idolized), and killing them changes no reputation
  (check the Pip-Boy's Reputation page before and after).
- Wearing Legion armor doesn't make them friendly (the armor faction was removed).
