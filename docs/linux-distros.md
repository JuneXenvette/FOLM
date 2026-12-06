# Which Linux setups FOLM runs on, and why

Checked 2026-12-04 by reading what FOLM asks of the system and testing what could be tested on the
owner's PC. "Checked" says how; nothing is marked as working because it should.

## What FOLM needs from the system

| Piece | Needed for | AppImage | Flatpak | From source |
|---|---|---|---|---|
| glibc 2.28 or newer (Qt 6.8 wheels: `manylinux_2_28`; every other bundled file needs 2.28 or less, read with `objdump -T` from the build) | starting at all | ✔ needed | – (runtime has its own) | – (your Python's) |
| Qt's X11 helper libraries (`libxcb-cursor` and 6 more) | the window on X11 | bundled | in the runtime | your distro's (`libxcb-cursor0` on Debian/Ubuntu) |
| libGL/EGL, fontconfig, freetype, dbus, xkbcommon | the window | from the system (every desktop has them) | runtime | system |
| FUSE (`fusermount3` or `fusermount`) | mounting the AppImage | needed, or run with `--appimage-extract-and-run` | – | – |
| Python 3 with venv, PySide6, PyYAML | everything | bundled | bundled | `./setup.sh` (`python3-venv`) |
| 7-Zip | unpacking mods | bundled (`7zz`) | bundled | `p7zip-full` / `7zip` |
| `pgrep`, `ps` (procps) | "is Steam running?", the crash watch | system (installed everywhere by default) | runtime | system |
| `xdg-open` | opening folders, reports, links; starting Steam when there's no `steam` command | system (`xdg-utils`) | runtime (through the portal) | system |
| Steam with Proton | the game | system | system | system |
| `unrar`, Mono + `mcs`, `bubblewrap`, `xdotool` + `xprop`, `wmctrl` | optional: rare RARs, old FOMM installers, Windows installers in a sandbox, borderless window | system | **not available** (can't reach the PC's programs) | system |

`folm.py doctor` checks every row it can: missing tools with the install command for apt, dnf, pacman
and zypper, which Steam is installed, folders it can't open, and whether hard links work between FOLM's
folder and the game (if not, deploy copies: it works, but takes disk space twice).

## Steam installs

FOLM used to look for Steam only in `~/.local/share/Steam` and start it with the `steam` command. Since
2026-12-04 it reads every Steam folder and its library list, and starts the game the way that works:

| Steam | Folder | Found | Started with | Checked |
|---|---|---|---|---|
| Valve's package (Mint, Ubuntu `steam`, Arch, Fedora RPM Fusion) | `~/.local/share/Steam` (and the `~/.steam/steam` link) | ✔ | `steam -applaunch` | on the owner's PC, and in tests |
| Debian/Ubuntu `steam-installer` | `~/.steam/debian-installation` | ✔ | `steam -applaunch` | tests with that folder layout |
| Flatpak Steam (`com.valvesoftware.Steam`) | `~/.var/app/com.valvesoftware.Steam/.local/share/Steam` | ✔ | `flatpak run com.valvesoftware.Steam -applaunch` | tests with that folder layout; not with a real Flatpak Steam |
| Snap Steam | `~/snap/steam/common/.local/share/Steam` | ✔ | its `steam` command, else a `steam://` link | folder found in code; not tested |
| Libraries on other drives | from `libraryfolders.vdf` | ✔ | – | tests |

## Setups

| Setup | State | How it was checked |
|---|---|---|
| Linux Mint 22 Cinnamon, X11, AMD (RADV), native Steam | ✅ works | the owner's daily setup since FOLM 0.1 |
| FOLM's Flatpak on Mint 22.1 (Flatpak 1.14.6) | ✅ works, without the optional tools | built, installed and run 2026-12-04: self-test, doctor, NVForever status, the window on the real 278-mod profile, hard links into `Data`, Proton prefix writable |
| Other glibc-2.28+ distros with the AppImage (Ubuntu 20.04+, Debian 10+, Fedora 29+, openSUSE Leap 15.3+, Arch, SteamOS 3 desktop mode) | ❓ should work | library requirements read from the build; not run on them |
| Wayland | ❓ not tested | Qt runs on Wayland natively; FOLM's borderless-window fix uses X11 tools and is skipped there (doctor says so) |
| NVIDIA | ❓ not tested | FOLM doesn't touch the GPU; the game runs through Proton/DXVK as without FOLM |
| Steam Deck | ❓ not tested | Desktop Mode is Arch-based with Valve's Steam folder; Game Mode can't show FOLM's window |
| Flatpak Steam, Snap Steam | ❓ not tested with the real thing | folders found and launch commands chosen, in tests |
| CachyOS (Arch-based; a player uses it) | ❓ should work | the AppImage's library needs are met by Arch; Steam is the normal package. Its Proton (`proton-cachyos`) installs in `/usr/share/steam/compatibilitytools.d`, which FOLM didn't search for Windows tools until 2026-12-06 (now: the user's own custom Protons, then the system's, then Steam's). Not run on it |
| SteamOS 3 (Steam Deck), Desktop Mode | ❓ should work with the Flatpak | read-only system: the Flatpak needs nothing installed. SD-card libraries live under `/run/media`, which the Flatpak couldn't see until 2026-12-06 (now granted, with `/media` and `/mnt`). Not run on it |

## Found and fixed on 2026-12-04

- **The game wasn't found with Flatpak, Snap or Debian-packaged Steam**, and ▶ Play failed with "Steam isn't on
  PATH" when there was no `steam` command. Fixed: all Steam folders are read; Play uses the Flatpak Steam or a
  `steam://` link.
- **A locally built AppImage only ran on glibc 2.38+**: `libxcb-cursor.so.0` is copied from the build PC (Mint
  22). Release AppImages are built on Ubuntu 22.04, so they aren't affected; the build now prints the glibc it
  needs.
- **Doctor didn't check `pgrep`/`ps` or `xdg-open`**, which FOLM uses. It does now.
