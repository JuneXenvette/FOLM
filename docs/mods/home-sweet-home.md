# Home Sweet Home (design, 2026-11-24)

Give your character a home in New Vegas or TTW, and a reason to go back to it. A script mod like
the Cheat Terminal: an MCM Extender page plus `.gek` handlers, no plugin, no GECK. Builder:
`tools/make_home_sweet_home.py`, handlers in `tools/home_sweet_home/`.

## Status

- **2026-12-07: merged into CoreOut 1.1-test** (user: CoreOut, Home Sweet Home and Professions become one mod). `tools/make_coreout.py` builds it in: same handlers and aux maps (saves carry over), its pages join CoreOut's menu. This builder stays as the source of those parts; its own zip is no longer released.
- **0.1-test (2026-11-24): built, installed in the Personal profile, not yet run in game.** The
  first run shows whether every handler compiles (`HSH-compile.txt` in the game folder) and whether
  the menu events below fire.
- The name may clash on Nexus: check before the first public upload.

## What 0.1 does

- **Home:** Esc > Mod Config > Home Sweet Home > Home > "Make this place my home", standing inside
  any interior. One home per character. "Forget my home" keeps the record.
- **Homecoming:** a load screen closing in the home cell after being away. One day or more away
  gives a corner note ("Home. 4 days on the road."; 7+ days: "Home, at last.").
- **A night at home:** sleep or wait 4+ hours in the home cell. Restores the seven limb conditions
  and `SleepDeprevation`, counts a night, and the first night at a new home gets its own note.
- **Record page:** days on the road, longest time away, homecomings, nights at home.
- **Hardcore page (off by default):**
  - Road weariness: N days away (slider, 14 default) gives `ModAV CarryWeight -30`; given back on
    coming home, on forgetting home, or when the switch goes off. The amount is kept in `HSHWeary`.
  - Break-ins: coming home after 10+ days, 20% chance (+5% per extra week, at most 60%) that a third
    of the caps and ammo in the home cell's containers is gone (`GetFirstRef 27 0` loop).

## How it fits together

| Hook | Handler | Purpose |
|---|---|---|
| Pause menu opens (1013) | `Open.gek` | weariness check, fill the live lines |
| Load screen closes (1007) | `Arrive.gek` | home or left home; `Homecoming.gek` |
| Sleep/wait opens / closes (1012) | `SleepOpen.gek` / `SleepClose.gek` | hours slept, night at home |
| Game start (`gr_`) | `Diag.gek` | compile all, errors to `HSH-compile.txt` |

- Per character (aux vars on the player, saved): `HSHHome` (cell), `HSHName`, `HSHAt` (1 = at
  home), `HSHLast` (game day you left), `HSHDays`, `HSHLong`, `HSHComings`, `HSHNights`, `HSHFirst`,
  `HSHWeary`. `*HSHSl` is the temporary sleep start.
- Settings (MCM, `HSH` string map, all saves): `wear`, `wdays`, `brk`. Buttons use `HSHB`.
- Requires xNVSE, JIP LN (aux vars, `LNGetName`, `GetFilesInFolder`), ShowOff (`AuxStringMap*`),
  MCM + MCM Extender.

## Open questions for the first test

- Does JIP's menu close event fire for the loading menu (1007), and open/close for sleep/wait
  (1012)? If 1007 doesn't, homecoming needs another trigger (JIP's `OnCellEnter` event).
- Does `RestoreAV SleepDeprevation` lower tiredness (as the Cheat Terminal's Heal assumes)?
- Removing the mod while road weariness is on leaves the -30 carry weight; the README says to go
  home or switch it off first.

## Later

- Notes under the door on coming home (a neighbour's warning, a raider threat, a caravan passing).
- Upkeep: pay to keep the place safe, instead of break-ins being pure chance.
- HSH Homes: an add-on plugin with lore-friendly homes where there are none (Freeside first),
  vanilla and TTW versions. GECK work: interior, door, navmesh, lighting, non-respawning storage.
- Neighbours who know you (dialogue, GECK).
