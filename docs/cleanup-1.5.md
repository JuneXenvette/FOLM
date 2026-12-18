# FOLM 1.5 cleanup: tech debt and bloat (2026-12-18)

## What the scan found
- **Dead code: none.** Every top-level function, class, method and constant in folm.py, folm_gui.py and
  folm_core (1,331 names) is used outside its own definition. ruff finds no unused imports, unused
  variables or commented-out code. What's left is style only (`open().read()` one-liners), not bloat.
- **Bloat in the builds:** the AppImage and the Flatpak copy all of `assets/`, but the app only uses the
  five `folm-icon-*.png` files. The README logo (2.3 MB) and the screenshots (~2 MB) ride along in every
  download.
- **Stale tech-debt entries:** nxm links (done in 1.5), NVForever's `installed.json` and half-staged
  updates (done in aa4517f) are still listed as open.
- **Leftover worktrees:** five old ones in `.claude/worktrees/` (CoreOut and the 12-04 cycle). Not removed:
  some are on branches with unmerged work; the user decides.

## Chunk 1 (now)
1. Builds ship only what the app uses: `assets/folm-icon-*.png` and `assets/README.md` (the artwork credit).
   Files: `packaging/build-appimage.sh`, `packaging/flatpak/io.github.JuneXenvette.FOLM.json`,
   `packaging/flatpak/flathub/io.github.JuneXenvette.FOLM.json`.
2. Path checks (audit 2026-12-13): a mod name from the CLI, the window or a mod list can't hold `/` or be
   `.`/`..` (`Manager.install`, same rule as `rename_mod`); a BAIN wizard's `RenameEspm` new name can't hold
   a folder (`bainwizard.c_renameespm`).
3. Tech-debt list: move the paid-off items.

Done test: unit tests for both path checks; full suite passes; the rebuilt AppImage passes `--self-test`
and is smaller.

## Later chunks (one each)
- CLI: errors that aren't FolmError end in a traceback; print one line plus where the full one is.
- Warn past 255 active plugins (the game's limit).
- Fallout.ini read as UTF-8: read and write it as cp1252 so other bytes survive.
- Mod list from a profile: fall back to the profile's `disabled_plugins` when a mod's folder is gone.
- PyYAML: requirements.txt says 6.0.2, the Flatpak ships 6.0.3; pick one.
