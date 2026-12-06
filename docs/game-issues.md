# In-game problems

Crashes and mod problems seen while playing (not bugs in FOLM's own code, which are in
[tech-debt.md](tech-debt.md)). Moved out of tech-debt.md on 2026-12-06; the Second Wind notes
below are input for the [Second Wind roadmap](memory-project/second-wind-roadmap.md).

## Open

- **Crash 2026-12-03 21:24, 30 s after loading Save 242 (Personal, Mojave Outpost): `resurrect` on the player
  from the console.** Not memory (room 815 MB) and not a mod. Cobb's call stack, named with the FNV
  decompilation: ConsoleManager::Idle -> Script::CompileScriptText / Run -> Cmd_ResurrectActor_Execute ->
  PlayerCharacter::Resurrect -> TESObjectREFR::InitAnimation -> ReplaceModel -> TESNPC::ReplaceRefModel ->
  BipedAnim_LoadBipedParts -> InventoryStackRecord::SetEquipmentState (EIP 0x004BD8DC, ecx = 0): re-dressing
  the resurrected player reads an equipped stack that isn't there. Lesson: never `player.resurrect` (console,
  bat files, scripts); reload a save instead, as CoreOut's death screen now does. The Cheat Terminal's
  Resurrect only takes the crosshair target, never the player. Report:
  ~/Games/FOLM/courier/sessions/20261203-212308/report.txt.

- **Crash 2026-12-03 12:56 right after trading with Chet (Personal, Goodsprings): stale item in the barter menu.**
  Memory fine (largest free 596 MB). Call stack: BarterMenu::CompleteTransaction (0x72FD10) -> Script::SetActionFlag
  -> ExtraDataList::GetScriptLocals -> BaseExtraList::GetExtraData (EIP 0x410286): one traded item's extra-data
  list was already freed. Usual cause: a script changes the player's or the vendor's inventory while the barter
  menu is open (equip/unequip, AddItem/RemoveItem in MenuMode). Suspects to check, in order: Readius' MenuMode
  block (equips BIDEpipReadius and re-reads armor in menus), CoreOut's equip/aid handlers (WeapEquip on
  OnActorEquip), Sexout/NX scripts that run in menus. Reproduce: same save, trade the same items with Chet.
  Report: ~/Games/FOLM/courier/sessions/20261203-114836/report.txt.

- **Crash 2026-12-02 23:00 after ~2 h (Personal profile, Mojave): address space ran out.** Empty crash-logger call
  trace; FOLM's map says 4063 of 4096 MB reserved (heap + everything), Second Wind's 22:59 line va_free=40 MB
  (largest free block 155-171 MB), bigfail=0 and poolsfull=0, RAM and swap fine. So nothing failed inside Second
  Wind's own heap: the allocation that failed came from outside it (D3D/driver, DLLs, a mapped file) with the heap
  sitting on almost all the room. For the Second Wind work: give reserved-but-unused heap blocks back sooner when
  va_free drops under ~200 MB, and log which allocator asked last. Report:
  ~/Games/FOLM/courier/sessions/20261202-205713/report.txt.

- **Second Wind ideas from the 2026-12-02 crash (user, 2026-12-04):**
  1. **GPU requests on the GPU.** What the graphics side asks for (textures, buffers) should live on the GPU / in
     the 64-bit helper, not in the game's 4 GB. Check first what DXVK already keeps outside the process and what
     still lands inside it (the 12-02 map: graphics and mapped files only 18 MB at the fullest point).
  2. **No warning before the crash.** The user got no low-memory warning: room fell from ~600 MB to ~155-171 MB in
     the last hour and va_free hit 40 MB at 22:59, with no message. Find out why the warning didn't fire (does it
     watch "room"/largest block only, or the heap's own counters?) and make it watch total free address space too.
  3. **Catch it like a sneeze.** The 64-bit helper watches the trend (free space falling, largest block shrinking,
     reserved-but-unused heap growing) and acts before the cliff: give heap reserves back, flush caches, force a
     cell/texture cleanup, then warn and offer a save. Data to train the thresholds on: the 12-02 report.

- **Readius: problems in the Vault 101 start (user, 2026-11-30).** Readius problems came back during the Vault 101
  childhood start (TTW 3.4). The installed Readius TTW Patch already matches the current builder and already waits
  until CG04 "Escape!" is completed (checked 2026-11-30), so "wait until you leave the vault" is in place; the bug is
  something else. Waiting on the user's description of what goes wrong. Still to test: the escape, the Tranquility
  Lane exit. Doc Mitchell start (user 2026-11-30: no issues there, it swaps once).

## Fixed

- **Fixed 2026-11-30 (not yet confirmed in game):** ~~Loot menu drawn in the top-left corner~~. Cause: GrimOut's
  LootKey.gek set LootMenu's TakeKey before LootMenu's first run, so LootMenu never wrote its defaults (x/y 0,
  width 0). LootKey now writes LootMenu's own defaults when Width is 0 (~/FOLM-personal/grimout/make_grimout.py).
  Was: **Loot menu drawn in the top-left corner (user, 2026-11-30).** In Vault 101 the container loot menu (title +
  "F) Take") was drawn at screen 0,0 with its title cut off, not next to the crosshair. User is checking whether
  it keeps happening or only right after a load. Screenshot sent in the Vesktop side session.

- **Done 2026-11-30:** ~~LUST meter overlapping the XP bar~~. User: keep it off in every game, no replacement
  needed (Spunk's start-up messages are enough). Sexout Spunk's SpunkLustHud.xml now has <visible>&false;</visible>;
  original in ~/FOLM-personal/removed-from-mods/SpunkLustHud.before-hidden.xml.
