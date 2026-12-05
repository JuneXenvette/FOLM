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

## The plan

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
