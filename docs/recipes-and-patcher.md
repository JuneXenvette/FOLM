# Recipes, the built-in patcher and bug reports

Two FOLM features that grow out of the work on the Personal profile (TTW + Sexout + GrimOut, 2026-11):

1. **Recipes:** one file that rebuilds a whole setup on another PC: every mod, every hand-made fix, our own
   mods, and the patches built for that load order. It extends today's modlists (`folm_core/modlist.py`).
2. **The patcher:** FOLM builds, explains and lets the player make compatibility patches. It grows out of
   the three patch builders written for Personal (`make_merge_fix.py`, `make_conflict_patch.py`,
   `make_delilah_ttw_patch.py` in FOLM-personal).

Both follow one rule: **a recipe holds what was done, never someone else's mod files**. Downloads stay
with the player: in their Downloads folder, on a USB drive. A personal recipe can point at the player's own
backup copies; a shared recipe only names downloads and Nexus pages.

---

## Part 1: Recipes

### What a modlist holds today

From `.folmlist` version 1:
- **Downloads and names:** each mod's download (file name start, Nexus page) and its FOLM name.
- **Mod settings:** whether it's turned on, plugins to keep off, paths to leave out, a note and tags.
- **Repacks:** a folder next to the list holding mods FOLM repacked.

`modlist save` writes the active profile out, `check` reports what's missing, and `install` installs in order.

### What a recipe adds (`.folmlist` version 2)

A recipe is a modlist with more kinds of steps, run in order. Version 1 files stay valid: a list with only
`mods:` is a recipe with nothing else in it.

```yaml
folm_list: 2
name: Personal (TTW + Sexout + GrimOut)
edition: courier
about: My full setup as of 2026-11-27.
needs:                       # checked before anything installs
  game: steam-1.4.0.525
  ttw: "3.4"                 # TTW is never bundled: the player installs it with its own installer
  xnvse: ">=6.3"
steps:
  - mod: {file: "Delilah", nexus: null, name: Delilah 1.7, source: "usb:FONV MODS/Delilah.7z"}
    fomod: {Main: [Delilah], Options: [No textures]}    # the installer's choices, replayed
    move_out: ["data/"]                                  # the old nested copy inside the archive
  - mod: {file: Enhanced Camera, nexus: 55334, name: Enhanced Camera 1.4c}
    ini:                                                 # setting edits, made in place
      - {file: NVSE/Plugins/NVSE_EnhancedCamera.ini, key: bUseThirdPersonArms, value: "0"}
  - own: {name: GrimOut, pack: "own/GrimOut 1.7.zip"}    # our mods travel as files (they're ours)
  - order:                                               # load-order rules beyond LOOT's
      after: {"Enhanced Animations 3rd Person Movement": "3rd Person Animation Fixpack"}
      last: [DNWeathers.esp]
  - game_ini:                                            # FalloutPrefs / Fallout.ini
      - {file: FalloutPrefs.ini, section: GamePlay, key: bSaveOnTravel, value: "0"}
  - build: merge_fix                                     # patches made for this exact load order
  - build: conflict_patch
  - build: {patch: delilah_ttw, needs: [Delilah 1.7, YUPTTW.esm]}
  - check: [preflight, overrides]                        # the setup must pass before it's "done"
```

**Step kinds:**

| Step | Does | Undo |
|---|---|---|
| `mod` | finds the download, installs it, replays the `fomod` choices, applies `remove`, `move_out`, `plugins_off` and `ini` | uninstall the mod |
| `own` | installs one of our mods from the recipe's `own/` folder | uninstall |
| `ini` | sets a key in a mod's file, in place (hard-link safe) | the old value is recorded |
| `game_ini` | sets a key in the game's own INI files (the Proton prefix on Linux) | the old value is recorded |
| `order` | load-order rules: `after`, `last` | remove the rule |
| `build` | runs a patch builder (Part 2) on the installed setup | delete the built patch |
| `check` | preflight, the 3-way override check, missing masters | none |

### Where the steps come from: a journal

The recipe shouldn't have to be pieced together later. Every change FOLM makes, or that's made through
FOLM's CLI, is appended to a **journal** (`<FOLM folder>/journal/<profile>.jsonl`, `folm_core/journal.py`; built
2026-11-27): installs, edits, moves, order
changes and patch builds, each with a timestamp and a one-line reason (the mod note). `modlist save --recipe`
turns the journal plus the current profile into a recipe:
- **It skips undone steps:** something installed and later removed doesn't appear.
- **It squashes settings:** an INI key set three times becomes one step with the last value.
- **It flags unrecorded changes:** anything changed outside FOLM (found by comparing the mod folders with
  their downloads) is listed so the player can add it or leave it.

For Personal, the history so far (my notes, mod notes, CHECKLIST.txt, the patch scripts) is turned into
the first recipe by hand once. After that the journal keeps it current.

### Installing a recipe on another PC

1. **Check:** the game version, TTW, xNVSE, and which downloads are found (with Nexus links for the
   missing ones). Nothing installs until everything is there, or the player says to skip.
2. **Install:** run the steps in order, logging each one, and stop at the first failure with a plain
   message. It can resume from that step.
3. **Build the patches**, then deploy.
4. **Check:** preflight, plus the override check against the recipe's own record of what each patch
   should win. A setup that doesn't pass is reported, not hidden.

### Size and sharing

- **Personal recipes** can point at the player's USB backups (`source: usb:...`).
- **Shared recipes** (CoreOut, GrimOut on LoversLab) carry only names and pages, plus our own mods.
  Sexout and other LoversLab files are linked, never bundled.

---

## Part 2: The built-in patcher

### Level 1: automatic patches (from the Personal builders)

- **Merge Fix:** for dialogue topics and form lists that several plugins change, keeps every plugin's
  quests and entries. It walks the load order applying each plugin's own adds and removes.
- **Conflict Patch:** a per-part 3-way merge across these record types:
  - cells, placed references, leveled lists;
  - NPCs, creatures, armor;
  - dialogue lines.

  For each part, the last plugin that changed it wins, and lists are merged entry by entry. Copied
  parents (worlds, topics) are renumbered.
- **When they run:** both rebuild automatically after a deploy whenever the active plugins changed, in
  the right order (Merge Fix, then Conflict Patch). They skip themselves, so neither depends on the other.
- **What they report:** what each patch carries and what it left alone, with the reason ("part not
  understood", "both sides changed the script").

### Level 2: conflicts explained

A **Conflicts** view built from the 3-way override check, in plain words:
- "Delilah undoes YUP's fix to InjuredBoomerSCRIPT."
- "NCR Rearmament and TTW both change this armor's DT; NCR Rearmament wins (it loads later)."
- "Handled by the Conflict Patch" / "accidental copy of vanilla (harmless once patched)" / "needs a choice".

Each item offers a fix: an automatic patch, a rule (Level 3), or keeping it as it is with a note.

### Level 3: patches the player makes

A **rule file** per patch (`patches/<name>.yaml`), written through a guided screen or by hand. FOLM turns it
into a plugin and rebuilds it like the automatic ones.

```yaml
patch: NCR armor keeps TTW DT
rules:
  - record: ARMO falloutnv.esm:0EE693
    take: {DNAM: TaleOfTwoWastelands.esm}          # one part from one plugin
  - record: MESG falloutnv.esm:1009D0
    base: YUPTTW.esm
    add_buttons_from: delilah.esp                  # keep both mods' buttons
  - records: {type: LVLI, from: "Classic Fallout Weapons Remastered.esp"}
    merge_lists: true
  - record: SCPT falloutnv.esm:152E89
    merge_script: [delilah.esp, YUPTTW.esm]        # statement-level merge of the compiled code
```

**What the rules can do,** in the order they'd be built:

| Rule | Safe because |
|---|---|
| `take` a part from a plugin | parts are copied whole and form ids renumbered, as the Conflict Patch already does |
| `merge_lists` (leveled lists, form lists, container items, choices) | entries are merged by form id in 3-way order |
| `base` + `add_buttons_from` / `append_from` | additions go at the end, so the numbers scripts use don't shift |
| `merge_script` | the 3-way merge of compiled statements from `make_delilah_ttw_patch.py`. It refuses when both sides change the same statements, and says so: that case needs the GECK or a human |
| `forward` (undo an accidental copy) | the previous winner's record is copied unchanged |

**Every built patch is checked** before it's installed, the way today's patches were:
- **Structure:** each children group sits right after its parent, and no record points at a missing master.
- **Copied parents:** they match their winners.
- **Merged scripts:** checked both ways. Merged against side A gives exactly side B's changes, and the
  reverse.

### Teaching side

Each rule screen explains what it changes in plain words (the record, the part, which plugin wins and
why). That's also Sunday's lessons: Lesson 1 (records and subrecords) walks through the Conflict Patch.

---

## Build order

1. **The journal** (built 2026-11-27): FOLM records its own changes; `folm journal` shows them, and `folm journal
   note` / `folm journal edit --file --key --old --value --why` writes down hand changes. Still to add: the FOMOD
   choices of each install.
2. **Recipe v2 format, `ini` and `order` steps, `modlist save --recipe`.** Then the first Personal recipe,
   written by hand from the notes.
3. **Move the patch builders into FOLM** (`folm_core/patcher/`), with tests built from small fake plugins
   (`write_test_plugin`), plus auto-rebuild after deploy.
4. **The Conflicts view:** a CLI first (`folm conflicts --explain`), then the GUI.
5. **Rule files,** in this order: `take`, `forward`, `merge_lists`, `add_buttons_from`, `merge_script`.
6. **Recipe install on a second PC:** check, install, resume, build, verify. Test it on a fresh profile
   first.

---

## Part 3: Bug reports

Players (and the user, from another PC) need one easy way to send a useful report about FOLM, Second Wind,
FOLM Camera, GrimOut or our patches. Pieces that exist: `folm crash-report` (what happened in the last
session, with findings) and the GitHub bug-report form (`.github/ISSUE_TEMPLATE/bug_report.yml`).

### "Report a problem" (GUI button and `folm report`)

1. **Ask three short things:** what happened, what you were doing, and does it happen every time?
   Optionally, which mod it's about (FOLM itself, Second Wind, FOLM Camera, GrimOut, a patch).
2. **Collect into one zip** (`FOLM report <date>.zip`, saved where the player can see it):
   - the crash report and its session folder (memory.log, memmap.log, perf CSV);
   - our plugins' logs: secondwind.log (+ last60), folmcamera.log, and nvse.log with the plugin load lines;
   - the load order, the mod list (names and versions only), preflight output, and the patches' build
     reports (what each one carries and leaves alone);
   - the recipe or journal tail, which says what changed since the last good session. That's the single
     most useful thing for "it worked yesterday".
3. **Clean it before it's saved:** replace the home folder path and user name with `~`, and drop the
   email, Nexus/Steam ids, and any key or token that turns up in a log. Then show the player the file list
   and let them remove anything.
4. **Hand it over, never send it:** open the right page for the mod (GitHub issues for FOLM / Second Wind /
   FOLM Camera, the Nexus or LoversLab bug tab for releases) with the title filled in and the steps
   copied, and the player attaches the zip. FOLM doesn't upload anything itself, and nothing personal goes
   into the page's URL.

### Making reports useful

- **Report ids:** each zip has a short id, also written into the logs, so a follow-up can name it.
- **Versions everywhere:** each of our plugins writes its version and build date at the top of its log,
  so a report always says which build it was.
- **Known problems first:** before writing a report, FOLM checks the findings against a known-problems
  list shipped with FOLM (for example "Out of memory after reloads: see Second Wind"). The player sees the
  fix right away and may not need to report at all.
- **Reproduce kit:** for patch bugs, the report holds the patch rule files and the records in question, so
  the problem can be rebuilt without the player's whole setup.

### Build order

After the journal (Part 1, step 1), because the report leans on "what changed". The cleaning step and the
file list come first: they're what makes it safe to ask anyone for a report.
