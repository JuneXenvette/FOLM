# CoreOut Quick Start (plan, user 2026-11-28)

Our own quick start, to replace "TTW Quick Start" (Nexus mod). Not built yet.

**Wanted (user, 2026-11-30):** TTW Quick Start is switched off now, so every Capital Wasteland start plays Vault 101
in full. The user doesn't want that every time: build this skip together with the Starts package (Daddy's Boy/Girl
ranks), since both hook the same Vault 101 moments.

## Why

TTW Quick Start replaces TTW's start script (`TTWStartSCPT`): on the first frame it sets "start in the Capital
Wasteland" and drops the player at the end of Vault 101. So:
- TTW's own **Capital / Mojave choice never shows** (found 2026-11-28 on a new game).
- The **10th birthday and the G.O.A.T. are skipped**, the two Vault moments the perk plan uses for Daddy's
  Boy/Girl (`perk-rework.md`).

## What ours does

1. **TTW's choice first, always:** Capital Wasteland or Mojave Wasteland (TTW's `TTWStartMessage`, untouched).
2. **Then, for the Capital Wasteland, a second choice:** play Vault 101 from birth, or **skip to the vault
   exit** (character edit, then the door), like TTW Quick Start does today.
3. **Skipping still counts:** what the skipped scenes would give is given at the exit: the three
   Daddy's Boy/Girl ranks (birthday, G.O.A.T., leaving the vault), the Pip-Boy, the BB gun, the G.O.A.T. tag
   skills (picked from the exit menu). Nothing earned in the vault is lost by skipping.
4. **The Mojave start** stays TTW's (Doc Mitchell's).
5. **CoreOut's Core/Grim prompt** comes where it does now (the vault door / Doc Mitchell's), so Hardcore and the
   preset are set the same way on every start.
6. **Starting kit** (user, 2026-11-28): a classic Fallout weapon (a pistol from Classic Fallout Weapons
   Remastered, when installed; else the 10mm pistol) with some ammo, a few stimpaks, a RadAway and a few basics.
   TTW Quick Start's kit (16 stimpaks, 300 caps, baton, vault suits...) is too generous for Grim; amounts follow
   the preset (Core a bit more, Grim less), the kind of items stays the same.

## How (to check when building)

- Part of CoreOut, not a separate mod. CoreOut.esp already overrides one start message; the skip needs the same
  kind of override of `TTWStartSCPT` (or a quest stage hook), plus a script to fast-forward CG01-CG04 the way
  TTW Quick Start does (complete and stop CG01-CG03, move the player to the exit marker).
- Read TTW Quick Start's records first (it changes CG01-CG04, TTWStart, CGTutorial, Vault101ExitScript, one
  Vault101a cell) and redo the same steps ourselves; don't ship its files.
- Saves made with TTW Quick Start: switching to ours is for new games only. FOLM already warns when a mod a save
  uses is removed.

## Until then

The user's current GrimOut playthrough (2026-11-28) is a Capital Wasteland quick start, so TTW Quick Start stays
on in Personal.
