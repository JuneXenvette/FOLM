# CoreOut: mod list for the Nexus page (draft, 2026-11-28)

**Post only when CoreOut is finished** (user, 2026-11-28). Built from the Personal load order. Before posting,
check each mod's current version and page, and leave out anything adult: that's GrimOut's list (LoversLab).

## Requirements

Checked against every command CoreOut's scripts use (matched to the plugin that registers it in the game's NVSE log):

| Mod | Why |
|---|---|
| Fallout: New Vegas (all DLC) | the game |
| **Tale of Two Wastelands** (+ TTW NVSE) | required (user, 2026-11-28): CoreOut.esp has TTW and its masters as masters, so the game won't load it without TTW. Covers both starts (Doc Mitchell's and Vault 101) |
| **Second Wind** (early release) | required for stability (user, 2026-11-28): a TTW load order this size needs it. Second Wind has to be published first, so its Nexus page exists to link to |
| **Classic Fallout Weapons Remastered** (1.2, Nexus 73805) | required (user, 2026-12-05): its startup scripts add the classic Fallout weapons to the world's leveled lists (enemies, containers, vendors; switches in its config/CFWR Config.ini), which CoreOut's enemy loadouts count on. Works with TTW (its own TTW integration) and plain NV. Needs the four small pre-order packs (Classic, Mercenary, Tribal, Caravan) that come with the game. Checked on NVForever: scripts all clear, its kNVSE animation folders are built in there |
| **EVE** (1.19, Nexus 42666) + **EVE Lite TTW** (Nexus 89410, TTW only) | part of CoreOut's loadout (user, 2026-12-07): plain NV uses EVE 1.19; TTW adds EVE Lite TTW, whose `EVE FNV - ALL DLC.esp` replaces EVE's with a TTW-safe one (it has TTW as a master, so never on plain NV). Mods that ship old copies of EVE textures (Colossus T49) must lose to EVE |
| **NCR Rearmament (Lore)** (1.5, Nexus 40139) | part of CoreOut's loadout (user, 2026-12-07): the NCR's armor. Clean: FNVEdit 4.1.5f's Quick Auto Clean finds 0 ITMs and 0 deleted references (2026-12-08); LOOT's "18 ITM" was counted by FNVEdit 4.0.3g, so LOOT's warning can be ignored. A matching Legion armor mod is wanted (not picked yet) |
| xNVSE (6.4+) | script functions, user-defined functions, events |
| JIP LN NVSE | aux variables, menu and key events, use-item events, teammates, terminal locks, effect editing |
| ShowOff xNVSE | the MCM's string maps (AuxStringMap) |
| The Mod Configuration Menu (MCM) + MCM Extensions (with UI Organizer) | the CoreOut settings pages (JSON menus) |
| lStewieAl's Tweaks | barter prices, slower backpedaling, the XP rate, skill points, one perk point per level, Better Flycam. CoreOut's page has to say which Stewie settings to set (we can't ship Stewie's INI) |

**Release order:** Second Wind (early release) first, then CoreOut, then GrimOut (LoversLab).

## Tested with (Personal, non-adult)

**Frameworks and engine:** TTW NVSE, JohnnyGuitar NVSE, kNVSE, hNVSE, KCNVSE, NVSE Extender (NX), SUP NVSE, NVTF,
NVHR, OneTweak, Engine Optimizations, Crash Logger, Improved Console, FNV Mod Limit Fix, ActorCause Save Bloat Fix,
Viewmodel Shake Fix, Vanilla Weapon Scale Fix, KEYWORDS.

**Fixes:** YUP TTW, Goodies - Jacobstown Water Fix, Naval Chair Fix, Water Tower Clark County Fix, FaceGen Tint Fixes
for TTW, 3rd Person Animation Fixpack.

**Interface:** MCM BugFix, UI Organizer, JAM, Vanilla UI Plus, Forno and VK UI, Primary Needs HUD, LootMenu, Readius
NV, Character Preset Menu.

**Gameplay:** TTW Perks Expanded, TTW Additional Perks, Functional Nuclear Anomaly TTW, Perk Per Level, Simple
Diseases, Lootable Safehouse Keys, B42 Inject / Loot / Interact / Inspect / Quickthrow / Melee Bash / Recoil / True
Leaning / Inertia, Sit Down, Enhanced Movement, Iron Sights Aligned, Smooth True Ironsights, ISControl, HIPControl,
Bullet Snap ReRedux, Delay DLC TTW, TTW Quick Start.

**World and creatures:** The Living Desert, Mojave Wildlife, Prodlimen Creature Pack, Two Wastelands Redesigned,
Casino Crowds, Novac Apartment Revised TTW, Arroyo 88, Lucky 38 Suite Strip View, Freeside Lights Imposter, Freeside
Sign (animated), Distributed Necklaces and Chains, Afterglow - Neon Illumination, NCR Rearmament (Lore).

**Companions:** Vulpes Inculta Companion, NVWillow (+ TTW patch), 188 Veronica Update.

**Weapons and animation:** EVE + EVE Lite TTW, NVAO Guns (+ hotfixes),
Enhanced Animations - 3rd Person Movement, Animated Cigarettes.

**Bodies, hair and outfits:** Type 3 / Breeze, Roberts, BOG Body Replacer, NV Compatibility Skeleton, Inked Type 3,
Simple Hairs, Megaton Hairs, Acies YunDao Hair Pack, Hair Patcher Two, Mojave Delight (Type 3 and Coolhair), T3
Armors and Outfits, Type3 M Clothing, Type 3 Honest Hearts Complete, Lonesome Road Type3 Armors, Tough Girl Outfit,
Wasteland Courier, Tactical Clothing Outfits, FNV Outfits, Waster Scarf Fixed, RCSS, Colossus T49.

**Visuals, weather and LOD:** Vegas Shaders, Shader Loader, Climate Control NVSE, MoonlightNVSE, Desert Natural
Weathers TTW, Longer Weather Transitions, Atmospheric Lighting Tweaks - TTW, Accurate Stars, Mojave Nights, NMC's
Textures, Vanilla Plus Terrain, Parallax Shaders Terrain Optimized, Enhanced Blood Textures, LOD Flicker Fix, LOD
Fixes and Improvements, VNV LOD Guide Plugins, High Priority LOD - TTW, Much Needed LOD, LODadditions, FNV LOD
Supplementation, TCM's LOD Overhaul, More LODs, Curated Rock LOD, LODIFY, Decent LOD Kit, TTW Fallout 3 LOD,
Physically Based LOD, Nuclear Core, Nuclear Trees, Wasted LOD - Cliffs of DC, RubbleBlockade LOD Fixed.

**Audio:** Restored Physics Sounds, Sound Extender, Imperium Radio (+ TTW patch), NAWEMO.

**Also by us:** FOLM (mod manager), Home Sweet Home, Professions, Second Wind, FOLM Camera.

## Not listed

- Our personal patches (Conflict Patch, Merge Fix, the TTW patches): they hold other authors' records and are built
  on each player's PC. Later they become the CoreOut Patch, built by FOLM (`master-patches.md`).
- Anything adult (GrimOut's list).
- Mods I wasn't sure are non-adult: Mercenary Wanderer, Kristina's Closet, Fatigue Overhaul, Delilah. Check each one's
  source page before posting.
