# Windows installers and tools in the Flatpak: what works, and the plan

Checked 2026-12-05 on Mint 22.1, Flatpak 1.14.6, FOLM 1.3.0's Flatpak (runtime org.freedesktop.Platform
26.08), Steam's Proton 10.0. The AppImage runs them today: Proton's Wine in an `unshare` + overlayfs +
`bwrap` sandbox (folm_core/wintool.py). None of those three work inside a Flatpak as they are.

## What was tested

| Piece | Inside the Flatpak | How |
|---|---|---|
| `bwrap` | ❌ not in the runtime | `command -v bwrap` |
| `unshare -rm` (user namespace, for the overlay mount) | ❌ "Operation not permitted": Flatpak blocks nested user namespaces | ran it |
| Proton 10's `wine` | ❌ it's a 32-bit program (`/lib/ld-linux.so.2`) and the runtime has no 32-bit libraries | ran it |
| Proton 10's `wine64` on a **64-bit** .exe | ✅ `wineboot` made a prefix; the exe ran and wrote its file | test exe built with MinGW |
| Proton 10's `wine64` on a **32-bit** .exe | ❌ "Application could not be started" (needs the 32-bit side) | same test, i686 build |
| `flatpak-spawn --sandbox` (Flatpak's own sub-sandbox, no extra permission) | ✅ Wine ran in it; the game folder exposed read-only refused a write; only the exposed folders were visible; no network | `--no-network --sandbox-expose-path=... --sandbox-expose-path-ro=...` |

Which tools are 32-bit (read from the PE headers of every .exe on the owner's PC): nearly all of them:
xEdit (FNVEdit.exe), xLODGen, LODGen, Texconv, the GECK, nvse_loader/fose_loader, folm-memwatch.exe.
64-bit versions exist for some: FNVEdit64, xLODGenx64, LODGenx64, Texconvx64. So 32-bit support is needed.

## Built (2026-12-06)

All four steps are in (folm_core/wintool.py, the manifest, build-local.sh). Tested in the installed
Flatpak on this PC (Compat.i386 26.08 was already installed system-wide), with small test programs built
with MinGW:

| Test | Result |
|---|---|
| Proton 10's `wine` on a 32-bit and a 64-bit .exe (`flatpak build`, extension mounted) | ✅ both ran |
| A 32-bit "patcher" (`in_game_folder`) through `wintool.run` + `collect` | ✅ ran on the game copy; only its new file became the mod; the tool's own files left out |
| A read-only tool (`writes_game=False`) writing into the real game folder | ✅ refused (the write failed) |
| The same tool saving to drive O: | ✅ the file was collected |
| A 32-bit program with a window | ✅ the window opened from the sub-sandbox; FOLM's "waiting for …" progress lines showed |
| The real game folder after all of it | ✅ untouched |

How it works now: `wintool.in_flatpak()` switches `run` to `flatpak-spawn --sandbox --no-network
--watch-bus` with `share-display`, `share-gpu` and `share-sound`. The TTW installer (`writes_game=False`)
sees the real game read-only. Every other installer or patcher works on `copy_game`'s copy (reflinked
where the filesystem can; otherwise a real copy, after a free-space check that names the size). `collect`
then compares the copy with the game: same size and time means unchanged, without reading the file.
`wine_for` uses Proton's `wine`, or `wine64` for a 64-bit tool when there's no 32-bit support. A 32-bit
tool without it gets a message naming the extension to install, and `doctor` says the same.

FNVEdit 4.1.5f (32-bit) started inside the Flatpak with Proton 10 and opened its window, but it didn't load
while the screen was locked: its main thread sat idle in the message loop (winedbg). The same happened with
the system's Wine outside the Flatpak, and the small window test's timer also never fired while locked,
so the lock screen, not the Flatpak, is the likely cause. To check with the screen unlocked: a
`-script:` run on FalloutNV.esm (needs `-I:` pointing at the game's Fallout.ini in a fresh prefix, or
FNVEdit waits for it).

**Second try, 2026-12-06 (screen still locked), on a virtual screen (Xephyr :7, with and without the metacity
window manager):** FNVEdit 4.1.5f with `-FNV -autoload -nobuildrefs -script:` on FalloutNV.esm alone, the same
flags as the launcher that worked on 2026-11-23 (`~/FOLM-personal/patches/xrun.sh`). Inside the Flatpak with
Proton 10's wine, and outside it with the system's Wine 9.0 and `~/.wine`: **the same stall in both**, so it
isn't the Flatpak. FNVEdit stops after "Loading active plugin list" with 2 s of CPU and 94 MB in use (it never
reads the plugin). winedbg: the main thread runs xEdit's startup timer (WM_TIMER), which calls GetCursorPos;
a worker thread waits for it without a timeout. So timers do fire; xEdit's startup waits for something a real,
unlocked desktop gives (input focus or mouse/keyboard state, likely). Its plugin-selection dialog is mapped
but never painted. Settles it: run the same thing with the screen unlocked (the test folder below is ready).

Test folder, kept for that run: `~/Games/FOLM/work/flatpak-xedit-test` (an FNVEdit copy with a probe script,
plain `plugins.txt` with FalloutNV.esm, the game's Fallout.ini, a ready Proton prefix). `run.sh` runs it in the
Flatpak (`flatpak run --command=sh io.github.JuneXenvette.FOLM run.sh`), `run-sys.sh` outside with the system's
Wine. Success: `xedit.log` has a `FOLMPROBE FalloutNV.esm records=...` line. Its cache and backups go into the
test folder, never into the game's Data (an earlier run's `-D:` without `-C:` made an empty `FNVEdit Cache`
folder in Data; removed).

Not yet tried: a real installer (TTW, a BSA decompressor, the Anniversary Patcher) or xEdit/GECK from the
Flatpak's Tools tab; a PC without the extension (only unit-tested); an ext4 game drive, where the copy is
a real copy (the test game was tiny).

## TTW and BOG installed from the Flatpak (2026-12-06, evening)

The real thing, on the user's PC, from the Flatpak built from this tree (`build-local.sh --install`), archives
read straight off the USB drive (`/media`):

- **Tale of Two Wastelands 3.4**: installed in 36 minutes, 288 files, 18 GB. Checked against the earlier
  install (AppImage path, 2026-11-16): the same 288 files, every .esm byte-identical, every BSA holding the
  same files with the same contents (only the packing order inside the archives differs). Four problems found
  and fixed on the way:
  1. The installer's sub-sandbox (`flatpak-spawn --sandbox`) started in FOLM's own working folder, which it
     can't see: `bwrap: Can't chdir`, and the installer never started. Now `--directory=` its own home.
  2. "BASS Init error" on Install: TTW's installer uses the BASS audio library and needs a sound device even
     though it plays nothing. The Flatpak had no sound access; it now has `--socket=pulseaudio` (FLATHUB.md).
  3. "Cannot create file ...\Fallout New Vegas\libvorbisfile.dll. Access denied": TTW writes next to the
     game's exe, and the Flatpak shows the game read-only. A tool that only reads the game now gets a
     stand-in folder: the game's top files copied (a few MB), every folder in it a link to the real,
     read-only one (`wintool.shadow_game`).
  4. "XD3_INVALID_INPUT" a few files in: Wanderer (Fallout 3) was deployed, so the ESM Patcher's DLC files
     were in Fallout 3's Data instead of the originals. While TTW installs, FOLM now takes the other game's
     mods out as well and puts them back after.
- **BOG Body Replacer 2.0** (an old FOMM C# script installer): the Flatpak has no Mono. Now Wine's own
  Mono (wine-mono, which Proton ships) compiles the script with its `mcs.exe` and Wine runs the installer,
  sandboxed like the Windows tools. The mod's own wizard appeared and installed 32 files. Its "Archive
  Invalidation" page shows red errors (it looks for `Fallout - AI!.bsa`): FOLM uses `bInvalidateOlderFiles`,
  tick "I have installed Invalidation myself". It first crashed there: the shim returned no value for a
  missing INI key; it now returns "" as FOMM did.

- **FNVEdit 4.1.5f** (2026-12-07): runs from the Flatpak on the real desktop. Started 11:13 while the screen
  locked, sat waiting (6 s of CPU in 5 minutes, as on the virtual screens before), and the moment the user
  unlocked it went on: FalloutNV.esm loaded (465,054 records) in 4 s, the probe script ran, log written, exit 0.
  So the stall was never the Flatpak: xEdit's start-up waits on a live, unlocked desktop (its timer polls the
  cursor). Headless runs on Xephyr/Xvfb won't work; run it while the player is at the PC.

## The plan (2026-12-05)

1. **32-bit libraries:** add the runtime's 32-bit extensions to the manifest, the same way Lutris, Bottles
   and Heroic do on Flathub (the shape below is from memory: copy the exact block from Lutris's Flathub
   manifest when building it):
   ```json
   "add-extensions": {
     "org.freedesktop.Platform.Compat.i386": { "directory": "lib/i386-linux-gnu", "version": "26.08" },
     "org.freedesktop.Platform.GL32": { "directory": "lib/i386-linux-gnu/GL", "version": "1.4",
                                        "versions": "26.08;1.4", "subdirectories": true,
                                        "no-autodownload": true, "autodelete": false,
                                        "add-ld-path": "lib", "merge-dirs": "vulkan/icd.d;glvnd/egl_vendor.d",
                                        "download-if": "active-gl-driver", "enable-if": "active-gl-driver" }
   },
   "finish-args": [ "--allow=multiarch", ... ]
   ```
   Then Proton's own 32-bit `wine` should start. **Not tested yet**: it needs the extension installed on
   this PC (`flatpak install --user org.freedesktop.Platform.Compat.i386//26.08`), which is the owner's call.
2. **The sandbox:** in the Flatpak, `wintool.run` uses `flatpak-spawn --sandbox --no-network` instead of
   `unshare` + `bwrap`, exposing the tool's folder, its Wine prefix, Proton (read-only), the output folder
   (drive O:) and the game folder **read-only**.
3. **Tools that change the game folder in place** (BSA decompressors, the Anniversary Patcher, ESM fixers):
   no overlay is possible, so the game folder they see is a working copy: copied with `cp --reflink=auto`
   (instant and free on btrfs/XFS; a real copy elsewhere, so FOLM checks free space first and says how much
   it needs). Afterwards FOLM compares the copy with the real game (size, time, then contents) and the
   differences become the mod, as the overlay's upper folder does today. Tools that only read the game
   and write elsewhere (the TTW installer writes to its destination folder) skip the copy.
4. **Tools tab:** prefer the 64-bit builds where they exist (FNVEdit64, xLODGenx64): they work in the
   Flatpak even without step 1.

## For Flathub

`flatpak-spawn --sandbox` uses the Flatpak portal, which every app may use: no new permission. The 32-bit
extensions are standard. Neither needs `--talk-name=org.freedesktop.Flatpak` (running programs on the
host), which Flathub reviewers push back on.
