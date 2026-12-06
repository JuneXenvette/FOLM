# Companions help (user idea, 2026-12-05; not built, numbers to decide)

Fits CoreOut's Charisma section ("companion bonuses, later" in coreout.md).

## 1. Companions pass skill checks for you
If a companion who knows the skill is with you, CoreOut's own skill gates let you through. Example from the user:
the Vault 13 package's **Repair 50** rewire, with **Raul** or **ED-E** in the party.

Where it applies first (CoreOut's own gates, which its scripts control):
- The package rewire (Repair 50): `Package.gek`.
- Locks: Hard needs Perception 6, Very Hard 8 (`LockGate.gek`).
- Grim: hard terminals need Intelligence 6 / 8 (`HackGate.gek`).
- Grim: Doctor's Bag and Super Stimpak need Medicine 50 (`Meds.gek`, `MedUse.gek`).
- Later, maybe: vanilla dialogue skill checks. Those are record conditions in thousands of lines, so a much
  bigger job; not planned yet.

To decide: which companion covers which skill (first guess, by lore: Raul Repair, ED-E Repair/Science,
Arcade Science/Medicine, Veronica Repair/Melee, Cass Barter/Guns, Boone Guns, Lily Melee, Rex none), and whether
a companion only lowers the requirement or skips it.

## 2. Companions raise your skills
User's example: **Boone: Guns +25 while he's with you, +50 after his quest** ("I Forgot to Remember to Forget"),
on top of his Spotter perk. The other companions get one of these each, to decide.

How: a script loop like `Team.gek` checks who's in the party (`GetPlayerTeammate`) and applies the bonus with
`ModAV`, tracked in an aux var so it never stacks and comes off when they leave (the same way Professions does
its bonuses). Works in NVForever too (only functions it already has).
