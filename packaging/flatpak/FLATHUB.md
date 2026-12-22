# FOLM on Flathub: what's ready, and the submission steps

Prepared 2026-12-04. **Not submitted yet**: submitting is the owner's step (it needs a GitHub account and
answers to the reviewers).

## What's here

| File | What it is |
|---|---|
| `io.github.JuneXenvette.FOLM.json` | The manifest: runtime `org.freedesktop.Platform` 26.08, the pinned Qt/PyYAML wheels and 7-Zip (each with its SHA-256), FOLM itself, and the permissions. |
| `io.github.JuneXenvette.FOLM.metainfo.xml` | The store page. `appstreamcli validate --pedantic`: passes (one pedantic note: capital letters in the ID, which is the GitHub user name). |
| `io.github.JuneXenvette.FOLM.desktop` | The menu entry. `desktop-file-validate`: passes. |
| `folm.sh` | Starts the app, or the command-line tool with `--cli`. |
| `build-local.sh` | Builds and (with `--install`) installs the same Flatpak on this PC without flatpak-builder. |

## Checked on the owner's PC (Linux Mint 22.1, Flatpak 1.14.6), 2026-12-04

- Built with `build-local.sh`, installed with `flatpak install --user`, run with `flatpak run`.
- The self-test (Qt starts, FOLM's code loads, the bundled 7-Zip runs) passes inside the sandbox.
- `--cli doctor` inside the sandbox: finds Steam, the game folder and its Proton prefix; hard links from
  `~/Games/FOLM` into the game's `Data` work (no copy fallback).
- The app window opens on the real profile (278 mods); the NVForever edition is in the Edition box; "Add FOLM to the
  app menu" is hidden (the Flatpak has its own entry).
- `--cli nvforever` resolves NVForever's folder to the real `~/.local/share/nvforever`, not the sandbox's.

Not checked: Flathub's own builder (flatpak-builder with the 26.08 Sdk was not installed here), a
Wayland session, Flatpak Steam, and pressing Play from the Flatpak (it opens `steam://rungameid/22380`
through the desktop portal; the game was not started in this check).

## Why each permission

| Permission | Why |
|---|---|
| `--filesystem=home` | FOLM deploys with **hard links** from its folder (`~/Games/FOLM`) into the game's `Data` folder, and writes the game's `plugins.txt` and INIs in the Proton prefix (`steamapps/compatdata/22380`). A hard link only works inside one mount: tested 2026-12-04, two folders granted one by one give `EXDEV` (Invalid cross-device link), so FOLM would copy every file (gigabytes for Tale of Two Wastelands). `home` is one mount that holds FOLM's folder, native Steam (`~/.local/share/Steam`, `~/.steam`), Downloads (new mod files) and NVForever's folders (`~/.local/share/nvforever`, releases unpacked under `~/Games`). |
| `--filesystem=~/.var/app/com.valvesoftware.Steam` | Flatpak Steam's games and Proton prefixes. `home` does **not** cover `~/.var/app` (checked 2026-12-13: inside the sandbox only FOLM's own folder is there). It's a mount of its own, so a game in Flatpak Steam gets copies, not hard links. |
| `--filesystem=xdg-download` | Downloads when it's set outside home. |
| `--share=network` | Optional checks the user starts: FOLM update check, LOOT masterlists, Nexus requirement lists. |
| `--socket=wayland`, `--share=ipc`, `--device=dri` | The Qt window. |
| `--socket=x11` | Windows installers and tools FOLM runs under Wine open their windows through X11 (XWayland on a Wayland desktop). Not `fallback-x11`: that gives no X11 on Wayland, and TTW's installer quit with exit code 1 and no window (bug report 2026-12-22, Steam Deck). Flathub's linter may ask why both x11 and wayland are there: this is the reason. |
| `--socket=pulseaudio` | Windows installers FOLM runs under Wine need a sound device even when they make no sound: TTW's installer stops with "BASS Init error" without one (it uses the BASS audio library). The game itself is started by Steam, outside the Flatpak. Added 2026-12-06. |
| `--filesystem=/media`, `/run/media`, `/mnt` | Steam libraries on another drive: a Steam Deck's SD card (`/run/media/...`), a second disk mounted by the desktop (`/media/...`, `/run/media/...`) or by hand (`/mnt/...`). The game's Proton prefix lives in the same library, so without these FOLM can't reach the game at all. Lutris and other game launchers on Flathub ask for the same. Added 2026-12-06 (was an override the player had to run). |

A library somewhere else (`/games`, ...) still needs one grant, and `folm.py doctor` names the exact
command: `flatpak override --user --filesystem=<library> io.github.JuneXenvette.FOLM`.

Windows installers and tools run in the Flatpak (from the release after 1.3.0): Proton's Wine inside
`flatpak-spawn --sandbox` (no new permission), with the runtime's 32-bit extensions
(`org.freedesktop.Platform.Compat.i386`, `GL32`) and `--allow=multiarch`, as Lutris, Bottles and Heroic
do. See [docs/flatpak-windows-tools.md](../../docs/flatpak-windows-tools.md). What still doesn't run
(store text and `doctor` say so): old FOMM C# script installers (no Mono) and the crash watch (can't see
the game's process). The AppImage keeps them.

The `flathub/` manifest still points at the v1.3.0 tag, which has neither the runner nor the extensions:
copy the `add-extensions` block, `--allow=multiarch` and the `i386-support` module from the main manifest
into it when it moves to the next release tag.

## Submission steps (owner)

For 1.3.0 steps 1 and 2 are done: `flathub/io.github.JuneXenvette.FOLM.json` points at the `v1.3.0` tag,
and `flathub/PULL-REQUEST.md` has the pull request text and the browser steps.

1. Tag the release on GitHub (e.g. `v1.3.0`) and add it to the metainfo's `<releases>` with its date.
2. In the manifest's last module, replace the local source

   ```json
   { "type": "dir", "path": "../.." }
   ```

   with the tag:

   ```json
   { "type": "git", "url": "https://github.com/JuneXenvette/FOLM.git", "tag": "v1.3.0", "commit": "<full commit hash of the tag>" }
   ```

3. Fork https://github.com/flathub/flathub, branch from `new-pr`, add only the manifest (Flathub
   builds the rest from the tag), and open the pull request against `new-pr`. Flathub's guide:
   https://docs.flathub.org/docs/for-app-authors/submission
4. In the pull request, explain `--filesystem=home` with the hard-link reason above. Reviewers ask for
   it.
5. Flathub's checks run `flatpak-builder-lint`; fix what it reports there.
