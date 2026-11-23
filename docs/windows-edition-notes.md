# Windows edition: notes for later

**Not now.** We're doing Second Wind and Linux first, so bug reports and data come from one platform we
control, not three things at once. Windows starts when Second Wind is stable on Linux (road map layer 6)
and the FOLM port (guide Stage 7) begins. Until then, anything we learn that matters for Windows goes
here, so it's ready when we get there.

Order when the time comes: **Second Wind on Windows first** (it's already a Windows program, the gentler
start), **then FOLM's Windows edition**.

## Second Wind on Windows

- **It's already Windows code.** The plugin and the heap run inside the game, so the same DLLs work on
  Windows. Only the testing is new. Plan: build and run the Wine tests on GitHub's Windows machines too
  (the fake-xNVSE session in `secondwind/plugin/test_host.c`, the allocator stress test).
- **The loader needs no setup on Windows.** On Linux Proton has to be told to load our `d3dx9_38.dll`
  (`WINEDLLOVERRIDES`). On Windows the game loads a DLL from its own folder first. Expect players to
  have NVHR's `d3dx9_38.dll` already there: the installer and README must say "replace NVHR's, or use
  companion mode".
- **Memory looks different on Windows (measured under Wine, 2026-11-23, road map Q4).** Under Proton,
  Wine marks ~2.4 GB as "reserved" up front and hands it out on demand, so reading free space off
  `VirtualQuery` undercounts badly. On Windows `VirtualQuery` should tell the truth, and the layout
  will be different: no placeholders at 0x68000000 / 0x80000000, and different DLL positions. Second
  Wind asks for its room (reserve, release, halve) on both, so the figures stay comparable. **Test on
  Windows:** run `secondwind/research/vaprobe.c` and compare its map with the Proton table in
  `secondwind/research/README.md`.
- **Allocation order differs.** Under Proton, Wine hands out low addresses first (bottom-up), then its
  reserved areas. Windows has its own order (and top-down for some requests). The 85 MB loading-screen
  request may land elsewhere, so check the reserve's behaviour on Windows separately.
- **Quit lines.** NVTF's `bFastExit=1` ends the game with TerminateProcess, skipping DllMain. The
  plugin hears the quit through xNVSE first (to confirm). Same on Windows; test both.
- **Crash loggers** (Cobb, Yvile) behave the same; Windows players are more likely to have one already.
- **CPU-specific builds:** NVHR ships ia32 … avx512 builds. We ship one; if Windows testers' speed tests
  say otherwise, revisit.
- **Windows players' expectations:** an installer for MO2 / Vortex (FOMOD or plain), a Nexus page with
  NVHR credit (road map section 1), and a clear "needs" list (road map section 2), where the Linux-only
  row doesn't apply.

## FOLM on Windows (the manager)

Things the Linux version does that need a Windows way:
- **Finding the game and Steam:** registry and `libraryfolders.vdf` instead of `~/.local/share/Steam`.
  The Steam app id comes from the library's appmanifest, the same way the watcher's launch check now
  finds it (`crash._steam_app_id`).
- **Starting the game:** `steam://rungameid/22380` with no Proton. The watcher's "is Steam still
  launching it?" check looks for Proton and for Steam's launch process carrying `AppId=22380`; on Windows
  that becomes Steam's own child process. Steam's first minutes (updates, cloud sync) can take over 3
  minutes (2026-11-23 02:46): the watcher must wait for them on Windows too.
- **Watching the game's memory:** the Linux watcher reads `/proc`. On Windows, use `GetProcessMemoryInfo`
  and Second Wind's own log (`secondwind.log`, `secondwind-last60.log`). Standalone first: the gauge
  and warnings move into Second Wind (road map layer 3), so the Windows edition mostly reads them.
- **Keeping each launch's logs:** the game rewrites `nvse.log` and friends every launch. FOLM now copies
  them into `<session>/logs` (`crash.keep_logs`); same need on Windows.
- **Deploying:** hard links work on NTFS (same volume), so the deploy model carries over; Windows locks
  open files, so deploying while the game runs must be refused.
- **Wine-only features to leave out:** the Wine DLL override, Proton prefixes, earlyoom checks, swap
  advice, `vm.swappiness`.
- **Script mods (Cheat Holotape, etc.)** are plain game files: no change.

## Bug intake (when Windows opens)

- One tracker label per platform; ask for `secondwind.log`, `secondwind-last60.log` and the crash
  logger's log with every report. `tools/session_holes.py` shows what a report is missing.
- Start with a small group of Windows testers (announcement draft already asks for them), not a public
  release.
