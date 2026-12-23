"""manager - the FOLM engine API shared by the command line (folm.py) and the app (folm_gui.py).

Everything here returns data or raises FolmError; nothing prints or exits, so a
GUI can call it directly and show results however it likes.
"""

import contextlib
import functools
import json
import os
import re
import shutil
import subprocess
import struct
import tempfile
import threading
import time

from . import archive as archive_mod, deploy as dep, detect, fomod, loadorder, wineprefix

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEAM = os.path.expanduser("~/.local/share/Steam")
# Where Steam keeps its files, by how it was installed: Valve's package and most distros, the ~/.steam
# link, Debian/Ubuntu's steam-installer, the Flatpak (com.valvesoftware.Steam), the Snap.
STEAM_ROOTS = ("~/.local/share/Steam", "~/.steam/steam", "~/.steam/debian-installation",
               "~/.var/app/com.valvesoftware.Steam/.local/share/Steam",
               "~/.var/app/com.valvesoftware.Steam/data/Steam", "~/snap/steam/common/.local/share/Steam")
FLATPAK_STEAM = "com.valvesoftware.Steam"
OVERWRITE = "Overwrite"
EDITIONS = ("courier", "wanderer", "nvforever")
# The game each edition plays: NVForever runs New Vegas (and TTW) in its own engine, so LOOT, Nexus and the
# base plugins are New Vegas's; its mods, profiles and folders are its own.
GAME_OF = {"courier": "courier", "wanderer": "wanderer", "nvforever": "courier"}

# Mod list sections, in load order. "Sort mods" arranges by these. The order follows
# the community-standard New Vegas guide structure (Utilities, Bug Fixes, User Interface,
# Content, Gameplay, Visuals), with TTW / the base game first and our own mods after.
CATEGORIES = ["Base game & TTW", "Utilities & engine", "Bug fixes", "UI & menus",
              "Content", "Gameplay", "Visuals", "Our mods", "Other"]
TAG_CATEGORY = [("ours", "Our mods"), ("visuals", "Visuals"), ("gameplay", "Gameplay"),
                ("ui", "UI & menus"), ("fixes", "Bug fixes"), ("engine", "Utilities & engine"),
                ("ini", "Utilities & engine"), ("ttw", "Base game & TTW")]
BASE_PLUGINS = {"falloutnv.esm", "fallout3.esm", "taleoftwowastelands.esm"}


class FolmError(Exception):
    pass


def home():
    """FOLM's own folder: FOLM_HOME, else where the player moved it (Settings → Folders), else ~/Games/FOLM."""
    from . import location
    return location.home()


def _undeploy_all(log):
    """Take every edition's mods out of its game (deployed files are links into FOLM's folder)."""
    for ed in EDITIONS:
        m = Manager(ed)
        if m.ready and m.deployed:
            if not m.nvf and wineprefix_busy(m):
                raise FolmError("The game (or another Wine program) is still running. Close it, then try again.")
            log(f"Taking {ed}'s mods out of the game first…")
            m.undeploy(log)


def use_home(new, log=print):
    """Use another folder that already holds a FOLM setup. This folder's mods come out of the game first:
    the other folder has no record of them, so its next deploy would take them for game files."""
    from . import location
    _undeploy_all(log)
    location.remember(new)
    return {"new": new}


def move_home(new, log=print):
    """Move FOLM's folder (every edition's mods, profiles, downloads, tools) to `new` and use it from now on.
    Every edition's mods come out of its game first (deployed files are links into FOLM's folder), and
    NVForever's links into FOLM's mods follow the move. Play puts the mods back. Returns location.move()'s
    result ({"copied", "old", "new"}); after a copy to another drive the old folder is still there."""
    from . import location, nvforever
    old = home()
    new = os.path.abspath(os.path.expanduser(new))
    why = location.check_move(old, new)
    if why:
        raise FolmError(why)
    _undeploy_all(log)
    try:
        r = location.move(old, new, log=log)
    except location.MoveError as e:
        raise FolmError(str(e)) from e
    n = nvforever.retarget_links(os.path.join(old, "nvforever", "mods"), os.path.join(new, "nvforever", "mods"))
    if n:
        log(f"Pointed NVForever's {n} mod link(s) to the new place.")
    return r


def wineprefix_busy(m):
    from . import wineprefix
    try:
        return wineprefix.prefix_busy(m.data["prefix"])
    except (KeyError, OSError):
        return False


def game_info(edition):
    with open(os.path.join(HERE, "games", GAME_OF.get(edition, edition), "game.json")) as fh:
        return json.load(fh)


def steam_roots():
    """Steam's own folders on this PC (any way it was installed), each once even when linked."""
    out, seen = [], set()
    for r in STEAM_ROOTS:
        p = os.path.expanduser(r)
        if os.path.isdir(os.path.join(p, "steamapps")):
            real = os.path.realpath(p)
            if real not in seen:
                seen.add(real)
                out.append(p)
    return out or [STEAM]


def steam_libraries():
    """Every steamapps folder: each Steam root's own, then the library folders it lists."""
    libs, seen = [], set()

    def add(p):
        real = os.path.realpath(p)
        if real not in seen:
            seen.add(real)
            libs.append(p)
    for root in steam_roots():
        add(os.path.join(root, "steamapps"))
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.exists(vdf):
            with open(vdf, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for m in re.finditer(r'"path"\s+"([^"]+)"', text):
                add(os.path.join(m.group(1).replace("\\\\", "\\"), "steamapps"))
    return libs


def in_flatpak():
    """True when FOLM itself runs as a Flatpak (it can't see the PC's processes or run its programs)."""
    return os.path.exists("/.flatpak-info")


def steam_command(app):
    """The command that asks Steam to start a game: the steam program, else the Flatpak Steam, else the
    steam:// link (desktop portal / xdg-open: works from inside FOLM's own Flatpak too)."""
    steam = shutil.which("steam")
    if steam and not in_flatpak():
        return [steam, "-applaunch", str(app)]
    if shutil.which("flatpak") and not in_flatpak() and subprocess.run(
            ["flatpak", "info", FLATPAK_STEAM], capture_output=True).returncode == 0:
        return ["flatpak", "run", FLATPAK_STEAM, "-applaunch", str(app)]
    opener = shutil.which("xdg-open") or shutil.which("gio")
    if opener:
        return [opener, *(["open"] if opener.endswith("gio") else []), f"steam://rungameid/{app}"]
    return None


def empty_profile():
    return {"mods": [], "plugin_order": [], "disabled_plugins": [], "plugin_last": []}


def _quiet(*a):
    pass


WIZARD_FILES = ("wizard.txt", "wizard images")       # a BAIN wizard's own files: not installed

UNPACK = "folm-unpack-"                 # temporary folders for installs, in the edition folder


def _installdir(lib, app):
    """The folder name (in steamapps/common) Steam keeps for an app in this library, or None."""
    try:
        with open(os.path.join(lib, f"appmanifest_{app}.acf"), encoding="utf-8", errors="replace") as fh:
            m = re.search(r'"installdir"\s+"([^"]+)"', fh.read(20_000))
    except OSError:
        return None
    return m.group(1) if m else None


def steam_app_of(game_dir, usual, unsure=None):
    """The Steam app id of the copy in this folder. Regional copies have their own (New Vegas in Polish, Czech and
    Russian is 22490, not 22380), and Steam starts the game and names its Proton prefix by it. `usual` when
    Steam's files name the folder for both; `unsure` (else `usual`) when they don't say."""
    common, name = os.path.split(os.path.normpath(game_dir))
    lib = os.path.dirname(common)
    if (_installdir(lib, usual) or "").lower() == name.lower():
        return usual
    unsure = unsure or usual
    if os.path.basename(common).lower() != "common":
        return unsure
    try:
        apps = sorted(int(m.group(1)) for m in (re.fullmatch(r"appmanifest_(\d+)\.acf", f) for f in os.listdir(lib)) if m)
    except OSError:
        return unsure
    return next((a for a in apps if (_installdir(lib, a) or "").lower() == name.lower()), unsure)


def find_game(g):
    """(game folder, its steamapps folder) for a game.json, or (None, None): the usual folder name first, then
    the folder Steam lists for the game's other app ids (regional copies)."""
    libs = steam_libraries()
    for lib in libs:
        cand = os.path.join(lib, "common", g["install_dir"])
        if os.path.isdir(cand):
            return cand, lib
    for lib in libs:
        for app in [g["steam_app_id"], *g.get("other_steam_app_ids", [])]:
            name = _installdir(lib, app)
            if name and os.path.isdir(os.path.join(lib, "common", name)):
                return os.path.join(lib, "common", name), lib
    return None, None


class Manager:
    """One edition's setup: game paths, named profiles, staged mods."""

    def __init__(self, edition="courier"):
        if edition not in EDITIONS:
            raise FolmError(f"unknown edition {edition!r}")
        self.edition = edition
        self.game = GAME_OF[edition]
        self.nvf = edition == "nvforever"
        self.dir = os.path.join(home(), edition)
        self.path = os.path.join(self.dir, "profile.json")
        self.data = {}
        self._mtime = None
        if os.path.exists(self.path):
            self._load()
            if "profiles" not in self.data:          # upgrade a v0.1 file
                self.data["profiles"] = {"Default": {k: self.data.pop(k, []) for k in empty_profile()}}
                self.data["active"] = "Default"
                self.save()
            old = os.path.join(self.mods_dir, OVERWRITE)  # early shared Overwrite -> Default's
            if os.path.isdir(old) and not os.path.exists(os.path.join(self.mods_dir, f"{OVERWRITE} [Default]")):
                os.rename(old, os.path.join(self.mods_dir, f"{OVERWRITE} [Default]"))
        self._clear_old_unpacks()

    def _clear_old_unpacks(self, age=86400):
        """Remove unpack folders a stopped install left behind (a day old or more, so another FOLM's
        install in progress is never touched). Older FOLMs named them tmpXXXXXXXX."""
        try:
            names = os.listdir(self.dir)
        except OSError:
            return
        for f in names:
            p = os.path.join(self.dir, f)
            if not (f.startswith(UNPACK) or re.fullmatch(r"tmp[a-z0-9_]{8}", f)) or not os.path.isdir(p) \
                    or os.path.islink(p):
                continue
            try:
                if time.time() - os.stat(p).st_mtime >= age:
                    shutil.rmtree(p, ignore_errors=True)
            except OSError:
                pass

    # ------------------------------------------------------------ state
    def _load(self):
        with open(self.path) as fh:
            self.data = json.load(fh)
        self._mtime = os.stat(self.path).st_mtime_ns

    def sync(self):
        """Re-read profile.json if another FOLM (CLI or app) changed it since we last read/wrote it.
        True if it did."""
        try:
            if os.stat(self.path).st_mtime_ns != self._mtime:
                self._load()
                return True
        except FileNotFoundError:
            pass
        except json.JSONDecodeError:       # caught mid-write by an older FOLM: keep what we have, retry later
            pass
        return False

    @property
    def ready(self):
        return bool(self.data.get("game_dir"))

    def need(self):
        self.sync()
        if not self.ready:
            raise FolmError(f"No {self.edition} setup yet. Run init first.")
        return self

    @property
    def cur(self):
        self.sync()
        return self.data["profiles"][self.data["active"]]

    @property
    def active(self):
        return self.data.get("active")

    def save(self):
        """Write profile.json in one step (a new file swapped in), so another FOLM reading it at the same
        moment never sees it half written."""
        os.makedirs(self.dir, exist_ok=True)
        tmp = f"{self.path}.tmp-{os.getpid()}"
        with open(tmp, "w") as fh:
            json.dump(self.data, fh, indent=1)
        os.replace(tmp, self.path)
        self._mtime = os.stat(self.path).st_mtime_ns

    mods_dir = property(lambda s: os.path.join(s.dir, "mods"))
    manifest = property(lambda s: os.path.join(s.dir, "deployed.json"))
    lo_state = property(lambda s: os.path.join(s.dir, "loadorder-state.json"))
    deploy_state = property(lambda s: os.path.join(s.dir, "deploy-state.json"))
    backups = property(lambda s: os.path.join(s.dir, "backups", "overwritten"))
    overwrite_name = property(lambda s: f"{OVERWRITE} [{s.data['active']}]")
    overwrite_dir = property(lambda s: os.path.join(s.mods_dir, s.overwrite_name))
    @property
    def data_dir(self):
        """The game's Data folder, whatever its case on disk (a "data" folder must not get a twin "Data")."""
        g, name = self.data["game_dir"], self.data["data_dir"]
        if not os.path.isdir(os.path.join(g, name)):
            try:
                name = next((d for d in os.listdir(g) if d.lower() == name.lower()
                             and os.path.isdir(os.path.join(g, d))), name)
            except OSError:
                pass
        return os.path.join(g, name)
    @property
    def plugins_txt(self):
        """The game's plugins.txt: the path set with `folm.py plugins-txt` if any, else the prefix's
        AppData/Local/<game>/plugins.txt (Proton, Lutris or plain Wine layout, see wineprefix.user_dir)."""
        if self.data.get("plugins_txt_override"):
            return self.data["plugins_txt_override"]
        app = os.path.basename(game_info(self.game)["prefix_appdata"])
        return os.path.join(wineprefix.user_dir(self.data["prefix"]), "AppData", "Local", app, "plugins.txt")

    def set_plugins_txt(self, path):
        """Use this plugins.txt (a file, or the folder holding it) instead of the one FOLM finds in the prefix;
        None or "auto" goes back to finding it. Returns the path now used."""
        self.need()
        if path in (None, "", "auto"):
            self.data.pop("plugins_txt_override", None)
        else:
            path = os.path.abspath(os.path.expanduser(path))
            if os.path.isdir(path):
                path = os.path.join(path, "plugins.txt")
            if not os.path.isdir(os.path.dirname(path)):
                raise FolmError(f"There's no folder {os.path.dirname(path)}. Give the plugins.txt file or its folder.")
            self.data["plugins_txt_override"] = path
        self.save()
        return self.plugins_txt

    @property
    def deployed(self):
        if self.nvf:                      # nothing goes into the game: "deployed" = NVForever has the list
            return os.path.exists(self.deploy_state)
        return os.path.exists(self.manifest)

    def mods(self):
        return self.cur["mods"]

    def mod(self, name):
        for m in self.cur["mods"]:
            if m["name"].lower() == name.lower():
                return m
        raise FolmError(f"No mod called {name!r} in profile {self.active!r}.")

    def overwrite_count(self):
        d = self.overwrite_dir
        return len(dep.walk_rel(d)) if os.path.isdir(d) else 0

    def enabled(self):
        names = [m["name"] for m in self.cur["mods"] if m["enabled"]]
        if self.overwrite_count():
            names.append(self.overwrite_name)
        return names

    # ------------------------------------------------------------ setup
    def init(self, game_dir=None, prefix=None):
        g = game_info(self.game)
        # full, clean paths: a relative one would point somewhere else from another folder, and a trailing slash
        # broke the proxy-DLL check (audit, 2026-12-13)
        game_dir = os.path.normpath(os.path.abspath(os.path.expanduser(game_dir))) if game_dir else None
        prefix = os.path.normpath(os.path.abspath(os.path.expanduser(prefix))) if prefix else None
        lib = None
        if not game_dir:
            game_dir, lib = find_game(g)
        if not game_dir or not os.path.isdir(game_dir):
            raise FolmError(f"Couldn't find {g['game']}. Give its folder.")
        app = steam_app_of(game_dir, g["steam_app_id"])
        prefix = prefix or wineprefix.containing_prefix(game_dir) or os.path.join(  # Lutris/Wine: the game's own
            lib or os.path.dirname(os.path.dirname(game_dir)),
                                        "compatdata", str(app))
        self.data.update({
            "edition": self.edition, "game": g["game"], "game_dir": game_dir,
            "data_dir": g["data_dir"], "prefix": prefix, "steam_app_id": app,
        })
        self.data.pop("plugins_txt", None)      # was a Proton-only path; plugins_txt works it out now
        self.data.setdefault("profiles", {"Default": empty_profile()})
        self.data.setdefault("active", "Default")
        self.data.setdefault("library_folders", [])
        os.makedirs(self.mods_dir, exist_ok=True)
        self.save()
        return {"game_dir": game_dir, "prefix": prefix, "prefix_exists": os.path.isdir(prefix)}

    def _true_app_id(self):
        return steam_app_of(self.data["game_dir"], game_info(self.game)["steam_app_id"], self.data.get("steam_app_id"))

    def match_steam_copy(self, log=_quiet):
        """Setups made before 1.4.5 saved the usual Steam id for a regional copy too, so the mods' plugin list and INI
        changes went into a Proton prefix the game never reads. Take them out there and use the copy's own id and
        prefix. A prefix set by hand stays. True if something changed (deploy afterwards)."""
        old, app = self.data.get("steam_app_id"), self._true_app_id()
        if old == app:
            return False
        if not self.nvf and self.deployed:
            self.undeploy(log)
        prefix = self.data.get("prefix") or ""
        if os.path.basename(os.path.dirname(prefix)) == "compatdata" and os.path.basename(prefix) == str(old):
            self.data["prefix"] = os.path.join(os.path.dirname(prefix), str(app))
        self.data["steam_app_id"] = app
        self.data.pop("steam_fixes", None)           # FOLM's launch options were put on the other id
        self.save()
        log(f"Your copy of the game is Steam app {app}: FOLM now starts that one and uses its Proton files.")
        return True

    def change_game_dir(self, game_dir, log=_quiet):
        """Use the game in another folder (moved to another Steam library, or FOLM found the wrong one).
        The mods come out of the old folder first; profiles and mods stay. The Proton prefix is the one
        Steam keeps next to the new folder (steamapps/compatdata). Returns init()'s result."""
        self.need()
        g = game_info(self.game)
        game_dir = os.path.abspath(os.path.expanduser(game_dir))
        if not dep.exists_ci(game_dir, g["exe"]):
            raise FolmError(f"{game_dir} isn't a {g['game']} folder: there's no {g['exe']} in it.")
        if os.path.realpath(game_dir) == os.path.realpath(self.data["game_dir"]):
            raise FolmError("That's the game folder FOLM already uses.")
        if self.deployed:
            if not self.nvf and wineprefix_busy(self):
                raise FolmError("The game (or another Wine program) is still running. Close it, then try again.")
            log("Taking the mods out of the old game folder first…")
            self.undeploy(log)
        old = self.data.get("prefix") or ""
        in_steam = os.path.basename(os.path.dirname(game_dir)).lower() == "common"   # steamapps/common: Steam's
        kept = None if in_steam or os.path.basename(os.path.dirname(old)) == "compatdata" else old  # else a hand-set one stays
        r = self.init(game_dir=game_dir, prefix=wineprefix.containing_prefix(game_dir) or kept)
        log(f"Game folder is now {game_dir}.")
        if not r["prefix_exists"]:
            log(f"⚠ No Proton files next to it yet ({r['prefix']}): start the game once from Steam.")
        return r

    # ------------------------------------------------------------ mods
    @staticmethod
    def guess_name(archive):
        return re.sub(r"(-\d+)+.*$|\.(7z|zip|rar|fomod|exe)$", "", os.path.basename(archive)).strip() or "mod"

    def fomod_context(self):
        """What a FOMOD may check: files already in the game + in enabled mods, and active plugins."""
        files = set()
        if os.path.isdir(self.data_dir):
            files |= dep.walk_rel(self.data_dir)
        for name in self.enabled():
            d = os.path.join(self.mods_dir, name)
            if os.path.isdir(d):
                files |= {rel for rel, is_root in dep.mod_files(d) if not is_root}
        dis = {d.lower() for d in self.cur["disabled_plugins"]}
        active = [f for f in files if "/" not in f and f.lower().endswith((".esm", ".esp")) and f.lower() not in dis]
        return fomod.Context(files, active)

    @staticmethod
    def file_fingerprint(path):
        """Cheap identity of a download: size + hash of its first and last MB (fast even for TTW's 1.3 GB)."""
        import hashlib
        try:
            size = os.path.getsize(path)
            h = hashlib.sha1(str(size).encode())
            with open(path, "rb") as fh:
                h.update(fh.read(1 << 20))
                if size > 2 << 20:
                    fh.seek(-(1 << 20), os.SEEK_END)
                    h.update(fh.read())
            return h.hexdigest()
        except OSError:
            return None

    @staticmethod
    def _file_stem(path):
        """'Stewie Tweaks INI-23561-10-0-1700000000.7z' -> 'stewie tweaks ini' (same page, different files differ)."""
        base = os.path.basename(path or "")
        return re.sub(r"-\d{2,7}(-[\w.]*)*\.\w+$|\.\w+$", "", base).strip().lower()

    @staticmethod
    def version_stem(text):
        """A mod's name without its version: 'Second Wind NVHR v3' -> 'second wind nvhr', 'Stewie Tweaks
        10.05' -> 'stewie tweaks'. Only things that look like versions go (v3, 1.2, 10.05b); plain numbers
        stay, so 'Part 1 of 2' and 'Part 2 of 2' are different mods."""
        t = re.sub(r"\.(7z|zip|rar|fomod|exe)$", "", os.path.basename(text or "").lower())
        t = re.sub(r"(-\d+)+(-[\w.]*)*$", "", t)                  # Nexus's -id-version-time suffix
        t = re.sub(r"\bv(er(sion)?)?\.?\s*\d+(\.\d+)*[a-z]?\b|\b\d+(\.\d+)+[a-z]?\b", " ", t)
        return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())

    def find_duplicates(self, archive, name=None):
        """Mods (any profile) installed from this same file, or from another version of it.
        Returns [(kind, profile, mod)] with kind "same" or "version", this profile first.
        Another version: the same Nexus page and file, or (for mods not from Nexus, or where one side's
        page isn't known) the same name once versions are taken off, like 'My Mod v2' and 'My Mod v3'."""
        from . import requires
        fp = self.file_fingerprint(archive)
        base = os.path.basename(archive).lower()
        nid = requires.nexus_id({"source": archive})
        stem = self._file_stem(archive)
        names = {self.version_stem(name or ""), self.version_stem(self.guess_name(archive))} - {""}
        hits, learned = [], False
        profiles = sorted(self.data["profiles"].items(), key=lambda kv: kv[0] != self.active)
        for prof, p in profiles:
            for mod in p["mods"]:
                src = mod.get("source") or ""
                if not src:
                    continue
                known = mod.get("source_fp")
                if not known and os.path.exists(src):        # installed before fingerprints: learn it once
                    known = mod["source_fp"] = self.file_fingerprint(src)
                    learned = learned or bool(known)
                if fp and known:
                    same = known == fp                       # both known: the contents decide, not the name
                else:
                    same = os.path.basename(src).lower() == base
                if same:
                    hits.append(("same", prof, mod))
                elif nid and requires.nexus_id(mod) == nid and self._file_stem(src) == stem:
                    hits.append(("version", prof, mod))
                elif not (nid and requires.nexus_id(mod) and requires.nexus_id(mod) != nid) and names & {
                        self.version_stem(mod["name"]), self.version_stem(self.guess_name(src))}:
                    hits.append(("version", prof, mod))
        if learned:
            self.save()
        return hits

    def rename_mod(self, old, new, log=_quiet):
        """Rename a staged mod: its folder, every profile's entry and the deploy record, in one step."""
        self.need()
        entry = self.mod(old)
        old = entry["name"]
        new = new.strip()
        if not new or "/" in new or new in (".", ".."):
            raise FolmError(f"{new!r} can't be a mod name.")
        if new == old:
            return old
        src, dst = os.path.join(self.mods_dir, old), os.path.join(self.mods_dir, new)
        if os.path.exists(dst) and new.lower() != old.lower():
            raise FolmError(f"A mod called {new!r} is already staged.")
        if os.path.isdir(src):
            os.rename(src, dst)
        dep.rename_mod(self.manifest, src, dst, old, new)
        for p in self.data["profiles"].values():
            for x in p["mods"]:
                if x["name"] == old:
                    x["name"] = new
            for h in p.get("handled", []):
                if h.get("by") == old:
                    h["by"] = new
        self.save()
        log(f"  renamed '{old}' to '{new}'")
        return new

    def _free_name(self, name):
        n, i = name, 2
        while os.path.exists(os.path.join(self.mods_dir, n)):
            n, i = f"{name} ({i})", i + 1
        return n

    def install(self, archive, name=None, chooser=None, log=_quiet, detected=None, check_requires=True):
        """Stage a mod (see _install), then say what it needs that isn't installed.

        If the same file (or another version of it) is already installed, asks first via the chooser:
        same file -> don't install again (or reinstall / second copy); other version -> update (or keep both)."""
        self.need()
        try:
            r = detected or detect.detect(archive)
        except (ValueError, OSError):
            r = {}
        if r.get("type") == "tool":
            return self.install_tool(archive, r["tool"], log)
        dups = self.find_duplicates(archive, name)
        replace = None
        if dups:
            kind, prof, old = dups[0]
            here = prof == self.active
            where = "" if here else f" in profile '{prof}'"
            if kind == "same":
                first = ("Don't install it again", f"It's already installed as '{old['name']}'{where}.") if here else \
                    ("Add the installed copy to this profile", f"'{old['name']}' is already installed{where}; "
                     "use the same files here (nothing is installed twice).")
                opts = [first, ("Replace it (reinstall)", "Install it again over the existing copy, keeping its "
                                "place in the list, on/off state, notes and tags."),
                        ("Install a second copy", "Keep both as separate mods.")]
                title = "This mod is already installed"
            else:
                opts = [("Update", f"Replace '{old['name']}'{where} with this version, keeping its place in the "
                         "list, on/off state, notes and tags."),
                        ("Keep both", "Install this version as a separate mod."),
                        ("Cancel", "Don't install it.")]
                title = "Another version of this mod is installed"
            group = {"name": title, "type": "SelectExactlyOne", "plugins": [
                {"name": n, "description": d, "image": None, "type": "Recommended" if i == 0 else "Optional"}
                for i, (n, d) in enumerate(opts)]}
            pick = (chooser or (lambda s, g: fomod.default_choice(g)))("Already installed", group)
            choice = opts[pick[0]][0] if pick else "Cancel"
            if choice == "Don't install it again" or choice == "Cancel":
                raise FolmError(f"Not installed: {os.path.basename(archive)} is already installed as "
                                f"'{old['name']}'{where}." if kind == "same" else "install cancelled")
            if choice == "Add the installed copy to this profile":
                if os.path.isdir(os.path.join(self.mods_dir, old["name"])):
                    entry = {k: v for k, v in old.items()}
                    entry["enabled"] = True
                    self.cur["mods"].append(entry)
                    self.save()
                    log(f"  added the installed copy '{old['name']}' to this profile")
                    return old["name"], {"type": old.get("type", "data"), "warnings": [], "reused": True}
            elif choice in ("Replace it (reinstall)", "Update"):
                replace = old
            else:                                             # second copy / keep both
                name = self._free_name(name or self.guess_name(archive))
        if replace is None:
            result = self._install(archive, name, chooser, log, detected=r or None)
        else:
            result = self._replace(replace, archive, chooser, log, detected=r or None)
            if name and name != result[0]:          # an update asked for a new name ("My Mod v3")
                if os.path.exists(os.path.join(self.mods_dir, name)) and name.lower() != result[0].lower():
                    log(f"  kept the name '{result[0]}': another mod is already called '{name}'")
                else:
                    result = (self.rename_mod(result[0], name, log), result[1])
        entry = next((x for x in self.cur["mods"] if x["name"] == result[0]), None)
        if entry is not None:
            entry["source_fp"] = self.file_fingerprint(archive)
            try:                                     # the update check matches renamed downloads by size
                entry["source_size"] = os.path.getsize(archive)
            except OSError:
                pass
            if self.nvf and self.nvf_kinds([entry["name"]]).get(entry["name"]) == "dll-only":
                entry["enabled"] = False
                log("  ℹ Only an engine plugin (DLL), which NVForever doesn't load: installed, but left off.")
            self.save()
        if not check_requires:                       # a mod list checks once, after its last mod
            return result
        try:
            from . import requires
            for r in requires.check(self, only=result[0]):
                log(("  ✖ " if r["severity"] == "error" else "  ⚠ " if r["severity"] == "warn" else "  ℹ ")
                    + requires.describe(r))
        except Exception as e:                       # never let the check spoil an install
            log(f"  (couldn't check its requirements: {e})")
        return result

    def _replace(self, old, archive, chooser, log, detected=None):
        """Install `archive` in place of the staged mod `old` (update / reinstall). The old files are kept
        aside until the new install has worked; every profile that lists the mod gets the new files."""
        name = old["name"]
        dest = os.path.join(self.mods_dir, name)
        aside = os.path.join(self.dir, f".replacing-{int(time.time())}")
        gone = dep.forget_mod(self.manifest, name)     # else the old links get caught into Overwrite
        if gone:
            log(f"  took {gone} file(s) of the old version out of the game folder; deploy to put the new ones in")
        if os.path.isdir(dest):
            os.rename(dest, aside)
        before = [dict(x) for x in self.cur["mods"]]
        pos = next((i for i, x in enumerate(self.cur["mods"]) if x["name"] == name), None)
        if pos is not None:
            self.cur["mods"].pop(pos)
        try:
            result = self._install(archive, name, chooser, log, detected=detected)
        except Exception:
            if os.path.isdir(aside):
                if os.path.isdir(dest):
                    shutil.rmtree(dest, ignore_errors=True)
                os.rename(aside, dest)
            self.cur["mods"][:] = before
            self.save()
            raise
        new = self.cur["mods"].pop(next(i for i, x in enumerate(self.cur["mods"]) if x["name"] == name))
        for k in ("enabled", "notes", "tags", "category"):
            if k in old:
                new[k] = old[k]
        self.cur["mods"].insert(pos if pos is not None else len(self.cur["mods"]), new)
        for p in self.data["profiles"].values():          # other profiles listing it: point at the new install
            for x in p["mods"]:
                if x is not new and x["name"] == name:
                    x.update({k: v for k, v in new.items() if k not in ("enabled", "notes", "tags", "category")})
        self.save()
        shutil.rmtree(aside, ignore_errors=True)
        log(f"  replaced '{name}' with {os.path.basename(archive)}")
        return result

    def _install(self, archive, name=None, chooser=None, log=_quiet, detected=None):
        """Stage a mod from an archive. Returns (name, detect_result).

        FOMOD (XML) mods need a chooser(step, group) -> [option indexes]; without one,
        the installer's defaults (required + recommended options) are used.
        """
        self.need()
        if os.path.splitext(archive)[1].lower() in (".esp", ".esm", ".esl") and os.path.isfile(archive):
            return self._install_plugin(archive, name or os.path.splitext(os.path.basename(archive))[0])
        try:
            r = detected or detect.detect(archive)
        except ValueError:
            raise FolmError(f"{os.path.basename(archive)} isn't a mod archive FOLM can open "
                            "(mods come as .7z, .zip, .rar, .fomod or .exe files).")
        name = name or self.guess_name(archive)
        if r["type"] == "fomod-xml":
            return self._install_fomod(archive, name, r, chooser or (lambda s, g: fomod.default_choice(g)), log)
        if r["type"] == "fomod-csharp":
            return self._install_legacy(archive, name, r, log)
        if r["type"] == "nested":
            with tempfile.TemporaryDirectory(dir=self.dir, prefix=UNPACK) as tmp:
                try:
                    archive_mod.extract(archive, tmp)
                except archive_mod.ArchiveError as e:
                    raise FolmError(str(e))
                inner = os.path.join(tmp, r["inner"])
                log(f"  {os.path.basename(archive)} wraps {os.path.basename(inner)}: installing that")
                result = self._install(inner, name, chooser=chooser, log=log)
            self.mod(result[0])["source"] = os.path.abspath(archive)   # the download, not the temporary inner file
            self.save()
            return result
        if r["type"] == "source":
            raise FolmError(f"{os.path.basename(archive)} is the mod's source code (for programmers), not something "
                            "to install. Download the mod's main file instead.")
        if r["type"] in ("exe-installer", "ttw-installer"):
            return self._install_wintool(archive, name, r, chooser or (lambda s, g: fomod.default_choice(g)), log)
        if r["type"] == "bain":
            return self._install_bain(archive, name, r, chooser or (lambda s, g: fomod.default_choice(g)), log)
        if r["type"] == "unknown":
            raise FolmError(f"{os.path.basename(archive)} doesn't look like a {game_info(self.game)['game']} mod: "
                            "no plugins, game folders, installer or script extender files in it. "
                            "Is it for another game?")
        if r["type"] not in ("data", "data+game-root", "game-root"):
            raise FolmError(f"FOLM doesn't recognise this kind of mod ({r['type']}).")
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"A mod called {name!r} is already staged.")
        with tempfile.TemporaryDirectory(dir=self.dir, prefix=UNPACK) as tmp:
            try:
                archive_mod.extract(archive, tmp)
            except archive_mod.ArchiveError as e:
                raise FolmError(str(e))
            os.makedirs(dest)
            if r["data_root"] is not None:
                src = os.path.join(tmp, r["data_root"]) if r["data_root"] else tmp
                for item in os.listdir(src):
                    if r["type"] == "data+game-root" and item in r["game_root_files"] and r["data_root"] == "":
                        continue
                    if item.lower() == "fomod" or item in r.get("skip", ()):   # installer metadata, extras
                        continue
                    shutil.move(os.path.join(src, item), dest)
            if r["game_root_files"]:
                base = os.path.join(tmp, detect.unwrap(*detect.list_folder(tmp))) if r["type"] == "game-root" else \
                    os.path.dirname(os.path.join(tmp, r["data_root"])) if r["data_root"] else tmp
                rootd = os.path.join(dest, dep.ROOT_DIR)
                os.makedirs(rootd, exist_ok=True)
                for item in r["game_root_files"]:
                    p = os.path.join(base, item)
                    if os.path.lexists(p):
                        shutil.move(p, rootd)
        self.cur["mods"].append({"name": name, "enabled": True, "type": r["type"],
                                 "source": os.path.abspath(archive), "notes": "", "tags": []})
        self.save()
        return name, r

    def _install_plugin(self, path, name):
        """A bare plugin (some sites offer an update as just the .esp): stage it as a mod of its own."""
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"A mod called {name!r} is already staged.")
        os.makedirs(dest)
        shutil.copy2(path, dest)
        r = {"type": "data", "data_root": "", "game_root_files": []}
        self.cur["mods"].append({"name": name, "enabled": True, "type": "data",
                                 "source": os.path.abspath(path), "notes": "", "tags": []})
        self.save()
        return name, r

    def _install_fomod(self, archive, name, r, chooser, log):
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"A mod called {name!r} is already staged.")
        with tempfile.TemporaryDirectory(dir=self.dir, prefix=UNPACK) as tmp:
            try:
                archive_mod.extract(archive, tmp)
            except archive_mod.ArchiveError as e:
                raise FolmError(str(e))
            root = os.path.join(tmp, r["data_root"]) if r["data_root"] else tmp
            try:
                entries, choices, info = fomod.run(root, chooser, self.fomod_context(), log=log)
            except fomod.FomodError as e:
                raise FolmError(f"FOMOD installer: {e}")
            os.makedirs(dest)
            try:
                res = fomod.install_files(root, entries, dest, log=log)
            except Exception:
                shutil.rmtree(dest, ignore_errors=True)
                raise
        for w in info["warnings"]:
            log(f"  ! {w}")
        log(f"  FOMOD '{info['name']}': installed {res['files']} file(s)")
        r = dict(r, warnings=r.get("warnings", []) + info["warnings"])
        self.cur["mods"].append({"name": name, "enabled": True, "type": "fomod-xml",
                                 "source": os.path.abspath(archive), "notes": "", "tags": [],
                                 "fomod_choices": choices})
        self.save()
        return name, r

    def _install_legacy(self, archive, name, r, log):
        """Old FOMM C# installer: compile + run it sandboxed (folm_core/legacy.py), then tidy staging."""
        from . import legacy, nvcase
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"A mod called {name!r} is already staged.")
        with tempfile.TemporaryDirectory(dir=self.dir, prefix=UNPACK) as tmp:
            try:
                archive_mod.extract(archive, tmp)
            except archive_mod.ArchiveError as e:
                raise FolmError(str(e))
            root = os.path.join(tmp, r["data_root"]) if r["data_root"] else tmp
            os.makedirs(dest)
            plugins, _ = loadorder.scan_plugins(self.data_dir) if os.path.isdir(self.data_dir) else ({}, [])
            ini_dir = self._my_games()
            wine_ctx = None
            if not legacy.host_mono():                    # no Mono here (FOLM's Flatpak): Wine's own Mono
                from . import wintool
                try:
                    wine, proton = wintool.find_wine(steam_roots(), steam_libraries())
                    wine_ctx = (os.path.realpath(wine), os.path.realpath(proton) if proton else None,
                                os.path.join(home(), "prefixes", "installer", "pfx"), os.path.join(home(), "work"))
                except wintool.ToolError:
                    pass
            try:
                plan = legacy.run(root, self.data["game_dir"], dest, list(plugins), ini_dir=ini_dir, log=log,
                                  wine_ctx=wine_ctx)
            except legacy.LegacyError as e:
                shutil.rmtree(dest, ignore_errors=True)
                raise FolmError(f"old FOMM installer: {e}")
        if not plan.get("result"):
            shutil.rmtree(dest, ignore_errors=True)
            raise FolmError("the mod's installer was cancelled or reported failure")
        tidy = nvcase.Fixer(lowercase=False)
        tidy.fix_dir(dest)                       # merge Textures/textures-style twins from the archive
        requests = [a for a in plan["actions"] if a.get("op") in ("plugin", "ini")]
        log(f"  installed {plan['installed']} file(s); merged {sum(1 for o in tidy.ops if o['op'] == 'rmdir')} "
            f"duplicate-case folder(s); {len(requests)} plugin/INI request(s) kept for review")
        self.cur["mods"].append({"name": name, "enabled": True, "type": "fomod-csharp",
                                 "source": os.path.abspath(archive), "notes": "", "tags": [],
                                 "legacy_requests": requests})
        self.save()
        return name, r

    def _install_bain(self, archive, name, r, chooser, log):
        """BAIN package: numbered option folders ("00 Core", "10 Option"). Picked ones are merged in order.
        A package with a wizard.txt asks the wizard's questions instead (folm_core/bainwizard.py); if its
        script can't be run, FOLM says why and offers the plain package list."""
        from . import nvcase
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"A mod called {name!r} is already staged.")
        opts = r["options"]
        with tempfile.TemporaryDirectory(dir=self.dir, prefix=UNPACK) as tmp:
            try:
                archive_mod.extract(archive, tmp)
            except archive_mod.ArchiveError as e:
                raise FolmError(str(e))
            root = os.path.join(tmp, r["data_root"]) if r["data_root"] else tmp
            wiz = self._run_bain_wizard(root, r, opts, chooser, log) if r.get("wizard") else None
            if r.get("simple"):
                names = [""]                                  # a simple package is one package: all of it
            elif wiz is not None:
                names = wiz.packages()
                if not names:
                    raise FolmError("the wizard chose no packages, so there's nothing to install")
            else:
                names = self._pick_bain_packages(opts, chooser)
            os.makedirs(dest)
            for o in names:                                   # in number order: later packages win
                src = os.path.join(root, o)
                kids = {k.lower(): k for k in os.listdir(src)}
                if "data" in kids and os.path.isdir(os.path.join(src, kids["data"])):
                    src = os.path.join(src, kids["data"])     # a package that mirrors the game folder
                shutil.copytree(src, dest, dirs_exist_ok=True,
                                ignore=lambda d, fs, top=src: {f for f in fs if f.lower() in WIZARD_FILES}
                                if d == top else set())
        notes = ""
        if wiz is not None:
            notes = self._apply_bain_wizard(dest, wiz, log)
        tidy = nvcase.Fixer(lowercase=False)
        tidy.fix_dir(dest)
        log("  BAIN: installed the package" if names == [""] else f"  BAIN: installed {', '.join(names)}")
        choices = {"BAIN/Packages": names}
        if wiz is not None:
            choices.update(wiz.choices)
        self.cur["mods"].append({"name": name, "enabled": True, "type": "bain",
                                 "source": os.path.abspath(archive), "notes": notes, "tags": [],
                                 "bain_choices": choices})
        self.save()
        return name, r

    def _pick_bain_packages(self, opts, chooser):
        core = [o for o in opts if re.match(r"^0+\s", o) or re.search(r"\b(core|main|required|base)\b", o, re.I)]
        group = {"name": "Packages", "type": "SelectAny", "plugins": [
            {"name": o, "description": "Core files: install these." if o in core else "Optional package.",
             "image": None, "type": "Recommended" if o in (core or opts[:1]) else "Optional"} for o in opts]}
        picked = chooser("BAIN", group)
        if picked is None:
            raise FolmError("install cancelled")
        picked = sorted(set(picked))
        if not picked:
            raise FolmError("no packages chosen")
        return [opts[i] for i in picked]

    def _bain_env(self):
        """What a BAIN wizard may ask about this setup: files in Data, plugin states, versions."""
        game_dir = self.data.get("game_dir") or ""
        enabled = [os.path.join(self.mods_dir, n) for n in self.enabled()]

        def data_file_exists(rel):
            rel = rel.replace("\\", "/").strip("/")
            return any(dep.exists_ci(base, rel) for base in [self.data_dir if game_dir else None, *enabled] if base)

        active = self.profile_plugins(self.active) if game_dir and os.path.isdir(self.data_dir) else set()
        present = set(active) | {p.lower() for n in self.enabled() for p in self.mod_plugins(n)}

        def espm_status(name):
            low = name.lower()
            return 2 if low in active else 0 if low in present or (
                game_dir and dep.exists_ci(self.data_dir, name)) else -1
        versions = {"game": "1.4.0.525" if self.game == "courier" else "1.7.0.3", "wb": "314"}
        loader = "nvse_steam_loader.dll" if self.game == "courier" else "fose_loader.exe"
        se_mod = next((m["name"] for m in self.cur["mods"] if m.get("enabled") and os.path.isdir(
            os.path.join(self.mods_dir, m["name"])) and dep.exists_ci(os.path.join(self.mods_dir, m["name"]),
                                                                      "_root/" + loader)), None)
        if se_mod or (game_dir and dep.exists_ci(game_dir, loader)):
            found = re.search(r"(\d+(?:\.\d+)+)", se_mod or "")
            versions["se"] = found.group(1) if found else "6.0"
        return {"data_file_exists": data_file_exists, "espm_status": espm_status, "versions": versions}

    def _run_bain_wizard(self, root, r, opts, chooser, log):
        from . import bainwizard
        path = os.path.join(root, os.path.basename(r["wizard"]))
        with open(path, "rb") as fh:
            raw = fh.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
        espms, files = {}, {}
        for o in opts:
            src = os.path.join(root, o)
            kids = {k.lower(): k for k in os.listdir(src)}
            if "data" in kids and os.path.isdir(os.path.join(src, kids["data"])):
                src = os.path.join(src, kids["data"])
            espms[o] = sorted(f for f in os.listdir(src) if f.lower().endswith((".esp", ".esm")))
            files[o] = sorted(dep.walk_rel(src))
        env = self._bain_env()
        env["files"] = files
        try:
            return bainwizard.run(text, opts, espms, chooser, env, image_root=root)
        except bainwizard.WizardCancel as e:
            raise FolmError(str(e))
        except bainwizard.WizardError as e:
            log(f"  ! The wizard couldn't run ({e}); choose the packages yourself.")
            return None

    def _apply_bain_wizard(self, dest, wiz, log):
        """Leave out the plugins the wizard turned off, rename the ones it renamed, make its INI edits in
        the mod's own INI files. Returns the wizard's notes as text for the mod's notes."""
        from . import ini
        for f in os.listdir(dest):
            low = f.lower()
            if low in wiz.espms_off:
                os.remove(os.path.join(dest, f))
                log(f"  BAIN wizard: left out {f}")
            elif low in wiz.renames:
                os.rename(os.path.join(dest, f), os.path.join(dest, wiz.renames[low]))
                log(f"  BAIN wizard: {f} installed as {wiz.renames[low]}")
        notes = list(wiz.notes)
        for file, section, key, value in wiz.ini_edits:
            target = dep.exists_ci(dest, file.replace("\\", "/"))
            if target is None:
                hits = [os.path.join(d, f) for d, _, fs in os.walk(dest) for f in fs
                        if f.lower() == os.path.basename(file.replace("\\", "/")).lower()]
                target = hits[0] if len(hits) == 1 else None
            if target and value is not None:
                ini.set_keys(target, section, {key: value})
                log(f"  BAIN wizard: set [{section}] {key}={value} in {os.path.relpath(target, dest)}")
            else:
                notes.append(f"The wizard asks for {file} [{section}] {key}"
                             + (f" = {value}" if value is not None else " turned off") + " (not in this mod: set it by hand).")
        for n in notes:
            log(f"  BAIN wizard note: {n}")
        return "\n".join(notes)

    def other_game_dirs(self):
        """The other Fallout game's folder, if installed (TTW's installer needs both)."""
        out = {}
        for ed in ("courier", "wanderer"):
            if ed == self.game:
                continue
            found = find_game(game_info(ed))[0]
            if found:
                out[ed] = found
        return out

    def _install_wintool(self, archive, name, r, chooser, log):
        """A Windows installer or patcher: run it like on Windows (folm_core/wintool.py); its output is the mod."""
        from . import wintool, wineprefix
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"A mod called {name!r} is already staged.")
        why = wintool.available()
        if why:
            raise FolmError(why)
        if wineprefix.prefix_busy(self.data["prefix"]):
            raise FolmError("Close the game first: FOLM takes your mods out of the game while the installer runs.")
        work = os.path.join(home(), "work")
        os.makedirs(work, exist_ok=True)
        job = tempfile.mkdtemp(prefix="tool-", dir=work)
        was_deployed, taken_out, others_out = self.deployed, False, []
        try:
            tool = os.path.join(job, "tool")
            os.makedirs(tool)
            if archive.lower().endswith(".exe"):
                shutil.copy2(archive, tool)
            else:
                try:
                    archive_mod.extract(archive, tool)
                except archive_mod.ArchiveError as e:
                    raise FolmError(str(e))
            exes = wintool.find_exes(tool)
            if not exes:
                raise FolmError("there's no installer .exe in this download")
            if len(exes) > 1:
                group = {"name": "Which program runs the install?", "type": "SelectExactlyOne", "plugins": [
                    {"name": os.path.relpath(e, tool), "description": "", "image": None,
                     "type": "Recommended" if i == 0 else "Optional"} for i, e in enumerate(exes)]}
                pick = chooser("Installer", group)
                if not pick:
                    raise FolmError("install cancelled")
                exe = exes[pick[0]]
            else:
                exe = exes[0]
            ttw = r["type"] == "ttw-installer"
            in_game = wintool.runs_in_game_folder(exe, r["type"])
            what = ("It runs from your game folder, as its instructions say." if in_game else
                    "It sees your game where Windows would.")
            confirm = {"name": f"Run {os.path.basename(exe)}?", "type": "SelectExactlyOne", "plugins": [
                {"name": "Run it", "type": "Recommended", "image": None, "description":
                 f"FOLM runs {os.path.basename(exe)} with Wine, like on Windows. {what}\n\n"
                 "Your real game folder is protected: whatever the program changes or adds is collected into a "
                 f"new mod, '{name}', which you can turn off or remove like any other.\n\n"
                 "If it asks where to put its files, choose drive O: (FOLM output)"
                 + (" as the TTW destination folder" if ttw else "") + ". Your mods are taken out of the game "
                 "while it runs, so it sees the plain game. No network access.\n\n"
                 "While it works, its window may look blank or frozen: that's normal (it draws again when it's "
                 "done). FOLM shows its progress in the status bar."
                 + ("\n\nTTW takes a while (about 20 minutes on a fast PC, longer on older ones)." if ttw else "")},
                {"name": "Cancel", "type": "Optional", "image": None, "description": "Don't run it."}]}
            pick = chooser("Windows installer", confirm)
            if pick != [0]:
                raise FolmError("install cancelled")
            try:
                wine, proton = wintool.find_wine(steam_roots(), steam_libraries())
            except wintool.ToolError as e:
                raise FolmError(str(e))
            if was_deployed:
                log("  taking your mods out of the game while it runs")
                self.undeploy(log=_quiet)
                taken_out = True
            if ttw:                    # TTW checks both games' files: the other game's mods come out too
                for ed in self.other_game_dirs():
                    o = Manager(ed)
                    if o.ready and o.deployed and o.data.get("game_dir") in self.other_game_dirs().values():
                        log(f"  taking {o.data.get('game', ed)}'s mods out of that game while it runs "
                            "(TTW needs its original files, e.g. the DLC .esm files an ESM patcher changes)")
                        o.undeploy(log=_quiet)
                        others_out.append(o)
            game_dir = self.data["game_dir"]
            others = self.other_game_dirs()
            reg = {"HKLM\\Software\\Bethesda Softworks\\" + ("FalloutNV" if self.game == "courier" else "Fallout3"):
                   game_dir}
            for ed, d in others.items():
                reg["HKLM\\Software\\Bethesda Softworks\\" + ("FalloutNV" if ed == "courier" else "Fallout3")] = d
            try:
                cap = wintool.run(exe, tool, job, game_dir, list(others.values()),
                                  os.path.join(home(), "prefixes", "installer", "pfx"), wine, proton,
                                  args=["-NoOggEnc2"] if ttw else [], in_game_folder=in_game, registry=reg,
                                  writes_game=not ttw, log=log)
                os.makedirs(dest)
                res = wintool.collect(cap, game_dir, dest, log=log)
            except wintool.ToolError as e:
                raise FolmError(str(e))
        finally:
            wintool.remove_tree(job)
            if taken_out:
                try:
                    self.deploy(log=_quiet)
                except Exception as e:
                    log(f"  ! couldn't put your mods back in the game ({e}); press Deploy")
            for o in others_out:
                try:
                    o.deploy(log=_quiet)
                except Exception as e:
                    log(f"  ! couldn't put {o.data.get('game', o.edition)}'s mods back ({e}); deploy that "
                        "edition again")
        if not res["files"]:
            shutil.rmtree(dest, ignore_errors=True)
            raise FolmError(wintool.nothing_made(os.path.basename(exe), cap))
        log(f"  collected {res['files']} file(s) the installer made into '{name}'"
            + (f"; it also deleted {len(res['deleted'])} game file(s), which FOLM leaves in place" if res["deleted"]
               else ""))
        self.cur["mods"].append({"name": name, "enabled": True, "type": "windows-installer",
                                 "source": os.path.abspath(archive), "notes": "", "tags": [],
                                 "ran": os.path.basename(exe), "deleted_by_installer": res["deleted"]})
        self.save()
        return name, r

    def fomod_preview(self, archive):
        """Read a FOMOD installer without installing: returns (extract_dir_owner, module_root).

        The caller must clean up the TemporaryDirectory it gets back.
        """
        r = detect.detect(archive)
        if r["type"] != "fomod-xml":
            raise FolmError("not an XML FOMOD")
        tmp = tempfile.TemporaryDirectory(dir=self.dir, prefix=UNPACK)
        try:
            archive_mod.extract(archive, tmp.name)
        except archive_mod.ArchiveError as e:
            tmp.cleanup()
            raise FolmError(str(e))
        return tmp, (os.path.join(tmp.name, r["data_root"]) if r["data_root"] else tmp.name)

    def add_folder(self, name):
        self.need()
        if not os.path.isdir(os.path.join(self.mods_dir, name)):
            raise FolmError(f"{name!r} isn't in {self.mods_dir}")
        if any(m["name"].lower() == name.lower() for m in self.cur["mods"]):
            raise FolmError(f"{name!r} is already in this profile")
        self.cur["mods"].append({"name": name, "enabled": True, "type": "folder", "notes": "", "tags": []})
        self.save()

    def staged_not_in_profile(self):
        """Mods in the shared library that this profile doesn't list yet."""
        if not os.path.isdir(self.mods_dir):
            return []
        have = {m["name"].lower() for m in self.cur["mods"]}
        return sorted(n for n in os.listdir(self.mods_dir)
                      if os.path.isdir(os.path.join(self.mods_dir, n)) and n.lower() not in have
                      and not n.startswith(OVERWRITE + " ["))

    # what Ctrl+Z puts back: this profile's mod list (order, on/off, notes, tags, categories) and plugins
    UNDO_KEYS = ("mods", "plugin_order", "disabled_plugins", "plugin_last")

    def snapshot(self):
        """This profile's mod list and plugin state, to put back later with restore() (undo)."""
        import copy
        return {"profile": self.active, **{k: copy.deepcopy(self.cur.get(k, [])) for k in self.UNDO_KEYS}}

    def restore(self, snap):
        """Put back a snapshot() of this profile. Mods it lists that are no longer in the library are left
        out (their files are gone). Returns the snapshot of what it replaced, for redo."""
        if snap.get("profile") != self.active:
            raise FolmError("that change was made in another profile")
        before = self.snapshot()
        import copy
        for k in self.UNDO_KEYS:
            if snap.get(k) is not None:
                self.cur[k] = copy.deepcopy(snap[k])
        self.cur["mods"] = [x for x in self.cur["mods"] if os.path.isdir(os.path.join(self.mods_dir, x["name"]))]
        self.save()
        return before

    def set_enabled(self, name, on):
        self.mod(name)["enabled"] = bool(on)
        self.save()

    def reorder(self, names):
        """Set the mod order from a list of names (must be the same set)."""
        by = {m["name"]: m for m in self.cur["mods"]}
        if set(names) != set(by):
            raise FolmError("reorder: mod list changed")
        self.cur["mods"] = [by[n] for n in names]
        self.save()

    def move_after(self, name, other):
        m, o = self.mod(name), self.mod(other)
        if m is o:
            return
        mods = self.cur["mods"]
        mods.remove(m)
        mods.insert(mods.index(o) + 1, m)
        self.save()

    def move_before(self, name, other):
        m, o = self.mod(name), self.mod(other)
        if m is o:
            return
        mods = self.cur["mods"]
        mods.remove(m)
        mods.insert(mods.index(o), m)
        self.save()

    def set_requirement_needed(self, name, needs, needed):
        """Mark one of a mod's requirements as not needed here (the checks stop naming it), or needed again."""
        entry = self.mod(name)
        have = [n for n in entry.get("not_needed", []) if n.strip().lower() != needs.strip().lower()]
        if not needed:
            have.append(needs.strip())
        if have:
            entry["not_needed"] = have
        else:
            entry.pop("not_needed", None)
        self.save()
        return have

    def set_note(self, name, text):
        self.mod(name)["notes"] = text
        self.save()

    def add_tags(self, name, tags):
        m = self.mod(name)
        m["tags"] = sorted(set(m.get("tags", [])) | {t.strip().lstrip("#").strip().lower() for t in tags if t.strip()})
        self.save()
        return m["tags"]

    def set_tags(self, name, tags):
        self.mod(name)["tags"] = sorted({t.strip().lstrip("#").strip().lower() for t in tags if t.strip()})
        self.save()

    def remove(self, name):
        """Remove a mod from this profile (its files stay in the shared library)."""
        self.cur["mods"].remove(self.mod(name))
        self.save()

    # ------------------------------------------------------------ categories + sorting
    def category_of(self, mod):
        """The mod's section: set by the player, else from its tags, else from its files."""
        if mod.get("category") in CATEGORIES:
            return mod["category"]
        tags = set(mod.get("tags", []))
        for tag, cat in TAG_CATEGORY:
            if tag in tags:
                return cat
        d = os.path.join(self.mods_dir, mod["name"])
        files = [(rel.lower(), root) for rel, root in dep.mod_files(d)] if os.path.isdir(d) else []
        tops = {f.split("/")[0] for f, root in files if not root}
        if any(f in BASE_PLUGINS for f, _ in files):
            return "Base game & TTW"
        if re.search(r"\b(fix|fixes|patch|bugfix|yup)\b", mod["name"].lower()):
            return "Bug fixes"
        if "menus" in tops or "uio" in tops:
            return "UI & menus"
        if any(root for _, root in files) or any(f.startswith("nvse/plugins/") for f, _ in files):
            return "Utilities & engine"
        if tops and tops <= {"textures", "meshes"}:
            return "Visuals"
        if any(f.endswith((".esp", ".esm")) and "/" not in f for f, _ in files):
            return "Content"
        return "Other"

    def set_category(self, name, category):
        if category not in CATEGORIES and category is not None:
            raise FolmError(f"unknown category {category!r}; choose from: {', '.join(CATEGORIES)}")
        m = self.mod(name)
        if category is None:
            m.pop("category", None)
        else:
            m["category"] = category
        self.save()

    def sorted_order(self):
        """Mod names ordered by category, never changing who wins a file conflict.

        Every pair of mods that share a file keeps its current relative order
        (loser before winner); otherwise mods go by category, then by their
        current position.
        """
        mods = self.cur["mods"]
        pos = {m["name"]: i for i, m in enumerate(mods)}
        names = set(pos)
        after = self._load_after(names)
        rank = self._effective_ranks(mods, after)
        out, done = [], set()
        while len(out) < len(names):
            ready = [n for n in names - done if after[n] <= done]
            if not ready:                                # shouldn't happen; keep the rest as-is
                ready = sorted(names - done, key=pos.get)[:1]
            n = min(ready, key=lambda x: (rank[x], pos[x]))
            out.append(n)
            done.add(n)
        return out

    def _load_after(self, names):
        """{mod: set of mods it must load after}, from who currently wins each shared file."""
        after = {n: set() for n in names}
        for provs in self.conflicts().values():
            ps = [p for p in provs if p in names]
            for a, b in zip(ps, ps[1:]):
                after[b].add(a)
        return after

    def _effective_ranks(self, mods, after):
        """A patch joins the section of the mod it patches: rank = max(own, everything it loads after)."""
        rank = {m["name"]: CATEGORIES.index(self.category_of(m)) for m in mods}
        changed = True
        while changed:
            changed = False
            for n, deps in after.items():
                r = max([rank[n]] + [rank[d] for d in deps])
                if r != rank[n]:
                    rank[n], changed = r, True
        return rank

    def sections(self):
        """{mod name: the section it's shown under} (a patch is shown with what it patches)."""
        mods = self.cur["mods"]
        names = {m["name"] for m in mods}
        return {n: CATEGORIES[r] for n, r in self._effective_ranks(mods, self._load_after(names)).items()}

    def sort_mods(self):
        """Apply sorted_order(). Returns (old_order, new_order)."""
        old = [m["name"] for m in self.cur["mods"]]
        new = self.sorted_order()
        self.reorder(new)
        return old, new

    # ------------------------------------------------------------ profiles
    def profiles(self):
        return list(self.data["profiles"])

    def create_profile(self, name, copy_from=None):
        ps = self.data["profiles"]
        name = self._check_profile_name(name)
        if copy_from and copy_from not in ps:
            raise FolmError(f"no profile {copy_from!r}")
        ps[name] = json.loads(json.dumps(ps[copy_from])) if copy_from else empty_profile()
        self.save()

    def switch_profile(self, name, log=_quiet):
        if name not in self.data["profiles"]:
            raise FolmError(f"no profile {name!r}")
        was = self.deployed
        if was:
            self.undeploy(log)
        self.data["active"] = name
        self.save()
        if was:
            return self.deploy(log)

    def _save_folder_for(self, name):
        """A profile's own saves folder, from before 1.2.0 (separate saves per profile), when it has one with
        saves in it: renaming the profile still takes it along. None otherwise: all profiles now share the
        game's Saves folder, and the Saves tab shows which saves suit which profile."""
        if name == "Default":
            return None
        d = self._save_folder_path(name)
        try:
            return d if d and any(f.lower().endswith(".fos") for f in os.listdir(d)) else None
        except OSError:
            return None

    def _save_folder_path(self, name):
        try:
            return os.path.join(self.ini_dir(), "Saves", re.sub(r'[\\/:*?"<>|]', "_", name))
        except KeyError:                                   # no game set up yet: no saves either
            return None

    def _check_profile_name(self, name):
        name = (name or "").strip()
        if not name:
            raise FolmError("give the profile a name")
        if name in self.data["profiles"]:
            raise FolmError(f"there's already a profile called {name!r}")
        if any(c in name for c in "[]"):
            raise FolmError("a profile name can't contain [ or ]")
        return name

    def rename_profile(self, old, new, log=_quiet):
        """Rename a profile, with its saves folder and its Overwrite (caught files). The active profile
        is taken out of the game and put back, because the game is told where its saves are."""
        if old not in self.data["profiles"]:
            raise FolmError(f"no profile {old!r}")
        if old == "Default":
            raise FolmError("the Default profile keeps the game's normal Saves folder, so it keeps its name; "
                            "copy it to a new profile instead")
        new = self._check_profile_name(new)
        if new == "Default":
            raise FolmError("'Default' is the profile that uses the game's normal Saves folder; pick another name")
        saves_old = self._save_folder_for(old)            # an old per-profile folder: it moves along
        saves_new = self._save_folder_path(new) if saves_old else None
        if saves_old and os.path.isdir(saves_old) and os.path.lexists(saves_new) and saves_new != saves_old:
            raise FolmError(f"a saves folder for {new!r} already exists ({saves_new}); pick another name")
        ow_old = os.path.join(self.mods_dir, f"{OVERWRITE} [{old}]")
        ow_new = os.path.join(self.mods_dir, f"{OVERWRITE} [{new}]")
        if os.path.lexists(ow_new):
            raise FolmError(f"a folder {os.path.basename(ow_new)!r} already exists in FOLM's mods; pick another name")
        if saves_old and os.path.isdir(saves_old) and self.data.get("prefix"):
            from . import wineprefix
            if wineprefix.prefix_busy(self.data["prefix"]):
                raise FolmError("The game (or another Wine program) is running; close it before renaming, "
                                "so its saves can be moved.")
        here = old == self.active and self.deployed
        if here:
            self.undeploy(log)
        ps = self.data["profiles"]
        self.data["profiles"] = {(new if k == old else k): v for k, v in ps.items()}
        if self.data["active"] == old:
            self.data["active"] = new
        if saves_old and os.path.isdir(saves_old) and saves_new != saves_old:
            os.rename(saves_old, saves_new)
            log(f"Moved its saves to {saves_new}")
        if os.path.isdir(ow_old):
            os.rename(ow_old, ow_new)
        self.save()
        if here:
            return self.deploy(log)

    def delete_profile(self, name):
        """Remove a profile. Its mods stay in the library and its saves stay where they are; files it
        caught (its Overwrite) become a staged mod, "Caught files from <name>", so nothing is lost.
        Returns (saves folder or None, caught-files mod name or None)."""
        if name == self.active:
            raise FolmError("can't delete the active profile; switch first")
        if name not in self.data["profiles"]:
            raise FolmError(f"no profile {name!r}")
        saves = self._save_folder_for(name)
        kept = None
        ow = os.path.join(self.mods_dir, f"{OVERWRITE} [{name}]")
        if os.path.isdir(ow):
            if dep.walk_rel(ow):
                kept, n = f"Caught files from {name}", 2
                while os.path.lexists(os.path.join(self.mods_dir, kept)):
                    kept, n = f"Caught files from {name} ({n})", n + 1
                os.rename(ow, os.path.join(self.mods_dir, kept))
            else:
                shutil.rmtree(ow, ignore_errors=True)
        self.data["profiles"].pop(name)
        self.save()
        return (saves if saves and os.path.isdir(saves) else None), kept

    # ------------------------------------------------------------ LOOT
    def loot_masterlist(self, log=_quiet, force=False):
        """LOOT's masterlist for this edition (downloaded from LOOT's GitHub, cached a week)."""
        from . import loot
        if getattr(self, "_loot", None) is None or force:
            self._loot = loot.load(loot.update(home(), self.game, log=log, force=force))
        return self._loot

    def game_view(self):
        """What LOOT's conditions see: the game's Data folder (+ '../' root files) and active plugins."""
        from . import loot
        files = {rel: os.path.join(self.data_dir, rel) for rel in dep.walk_rel(self.data_dir)}
        g = self.data["game_dir"]
        for f in os.listdir(g):
            if os.path.isfile(os.path.join(g, f)):
                files["../" + f] = os.path.join(g, f)
        plugins, _ = loadorder.scan_plugins(self.data_dir)
        dis = {d.lower() for d in self.cur["disabled_plugins"]}
        return loot.GameView(files, [p for p in plugins if p.lower() not in dis], plugins), plugins

    def loot_check(self, log=_quiet):
        """(extra_after, group_rank, messages) for the plugins in the game folder, or None if LOOT is unavailable."""
        try:
            from . import loot
            ml = self.loot_masterlist(log=log)
        except Exception as e:                       # offline and no cache: sort without LOOT
            log(f"  ! LOOT unavailable ({e}); sorting by masters only")
            return None
        view, plugins = self.game_view()
        after, ranks, msgs = loot.evaluate(ml, list(plugins), view)
        return after, ranks, self._apply_handled(msgs)

    # ------------------------------------------------------------ "Marked as handled" LOOT messages
    def handled(self):
        return self.cur.setdefault("handled", [])

    def _handled_entry(self, plugin, text):
        key = ((plugin or "").lower(), text.strip())
        return next((h for h in self.handled() if ((h.get("plugin") or "").lower(), h["text"].strip()) == key), None)

    def _apply_handled(self, msgs):
        """Handled messages become severity 'handled' while the mod that handles them is enabled."""
        enabled = set(self.enabled())
        out = []
        for sev, plugin, text in msgs:
            h = self._handled_entry(plugin, text) if sev in ("error", "warn") else None
            if h and (not h.get("by") or h["by"] in enabled):
                why = f"handled by {h['by']}" if h.get("by") else "marked as handled"
                out.append(("handled", plugin, f"{text}  [{why}{': ' + h['note'] if h.get('note') else ''}]"))
            elif h and h.get("by"):
                out.append((sev, plugin, f"{text}  [was handled by {h['by']}, which is now off or removed]"))
            else:
                out.append((sev, plugin, text))
        return out

    def mark_handled(self, plugin, text, by=None, note=""):
        """Remember that a LOOT error/warning is dealt with (e.g. by a community patch mod)."""
        if by and by not in {x["name"] for x in self.mods()}:
            raise FolmError(f"no mod called {by!r} in this profile")
        text = re.sub(r"\s+\[(handled by|marked as handled|was handled by).*\]$", "", text).strip()
        self.cur["handled"] = [h for h in self.handled()
                               if ((h.get("plugin") or "").lower(), h["text"]) != ((plugin or "").lower(), text)]
        self.cur["handled"].append({"plugin": plugin or "", "text": text, "by": by or None, "note": note.strip(),
                                    "date": time.strftime("%Y-%m-%d")})
        self.save()

    def unmark_handled(self, plugin, text):
        text = re.sub(r"\s+\[(handled by|marked as handled|was handled by).*\]$", "", text).strip()
        before = len(self.handled())
        self.cur["handled"] = [h for h in self.handled()
                               if ((h.get("plugin") or "").lower(), h["text"]) != ((plugin or "").lower(), text)]
        self.save()
        return before != len(self.cur["handled"])

    # ------------------------------------------------------------ game
    def deploy(self, log=_quiet):
        self.need()
        if self.nvf:
            return self._nvf_deploy(log)
        self.match_steam_copy(log)
        self.finish_interrupted_tool(log)
        self._game_settings(apply=False)          # undo the last run's INI/dxvk changes first (never caught as strays)
        if os.path.exists(self.lo_state):
            loadorder.restore(self.plugins_txt, self.lo_state, log=_quiet)
        if os.path.exists(self.manifest):           # undeploy (catching strays) first, so Overwrite can be tidied
            dep.undeploy(self.manifest, log=_quiet, overwrite_dir=self.overwrite_dir)
        # A copy in Overwrite identical to the mod's own does nothing now, but would beat the mod's next
        # version (how stale builds ended up winning): set it aside. Nothing is lost; it's the mod's file.
        self.set_aside_overwrite(kinds=("same",), log=log)
        names = self.enabled()
        dep.deploy(self.data["game_dir"], self.data_dir, self.mods_dir, names,
                   self.manifest, self.backups, log=log, overwrite_dir=self.overwrite_dir)
        if self.overwrite_name not in names and self.overwrite_name in self.enabled():
            dep.deploy(self.data["game_dir"], self.data_dir, self.mods_dir, self.enabled(),
                       self.manifest, self.backups, log=log, overwrite_dir=self.overwrite_dir)
        lc = self.loot_check(log=log)
        rules = (lc[0], lc[1]) if lc else None
        invalidate = self.setting("archive_invalidation")
        if not self.data.get("plugins_txt_override") and not os.path.isdir(wineprefix.user_dir(self.data["prefix"])):
            log(f"  ! The game's Wine prefix isn't at {self.data['prefix']} yet, so the game may not read the plugins.txt "
                "written there. Start the game once from Steam; if it runs from Lutris or another launcher, tell FOLM "
                "where its plugins.txt is: folm.py plugins-txt <file or folder>")
        order, active, problems = loadorder.apply(self.data_dir, self.plugins_txt, self.cur["plugin_order"],
                                                  self.cur["disabled_plugins"], self.game, self.lo_state,
                                                  log=log, rules=rules, redate_bsas=invalidate,
                                                  last=self.cur.get("plugin_last", []))
        self._game_settings(apply=True, log=log)
        with open(self.deploy_state, "w") as fh:
            json.dump(self._fingerprint(), fh, indent=1)
        return {"order": order, "active": active, "problems": problems, "loot": lc[2] if lc else [],
                "save_warnings": self.save_warnings(active)}

    def undeploy(self, log=_quiet):
        self.need()
        if self.nvf:
            if os.path.exists(self.deploy_state):
                os.remove(self.deploy_state)
            log("NVForever reads FOLM's mod folders directly, so there's nothing to take out of the game.")
            return
        self.finish_interrupted_tool(log)
        self._game_settings(apply=False, log=log)
        loadorder.restore(self.plugins_txt, self.lo_state, log=log)
        dep.undeploy(self.manifest, log=log, overwrite_dir=self.overwrite_dir)
        if os.path.exists(self.deploy_state):
            os.remove(self.deploy_state)

    # ------------------------------------------------------------ is the game up to date with FOLM?
    def _mod_signature(self, name):
        """Cheap fingerprint of a staged mod's files: count, total size, newest change."""
        n = size = newest = 0
        for dp, _, fn in os.walk(os.path.join(self.mods_dir, name)):
            for f in fn:
                try:
                    st = os.stat(os.path.join(dp, f))
                except OSError:
                    continue
                n, size, newest = n + 1, size + st.st_size, max(newest, st.st_mtime_ns)
        return f"{n}:{size}:{newest}"

    def _fingerprint(self):
        names = [n for n in self.enabled() if n != self.overwrite_name]
        return {"profile": self.active, "order": names, "mods": {n: self._mod_signature(n) for n in names},
                "disabled_plugins": sorted(d.lower() for d in self.cur["disabled_plugins"]),
                "plugin_order": list(self.cur["plugin_order"]), "plugin_last": list(self.cur.get("plugin_last", [])),
                "settings": {k: self.setting(k) for k in self.SETTINGS}}

    def pending_changes(self):
        """What the game doesn't have yet, in plain words ([] = the game matches FOLM)."""
        self.need()
        if not self.deployed:
            return ["Your mods aren't in the game yet."] if self.enabled() else []
        if not self.nvf and self.data.get("steam_app_id") != self._true_app_id():
            return [f"Your copy of the game is Steam app {self._true_app_id()}, and the load order went to another "
                    "copy's Proton files. Deploying puts it in the right place."]
        try:
            old = json.load(open(self.deploy_state))
        except (OSError, ValueError):
            return ["FOLM hasn't recorded what's in the game yet (deploy once to start tracking changes)."]
        new = self._fingerprint()
        out = []
        if old.get("profile") != new["profile"]:
            return [f"You switched to the profile '{new['profile']}'."]
        before, now = old.get("mods", {}), new["mods"]
        out += [f"New mod: {n}" for n in new["order"] if n not in before]
        out += [f"Turned off: {n}" for n in old.get("order", []) if n not in now]
        out += [f"Updated: {n} (its files changed)" for n in new["order"] if n in before and before[n] != now[n]]
        if [n for n in old.get("order", []) if n in now] != [n for n in new["order"] if n in before]:
            out.append("Mod order changed (which mod wins a file conflict)")
        if old.get("disabled_plugins") != new["disabled_plugins"] or old.get("plugin_order") != new["plugin_order"] \
                or old.get("plugin_last", []) != new["plugin_last"]:
            out.append("Plugins turned on/off or moved")
        if old.get("settings") != new["settings"]:
            out.append("Game settings changed (⚙ Settings)")
        return out

    # ------------------------------------------------------------ settings
    SETTINGS = {
        "archive_invalidation": (True, "Archive invalidation: loose mod files override the game's archives"),
        "fps_cap": (120, "FPS cap through DXVK, keeps physics stable with V-Sync off (0 = off)"),
        "borderless": (True, "Borderless window: no title bar, so the whole picture fits the screen"),
        "low_memory_save": (True, "Save the game by itself when its memory runs low (New Vegas; needs JIP LN)"),
        "sound_fix": (True, "Fix crackling sound: a bigger sound buffer, set in the game's Steam launch options"),
        "nvtf_texture_pool": (True, "NVTF: keep one copy of each texture, not two (saves memory; New Vegas, windowed)"),
        "gamemode": (False, "GameMode: full CPU speed while the game runs (needs GameMode installed)"),
    }

    def setting(self, key):
        return self.data.get("settings", {}).get(key, self.SETTINGS[key][0])

    def set_setting(self, key, value):
        if key not in self.SETTINGS:
            raise FolmError(f"unknown setting {key!r}; choose from: {', '.join(self.SETTINGS)}")
        default = self.SETTINGS[key][0]
        if isinstance(default, bool):
            value = bool(value)
        elif isinstance(default, int):
            try:
                value = int(value)
            except (TypeError, ValueError):
                raise FolmError(f"{key} needs a number")
            if value < 0 or value > 1000:
                raise FolmError(f"{key} must be between 0 and 1000")
        self.data.setdefault("settings", {})[key] = value
        self.save()
        if key in ("sound_fix", "gamemode"):
            self.steam_fixes()

    def steam_fixes(self, log=_quiet):
        if self.nvf:
            return
        self._steam_fixes(log)

    def _steam_fixes(self, log=_quiet):
        """Put FOLM's quiet launch-option fixes into Steam (or take them out), while Steam is closed.
        Nothing to see: with Steam open it waits until next time."""
        from . import steamopts
        app = self.data.get("steam_app_id") or game_info(self.game)["steam_app_id"]
        wanted = {v: x for v, (x, key) in steamopts.FIXES.items() if self.setting(key)
                  and (v != "gamemoderun" or steamopts.gamemode_why_not() is None)}
        before = set(self.data.get("steam_fixes", []))
        try:
            ours, note = steamopts.sync(app, wanted, before)
        except (OSError, ValueError) as e:
            log(f"Couldn't update Steam's launch options ({e}); the game runs without them.")
            return
        if ours != before:
            self.data["steam_fixes"] = sorted(ours)
            self.save()
        if note:
            log(note)

    ARCHIVE_KEYS = {"bInvalidateOlderFiles": "1", "SInvalidationFile": ""}
    ini_state = property(lambda s: os.path.join(s.dir, "ini-state.json"))

    def ini_dir(self):
        return self._my_games()

    def _my_games(self):
        """Documents/My Games/<game> in the prefix (Proton, Lutris or plain Wine layout)."""
        return os.path.join(wineprefix.user_dir(self.data["prefix"]), "Documents", "My Games",
                            os.path.basename(game_info(self.game)["ini_dir"]))

    def _profile_save_folder(self):
        """None: every profile saves in the game's Saves folder (separate folders per profile were dropped
        in 1.2.0; they never reached the game here, and they'd keep copies of the same playthrough apart)."""
        return None

    def save_dir(self):
        """Where the game really saves: SLocalSavePath as the game reads it (Fallout.ini, then
        FalloutPrefs.ini, then JIP LN's FalloutCustom.ini; the last one that sets it wins). Only when none
        of them sets it, the folder FOLM would choose for this profile."""
        found = None
        for f in ("Fallout.ini", "FalloutPrefs.ini", "FalloutCustom.ini"):
            try:
                with open(os.path.join(self.ini_dir(), f), encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            mm = re.findall(r"^\s*SLocalSavePath\s*=\s*(.+?)\s*$", text, re.M | re.I)
            if mm and mm[-1].strip("\\/ "):
                found = mm[-1]
        if found:
            parts = [x for x in re.split(r"[\\/]+", found) if x]
            return os.path.join(self.ini_dir(), *parts)
        sub = self._profile_save_folder()
        base = os.path.join(self.ini_dir(), "Saves")
        return os.path.join(base, sub) if sub else base

    def _game_settings(self, apply, log=_quiet):
        if self.nvf:                       # NVForever has its own settings; the game's INIs aren't used
            return
        self._game_settings_proton(apply, log)

    def _game_settings_proton(self, apply, log=_quiet):
        """Write (apply) or undo FOLM's game settings, reversibly.

        - archive invalidation: [Archive] keys in FalloutCustom.ini (JIP LN) or Fallout.ini
        - per-profile saves:    [General] SLocalSavePath in Fallout.ini
        - FPS cap:              d3d9.maxFrameRate in the game folder's dxvk.conf
        Fallout.ini and an existing dxvk.conf are backed up before FOLM first touches them.
        """
        from . import ini
        if os.path.exists(self.ini_state):
            st = json.load(open(self.ini_state))
            entries = st.get("ini") or ([{"path": st["path"], "section": "Archive", "previous": st["previous"]}]
                                        if "path" in st else [])
            for e in reversed(entries):
                ini.restore_keys(e["path"], e["section"], e["previous"])
            for f in st.get("files", []):
                if f.get("backup") and os.path.exists(f["backup"]):
                    if os.path.isdir(os.path.dirname(f["path"])):
                        shutil.move(f["backup"], f["path"])
                    else:
                        # its folder went with a purge (NVTF.ini lives in a mod's NVSE/Plugins): the backup is the
                        # mod's own file moved aside, and the mod still has it, so the next deploy brings it back.
                        # Moving it into a missing folder crashed every deploy after that (2026-12-09).
                        os.remove(f["backup"])
                elif os.path.exists(f["path"]):
                    os.remove(f["path"])
            if st.get("dll_overrides"):
                from . import wineprefix
                if wineprefix.prefix_busy(self.data["prefix"]):
                    raise FolmError("The game (or another Wine program) is still running in this game's prefix. "
                                    "Close it, then try again.")
                wineprefix.set_overrides(self.data["prefix"], st["dll_overrides"])
            os.remove(self.ini_state)
        if os.path.isdir(self.data_dir):
            from . import lowmemsave
            lowmemsave.clear_request(self.data_dir)      # a save request left from a session that ended
        if not apply:
            return
        st, done = {"ini": [], "files": []}, []
        jip = dep.exists_ci(self.data_dir, "NVSE/Plugins/jip_nvse.dll")
        custom = os.path.join(self.ini_dir(), "FalloutCustom.ini")
        game_ini = os.path.join(self.ini_dir(), "Fallout.ini")

        def save_state():                    # after every change, so a failure part-way can still be undone
            with open(self.ini_state, "w") as fh:
                json.dump(st, fh, indent=1)

        def edit(path, section, keys):
            if path == game_ini and os.path.exists(path):
                bak = os.path.join(self.dir, "backups", "Fallout.ini.folm-backup")
                if not os.path.exists(bak):
                    os.makedirs(os.path.dirname(bak), exist_ok=True)
                    shutil.copy2(path, bak)
            st["ini"].append({"path": path, "section": section, "previous": ini.set_keys(path, section, keys)})
            save_state()

        if self.setting("archive_invalidation"):
            if jip or os.path.exists(game_ini):
                edit(custom if jip else game_ini, "Archive", self.ARCHIVE_KEYS)
                done.append(f"archive invalidation ({'FalloutCustom.ini' if jip else 'Fallout.ini'})")
            else:
                # no Fallout.ini yet (the game hasn't run in this prefix): one FOLM made would hold only these keys,
                # and the game would then not write its full default one (audit, 2026-12-13)
                done.append("archive invalidation waits: Fallout.ini isn't there until the game has run once")
        sub = self._profile_save_folder()
        if sub:
            os.makedirs(os.path.join(self.ini_dir(), "Saves", sub), exist_ok=True)
            edit(game_ini, "General", {"SLocalSavePath": f"Saves\\{sub}\\"})
            done.append(f"saves in Saves/{sub}")
        # Mods that ship a proxy DLL next to the exe (e.g. NVHR's d3dx9_38.dll): make Wine load it
        from . import wineprefix
        mf = json.load(open(self.manifest)) if os.path.exists(self.manifest) else {"files": []}
        proxies = {}
        for dll, mod in wineprefix.needed(self.data["game_dir"], mf):
            proxies.setdefault(dll, mod)
        if proxies and os.path.exists(wineprefix.user_reg(self.data["prefix"])):
            if wineprefix.prefix_busy(self.data["prefix"]):
                log("Wine DLL overrides skipped: the game's prefix is in use. Deploy again after closing the game.")
            else:
                todo = {d: wineprefix.NATIVE_FIRST for d in proxies
                        if (wineprefix.get(self.data["prefix"], d) or "").replace(" ", "") != wineprefix.NATIVE_FIRST}
                if todo:
                    st["dll_overrides"] = wineprefix.set_overrides(self.data["prefix"], todo)
                    save_state()
                done.append("Wine loads " + ", ".join(f"{d}.dll ({proxies[d]})" for d in sorted(proxies)))
        if self.setting("low_memory_save"):
            from . import lowmemsave
            why = lowmemsave.why_not(self.game, self.data["game_dir"], self.data_dir)
            if not why:
                st["files"].append({"path": lowmemsave.install(self.data_dir), "backup": None})
                save_state()
                done.append("saves by itself when memory runs low")
        if self.setting("nvtf_texture_pool") and not self.nvtf_pool_why_not():
            # Same as dxvk.conf below: the deployed NVTF.ini is the mod's own file (a hard link), so move it
            # aside and write FOLM's copy; undo moves the mod's file back.
            p = dep.exists_ci(self.data_dir, "NVSE/Plugins/NVTF.ini")
            if (ini.get(p, "DirectX", "bUseDefaultPoolForTextures") or "0").split(";")[0].strip() != "1":
                bak = os.path.join(self.dir, "backups", "NVTF.ini.folm-backup")
                os.makedirs(os.path.dirname(bak), exist_ok=True)
                if os.path.exists(bak):
                    os.remove(bak)
                shutil.move(p, bak)
                shutil.copyfile(bak, p)
                st["files"].append({"path": p, "backup": bak})
                save_state()
                ini.set_keys(p, "DirectX", {"bUseDefaultPoolForTextures": "1"})
            done.append("NVTF keeps one copy of each texture")
        cap = int(self.setting("fps_cap") or 0)
        if cap > 0:
            conf = os.path.join(self.data["game_dir"], "dxvk.conf")
            bak = None
            lines = []
            if os.path.exists(conf):
                # Move it aside rather than editing it: a dxvk.conf deployed from a mod is a hard link to the
                # mod's own copy, and writing to it would change the mod. Moving keeps the link intact for restore.
                bak = os.path.join(self.dir, "backups", "dxvk.conf.folm-backup")
                os.makedirs(os.path.dirname(bak), exist_ok=True)
                with open(conf) as fh:
                    lines = [l for l in fh.read().splitlines() if not l.strip().startswith("d3d9.maxFrameRate")]
                if os.path.exists(bak):
                    os.remove(bak)
                shutil.move(conf, bak)
            lines.append(f"d3d9.maxFrameRate = {cap}")
            with open(conf, "w") as fh:
                fh.write("\n".join(lines) + "\n")
            st["files"].append({"path": conf, "backup": bak})
            save_state()
            done.append(f"FPS cap {cap}")
        with open(self.ini_state, "w") as fh:
            json.dump(st, fh, indent=1)
        if done:
            log("Game settings: " + ", ".join(done) + ".")

    def nvtf_pool_why_not(self):
        """None if NVTF's bUseDefaultPoolForTextures can be turned on safely here, else why not.
        It breaks alt-tab in exclusive fullscreen, so only when the game runs in a window."""
        from . import ini
        if self.game != "courier":
            return "New Vegas only (NVTF is a New Vegas plugin)"
        if not dep.exists_ci(self.data_dir, "NVSE/Plugins/NVTF.ini"):
            return "needs NVTF and its NVTF.ini"
        full = None
        for name in ("FalloutCustom.ini", "FalloutPrefs.ini"):
            v = ini.get(os.path.join(self.ini_dir(), name), "Display", "bFull Screen")
            if v is not None:
                full = v.split(";")[0].strip()
                break
        if full == "1":
            return "the game runs in exclusive fullscreen, where this breaks alt-tab (turn on Borderless window)"
        return None

    # ------------------------------------------------------------ saves + pre-Play checks
    def save_warnings(self, active=None):
        """[(save, [plugins it needs that won't be active])] for this profile's newest saves."""
        from . import saves
        if self.nvf:                       # NVForever's saves are its own format, in its own folder
            return []
        if active is None:
            rows, _ = self.plugin_order()
            active = [n for n, on, _, _ in rows if on]
        return saves.check(self.save_dir(), active)

    def _game_plugins(self):
        """Plugins in Data that came with the game (not deployed from a mod): lowercase names."""
        if self.nvf:
            return {p.lower() for p in self._nvf_base_plugins()[0]}
        plugins, _ = loadorder.scan_plugins(self.data_dir)
        mine, theirs = set(), set()
        if os.path.exists(self.manifest):
            with open(self.manifest) as fh:
                mf = json.load(fh)
            top = os.path.normpath(self.data_dir)
            for rec in mf.get("files", []):
                if os.path.dirname(os.path.normpath(rec["target"])) == top:
                    mine.add(os.path.basename(rec["target"]).lower())
            for b in mf.get("backups", []):                  # game plugins a mod replaced (TTW's masters)
                if os.path.dirname(os.path.normpath(b["target"])) == top:
                    theirs.add(os.path.basename(b["target"]).lower())
        return ({p.lower() for p in plugins} - mine) | {t for t in theirs if t.endswith((".esm", ".esp"))}

    def profile_plugins(self, name, game=None):
        """The plugins a profile turns on (lowercase): the game's own, plus those of its enabled mods, minus
        the ones turned off in its Plugins tab. That's what the game gets on the next deploy (▶ Play), even
        before a change is deployed."""
        p = self.data["profiles"][name]
        have = set(self._game_plugins() if game is None else game)
        for mod in p["mods"]:
            if mod.get("enabled"):
                have |= {x.lower() for x in self.mod_plugins(mod["name"])}
        return have - {d.lower() for d in p.get("disabled_plugins", [])}

    def saves_overview(self, active=None, cache=None):
        """Every save of this profile, newest first: [{"name", "path", "time", "plugins", "missing"}].
        "plugins" is None when a save can't be read. `cache` ({path: (mtime, plugins)}) skips saves read
        before, so a long list of saves is only read once."""
        from . import saves
        if self.nvf:
            return []
        game = self._game_plugins()
        if active is None:
            active = self.profile_plugins(self.active, game)
        out = []
        for path, mtime in saves.list_saves(self.save_dir()):
            hit = (cache or {}).get(path)
            plugins = hit[1] if hit and hit[0] == mtime else saves.plugins_in_save(path)
            if cache is not None:
                cache[path] = (mtime, plugins)
            out.append({"name": os.path.basename(path), "path": path, "time": mtime, "plugins": plugins,
                        "missing": saves.missing_for(plugins, active) if plugins is not None else [],
                        "fits": []})
        # saves that don't suit this profile: which other profiles they do suit
        if any(r["missing"] for r in out):
            others = {n: self.profile_plugins(n, game) for n in self.data["profiles"] if n != self.active}
            for r in out:
                if r["missing"]:
                    need = {p.lower() for p in r["plugins"]}
                    r["fits"] = [n for n, have in others.items() if need <= have]
        return out

    def plugin_sources(self, plugins):
        """Where each plugin comes from and where to get it: {plugin: {"mod", "url", "link"}}.
        "mod": the installed mod that has it (any profile), or None. "url" is, in order: that mod's Nexus
        page, LOOT's link for the plugin, or a Nexus search for its name. "link" says which, for the label."""
        from urllib.parse import quote
        from . import requires
        domain = requires.GAME_DOMAIN.get(self.game, "newvegas")
        entries = {}
        for prof in self.data["profiles"].values():         # Nexus records live on the profile entries
            for mod in prof["mods"]:
                if requires.nexus_id(mod) or mod["name"] not in entries:
                    entries[mod["name"]] = mod
        owner = {}
        try:
            names = sorted(os.listdir(self.mods_dir))
        except OSError:
            names = []
        for name in names:
            for f in self.mod_plugins(name):
                owner.setdefault(f.lower(), name)
        try:
            ml = self.loot_masterlist()
        except Exception:                                    # offline and never downloaded: no LOOT links
            ml = None
        game = self._game_plugins()
        out = {}
        for p in plugins:
            mod = owner.get(p.lower())
            if p.lower() in game:                            # the game's own (or its DLC): nothing to get
                out[p] = {"mod": mod, "url": None, "link": "comes with the game"}
                continue
            url = link = None
            nid = requires.nexus_id(entries.get(mod, {})) if mod else None
            if nid:
                url, link = f"https://www.nexusmods.com/{domain}/mods/{nid}", "Nexus page"
            if not url and ml is not None:
                for u in ml.entries_for(p)["url"]:
                    u = u.get("link") if isinstance(u, dict) else u
                    if isinstance(u, str) and u.startswith("http"):
                        site = re.sub(r"^https?://(www\.)?([^/]+).*$", r"\2", u)
                        url, link = u, "Nexus page" if "nexusmods.com" in u else f"Mod page ({site})"
                        break
            if not url:
                words = re.sub(r"([a-z])([A-Z])", r"\1 \2", os.path.splitext(p)[0])
                url = f"https://www.nexusmods.com/games/{domain}/search?keyword={quote(words)}"
                link = "Search Nexus"
            out[p] = {"mod": mod, "url": url, "link": link}
        return out

    def saves_needing(self, plugins):
        """Newest saves (of this profile) that use any of these plugins: [(save, [plugins])]. Plugins that add
        no forms of their own (override-only patches) are left out: removing one can't break a save."""
        from . import saves
        want = {p.lower() for p in plugins if self._adds_forms(p)}
        if not want:
            return []
        out = []
        for path, _ in saves.list_saves(self.save_dir())[:3]:
            used = [p for p in (saves.plugins_in_save(path) or []) if p.lower() in want]
            if used:
                out.append((os.path.basename(path), used))
        return out

    def _adds_forms(self, plugin):
        """esp.adds_forms for a plugin in an enabled mod (or Data); True when it can't be read (be careful)."""
        from . import esp
        path = next((os.path.join(self.mods_dir, x["name"], f) for x in reversed(self.cur["mods"]) if x["enabled"]
                     for f in self.mod_plugins(x["name"]) if f.lower() == plugin.lower()), None) \
            or os.path.join(self.data_dir, plugin)
        try:
            return esp.adds_forms(path)
        except (OSError, ValueError, struct.error):
            return True

    def mod_plugins(self, name):
        """Plugin files at the top of a staged mod's folder."""
        d = os.path.join(self.mods_dir, name)
        return sorted(f for f in os.listdir(d) if f.lower().endswith((".esm", ".esp"))) if os.path.isdir(d) else []

    def _exe_is_4gb(self):
        exe = os.path.join(self.data["game_dir"], game_info(self.game)["exe"])
        try:
            with open(exe, "rb") as fh:
                d = fh.read(4096)
            pe = struct.unpack_from("<I", d, 0x3C)[0]
            return bool(struct.unpack_from("<H", d, pe + 22)[0] & 0x20)
        except (OSError, struct.error):
            return None

    def preflight(self):
        """Checks before Play: [(severity, message)], severity 'error' or 'warn'."""
        self.need()
        if self.nvf:
            return self._nvf_preflight()
        out = []
        if not self.deployed:
            out.append(("warn", "Your mods aren't deployed, so the game will start without them."))
        if not in_flatpak() and subprocess.run(["pgrep", "-x", "steam"], capture_output=True).returncode != 0:
            out.append(("warn", "Steam isn't running. FOLM will try to start it, but the game may show "
                                "'Application load error 65434' if Steam isn't ready."))
        from . import requires
        for r in requires.check(self):
            if r["severity"] in ("error", "warn"):
                out.append((r["severity"], requires.describe(r)))
        if self._exe_is_4gb() is False and dep.exists_ci(self.data_dir, "NVSE/Plugins") is not None:
            out.append(("error", f"{game_info(self.game)['exe']} isn't 4GB-patched any more (verifying files in "
                                 "Steam undoes it), so xNVSE and its plugins won't load. FOLM can't patch it for "
                                 "you; do it by hand: download \"FNV4GB for Proton\" "
                                 "(https://www.nexusmods.com/newvegas/mods/62552), put FalloutNVPatcher in the "
                                 f"game folder ({self.data['game_dir']}), run it there from a terminal "
                                 "(./FalloutNVPatcher), then delete it. Steam's verify undoes it again, so repeat "
                                 "this after every verify."))
        plugins_dir = dep.exists_ci(self.data_dir, "NVSE/Plugins")
        if plugins_dir and any(f.lower().endswith(".dll") for f in os.listdir(plugins_dir)) \
                and not dep.exists_ci(self.data["game_dir"], "nvse_steam_loader.dll"):
            out.append(("error", "NVSE plugins are installed but xNVSE isn't: they won't load."))
        if self.deployed:
            rows, problems = self.plugin_order()
            missing, other = {}, []
            for p in problems:
                mm = re.match(r"(.+?) needs missing master (.+)$", p)
                (missing.setdefault(mm.group(1), []).append(mm.group(2)) if mm else other.append(p))
            out += [("error", f"{pl} needs missing master{'s' if len(ms) > 1 else ''}: {', '.join(ms)}")
                    for pl, ms in missing.items()] + [("error", p) for p in other]
            out += [("error", f"LOOT: {pl + ': ' if pl else ''}{t}")
                    for sev, pl, t in getattr(self, "last_loot_messages", []) if sev == "error"]
            for save, miss in self.save_warnings([n for n, on, _, _ in rows if on]):
                out.append(("warn", f"Save '{save}' uses {', '.join(miss[:4])}{' …' if len(miss) > 4 else ''}, "
                                    "which won't be loaded. Loading it can break quests and scripts."))
        for mod, plugin, src in self.stale_tool_output():
            out.append(("warn", f"{plugin} in '{mod}' was made from an older version of '{src}' (it was updated "
                                f"since). Redo that change in xEdit, or turn '{mod}' off."))
        if not int(self.setting("fps_cap") or 0):
            from . import ini
            vsync = ini.get(os.path.join(self.ini_dir(), "FalloutCustom.ini"), "Display", "iPresentInterval") \
                or ini.get(os.path.join(self.ini_dir(), "FalloutPrefs.ini"), "Display", "iPresentInterval")
            if vsync == "0":
                out.append(("warn", "V-Sync is off and there's no FPS cap: above ~120 FPS physics can break "
                                    "(bouncing NPCs). Turn on the FPS cap in Settings."))
        return out

    def catch(self, log=_quiet):
        self.need()
        if self.nvf:
            raise FolmError("NVForever writes into its own folder, never into the mods, so there's nothing to catch.")
        if not self.deployed:
            raise FolmError("Nothing is deployed, so there's nothing to catch.")
        return self._catch_into(self.overwrite_dir, log)

    def _catch_into(self, target, log=_quiet):
        """Collect stray game-folder files into `target`, leaving FOLM's own settings files (dxvk.conf
        for the FPS cap) out of it: they're undone first and written again afterwards."""
        self._game_settings(apply=False)
        try:
            return dep.catch(self.manifest, target, log)
        finally:
            self._game_settings(apply=True)

    def plugin_order(self):
        """[(name, active, load_index_or_None)], problems."""
        self.need()
        plugins, bad = self._nvf_plugins() if self.nvf else loadorder.scan_plugins(self.data_dir)
        lc = self.loot_check()
        extra, ranks = (lc[0], lc[1]) if lc else ({}, {})
        order, problems = loadorder.sort_plugins(plugins, self.cur["plugin_order"], self.game, extra, ranks,
                                                 self.cur.get("plugin_last", []))
        self.last_loot_messages = lc[2] if lc else []
        problems = loadorder.active_problems(plugins, problems, self.cur["disabled_plugins"])
        dis = {d.lower() for d in self.cur["disabled_plugins"]}
        rows, i = [], 0
        for n in order:
            on = n.lower() not in dis
            rows.append((n, on, i if on else None, plugins[n]["masters"]))
            i += on
        return rows, bad + problems

    def move_plugin(self, name, where):
        """Move a plugin in the load order. where: "earlier" / "later" (one place, among the plugins it's
        free to swap with: masters and LOOT rules still win), "end" (keep it at the end, after plugins
        added later too; the last one put there loads last) or "auto" (back to FOLM's own order)."""
        last = [p for p in self.cur.get("plugin_last", []) if p.lower() != name.lower()]
        if where == "end":
            last.append(name)
        elif where in ("earlier", "later"):
            rows, _ = self.plugin_order()
            names = [r[0] for r in rows]
            i = next(k for k, n in enumerate(names) if n.lower() == name.lower())
            j = i - 1 if where == "earlier" else i + 1
            if 0 <= j < len(names):
                names[i], names[j] = names[j], names[i]
            pinned = {p.lower() for p in last}
            self.cur["plugin_order"] = [n for n in names if n.lower() not in pinned]
            if any(p.lower() == name.lower() for p in self.cur.get("plugin_last", [])):   # moving among the end ones
                last = [n for n in names if n.lower() in pinned or n.lower() == name.lower()]
        elif where == "auto":
            self.cur["plugin_order"] = [p for p in self.cur["plugin_order"] if p.lower() != name.lower()]
        self.cur["plugin_last"] = last
        self.save()

    def set_plugin_active(self, name, on):
        dis = [d for d in self.cur["disabled_plugins"] if d.lower() != name.lower()]
        if not on:
            dis.append(name)
        self.cur["disabled_plugins"] = dis
        self.save()

    @contextlib.contextmanager
    def reusing_conflicts(self):
        """Inside this block the conflict scan runs once and is shared (the mod list, its sections and
        the Conflicts tab all need it). Nothing may change the mods inside the block. The shared scan is this
        thread's only: the window's refresh runs in the background, and a click meanwhile scans afresh."""
        t = self._conflict_tls()
        t.cache, t.reuse = None, True
        try:
            yield
        finally:
            t.cache, t.reuse = None, False

    def _conflict_tls(self):
        t = self.__dict__.get("_ctls")
        if t is None:
            t = self.__dict__.setdefault("_ctls", threading.local())
        return t

    def conflicts(self, only=None):
        self.need()
        t = self._conflict_tls()
        if getattr(t, "reuse", False):
            if getattr(t, "cache", None) is None:
                t.cache = self._scan_conflicts()
            c = t.cache
        else:
            c = self._scan_conflicts()
        if only:
            c = {p: v for p, v in c.items() if any(x.lower() == only.lower() for x in v)}
        return c

    def _scan_conflicts(self):
        baseline = None
        if self.deployed and os.path.exists(self.manifest):
            with open(self.manifest) as fh:
                baseline = json.load(fh).get("baseline")
        return dep.conflicts(self.data["game_dir"], self.data_dir, self.mods_dir, self.enabled(), baseline)

    def conflict_marks(self):
        """{mod_name: (files_won, files_lost)} for the mod list's conflict icons."""
        marks = {}
        for path, provs in self.conflicts().items():
            for i, m in enumerate(provs):
                w, l = marks.get(m, (0, 0))
                marks[m] = (w + 1, l) if i == len(provs) - 1 else (w, l + 1)
        return marks

    def overwrite_shadows(self):
        """Files in Overwrite that an enabled mod also has (see deploy.overwrite_shadows)."""
        return dep.overwrite_shadows(self.mods_dir, self.enabled(), self.overwrite_dir)

    def set_aside_overwrite(self, kinds=("older",), log=_quiet):
        """Move Overwrite's copies of mod files out of the way (kinds: "same", "older"), into a dated folder
        under backups, nothing deleted. If deployed, undeploys first and deploys again after, since the game
        folder is using those files."""
        hits = [x for x in self.overwrite_shadows() if x["kind"] in kinds]
        if not hits:
            if "older" in kinds:                    # asked for (the identical tidy at deploy stays quiet)
                log("Overwrite: no older copies of mod files.")
            return 0
        if self.deployed:
            self.undeploy(log=log)
            n = self.set_aside_overwrite(kinds, log)
            self.deploy(log=log)
            return n
        dest = os.path.join(self.dir, "backups", "overwrite set aside",
                            f"{self.active} {time.strftime('%Y-%m-%d %H%M%S')}")
        n = dep.set_aside(self.overwrite_dir, [x["path"] for x in hits], dest)
        by = {}
        for x in hits:
            by[x["mod"]] = by.get(x["mod"], 0) + 1
        what = " and ".join({"same": "identical", "older": "older"}[k] for k in kinds)
        log(f"Overwrite: set aside {n} {what} copies of mod files ("
            + ", ".join(f"{mod}: {c}" for mod, c in by.items()) + f") -> {dest}")
        self._conflict_tls().cache = None
        return n

    def overwrite_files(self):
        d = self.overwrite_dir
        return sorted(dep.walk_rel(d)) if os.path.isdir(d) else []

    # ------------------------------------------------------------ library + launch
    def library_folders(self):
        return self.data.setdefault("library_folders", [])

    def add_library_folder(self, folder):
        f = os.path.abspath(os.path.expanduser(folder))
        if f not in self.library_folders():
            self.library_folders().append(f)
            self.save()

    def remove_library_folder(self, folder):
        if folder in self.library_folders():
            self.library_folders().remove(folder)
            self.save()

    def scan_library(self):
        """Detect every mod file in the library folders; unreadable ones come back as type 'error'."""
        out = []
        for p in detect.scan(self.library_folders()):
            try:
                out.append(detect.detect(p))
            except (ValueError, OSError) as e:
                out.append({"source": p, "type": "error", "warnings": [str(e)], "plugins": []})
        return out

    # ------------------------------------------------------------ GECK (mod making)
    GECK_SETTINGS = {"General": {"bAllowMultipleMasterLoads": "1", "bUseMultibounds": "0"}}

    GECK_EXES = ("geck.exe", "fallout3 - garden of eden creation kit.exe")

    def geck_path(self):
        g = self.data["game_dir"]
        for f in sorted(os.listdir(g)):
            if f.lower() in self.GECK_EXES:
                return os.path.join(g, f)
        return None

    def _geck_ini(self):
        """Make GECK accept several master files (needed to build anything that uses a DLC or another mod's ESM)."""
        d = self._my_games()
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "GECKCustom.ini")
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(path) else []
        for section, keys in self.GECK_SETTINGS.items():
            if f"[{section}]" not in [l.strip() for l in lines]:
                lines += ["", f"[{section}]"]
            at = [l.strip() for l in lines].index(f"[{section}]")
            for k, v in keys.items():
                if not any(l.split("=", 1)[0].strip().lower() == k.lower() for l in lines):
                    lines.insert(at + 1, f"{k}={v}")
        open(path, "w").write("\n".join(lines).strip() + "\n")
        return path

    def geck(self, edit_mod=None, log=_quiet, runner=None):
        """Open GECK with this profile's mods; when it closes, capture what was saved.

        edit_mod: put changes back into that mod. Otherwise new files go to this
        profile's Overwrite, and keep_as_mod() turns them into a new mod.
        Returns the list of captured files (game-relative).
        """
        self.need()
        if edit_mod:
            self.mod(edit_mod)
        exe = self.geck_path()
        if not exe and runner is None:
            raise FolmError("GECK isn't installed. In Steam: Library > Tools > " + (
                            "'Fallout 3 Garden of Eden Creation Kit'" if self.game == "wanderer" else
                            "'Fallout New Vegas: Garden of Eden Creation Kit'") + " (it installs into the game folder).")
        if not self.deployed:
            self.deploy(log)
        self._geck_ini()
        before = set(self.overwrite_files())
        if runner:
            runner()
        else:
            g = self.data["game_dir"]
            from . import wintool
            try:
                wine, _ = wintool.find_wine(steam_roots(), steam_libraries())
            except wintool.ToolError as e:
                raise FolmError(f"to run GECK, {e}")
            from .requires import LOADERS
            name = next((f for f in os.listdir(g) if f.lower() == LOADERS[self.game]), None)
            try:                                    # Proton's wine, or wine64 without 32-bit support
                wine = wintool.wine_for(wine, os.path.join(g, name) if name else exe)
            except wintool.ToolError as e:
                raise FolmError(f"to run GECK: {e}")
            cmd = [wine, name, "-editor"] if name else [wine, os.path.basename(exe)]   # with xNVSE / FOSE
            env = dict(os.environ, WINEPREFIX=wineprefix.wine_dir(self.data["prefix"]), WINEDEBUG="-all")
            log("Opening GECK (close it when you're done; FOLM will collect what you saved)...")
            subprocess.Popen(cmd, cwd=g, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait()
            time.sleep(3)
            while subprocess.run(["pgrep", "-fi", "[g]eck.exe|[g]arden of eden creation kit.exe"],
                                 capture_output=True).returncode == 0:
                time.sleep(2)                       # nvse_loader returns early; wait for GECK itself
        target = os.path.join(self.mods_dir, edit_mod) if edit_mod else self.overwrite_dir
        self._catch_into(target, log)
        if edit_mod:
            got = sorted(dep.walk_rel(target))
            log(f"Changes saved into {edit_mod!r}. Deploy to put them in the game.")
            return got
        got = sorted(set(self.overwrite_files()) - before)
        log(f"GECK closed: {len(got)} new or changed file(s) collected." if got else "GECK closed: nothing new was saved.")
        return got

    def keep_as_mod(self, name):
        """Turn this profile's Overwrite (e.g. what you just saved in GECK) into a new mod."""
        src = self.overwrite_dir
        if not os.path.isdir(src) or not os.listdir(src):
            raise FolmError("there's nothing in Overwrite to keep")
        dest = os.path.join(self.mods_dir, name)
        if os.path.exists(dest):
            raise FolmError(f"a mod called {name!r} already exists")
        was = self.deployed
        if was:
            self.undeploy()
        os.rename(src, dest)
        self.cur["mods"].append({"name": name, "enabled": True, "type": "folder", "notes": "Made in GECK.",
                                 "tags": ["ours"], "category": "Our mods"})
        self.save()
        if was:
            self.deploy()
        return name

    # ------------------------------------------------------------ Tools tab (xEdit, xLODGen)
    def tools_status(self):
        """Every tool in the catalog with whether it's installed here: [{id, name, what, how, get, exe, version}]."""
        from . import tools
        out = []
        for t in tools.CATALOG:
            if t["id"] == "geck":
                exe = self.geck_path() if self.data.get("game_dir") and os.path.isdir(self.data["game_dir"]) else None
            else:
                exe = tools.find_exe(tools.tools_dir(home(), t["id"]), t["id"], self.game)
            if t["id"] == "geck":
                ver = tools.pe_version(exe) if exe else None
            else:
                ver = tools.tool_version(tools.tools_dir(home(), t["id"]), exe) if exe else None
            out.append({"id": t["id"], "name": t["names"][self.game], "what": t["what"], "how": t["how"],
                        "get": t["get"][self.game], "exe": exe, "version": ver})
        return out

    def install_tool(self, archive, tool_id, log=_quiet):
        """Unpack a tool download into FOLM's tools folder (replacing an older copy). Not deployed."""
        from . import tools
        dest = tools.tools_dir(home(), tool_id)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = tempfile.mkdtemp(prefix=f".{tool_id}-", dir=os.path.dirname(dest))
        try:
            if archive.lower().endswith(".exe"):
                shutil.copy2(archive, os.path.join(tmp, os.path.basename(archive)))
            else:
                archive_mod.extract(archive, tmp)
            if not tools.find_exe(tmp, tool_id, self.game):
                raise FolmError(f"{os.path.basename(archive)} doesn't contain the tool's program")
            keep = os.path.join(dest, "FOLM backups")          # xEdit backups survive an update
            if os.path.isdir(keep):
                shutil.move(keep, os.path.join(tmp, "FOLM backups"))
            if os.path.isdir(dest):
                shutil.rmtree(dest)
            os.rename(tmp, dest)
            tools.save_version(dest, archive)
        except archive_mod.ArchiveError as e:
            raise FolmError(str(e))
        finally:
            if os.path.isdir(tmp):
                shutil.rmtree(tmp, ignore_errors=True)
        name = tools.BY_ID[tool_id]["names"][self.game]
        log(f"Installed the tool {name}. Open it from the Tools tab.")
        return name, {"type": "tool", "tool": tool_id, "warnings": []}

    # xEdit and xLODGen can save over any plugin they load. A "tool session" makes that safe:
    #  * the game's own plugins (Fallout3.esm, DLC ESMs) are copied aside first,
    #  * each deployed mod plugin (normally a hard link to the mod's own file) is swapped for a copy, so
    #    nothing a tool writes can reach the mod's original,
    #  * the tool's earlier output is snapshotted (hard links: no extra space),
    #  * a journal on disk lists all of it, so if FOLM is closed or crashes mid-run, the next deploy,
    #    undeploy or tool run finishes the job: changed plugins go into the tool's mod, originals go back.
    TOOL_PLUGINS = (".esm", ".esp", ".esl")

    def _tool_session_dir(self):
        return os.path.join(home(), "tools", f"session-{self.edition}")

    def _begin_tool_session(self, target, log=_quiet):
        sd = self._tool_session_dir()
        if os.path.exists(os.path.join(sd, "journal.json")):
            self._finish_tool_session(log)
        if os.path.isdir(sd):
            shutil.rmtree(sd)
        os.makedirs(os.path.join(sd, "game"))
        ours, mf = set(), {"files": []}
        if os.path.exists(self.manifest):
            with open(self.manifest) as fh:
                mf = json.load(fh)
            ours = {os.path.normpath(r["target"]) for r in mf.get("files", [])}
        game = [f for f in (os.listdir(self.data_dir) if os.path.isdir(self.data_dir) else [])
                if f.lower().endswith(self.TOOL_PLUGINS) and os.path.isfile(os.path.join(self.data_dir, f))
                and not os.path.islink(os.path.join(self.data_dir, f))
                and os.path.normpath(os.path.join(self.data_dir, f)) not in ours]
        linked = [r for r in mf.get("files", []) if r.get("how") == "link"
                  and r["target"].lower().endswith(self.TOOL_PLUGINS)
                  and os.path.exists(r["target"]) and os.path.exists(r["source"])
                  and os.path.samefile(r["target"], r["source"])]
        need = sum(os.path.getsize(os.path.join(self.data_dir, f)) for f in game) + \
            sum(os.path.getsize(r["source"]) for r in linked)
        free = min(shutil.disk_usage(sd).free, shutil.disk_usage(self.data_dir).free)
        if free < need + (512 << 20):
            shutil.rmtree(sd, ignore_errors=True)
            raise FolmError(f"Not enough free disk space to protect your plugins while the tool runs: it needs "
                            f"about {(need >> 20) + 512} MB free, there's {free >> 20} MB. Free some space and try again.")
        journal = {"target": target, "game": {}, "linked": [], "snapshot": None}
        if os.path.isdir(target) and os.listdir(target):          # the tool's earlier work, kept
            snap = os.path.join(self._tool_history_dir(target), time.strftime("%Y-%m-%d_%H%M%S"))
            for rel in dep.walk_rel(target):
                d = os.path.join(snap, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                try:
                    os.link(os.path.join(target, rel), d)
                except OSError:
                    shutil.copy2(os.path.join(target, rel), d)
            journal["snapshot"] = snap
            self._prune_history(target)
        jpath = os.path.join(sd, "journal.json")

        def write():
            with open(jpath + ".tmp", "w") as fh:
                json.dump(journal, fh, indent=1)
            os.replace(jpath + ".tmp", jpath)
        write()                                                    # before anything is changed
        if game or linked:
            log(f"  protecting {len(game) + len(linked)} plugin(s) while the tool runs "
                f"({(need >> 20)} MB copied; this takes a moment)")
        for f in game:
            p = os.path.join(self.data_dir, f)
            shutil.copy2(p, os.path.join(sd, "game", f))
            st = os.stat(p)
            journal["game"][f] = [st.st_ino, st.st_size, st.st_mtime_ns]
            write()
        for r in linked:
            t = r["target"]
            tmp = t + ".folm-copy"
            shutil.copy2(r["source"], tmp)                         # keeps the date (Fallout 3's load order)
            os.replace(tmp, t)                                     # the game folder now has a separate copy
            st = os.stat(t)
            journal["linked"].append({"target": t, "source": r["source"],
                                      "stat": [st.st_ino, st.st_size, st.st_mtime_ns]})
            write()
        return journal

    def _tool_history_dir(self, target):
        return os.path.join(home(), "tools", "earlier output", self.edition, os.path.basename(target))

    def _prune_history(self, target, keep=10):
        d = self._tool_history_dir(target)
        runs = sorted(os.listdir(d)) if os.path.isdir(d) else []
        for old in runs[:-keep]:
            shutil.rmtree(os.path.join(d, old), ignore_errors=True)

    def _finish_tool_session(self, log=_quiet):
        """Put the game folder back the way FOLM left it; what the tool changed goes into its mod.
        Returns {"changed": n, "made_from": {rel: {"from", "fp"}}}. Safe to run again after a crash."""
        sd = self._tool_session_dir()
        jpath = os.path.join(sd, "journal.json")
        if not os.path.exists(jpath):
            return {"changed": 0, "made_from": {}}
        with open(jpath) as fh:
            journal = json.load(fh)
        target = journal["target"]
        changed, made_from = 0, {}

        def into_mod(p, rel):
            d = os.path.join(target, rel)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            if os.path.lexists(d):
                os.remove(d)                     # (the earlier version is in the snapshot)
            shutil.move(p, d)

        for f, was in journal["game"].items():
            copy, p = os.path.join(sd, "game", f), os.path.join(self.data_dir, f)
            if not os.path.exists(copy):
                continue
            now = os.stat(p) if os.path.exists(p) else None
            if now and [now.st_ino, now.st_size, now.st_mtime_ns] == was:
                os.remove(copy)
                continue
            if now:
                made_from[f] = {"from": "game", "fp": self.file_fingerprint(copy)}
                into_mod(p, f)
                changed += 1
                log(f"  {f} (a game file) was changed: the new version is in {os.path.basename(target)!r}, "
                    "the original is back in the game folder")
            shutil.move(copy, p)
        for rec in journal["linked"]:
            t, s = rec["target"], rec["source"]
            if os.path.exists(t) and os.path.exists(s) and os.path.samefile(t, s):
                continue                          # never swapped (FOLM stopped before this one)
            if os.path.exists(t):
                st = os.stat(t)
                if [st.st_ino, st.st_size, st.st_mtime_ns] != rec["stat"]:
                    rel = os.path.relpath(t, self.data_dir)
                    if rel.startswith(".."):
                        rel = os.path.join(dep.ROOT_DIR, os.path.relpath(t, self.data["game_dir"]))
                    inside = os.path.commonpath([os.path.abspath(s), os.path.abspath(target)]) == \
                        os.path.abspath(target)
                    if not inside:
                        made_from[rel] = {"from": s, "fp": self.file_fingerprint(s)}
                    into_mod(t, rel)
                    changed += 1
                else:
                    os.remove(t)                  # unchanged copy
            if not os.path.lexists(t) and os.path.exists(s):
                os.link(s, t)                     # back to the normal hard link
        # half-written saves (xEdit stopped while saving) don't belong in a mod
        for f in os.listdir(self.data_dir) if os.path.isdir(self.data_dir) else []:
            if re.search(r"\.(esm|esp|esl)\.save(\.|$)", f, re.I) or f.lower().endswith(".folm-copy"):
                d = os.path.join(sd + "-unfinished", f)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.move(os.path.join(self.data_dir, f), d)
                log(f"  {f} looks like an unfinished save; kept aside in {os.path.dirname(d)}")
        os.remove(jpath)
        shutil.rmtree(sd, ignore_errors=True)
        return {"changed": changed, "made_from": made_from}

    def finish_interrupted_tool(self, log=_quiet):
        """If a tool run was interrupted (FOLM closed or crashed), finish it now."""
        if not os.path.exists(os.path.join(self._tool_session_dir(), "journal.json")):
            return None
        log("Finishing an xEdit/xLODGen run that was interrupted...")
        with open(os.path.join(self._tool_session_dir(), "journal.json")) as fh:
            target = json.load(fh)["target"]
        res = self._finish_tool_session(log)
        if res["changed"]:
            self._register_tool_mod(os.path.basename(target), "a tool", res["made_from"])
        return res

    def _register_tool_mod(self, mod_name, tool_name, made_from):
        target = os.path.join(self.mods_dir, mod_name)
        if not os.path.isdir(target) or not os.listdir(target):
            return False
        entry = next((x for x in self.cur["mods"] if x["name"] == mod_name), None)
        if entry is None:
            entry = {"name": mod_name, "enabled": True, "type": "folder", "tags": ["ours"],
                     "notes": f"Made by {tool_name} in FOLM. Earlier versions: {self._tool_history_dir(target)}",
                     "category": "Our mods"}
        else:
            self.cur["mods"].remove(entry)
        entry["enabled"] = True
        entry.setdefault("made_from", {}).update(made_from)
        self.cur["mods"].append(entry)            # last, so its edits win over the plugins they came from
        self.save()
        return True

    def stale_tool_output(self):
        """[(mod, plugin, source mod)] for tool-made plugins whose original has changed since (mod updated)."""
        out = []
        for x in self.mods():
            if not x.get("enabled"):
                continue
            for rel, info in (x.get("made_from") or {}).items():
                src = info.get("from")
                if not src or src == "game" or not os.path.exists(os.path.join(self.mods_dir, x["name"], rel)):
                    continue
                now = self.file_fingerprint(src) if os.path.exists(src) else None
                if now and info.get("fp") and now != info["fp"]:
                    out.append((x["name"], os.path.basename(rel), os.path.relpath(src, self.mods_dir).split(os.sep)[0]))
        return out

    def run_tool(self, tool_id, log=_quiet, runner=None, extra_args=()):
        """Run xEdit or xLODGen on this profile's mods (deployed first). What it saves becomes a mod:
        "xEdit output" / "Generated LOD" (made, or added to, and enabled). Returns that mod's name or None.
        Your mods' files and the game's own plugins can't be changed by it (see _begin_tool_session)."""
        from . import tools, wintool, wineprefix
        self.need()
        if tool_id == "geck":
            return self.geck(log=log, runner=runner)
        info = next(t for t in self.tools_status() if t["id"] == tool_id)
        exe = info["exe"]
        if not exe and runner is None:
            raise FolmError(f"{info['name']} isn't installed. {tools.BY_ID[tool_id]['how']} ({info['get']})")
        if runner is None and wineprefix.prefix_busy(self.data["prefix"]):
            raise FolmError(f"Close the game first: {info['name']} can't work on files the game has open.")
        if runner is None:
            try:
                wine, _ = wintool.find_wine(steam_roots(), steam_libraries())
            except wintool.ToolError as e:
                raise FolmError(f"to run {info['name']}, {e}")
            try:                                    # FNVEdit64 / xLODGenx64 run even without 32-bit support
                wine = wintool.wine_for(wine, exe)
            except wintool.ToolError as e:
                raise FolmError(f"to run {info['name']}: {e}")
        if not self.deployed:
            self.deploy(log)
        mod_name = tools.OUTPUT_MOD[tool_id]
        target = os.path.join(self.mods_dir, mod_name)
        os.makedirs(os.path.join(home(), "tools"), exist_ok=True)
        work = tempfile.mkdtemp(prefix=f".run-{tool_id}-", dir=os.path.join(home(), "tools"))
        out = os.path.join(work, "output")
        os.makedirs(out)
        self._begin_tool_session(target, log)
        try:
            if runner:
                runner(out)
            else:
                cmd = [wine, os.path.basename(exe)] + tools.args_for(tool_id, self.game, self.data_dir, out) \
                    + list(extra_args)
                env = dict(os.environ, WINEPREFIX=wineprefix.wine_dir(self.data["prefix"]), WINEDEBUG="-all")
                log(f"Opening {info['name']} (close it when you're done; FOLM collects what it saved)...")
                subprocess.Popen(cmd, cwd=os.path.dirname(exe), env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait()
                b = os.path.basename(exe)
                while subprocess.run(["pgrep", "-fi", f"[{b[0]}]{re.escape(b[1:])}"],
                                     capture_output=True).returncode == 0:
                    time.sleep(2)
        finally:
            res = self._finish_tool_session(log)        # always: even if the tool or FOLM failed
        try:
            got = res["changed"]
            # xEdit's backups and cache go with the tool, not into a mod
            keep = os.path.join(tools.tools_dir(home(), tool_id), "FOLM backups", self.edition)
            if os.path.isdir(self.data_dir):
                for d in os.listdir(self.data_dir):
                    if tools.is_tool_clutter(d) and os.path.isdir(os.path.join(self.data_dir, d)):
                        dest = os.path.join(keep, d)
                        os.makedirs(dest, exist_ok=True)
                        for rel in dep.walk_rel(os.path.join(self.data_dir, d)):
                            os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
                            shutil.move(os.path.join(self.data_dir, d, rel), os.path.join(dest, rel))
                        shutil.rmtree(os.path.join(self.data_dir, d), ignore_errors=True)
            got += self._catch_into(target, log)
            for rel in dep.walk_rel(out):
                d = os.path.join(target, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                if os.path.lexists(d):
                    os.remove(d)
                shutil.move(os.path.join(out, rel), d)
                got += 1
        finally:
            shutil.rmtree(work, ignore_errors=True)
        if not self._register_tool_mod(mod_name, info["name"], res["made_from"]):
            if os.path.isdir(target):
                os.rmdir(target)
            log(f"{info['name']} closed: nothing was saved.")
            return None
        self.deploy(log)
        log(f"{info['name']} closed: {got} file(s) saved into the mod {mod_name!r} (enabled and deployed). "
            "Turn that mod off to undo it.")
        return mod_name

    def clean_plugin(self, plugin, log=_quiet, runner=None):
        """Clean a plugin LOOT says is dirty, with xEdit's Quick Auto Clean. The cleaned copy goes into
        'xEdit output' (turn it off to undo); the mod's own file and the game's files stay as they were."""
        if plugin.lower() in ("falloutnv.esm", "fallout3.esm"):
            raise FolmError(f"{plugin} is the game's main file: it should never be cleaned.")
        log(f"Cleaning {plugin} with xEdit (Quick Auto Clean). Its window closes by itself when it's done.")
        from . import tools
        info = next((t for t in self.tools_status() if t["id"] == "xedit"), None)
        if runner is None and info and info.get("exe"):
            tools.skip_developer_message(self.plugins_txt, self.game, info.get("version"))
        return self.run_tool("xedit", log=log, runner=runner,
                             extra_args=["-QAC", "-autoexit", "-autoload", plugin])

    def latest_session(self):
        d = os.path.join(self.dir, "sessions")
        # only real session folders: other files (perf-*.csv from the frame-time recorder) sort after them
        runs = sorted(r for r in os.listdir(d) if os.path.isfile(os.path.join(d, r, "session.json"))) \
            if os.path.isdir(d) else []
        return os.path.join(d, runs[-1]) if runs else None

    def crash_report(self, session=None):
        """(Re)build the crash report for a play session (default: the latest). Returns (path, crashed, findings)."""
        from . import crash
        session = session or self.latest_session()
        if not session:
            raise FolmError("no play sessions recorded yet (launch with Play first)")
        return crash.write_report(session, self.data["game_dir"])

    def play_watched(self, log=_quiet, stop=None):
        """Launch through Steam, watch the session, write a report when the game exits."""
        from . import crash
        if self.nvf:
            r = self.launch()
            from . import nvforever
            err = nvforever.early_exit(r.get("proc"))
            if err is not None:
                raise FolmError(nvforever.start_failure(err, in_flatpak()))
            log(f"NVForever started with {len(r['layers'])} mod folder(s). Its logs are in {r['home']}/logs.")
            from . import nvforever
            for line in nvforever.info_lines(r["dlls"]):
                log("  " + line)
            return {"report": None, "crashed": False, "findings": [], "started": None}
        if in_flatpak():                     # the sandbox can't see the game's process, so nothing to watch
            self.launch()
            log("Game launched. (The Flatpak can't watch the game for crashes; the AppImage can.)")
            return {"report": None, "crashed": False, "findings": [], "started": None}
        session = crash.start(self)
        self.launch()
        if self.setting("borderless"):
            from . import window
            window.borderless_when_ready(self.game, log=log, stop=stop)
        log("Game launched; FOLM is watching for crashes...")
        seen = crash.watch(session, stop=stop)
        if stop and stop():
            log("Stopped watching the game. It keeps running if it was; no crash report for this session.")
            return {"report": None, "crashed": False, "findings": [], "started": seen}
        if not seen:
            log("The game didn't seem to start within 3 minutes.")
        path, crashed, findings = crash.write_report(session, self.data["game_dir"])
        log(("Crash detected. " if crashed else "Game closed normally. ") + f"Report: {path}")
        return {"report": path, "crashed": crashed, "findings": findings, "started": seen}

    def launch(self):
        """Start the game through Steam (Proton handles the rest)."""
        self.need()
        if self.nvf:
            return self._nvf_launch()
        if not self.deployed:                               # (deployed: the next Deploy moves it, Play says so)
            self.match_steam_copy()
        app = self._true_app_id()
        cmd = steam_command(app)
        if not cmd:
            raise FolmError("Couldn't find Steam: no steam program, no Flatpak Steam, and no xdg-open to "
                            "open a steam:// link. Install Steam (folm.py doctor says how).")
        self.steam_fixes()                                  # only does something while Steam is closed
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return app

    # ------------------------------------------------------------ the NVForever edition (folm_core/nvforever.py)
    # NVForever plays New Vegas in its own engine. Its mods are staged here like any edition's, but nothing is
    # put into the game: NVForever is started with each enabled mod folder as a --mod-layer (lowest priority
    # first, as FOLM lists them), and reads its plugin list from its own folder, which FOLM writes. It only
    # takes plugins from its own mods folder, so the enabled mod folders are linked there too.
    def nvforever_launcher(self):
        from . import appprefs, nvforever
        return nvforever.find_launcher(appprefs.get(home(), "nvforever_launcher"))

    def set_nvforever_launcher(self, path):
        from . import appprefs, nvforever
        found = nvforever.launcher_under(os.path.abspath(os.path.expanduser(path)))
        if not found:
            raise FolmError(f"No NVForever release in {path}: FOLM looks for its nvforever.sh (or the nvforever "
                            "program) in that folder, or in a NVForever-… folder inside it.")
        appprefs.set(home(), "nvforever_launcher", found)
        return found

    def nvf_kinds(self, names=None):
        """{mod: 'builtin' / 'partly' / 'dll-only'} for mods with DLLs (others aren't listed)."""
        from . import nvforever
        names = [m["name"] for m in self.cur["mods"]] if names is None else names
        return {n: k for n, k, _ in nvforever.dll_report(self.mods_dir, names)}

    def nvf_script_check(self):
        """Check this profile's scripts with NVForever's own fnvtool (see nvforever.check_scripts): the active
        plugins in load order, and the enabled mod folders for Script Runner and function files."""
        from . import nvforever
        found = nvforever.fnvtool_for(self.nvforever_launcher())
        if not found:
            raise FolmError("NVForever's fnvtool wasn't found beside its launcher: it comes with NVForever's "
                            "release (set where it is with: folm.py nvforever --set-path <folder>).")
        owner = {}
        for name in self.enabled():                     # a later mod's copy of a plugin wins
            for f in self.mod_plugins(name):
                owner[f.lower()] = (name, os.path.join(self.mods_dir, name, f))
        rows, _problems = self.plugin_order()
        plugins = [(n, *owner.get(n.lower(), (None, None))[::-1]) for n, on, _, _ in rows if on]
        try:
            return nvforever.check_scripts(*found, self.data_dir, plugins, self._nvf_layers())
        except nvforever.ToolError as e:
            raise FolmError(str(e))

    def _courier_plugins_in_data(self):
        """Lowercase names of the plugins the Courier edition deployed at the top of Data: they belong to its
        profile, not to the game, so the NVForever edition leaves them out."""
        try:
            with open(os.path.join(home(), "courier", "deployed.json")) as fh:
                mf = json.load(fh)
        except (OSError, ValueError):
            return set()
        top = os.path.normpath(self.data_dir)
        return {os.path.basename(r["target"]).lower() for r in mf.get("files", [])
                if os.path.dirname(os.path.normpath(r["target"])) == top}

    def _nvf_base_plugins(self):
        plugins, bad = loadorder.scan_plugins(self.data_dir)
        courier = self._courier_plugins_in_data()
        return {n: h for n, h in plugins.items() if n.lower() not in courier}, bad

    def _nvf_plugins(self):
        """The game's own plugins, then the enabled mods' (a later mod's copy of a plugin wins), with headers."""
        from .plugins import PluginError, read_header
        plugins, bad = self._nvf_base_plugins()
        for name in self.enabled():
            for f in self.mod_plugins(name):
                try:
                    head = read_header(os.path.join(self.mods_dir, name, f))
                except (PluginError, OSError) as e:
                    bad.append(str(e))
                    continue
                for old in [k for k in plugins if k.lower() == f.lower()]:
                    del plugins[old]
                plugins[f] = head
        return plugins, bad

    def _nvf_deploy(self, log=_quiet):
        """Write NVForever's plugin list in this profile's load order, and link the enabled mod folders into
        NVForever's mods folder (it skips plugins anywhere else). Nothing is copied."""
        from . import nvforever
        for line in self.nvf_import_launcher():       # the launcher's own changes first, so they aren't lost
            log(line)
        rows, problems = self.plugin_order()
        names = [m["name"] for m in self.mods() if os.path.isdir(os.path.join(self.mods_dir, m["name"]))]
        if os.path.isdir(self.overwrite_dir):          # Overwrite (caught and tool-made files) wins over every mod
            names.append(self.overwrite_name)
        _, clash = nvforever.link_mods(self.mods_dir, names)
        on = {m["name"]: bool(m.get("enabled", True)) for m in self.mods()}
        nvforever.write_mod_order([(n, on.get(n, True)) for n in names if n not in clash],
                                  [n for n in names if n not in clash])
        problems = problems + [f"NVForever's mods folder already has a '{n}' that isn't FOLM's, so this mod's "
                               "plugins won't load there; rename one of them" for n in clash]
        off = [f for mod in self.mods() if not mod["enabled"] for f in self.mod_plugins(mod["name"])]
        path = nvforever.write_plugins([(n, on) for n, on, _, _ in rows], managed=off)
        if nvforever.ensure_game_path(self.data["game_dir"]):
            log(f"NVForever had no settings yet: pointed it at {self.data['game_dir']}.")
        active = [n for n, on, _, _ in rows if on]
        log(f"NVForever's plugin list: {len(active)} active plugin(s), in this profile's order ({path}).")
        for p in problems:
            log(f"  ! {p}")
        with open(self.deploy_state, "w") as fh:
            json.dump(self._fingerprint(), fh, indent=1)
        self._nvf_mark_written()
        return {"order": [n for n, *_ in rows], "active": active, "problems": problems,
                "loot": getattr(self, "last_loot_messages", []), "save_warnings": []}

    # ------------------------------------------------------------ NVForever's launcher <-> FOLM
    _nvf_sync = property(lambda s: os.path.join(s.dir, "launcher-sync.json"))

    def _nvf_files(self):
        from . import nvforever
        h = nvforever.home()
        return {"mod_order": os.path.join(h, nvforever.MOD_ORDER_FILE), "plugins": os.path.join(h, nvforever.PLUGINS_FILE)}

    def _nvf_mark_written(self):
        """Remember the launcher's two lists as FOLM wrote them, so a later change there is seen as the launcher's."""
        stamp = {}
        for k, p in self._nvf_files().items():
            try:
                stamp[k] = os.stat(p).st_mtime_ns
            except OSError:
                stamp[k] = None
        with open(self._nvf_sync, "w") as fh:
            json.dump({"profile": self.active, **stamp}, fh)

    def nvf_import_launcher(self):
        """Take what was changed in NVForever's launcher (Mods page: folder order and ticks, and its plugin list)
        since FOLM last wrote those lists into this profile. Returns lines saying what changed; [] if nothing."""
        from . import nvforever
        if not self.nvf or not self.ready:
            return []
        try:
            with open(self._nvf_sync) as fh:
                seen = json.load(fh)
        except (OSError, ValueError):
            return []                                 # FOLM hasn't written them yet: nothing of FOLM's to update
        if seen.get("profile") != self.active:
            return []                                 # written for another profile: the next deploy rewrites them
        files, out = self._nvf_files(), []
        changed = {k for k, p in files.items() if os.path.exists(p) and os.stat(p).st_mtime_ns != seen.get(k)}
        if "mod_order" in changed:
            rows = [r for r in nvforever.read_mod_order_file() if not r[2]]
            byname = {m["name"].lower(): m for m in self.mods()}
            listed = [byname[n.lower()] for n, _, _ in rows if n.lower() in byname]
            if listed:
                flips = []
                for n, on, _ in rows:
                    m = byname.get(n.lower())
                    if m and bool(m.get("enabled", True)) != on:
                        m["enabled"] = on
                        flips.append(f"{n} {'on' if on else 'off'}")
                old = [m["name"] for m in self.mods()]
                ids = {id(m) for m in listed}
                rest = iter(listed)
                self.cur["mods"] = [next(rest) if id(m) in ids else m for m in self.cur["mods"]]
                moved = old != [m["name"] for m in self.mods()]
                if flips or moved:
                    out.append("Took the mod list from NVForever's launcher: "
                               + ", ".join(flips + (["new order"] if moved else [])) + ".")
        if "plugins" in changed:
            try:
                with open(files["plugins"], encoding="utf-8", errors="replace") as fh:
                    listed = nvforever.parse(fh.read())
            except OSError:
                listed = []
            known, _ = self._nvf_plugins()
            lc = {k.lower(): k for k in known}
            ours = [(lc[n.lower()], a) for n, a in listed if n.lower() in lc]
            if ours:
                order = [n for n, _ in ours]
                off = [n for n, a in ours if not a]
                was_off = {d.lower() for d in self.cur["disabled_plugins"]}
                if order != [p for p in self.cur["plugin_order"] if p.lower() in lc] or \
                        {o.lower() for o in off} != {d for d in was_off if d in lc}:
                    new = iter(order)                 # the launcher's order, in the places those plugins had;
                    merged = [next(new, None) if p.lower() in lc else p for p in self.cur["plugin_order"]]
                    self.cur["plugin_order"] = [p for p in merged if p] + list(new)  # turned-off mods' keep theirs
                    self.cur["disabled_plugins"] = [d for d in self.cur["disabled_plugins"] if d.lower() not in lc] + off
                    out.append(f"Took the plugin list from NVForever's launcher ({len(order) - len(off)} active).")
        extra = nvforever.launcher_only_mods(self.mods_dir)
        if extra and changed:
            out.append("Mods installed with NVForever's launcher (FOLM leaves them to it; they load in NVForever): "
                       + ", ".join(extra))
        if out:
            self.save()
        self._nvf_mark_written()
        return out

    def _nvf_layers(self):
        """The enabled mod folders, lowest priority first (a later folder's file wins), Overwrite last. Mods
        installed with NVForever's own launcher and ticked there come first: given any --mod-layer, NVForever
        loads only the layers it's given (audit, 2026-12-13: the launcher's ticked mods didn't load)."""
        from . import nvforever
        theirs = [os.path.join(nvforever.home(), "mods", n) for n, on in nvforever.launcher_mod_rows(self.mods_dir) if on]
        out = [p for p in theirs if os.path.isdir(p)]
        out += [os.path.join(self.mods_dir, n) for n in self.enabled() if os.path.isdir(os.path.join(self.mods_dir, n))]
        return out + ([self.overwrite_dir] if os.path.isdir(self.overwrite_dir) else [])

    def _nvf_preflight(self):
        from . import nvforever
        out = []
        if not self.nvforever_launcher():
            out.append(("error", "FOLM doesn't know where NVForever is: unpack a release (github.com/LootJunkieAzza/"
                                 "NVForever) and choose its folder (folm.py nvforever --set-path FOLDER)."))
        staged = nvforever.staged_update(self.nvforever_launcher())
        if staged:
            out.append(("warn", f"NVForever's last update stopped part-way: {len(staged)} new file(s) are waiting in "
                                f"{nvforever.release_dir(self.nvforever_launcher())} ({', '.join(staged[:3])}…). "
                                "Open NVForever's own launcher and run its update again, or unpack the new release "
                                "next to this one: FOLM uses the newest release it finds there."))
        gp = nvforever.game_path()
        if gp and os.path.normpath(gp) != os.path.normpath(self.data["game_dir"]):
            out.append(("error", f"NVForever is set to the game in {gp}, but this profile uses "
                                 f"{self.data['game_dir']}. Change Path in "
                                 f"{os.path.join(nvforever.home(), nvforever.INI_FILE)} so both use the same game."))
        if self._courier_plugins_in_data() or os.path.exists(os.path.join(home(), "courier", "deployed.json")):
            out.append(("warn", "The Courier edition's mods are deployed in the game's Data folder, and NVForever "
                                "reads that folder too, so they mix into this profile. Undeploy them in the Courier "
                                "edition first (its ▶ Play puts them back)."))
        if not self.deployed:
            out.append(("warn", "NVForever's plugin list isn't written yet, so it starts with the game's own plugins."))
        rows, problems = self.plugin_order()
        out += [("error", p) for p in problems]
        if any(n.lower() == "taleoftwowastelands.esm" and on for n, on, *_ in rows) and not nvforever.ttw_start_set():
            out.append(("warn", "Tale of Two Wastelands is on, but NVForever's new game isn't set to TTW's start, so "
                                "New Game skips TTW's start menu and wakes in Doc Mitchell's house. Turn on TTW under "
                                "'New game start' on NVForever's Mods page (NVForever reads it from its own "
                                "NVForever.ini, not from FalloutCustom.ini). Loading a save isn't affected."))
        stray = self._courier_leftovers_in_data()
        if stray:
            out.append(("warn", "Files from the Courier edition's mods are still in the game's Data folder though it "
                                "isn't deployed, and NVForever runs them: " + ", ".join(stray[:5])
                                + (f" and {len(stray) - 5} more" if len(stray) > 5 else "")
                                + ". They're hard links, so removing them from Data keeps the mod's own copy."))
        return out

    def _courier_leftovers_in_data(self):
        """Loose script files in Data/NVSE that are the very files (hard links) of a Courier-edition mod while
        Courier has nothing deployed: left behind, and NVForever's script runner picks them up."""
        if os.path.exists(os.path.join(home(), "courier", "deployed.json")):
            return []                               # deployed: the warning above covers it
        nvse = os.path.join(self.data_dir, "NVSE")
        cmods = os.path.join(home(), "courier", "mods")
        if not os.path.isdir(nvse) or not os.path.isdir(cmods):
            return []
        found = []
        for dp, _, fn in os.walk(nvse):
            for f in fn:
                p = os.path.join(dp, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_nlink < 2:
                    continue
                rel = os.path.relpath(p, self.data_dir)
                for mod in os.listdir(cmods):
                    q = os.path.join(cmods, mod, rel)
                    try:
                        if os.path.samefile(p, q):
                            found.append(rel)
                            break
                    except OSError:
                        continue
        return sorted(found)

    def _nvf_launch(self):
        from . import appprefs, nvforever
        launcher = self.nvforever_launcher()
        if not launcher:
            raise FolmError("FOLM doesn't know where NVForever is yet: choose its folder first "
                            "(folm.py nvforever --set-path FOLDER, or ▶ Play in the app asks).")
        layers = self._nvf_layers()
        app = nvforever.launcher_app(launcher) if appprefs.get(home(), "nvforever_open_launcher") else None
        if app:            # NVForever's own launcher: Play there takes the mod list FOLM just wrote (mod-order.txt)
            proc = nvforever.launch(app)
        else:
            proc = nvforever.launch(launcher, [a for layer in layers for a in ("--mod-layer", layer)])
        return {"launcher": app or launcher, "layers": layers, "home": nvforever.home(), "proc": proc,
                "dlls": nvforever.dll_report(self.mods_dir, self.enabled())}


# ------------------------------------------------------------ the change journal (folm_core/journal.py)
# Each profile change is written down after it's made, only when something really changed. Wrapping the
# methods here keeps the journal out of the methods themselves.
def _journaled():
    from . import journal

    def wrap(meth, after):
        orig = getattr(Manager, meth)

        def w(self, *a, **k):
            before = _snapshot(self)
            r = orig(self, *a, **k)
            try:
                after(self, before, r, *a, **k)
            except Exception:            # the journal must never break the change it records
                pass
            return r
        functools.update_wrapper(w, orig)    # keeps the signature visible: the GUI checks for a log argument
        setattr(Manager, meth, w)

    def _snapshot(self):
        try:
            p = self.cur
            return {"mods": [(m["name"], m.get("enabled", True), m.get("notes", ""), tuple(m.get("tags", [])))
                             for m in p["mods"]],
                    "disabled": [d.lower() for d in p.get("disabled_plugins", [])],
                    "order": list(p.get("plugin_order", [])), "last": list(p.get("plugin_last", [])),
                    "profile": self.active}
        except Exception:
            return None

    def mods_of(snap):
        return {n.lower(): (n, en, note, tags) for n, en, note, tags in (snap or {}).get("mods", [])}

    def on_install(self, before, r, archive, name=None, *a, **k):
        new = set(mods_of(_snapshot(self))) - set(mods_of(before))
        got = r[0] if isinstance(r, tuple) and r and isinstance(r[0], str) else name
        for n in sorted(new) or ([got.lower()] if got else []):
            journal.record(self, "install", mod=mods_of(_snapshot(self)).get(n, (got,))[0],
                           archive=os.path.basename(str(archive)))

    def on_add(self, before, r, name):
        journal.record(self, "add", mod=name)

    def on_remove(self, before, r, name):
        journal.record(self, "remove", mod=name)

    def on_enabled(self, before, r, name, on):
        was = mods_of(before).get(name.lower())
        if was is None or bool(was[1]) != bool(on):
            journal.record(self, "enable" if on else "disable", mod=name)

    def on_move_after(self, before, r, name, other):
        journal.record(self, "move", mod=name, after=other)

    def on_reorder(self, before, r, names):
        old = [n for n, *_ in (before or {}).get("mods", [])]
        if old == list(names):
            return
        # the mods whose place changed relative to their neighbours: what a person actually dragged
        import difflib
        sm = difflib.SequenceMatcher(None, old, list(names), autojunk=False)
        moved = [n for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("insert", "replace") for n in names[j1:j2]]
        for n in moved:
            i = list(names).index(n)
            journal.record(self, "move", mod=n, after=names[i - 1] if i else None, first=(i == 0) or None)

    def on_note(self, before, r, name, text):
        was = mods_of(before).get(name.lower())
        if was is None or (was[2] or "") != (text or ""):
            journal.record(self, "note", mod=name, text=text)

    def on_tags(self, before, r, name, tags):
        was = mods_of(before).get(name.lower())
        now = mods_of(_snapshot(self)).get(name.lower())
        if was and now and tuple(was[3]) != tuple(now[3]):
            journal.record(self, "tags", mod=name, tags=list(now[3]))

    def on_plugin_active(self, before, r, name, on):
        was_off = name.lower() in (before or {}).get("disabled", [])
        if was_off == bool(on):                 # it changed
            journal.record(self, "plugin_on" if on else "plugin_off", plugin=name)

    def on_plugin_move(self, before, r, name, where):
        now = _snapshot(self)
        if before and now and (before["order"] != now["order"] or before["last"] != now["last"]):
            journal.record(self, "plugin_move", plugin=name, where=where)

    def on_deploy(self, before, r, *a, **k):
        if isinstance(r, dict):
            journal.record(self, "deploy", mods=len(self.enabled()), active=len(r.get("active") or []),
                           problems=len(r.get("problems") or []) or None)

    def on_profile(action):
        def f(self, before, r, name, *a, **k):
            if action == "renamed" and a:                  # the profile's journal goes with it
                old, new = journal.path_for(self.dir, name), journal.path_for(self.dir, a[0])
                if os.path.exists(old) and not os.path.exists(new):
                    os.replace(old, new)
                journal.record(self, "profile", action=action, name=f"{name} -> {a[0]}")
                return
            journal.record(self, "profile", action=action, name=name)
        return f

    for meth, fn in (("install", on_install), ("add_folder", on_add), ("remove", on_remove),
                     ("set_enabled", on_enabled), ("move_after", on_move_after), ("reorder", on_reorder),
                     ("set_note", on_note), ("add_tags", on_tags), ("set_tags", on_tags),
                     ("set_plugin_active", on_plugin_active), ("move_plugin", on_plugin_move),
                     ("deploy", on_deploy), ("create_profile", on_profile("created")),
                     ("switch_profile", on_profile("switched to")), ("rename_profile", on_profile("renamed")),
                     ("delete_profile", on_profile("deleted"))):
        wrap(meth, fn)


_journaled()
