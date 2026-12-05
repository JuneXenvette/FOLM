# Flathub pull request: what to paste

Open after `v1.3.0` is on GitHub (pushed tag). Steps, in the browser:

1. https://github.com/flathub/flathub → **Fork** (untick "Copy the master branch only").
2. In your fork, switch to the branch `new-pr`, then **Add file → Upload files**: upload
   `io.github.JuneXenvette.FOLM.json` from this folder. Commit it to a new branch, e.g. `folm`.
3. **Open pull request** with base `flathub/flathub` branch **`new-pr`** (not master).
4. Title: `Add io.github.JuneXenvette.FOLM`
5. Body: the text below. Tick the checklist boxes in Flathub's template only for what's true.

---

FOLM (Fallout Linux Manager) is a mod manager for Fallout: New Vegas, Tale of Two Wastelands and
Fallout 3 on Linux (Steam + Proton), and for NVForever, the open-source New Vegas engine. Upstream:
https://github.com/JuneXenvette/FOLM (GPL-3.0). I'm the developer.

**Why `--filesystem=home`:** FOLM deploys mods with hard links from its own folder (`~/Games/FOLM`)
into the game's `Data` folder, and writes the game's `plugins.txt` and INI files in the Proton prefix
(`steamapps/compatdata/22380`). A hard link only works within one mount: with the folders granted one by
one (`~/Games/FOLM`, `~/.local/share/Steam`, ...) linking fails with `EXDEV` (tested on Flatpak 1.14.6),
and FOLM would have to copy every file, which is many gigabytes for Tale of Two Wastelands. `home` is a
single mount that holds FOLM's folder, native Steam (`~/.local/share/Steam`, `~/.steam`), Flatpak Steam
(`~/.var/app/com.valvesoftware.Steam`), Downloads (new mod archives) and NVForever's folders.
Libraries on other drives need a user override, which `folm --cli doctor` prints.

**Other permissions:** `--share=network` for checks the user starts (FOLM updates, LOOT masterlists, Nexus
requirement lists); `xdg-download` for a Downloads folder outside home; Wayland/X11/IPC/DRI for the Qt window.

**Prebuilt parts:** PySide6/shiboken6 6.8.1 and PyYAML wheels from PyPI (pinned with SHA-256). 7-Zip is
built from source. Runtime `org.freedesktop.Platform` 26.08.

**Tested:** built and installed locally (`flatpak build` with the same finish-args), self-test inside the
sandbox, `--cli doctor`, the window on a real 278-mod profile, hard links into the game's `Data`.
Not yet run through `flatpak-builder` / `flatpak-builder-lint` locally.
