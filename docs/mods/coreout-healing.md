# CoreOut healing rework (plan, user 2026-11-28)

Not built. Healing should buy time, not reset a fight.

## The user's rule

**Stimpaks heal slowly.** They **can** restore crippled limbs, but barely: enough to limp away from a fight, not
to keep fighting at full strength.

## Starting numbers (to tune)

| Item | Now (Hardcore) | CoreOut |
|---|---|---|
| Stimpak | heals over a few seconds | heals over ~30 s; total about a third of today's |
| Stimpak on a crippled limb | full repair of every limb | a little limb condition, just above crippled: walking again, still weak |
| Super Stimpak | big heal, then a Max HP drop | slower, Medicine 50 still required on Grim (CoreOut's Meds.gek) |
| Doctor's Bag | fixes every limb | the real limb fix (Grim: Medicine 50, as now) |
| Food / water / sleep | small heals | stays the slow, steady way back |
| Medicine skill | scales stimpak healing | keeps doing that, so a medic heals noticeably better |

## How (to check when building)

- Stimpak and Super Stimpak are ALCH records: their effects (restore health, restore limb condition) have a
  magnitude and a duration. CoreOut.esp can override them, or a script edits the effects at load like Meds.gek
  does today (no plugin record needed then).
- Other mods' healing items (TTW's, Primary Needs', Simple Diseases') get the same treatment only if listed.
- Pairs with the perk rework: perks that boost healing (Chemist, Living Anatomy...) to recheck against it.
