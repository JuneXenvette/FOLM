# Release map (user, 2026-11-28; changed 2026-12-06)

The order things go public in. It decides what we work on: whatever the next release needs comes first.

| # | Release | Where | Needs | Deadline |
|---|---|---|---|---|
| 0 | **FOLM, squared off** | GitHub + Nexus + Flathub | open bugs and tech debt done ([tech-debt.md](tech-debt.md)); what's built tried in the real game (Flatpak Windows tools: FNVEdit, TTW installer); the background refresh | first (user, 2026-12-06) |
| 1 | **Second Wind, soft launch (alpha/beta)** | Nexus + GitHub | the Second Wind tool (the FPS/memory log) only, marked alpha/beta, credit to NVHR up front. The heap add-on comes later, once the tool has gathered enough data (user, 2026-11-28) | pushed back, no date (was 2026-12-31; user, 2026-12-06) |
| 2 | **CoreOut** | Nexus | Second Wind (early release) and TTW as requirements; one full test session (CHECKLIST); the perk rework; a plain mod list and Stewie settings on the page | when finished |
| 3 | **GrimOut** (CoreOut's harsher version) | to decide | CoreOut | when finished |

**2026-12-11: CoreOut/GrimOut work officially started (user).** CoreOut and GrimOut are now the main focus. Second
Wind is still a CoreOut requirement on the map (row 1, no date yet), so it has to ship before CoreOut does.

**Lists:** [mods/coreout-release-list.md](mods/coreout-release-list.md) (CoreOut).

**Later, not on the map yet:** NPC Perks (its own plugin; staged bosses), FOLM Camera, the CoreOut master patch (built by FOLM on each player's PC), Professions as its own release. (Home Sweet Home is no longer its own release: it's part of CoreOut, 2026-11-28.)

## What "soft launch" means for Second Wind

- Labelled alpha/beta on the page; known limits listed honestly.
- Only what's tested in the game ships. Untested layers stay out until they are.
- Linux first is the development order; a Windows player can still install it (it's a plain NVSE plugin), but the
  page says where it's been tested.
- The NVHR credit text from the road map goes on the page and in the README.
