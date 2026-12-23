# Changelog

What changed in each FOLM release. The newest is on top.

## 1.4.5

A hotfix for a bug report on the Nexus page. Thanks!

- **Regional Steam copies work, such as the Polish/Czech/Russian New Vegas.** That copy has its own Steam ID
  (22490, not 22380). FOLM always used the global one, so Play failed with "No licenses", and the load order and
  INI changes went into Proton files the game never reads. FOLM now reads the ID from Steam's own files, and
  finds the game when a regional copy uses another folder name. Already set up? Press ▶ Play or Deploy once: FOLM
  moves everything to the right place.

## 1.4.4

A hotfix for the first Steam Deck bug report, from the FOLM Discord. Thanks!

- **Flatpak: Windows installers open on Wayland desktops.** On a Wayland desktop FOLM's Flatpak got no X11
  display, and Wine can't open a window without one: the TTW installer quit after a few seconds with no window.
  The Flatpak now always gets X11 access. FNVEdit, xLODGen and the GECK run through Wine too, so this covers
  them as well. (The AppImage doesn't use this permission.)
- **An installer that fails says so.** FOLM said "cancelled, or it saved somewhere other than the game folder"
  even when the installer had stopped with an error. It now shows the exit code and what Wine said, and when
  the Flatpak has no X11 display it says that before starting the installer.

## 1.4.3

A hotfix for one bug report from the NVForever Discord. Thanks!

- **NVForever: a home folder moved in NVForever's launcher is followed.** NVForever 0.10's launcher can move
  its home (saves, settings, mods) to another folder. FOLM kept using the old default folder and started
  NVForever there, so FOLM's mods only showed up when FOLM started it; started from Steam or on its own,
  NVForever used the moved home and showed none of them. FOLM now finds the home the same way NVForever
  does: `NVFOREVER_HOME` if set, else the folder the launcher chose (`home-location.txt`) when it exists,
  else the default. After updating, press ▶ Play in FOLM once so it puts your mod list in the moved home.
  (The Flatpak can only follow a home inside your home folder, /media or /mnt.)

## 1.4.2

A hotfix for two bug reports from the FOLM Discord. Thanks for both!

- **The Tale of Two Wastelands installer stopped with "BASS Init error"** when FOLM ran it (AppImage and
  running from source; the Flatpak wasn't affected). FOLM runs Windows installers in a sandbox, and that sandbox
  had no sound at all; TTW's installer needs a sound device to start. The sandbox now gets the sound server's
  connection and the sound devices, and nothing else.
- **FOLM stayed locked after ▶ Play**, even after the game closed, and couldn't be closed (AppImage). While FOLM
  watches the game for crashes its window is locked, and if it never spotted the game it kept waiting, up to
  30 minutes while Steam looked busy; 1.4.1's "don't close FOLM mid-job" guard then refused to close it too.
  Now a **Stop watching the game** button in the status bar unlocks FOLM at once (the game keeps running), and
  closing FOLM during the watch just ends the watch.

## 1.4.1

Fixes found by reports and a full review of FOLM after 1.4.0.

### NVForever
- **The Flatpak started NVForever without your mod list.** NVForever made an empty home of its own inside the
  Flatpak's sandbox and started with the plain game. FOLM now tells NVForever where its home is every time it
  starts it.
- Mods ticked in NVForever's own launcher now load when ▶ Play starts the game directly too.
- **A newer NVForever release unpacked next to the old one is used**, even when FOLM remembered the old folder.
  FOLM also reads the version NVForever's own updater records, so a folder updated in place counts as the newer
  release.
- **An update that stopped part-way is noticed:** ▶ Play warns and says how to finish it.
- **If NVForever stops right after ▶ Play, FOLM shows why** instead of saying it started. In the Flatpak, a FOLM
  window left open across a graphics driver update can't start the game; FOLM now says to close and reopen it.

### Lutris, Bottles and plain Wine
- **plugins.txt and the game's INIs are found in any Wine prefix**, not only Steam's: FOLM finds the prefix from
  a game folder inside it and the right user folder in it.
- **Settings → Folders → Choose plugins.txt…** points FOLM at plugins.txt by hand for any other setup
  (`folm.py plugins-txt FOLDER`, and `plugins-txt auto` to go back).
- Deploy says so when the prefix's user folder isn't there yet.

### Mods and deploy
- A FOMOD installer can no longer write outside its mod's folder or copy files from outside its archive.
- Mods on another drive (copied, not linked): files of a mod that changed or was removed now come out on undeploy.
- Archives with "Error" in their name (such as Weapon Error Fix) install.
- plugins.txt is written in the encoding the game reads, so plugins with accented names stay active.
- FOLM no longer writes a stub Fallout.ini before the game has made its own.
- A game with a lowercase `data` folder no longer gets a second `Data` folder.
- Importing a New Vegas or Fallout 3 profile from Mod Organizer 2 keeps its plugins on.

### The window
- Closing FOLM during a deploy or install is refused until the job ends (it used to stop FOLM halfway).
- F9, dropping a file or a download's Install can no longer start a second job on top of a running one.
- Deploy and profile-switch output reaches the Log tab.
- Optimize and Sort before setup offer setup instead of an error.
- An error in a FOMOD dialog can no longer leave the install hanging.

### Flatpak
- Can see a Flatpak install of Steam (`~/.var/app/com.valvesoftware.Steam`).

## 1.4.0

### New
- **Import from Mod Organizer 2** (Settings → Folders → Import from MO2…, or `folm.py import-mo2`): an
  MO2 profile becomes a new FOLM profile, with its mods in MO2's order, on/off, separators as tags, MO2's
  Overwrite and plugin ticks. Files are hard-linked on the same drive (no extra space); MO2's folder is only
  read, never changed.
- **NVForever's launcher and FOLM share one mod list.** Deploy links every mod folder of the profile into
  NVForever's mods folder and writes the launcher's `mod-order.txt` (FOLM's order, on/off ticks; mods
  installed with the launcher keep their place). Turning mods on or off, moving them or changing the plugin
  list in the launcher comes back into FOLM's profile when you return to FOLM or deploy.
- **▶ Play in the NVForever edition opens NVForever's launcher** (news, settings, Mods page, Play), when the
  release has one; otherwise it starts the game straight away as before.
- **The Flatpak runs the TTW installer** end to end (tested: TTW 3.4 installed from the Flatpak, same
  content as an earlier install), and **old FOMM script installers** such as BOG: with no Mono on the PC,
  Proton's own wine-mono compiles and runs the script, sandboxed.
- **Settings → Folders:** **Change game folder…** (the game moved to another Steam library, or FOLM found
  the wrong one; mods and profiles stay, the mods come out of the old folder first) and **Move FOLM's
  folder…** (mods, profiles, downloads and tools to a bigger drive: instant on the same drive, a copy with a
  free-space check on another, then FOLM offers to delete the old copy). NVForever's links follow the move. If
  the moved folder's drive isn't plugged in, FOLM says so at start instead of starting empty. From a terminal:
  `folders` shows all three; `folders game|move|nvforever FOLDER` changes one. New FAQ entries explain each.
- **Memory guard for NVForever:** a game stuck taking memory used to fill the RAM and swap until the whole PC
  froze and had to be switched off. While FOLM runs, it now closes the game first, when the game takes more than
  the PC's RAM less 1.5 GB for the desktop, or when the PC is nearly out of RAM for 3 seconds. You lose what you
  did since your last save, not the PC. A desktop notification and `folm-memory-guard.log` in NVForever's folder
  say why. (The original game is 32-bit and stops at about 4 GB, so it can't do this.)
- **⚙ Profiles** (new, rename, delete) next to the Profile box is now a proper button like Deploy and Play;
  it was easy to miss.

- **Mod lists rebuild a setup exactly.** Each mod's FOMOD answers are saved and replayed, and each download's
  exact size picks the right file when two share a name. Load-last plugins and handled warnings travel with the
  list, and `--from` can be given several times (Downloads plus a USB drive).
- **Mods installed with NVForever's launcher show in FOLM's mod list,** greyed, with the launcher's ticks, under
  "From NVForever's launcher". FOLM leaves them to the launcher.
- **NVForever script check:** `folm.py nvforever --check-scripts` runs NVForever's own script tool over the
  profile and names each mod whose scripts won't run there yet.
- **NVForever with TTW:** the pre-Play check warns when NVForever's new game isn't set to TTW's start, and names
  New Vegas script files left in Data that NVForever would run.
- **Health check:** right-click a requirement to stop naming it for that mod (`folm.py requires MOD --not-needed
  REQ`). "Shared files" lines say whose skeleton and body meshes win (information, never a warning). The Overwrite
  area is shown again.
- **Update check finds renamed downloads,** by exact size, or else by Nexus's own file name.
- **Overwrite:** "Set aside old copies" (`folm.py overwrite --set-aside-old`) moves stale copies to backups.
- `folm.py move --before`.

- **The window no longer freezes while it refreshes on a big setup.** Reading the mods' files (conflicts, load
  order, Overwrite, changes not deployed yet) runs in the background and the lists fill in when it's done; the
  selected mod stays selected. Several refreshes asked for at once become one read.

### Fixed
- **Deploy could leave the game folder empty.** Undoing FOLM's NVTF.ini edit crashed when a purge had already
  removed its folder, which stopped the deploy halfway.
- **Overwrite kept stale builds:** a mod rebuilt in its folder was taken for a tool's edit. Deploy now sets aside
  copies identical to a mod's own.
- **A cut-off undeploy no longer catches the game's own masters into Overwrite.** The next run recovers it.
- **Turning off an override-only patch** (merge and conflict patches) no longer needs `--force`: a plugin with no
  records of its own can't break a save.
- **Readme files are no longer file conflicts.** A mod list install checks requirements once at the end, not after
  every mod.
- **The conflict scan is 8× faster** with nothing deployed.
- **NVForever: a removed mod's plugins stayed ticked** in NVForever's plugin list, with no file behind them.
- **NVForever:** plugins in FOLM's mod folders were skipped (TTW loaded as plain New Vegas, stuck at the
  Vit-o-matic); a turned-off mod's plugins stayed active.
- `folm.py health` runs again.
- **Cleaning a plugin no longer hangs on xEdit's developer message.** That window waits for a click, so
  a clean that should close by itself sat there until someone came back to the PC.
- **The low-memory save could miss a quick save.** If the game saved before FOLM's watcher first looked, FOLM
  never noticed and gave up after ten minutes.
- **Stopped installs no longer leave temporary folders behind.** FOLM clears day-old ones when it starts.
- **NVForever: files in Overwrite never loaded.** Files FOLM caught or a tool made (xEdit, LOD) now reach NVForever too,
  after every mod, whether Play opens NVForever's launcher or starts the game.
- **NVForever: changing the plugin order in its launcher lost turned-off mods' places.** Their plugins now keep their
  spot for when the mod is turned back on.
- **NVForever's mod list kept rows for mods that were gone,** at the top, after a profile switch, a rename or a
  removal; and a mod installed with NVForever's launcher that shared a FOLM mod's name lost its row.
- **NVForever's mods stopped loading after moving FOLM's folder** when the path went through a linked folder.
- **Switching to another FOLM folder left the mods in the game,** where the other folder's next deploy took them for
  game files. They now come out first.
- **Moving FOLM's folder to another drive could run out of space** because linked copies became full copies. They
  stay linked now.
- **Conflicts missed the game's own files** when the game's Data folder is a link to another drive.
- **A stale Overwrite copy could pass for your own edit after a mod update,** because archives keep their own file
  dates. FOLM now also looks at when the update was installed.
- **Old FOMM installers without 32-bit support** now say what's missing instead of an empty compile error.
- **The FNV BSA Decompressor said "8GB is required" on a disk with plenty of room.** Windows tools saw the
  game through drive Z:, whose root is the sandbox's own small in-memory folder, so free-space checks failed.
  Each game folder now gets its own drive (G:, H:, ...), and the tool measures the real disk.
- **The 4GB patch after a Steam verify:** FOLM can't re-apply it, and now says so: the pre-Play error and the
  FAQ give the steps to run the Linux patcher by hand.
- **Command line:** a question with nothing to type into (a script) is now a clear message, not a crash.
- **Flatpak:** Windows tools started in FOLM's own folder they can't see (they quit at once); no sound device
  (TTW's installer stopped with "BASS Init error"); tools that write next to the game's exe got a read-only
  folder (TTW: libvorbisfile.dll); while TTW installs, the other game's deployed mods come out (Wanderer's
  patched DLC files broke TTW's patching with XD3_INVALID_INPUT). The local Flatpak build had no app-menu
  entry.
- **FOMM scripts:** a missing INI key reads as an empty value, as in FOMM (BOG's archive invalidation page
  crashed on it).
- **BAIN wizards, tried on a real one** (Wrye Bash's BAIN Wizard Demo, 1,157 lines): "simple" packages
  (files at the top with a `Wizard.txt`, no numbered folders) now run their wizard instead of installing
  every plugin; the wizard's own `Wizard.txt` and `Wizard Images` aren't installed; a commented-out line
  ending in `\` no longer swallows the next line; a broken line only stops the wizard if it's reached;
  `EditINI('a.ini', ...)` call style, unset names, `int()`/`float()` of text and `CompareNVSEVersion` (and
  the other games' names) work as in Wrye Bash.

## 1.3.0

### New
- **NVForever edition.** NVForever, the open-source New Vegas engine, is a third edition next to Courier and
  Wanderer, with its own mods and profiles, because many older mods need DLLs it doesn't load. Its mods are
  never put in the game folder: ▶ Play writes NVForever's plugin list and starts it with each mod folder as a
  mod layer. Mods that only work as DLLs are installed but left off and greyed out; built-in ones are marked.
- **BAIN wizard scripts.** Packages with a `wizard.txt` now ask their questions and install what you pick
  (packages, plugins, INI settings, notes). A script FOLM can't run falls back to the package list.
- **A Flatpak of FOLM** (`packaging/flatpak/`), alongside the AppImage. Not on Flathub yet.
- **`doctor` says more:** your distro and Steam, folders FOLM can't open (with the exact fix in the Flatpak),
  whether hard links work, and two tools it uses but never checked (`pgrep`/`ps`, `xdg-open`).
- **A thank-you on first start.** The first time FOLM opens, it thanks you and links to the Posts section
  of FOLM's Nexus page for ideas and recommendations, asks you to share FOLM with other Linux players, and
  says what's next (The Elder Scrolls; a fully modded Skyrim after a PC upgrade). It shows once, never again.
- **The low-memory save says so in the game.** When FOLM has the game save itself because its memory
  is nearly full, a message in the corner of the screen now tells you ("memory nearly full, so your
  game was saved"). The desktop warning was easy to miss in fullscreen.
- **A plugin on its own installs as a mod.** Some sites offer an update as just the `.esp`; FOLM
  used to refuse it because it isn't an archive. It now installs as a mod of its own.

### Fixed
- **Flatpak, Snap and Debian-packaged Steam.** FOLM only looked in `~/.local/share/Steam` and needed the
  `steam` command; it now finds the game with any of them and starts it the matching way.
- **No missing-master error for a plugin you turned off.** A mod that ships two versions of a plugin
  (one for a mod you don't have) no longer blocks Play when you turn the unneeded one off. The
  reverse is now caught: an active plugin whose master you turned off is reported before you play.
- **A mod file removed while deployed no longer turns into a "game file".** If a mod's file was
  replaced or taken out while the mod was deployed (a reinstall, or removing one file from a mod),
  the old copy stayed in the game folder and the next deploy backed it up as if it were an original
  game file; undeploying would then put it back. FOLM now remembers exactly which file it placed.
- **A game file's backup is never overwritten.** If something stands where a backed-up game file
  belongs, it is set aside in `displaced/` and the original backup is kept.

## 1.2.0

The start of the memory project: FOLM now watches the game's 4 GB, warns before it's full and saves
the game for you. The plan is in `docs/memory-project/`.

### New
- **Updates window.** **Check for updates** now opens a window with every mod in your profile in three
  branches: needs an update, up to date, and can't be checked (with why). Every row has a link you can
  click: the mod's Nexus files page; for mods that didn't come from Nexus, their home page, LOOT's link
  for one of their plugins, or a Nexus search. Mods FOLM made on your PC (Generated LOD, Overwrite) are
  marked as nothing to download.
- **Move plugins in the load order.** Right-click a plugin in the Plugins tab: load it earlier or later,
  or keep it at the end of the load order (for mods that must load last, like a weather overhaul). It
  stays last after you add more plugins; undo works for it too.
- **Crash reports read Second Wind's heap log.** With the measuring build of NVHR (the first piece of
  Second Wind, built from NVHR's open source), the report says how big the memory request was that failed
  and how big the largest free gap in the game's 4 GB was, with how full each of NVHR's pools got.
  With Second Wind's v3 build it also says how many big requests its reserve caught, and shows who
  held the 4 GB (NVHR, DLLs, mapped files, the rest). With v4 it knows when the game quit normally, so a
  session where the reserve caught requests and the game then closed isn't reported as a crash.
- **Mod lists.** Settings tab → **Install a mod list…** reads a `.folmlist` file, finds its mods in your
  downloads folder, shows what's missing (with links to the Nexus pages) and installs the rest in order,
  including the list's clean-up steps (removing files, turning plugins off, notes). **Save this profile as
  a mod list…** writes your own. Command line: `folm.py modlist check|install|save`.
- `lists/ttw-lod.folmlist`: the LOD resources from the Viva New Vegas guide, for Tale of Two Wastelands.
- **Memory gauge.** New Vegas and Fallout 3 are 32-bit: they get 4 GB, however much RAM your PC has,
  and crash when it's full. While you play, FOLM now measures how full those 4 GB really are (a tiny
  read-only helper asks the game's own Wine) and warns you on the desktop before they run out: once
  when it's nearly full ("save soon"), again just before ("save now"). The crash report shows how the
  memory filled up, with a line every 10 minutes.
- **FAQ and Resources tabs.** Questions and answers about FOLM and modding, and links to the community's
  guides for New Vegas and Fallout 3 (Viva New Vegas, The Best of Times, TTW…), the tools mods need
  (xNVSE, FOSE, the 4GB and Anniversary patchers, the BSA decompressors) and modding tools (GECK Extender,
  BSArch, Wrye Flash, NifSkope, Blender's NIF addon, GIMP…), plus the GECK Wiki and xEdit's docs. Click a
  category to open it, then a topic to read it; the search box finds topics by any word.
- **Personalize** (Settings tab → Personalize…): FOLM's colors (text, background, highlight, category
  names, the selected tab) and font, shown live as you change them. Any color can be one of your game's
  own: FOLM reads the Pip-Boy and HUD colors you picked in the game. The **Pip-Boy** look uses your HUD
  color for the mod list's categories and your Pip-Boy color for the selected tab, and follows when you
  change them in the game.
- **Rename and delete profiles in the window** (the new **Profiles** menu, next to the profile list). A
  renamed profile takes its caught files along. Deleting a profile never deletes its
  saves or mods, and files it caught become a staged mod ("Caught files from …") instead of being lost.
  Command line: `folm.py profile rename OLD NEW`.
- **Tool versions** in the Tools tab (like FNVEdit 4.1.5f, xLODGen 4.1.5o), with a link to each tool's
  page to compare with the newest. xLODGen shows its beta number (like beta 132) when the download's name has it.
- **Fix for crackling sound** (Settings tab, on by default). Under Linux the game's sound can crackle when
  the PC is busy, like in a big gunfight. FOLM gives the game a bigger sound buffer
  (`PULSE_LATENCY_MSEC=60` in its Steam launch options), quietly, the next time Steam is closed when you
  press ▶ Play or open FOLM. Launch options you typed yourself are kept; turn the setting off and FOLM
  takes out only what it added.
- **⚡ Optimize** (toolbar): the fixes for problems nearly everyone has playing on Linux, in one window,
  each explained in plain words, with **Turn on all recommended**: crackling sound, borderless window
  (alt-tab under Proton), the 120 FPS cap (physics) and **GameMode** (new: full CPU speed while the game
  runs, when GameMode is installed and allowed to change the CPU speed; added to the game's Steam launch
  options like the sound fix). Left
  out on purpose: what Proton and DXVK already fix by themselves (Proton lets every 32-bit game use 4 GB).
  The FPS cap stays at 120, not your screen's refresh rate: tested on a 60 Hz screen without V-Sync, a
  60 cap made the game stutter. **One copy of each texture** (New Vegas, with NVTF, in a window) turns on NVTF's
  `bUseDefaultPoolForTextures`, which NVTF's own notes say texture mods need: the game stops keeping a
  second copy of every texture inside its 4 GB. FOLM writes its own copy of NVTF.ini on deploy, so the
  mod's file is never changed, and Undeploy puts the mod's back.
- **The game saves itself when its memory runs low** (New Vegas, with JIP LN and xNVSE 6.2.1 or newer).
  At the memory gauge's first warning, FOLM asks the game to save and gives the save its own name, like
  `FOLM_LowMemory_2026-11-21_21-04`. If a crash follows, you lose minutes, not an hour, and a crash in
  the middle of that save can only hit that one file, never your other saves. It never saves in menus
  (dialogue, the Pip-Boy); if it can't save within ten minutes, FOLM tells you to save yourself. It works
  through a small script FOLM adds on deploy and removes on undeploy. On by default; the Settings tab to turn
  it off.
- **Essentials in the 🩺 Health check:** xNVSE, the 4GB Patcher, JIP LN, NVTF and the BSA Decompressor
  (FOSE, the Anniversary Patcher and the FO3 BSA Decompressor for Fallout 3), each shown as installed or
  with a link to get it (double-click). The FAQ's new **Essentials** section says why each matters and
  which FOLM features use them. The low-memory save setting now says when it can't work here and why
  (e.g. "needs JIP LN") instead of being skipped silently.
- **FAQ: why start the game from FOLM.** ▶ Play is what runs the checks, the memory gauge, the
  low-memory save and crash reports; starting from Steam skips them.
- **FOLM's logo** at the left of the toolbar (hover it for the version). The window has always had the
  logo as its icon; on Cinnamon, add "Menu" to the left of the title bar buttons (System Settings →
  Windows → Titlebar) to see it in the title bar too.
- **Check for updates** (Tools tab, or `folm.py updates`): tells you when a newer FOLM is out, and which
  of your Nexus mods have a newer file on their page, with a link to it. FOLM reads which file you
  installed from the download's name, so it compares against that exact file. It only goes online when
  you press the button.

- **Search the mod list** (Ctrl+F): type any words and only mods with all of them in their name, type,
  tags or notes stay, under their category headings. Esc clears it. Dragging waits until the search is
  cleared, so a drop always lands where it looks.
- **Undo (Ctrl+Z) and redo (Ctrl+Y)** for the mod list: turning mods and plugins on or off, moving,
  sorting, removing, categories and notes, up to 50 steps.
- **Saves tab, with the profile as the selector:** every save, checked against the profile you've
  picked: green when all its plugins are on there, red when some are missing, with the profile it does
  fit. It follows along as you switch profiles or turn mods on and off, before you deploy. Double-click a
  save for its own window: every plugin in the order the save was made with, whether it's on now, off
  but installed (and as which mod) or not installed, and a link to get it: the Nexus page of the mod you
  installed it from, LOOT's link for that plugin, or a Nexus search for its name.
- **No more separate save folders per profile.** Every profile saves in the game's one Saves folder (the
  setting never reached the game here anyway, and copies of one playthrough spread over folders only
  take space); the Saves tab does the job instead. A profile's old saves folder is left where it is.
- **New downloads:** when a mod file lands in your Downloads folder (or a library folder), FOLM offers
  to install it at the bottom of the window. It only asks; turn it off in the Settings tab.
- **A newer version of a mod updates it in place** for mods not from Nexus too: installing "My Mod v3"
  over "My Mod v2" offers Update, keeping its place, on/off state, notes and tags. Versions like v3, 1.2
  or 10.05b count; plain numbers don't, so "Part 1 of 2" and "Part 2 of 2" stay two mods.
- **Shortcuts:** F9 ▶ Play, F5 refresh, Ctrl+F search, Ctrl+Z / Ctrl+Y undo and redo, Delete removes the
  selected mod (it asks first, and Ctrl+Z brings it back), Space turns it on or off.
- **Right-click a mod** for its Nexus page and the file you installed it from.
- **Settings is a tab now**, next to Tools, instead of a drop-down on the toolbar: every setting is
  shown at once, with the FPS cap as a list to pick from, and the mod list and Personalize buttons below.

### Fixed
- **Fewer false "needs" notes before Play.** A requirement whose author note says it's "only required for"
  some setups (like "Only required for FNV version" on a TTW install) no longer stops you at ▶ Play.
- **Updating a deployed mod no longer keeps the old version in the game.** The old version's files were
  still linked into the game folder; the next deploy took them for your own edits and kept them in
  Overwrite, where they won over the update. An update now takes the old files out of the game first.
- **FOLM looked for saves in the wrong folder.** With "separate saves per profile" on, it looked in
  `Saves\<profile>`, but the game kept saving in `Saves\`, so the "your saves use this mod" question and
  the save checks before ▶ Play saw no saves. FOLM now reads the saves folder the way the game does.
- **Ticking a mod with the keyboard (Space) could crash the window**: the list was rebuilt while Qt was
  still handling the key. It's rebuilt right after instead.
- **FOLM froze ("Wait or Force Close") when you clicked back into its window.** Every click rescanned all
  your mods' files, which takes seconds on a slow PC and longer while Steam starts. It now only refreshes
  when something really changed.
- An error box ("FOLM hit an error") when the command line changed a setting while the FOLM window was
  open: the window could read the profile file while it was half written. FOLM now writes it in one step.
- **Fewer false "needs" warnings before Play.** Requirements that aren't something the game loads are
  no longer reported: the GECK and xEdit (for making mods), guides (instructions, not downloads), and
  FNVLODGen/xLODGen once you've made a Generated LOD. "Soft requirement" and "recommended" notes count as
  optional. On a full TTW LOD setup this took the list from ten warnings to none.
- **Fallout 3 crash watching.** The crash watcher only ever looked for New Vegas's program, so it never
  saw Fallout 3 start; it now looks for the right game.
- **Crash reports spot out-of-memory crashes.** When the game runs out of its 32-bit memory (4 GB, however
  much RAM the PC has), the report now says so first, with what to cut down. It no longer lists every DLL
  the game had loaded as "files named in the crash log", and the memory log now records the game's own
  memory use too.
- **The crash watcher waits for Steam's game launcher.** It gave up three minutes after ▶ Play, so when
  you took longer in New Vegas's launcher, the session had no memory gauge, warnings or crash report.
  It now waits as long as Steam is still starting the game.
- **The memory gauge works beside the real game.** It took over a setting that only works inside the
  game's own process, and quit at once. Its warnings now go by how much of the 4 GB is really in use:
  the Heap Replacer sets aside nearly all of the 4 GB at the start, so "free" was near zero in a
  perfectly healthy game and would have warned straight away.
- **Deploy notices new settings.** A setting that's new in an update (like the low-memory save) now
  makes Deploy show "Game settings changed", so it's put into the game on the next ▶ Play instead of
  waiting until you change something else.
- **The window is much faster with big mod setups.** The conflict scan rebuilt its list of the game's
  files once for every mod file, so it slowed down as mods grew (17 seconds per refresh with TTW and
  generated LOD). It now scans once per refresh, and the LOOT masterlist is read once instead of every
  time: about 1.3 seconds for the same setup.

### Project
- **A new goal: let New Vegas breathe** instead of crashing when its 4 GB are full. The research report
  and the step-by-step plan are in `docs/memory-project/`. A Windows edition is planned.
- FOLM is actively developed again (the README said it wasn't maintained).
- Credits now include the tools and projects FOLM runs on or builds on.

## 1.1.1

### New
- **AppImage: FOLM is now one file.** Download `FOLM-1.1.1-x86_64.AppImage`, make it runnable and
  double-click it. It brings its own Python, Qt and 7-Zip, so there's no setup script, no Python
  environment and no 7-Zip to install. Only Steam and the game are needed. The command-line tool is
  inside too: `FOLM-1.1.1-x86_64.AppImage --cli doctor`.
- **⚙ Settings → Add FOLM to the app menu.** If you move the AppImage or download a newer one, the
  menu entry follows the one you opened last.
- **7-Zip 26.05 comes with the AppImage** and is used first. It opens RAR files that Ubuntu's older
  p7zip build can't.
- **Release builds on GitHub:** tagging a version builds the AppImage, with a `.sha256` file to check
  the download, from pinned and checksum-checked parts.

### Removed
- **Nexus sign-in and "Mod Manager Download" links.** Nexus only allows apps it has registered to use
  players' personal API keys, and FOLM isn't registered. Download mods with Nexus's normal **Manual
  download** button and drag the file onto FOLM, as before. The requirement check still reads each
  mod's Nexus page (public data, no account needed).
- **Updating from 1.0:** FOLM gives Nexus links back to the app that had them before you set up FOLM,
  removes its link handler, and deletes the API key it had stored. Nothing else changes: your
  profiles, mods and game setup stay exactly as they were.
- The `nexus-login`, `nexus-logout` and `nxm` commands, and `make-shortcut.sh --nexus`.

### Notes
- 1.1.0 was never released. Its AppImage work is part of 1.1.1.

## 1.0.0

First public release: a Linux mod manager for Fallout: New Vegas (with Tale of Two Wastelands) and
Fallout 3, covering installers of every kind, hard-link deployment that undoes exactly, LOOT sorting,
the health check, crash reports and the Tools tab (GECK, xEdit, xLODGen). See the README.
