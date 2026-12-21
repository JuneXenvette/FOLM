"""nvforever - play a FOLM profile in NVForever, the open-source New Vegas engine (GPL-3, native Linux).

NVForever (github.com/LootJunkieAzza/NVForever) reads the game's own Data folder, so the files FOLM
hard-links there on deploy are already what it loads. What it does NOT read is the game's plugins.txt or
the plugin file dates the original engine uses for load order: it keeps its own list in its home folder,

    $NVFOREVER_HOME, else $XDG_DATA_HOME/nvforever, else ~/.local/share/nvforever   (Linux)
    (NVForever 0.10+: a home moved in its launcher is named in home-location.txt there; see moved_home)

one plugin a line, a `*` in front of each one that loads, line order = load order. FOLM writes that list
from the profile's load order before it starts NVForever. NVForever never writes into the game folder and
never loads NVSE plugin DLLs: xNVSE, JIP LN and JohnnyGuitar are built into its engine, so mods that only
bring a DLL (engine patches such as NVHR, Second Wind, Stewie's Tweaks, Enhanced Camera) do nothing there.

Facts above are from NVForever's README and its source (crates/fnv-install: plugins.rs, lib.rs), read
2026-12-04; nothing here runs NVForever's code except the launcher the player chose.
"""

import json
import os
import re
import subprocess

PLUGINS_FILE = "plugins.txt"
MOD_ORDER_FILE = "mod-order.txt"         # NVForever's launcher: its Mods page's folder order (MO2's modlist.txt form)
LAUNCHER_APP = "nvforever-launcher"      # its graphical launcher (news, settings, Mods page, Play), beside the game
INI_FILE = "NVForever.ini"
LAUNCHERS = ("nvforever.sh", "nvforever")                   # release script first, then the bare binary
HEADER = ("; NVForever's plugins, in load order (top loads first). A * in front of a plugin turns it on.\n"
          "; Written by FOLM from its profile's load order when you play NVForever from FOLM; changes made\n"
          "; here are replaced the next time. Plugins FOLM doesn't know (NVForever's own Mods page) are kept.\n")
# Extenders whose script functions NVForever has built in, so their DLLs aren't needed there: xNVSE, JIP LN
# and JohnnyGuitar (its README), ShowOff, kNVSE, SUP and NX (its v0.6/v0.7 release notes), TTW NVSE's
# functions (docs/spec-notes/ext-small.md). File names as the mods ship them.
BUILTIN_DLLS = {"nvse_1_4.dll", "nvse_steam_loader.dll", "nvse_editor_1_4.dll", "jip_nvse.dll",
                "johnnyguitar.dll", "johnnyguitarnvse.dll", "showoffnvse.dll", "knvse.dll", "supnvse.dll",
                "nvse_extender.dll", "ttw_nvse.dll"}
DOCS = (".txt", ".md", ".pdf", ".html", ".htm", ".rtf", ".png", ".jpg", ".url",
        ".pdb", ".lib", ".exp")      # a DLL's debug/link files: not game content either


def home(env=None):
    """NVForever's home folder (where its plugins.txt, NVForever.ini, saves and mods live)."""
    env = os.environ if env is None else env
    if env.get("NVFOREVER_HOME"):
        return os.path.expanduser(env["NVFOREVER_HOME"])
    # Inside FOLM's Flatpak, XDG_DATA_HOME is the sandbox's own folder. NVForever is started from inside the
    # sandbox too, so FOLM tells it this home (nvf_env), or it would use a second, empty one there.
    flatpak = env.get("FLATPAK_ID") or (env is os.environ and os.path.exists("/.flatpak-info"))
    xdg = (env.get("HOST_XDG_DATA_HOME") if flatpak else env.get("XDG_DATA_HOME")) \
        or os.path.join(os.path.expanduser(env.get("HOME") or "~"), ".local/share")
    default = os.path.join(xdg, "nvforever")
    moved = moved_home(default)
    return moved or default


HOME_LOCATION_FILE = "home-location.txt"


def moved_home(default):
    """The home NVForever's launcher moved it to (its "Home folder" setting, NVForever 0.10+), or None.
    The launcher keeps the choice in home-location.txt in the default home's folder: its first line that is
    neither empty nor a # comment. NVForever follows it only when it's an absolute path to a folder that
    exists (an unplugged drive falls back to the default), so FOLM does the same (fnv-install
    home_location.rs, read 2026-12-21). FOLM used to skip this: it put the mods in the default home and
    started NVForever there, so starting NVForever any other way showed none of them (bug report 2026-12-21)."""
    try:
        with open(os.path.join(default, HOME_LOCATION_FILE), encoding="utf-8-sig", errors="replace") as fh:
            line = next((l.strip() for l in fh if l.strip() and not l.strip().startswith("#")), None)
    except OSError:
        return None
    if line and os.path.isabs(line) and os.path.isdir(line):
        return line
    return None


def candidates():
    """Folders where people unpack a NVForever release: checked when no launcher is set."""
    roots = [os.path.expanduser(p) for p in ("~/Games", "~/Applications", "~/.local/opt", "~", "~/Downloads")]
    out = []
    for r in roots:
        try:
            names = sorted(os.listdir(r))
        except OSError:
            continue
        for n in names:
            if n.lower().startswith("nvforever"):
                out.append(os.path.join(r, n))
    return out


def launcher_in(folder):
    """The launcher in an unpacked release folder (nvforever.sh, else the nvforever binary), or None."""
    if not folder:
        return None
    if os.path.isfile(folder):
        return folder if os.access(folder, os.X_OK) else None
    for sub in ("", "bin"):
        for name in LAUNCHERS:
            p = os.path.join(folder, sub, name)
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return p
    return None


def launcher_under(folder):
    """The launcher in `folder`, or in a release folder inside it (~/Games/NVForever/NVForever-v0.9.1-…),
    the newest version first. None if there's none."""
    p = launcher_in(folder)
    if p or not folder or not os.path.isdir(folder):
        return p
    try:
        subs = sorted((n for n in os.listdir(folder) if n.lower().startswith("nvforever")),
                      key=_version_key, reverse=True)
    except OSError:
        return None
    for n in subs:
        p = launcher_in(os.path.join(folder, n))
        if p:
            return p
    return None


def find_launcher(saved=None):
    """The saved launcher if it's still there (or a newer release unpacked beside it), else one found in the usual
    folders, else None. 2026-12-14: a saved 0.9.1 path kept winning after 0.9.2 was unpacked next to it."""
    p = launcher_in(saved)
    if p:
        return newer_beside(p) or p
    for folder in candidates():
        p = launcher_under(folder)
        if p:
            return p
    return None


def _version_key(name):
    """'NVForever-v0.10.2-x86_64…' sorts above 'NVForever-v0.9.1-…' (numbers compared as numbers)."""
    m = re.search(r"(\d+(?:\.\d+)+)", name)
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def release_dir(launcher):
    """The release folder a launcher sits in (one up from bin/), or None."""
    if not launcher:
        return None
    d = os.path.dirname(os.path.abspath(launcher))
    return os.path.dirname(d) if os.path.basename(d) == "bin" else d


def release_version(folder):
    """A release folder's version: NVForever's own record (update/installed.json, kept by its updater, which
    updates a folder in place without renaming it), else the version in the folder's name. () if neither."""
    try:
        with open(os.path.join(folder, "update", "installed.json"), encoding="utf-8") as fh:
            v = json.load(fh).get("version", "")
        key = _version_key(str(v))
        if key:
            return key
    except (OSError, ValueError, AttributeError):
        pass
    return _version_key(os.path.basename(os.path.normpath(folder)))


def newer_beside(launcher):
    """The launcher of a newer release unpacked next to this launcher's release folder, or None."""
    rel = release_dir(launcher)
    if not rel:
        return None
    mine, parent = release_version(rel), os.path.dirname(rel)
    if not mine:
        return None
    try:
        names = [n for n in os.listdir(parent) if n.lower().startswith("nvforever")]
    except OSError:
        return None
    best, best_v = None, mine
    for n in names:
        f = os.path.join(parent, n)
        v = release_version(f)
        if v > best_v:
            p = launcher_in(f)
            if p:
                best, best_v = p, v
    return best


def staged_update(launcher):
    """Files NVForever's updater left half-staged (`*.nvf-new`) in this launcher's release folder: an update
    that stopped part-way (seen 2026-12-12: one staged binary cut short). [] when there are none."""
    rel = release_dir(launcher)
    try:
        return sorted(n for n in os.listdir(rel) if n.endswith(".nvf-new")) if rel else []
    except OSError:
        return []


# ------------------------------------------------------------ the plugin list
def parse(text):
    """[(name, active)] from a NVForever plugins.txt (the first line of a name wins, as NVForever reads it)."""
    out, seen = [], set()
    for line in text.splitlines():
        t = line.strip()
        if not t or t[0] in ";#":
            continue
        active = t.startswith("*")
        name = t[1:].strip() if active else t
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append((name, active))
    return out


def render(rows, existing=(), managed=()):
    """The list FOLM writes: `rows` [(name, active)] in FOLM's load order, then any plugin in the `existing`
    list that FOLM doesn't know, as it was (on or off), so NVForever's own Mods page keeps its choices.
    `managed`: plugins of FOLM's own mods that are turned off; they leave the list instead of being kept."""
    known = {n.lower() for n, _ in rows} | {n.lower() for n in managed}
    keep = [(n, a) for n, a in existing if n.lower() not in known]
    return HEADER + "".join(("*" if a else "") + n + "\n" for n, a in [*rows, *keep])


def write_plugins(rows, nvf_home=None, managed=()):
    """Write NVForever's plugins.txt from FOLM's load order. The first time FOLM writes over a list it
    didn't write, that list is kept as plugins.txt.folm-backup. Returns the file's path."""
    nvf_home = nvf_home or home()
    path = os.path.join(nvf_home, PLUGINS_FILE)
    existing = []
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        existing = parse(text)
        bak = path + ".folm-backup"
        if not text.startswith(HEADER[:40]) and not os.path.exists(bak):
            with open(bak, "w", encoding="utf-8") as fh:
                fh.write(text)
    # plugins FOLM wrote last time that left the profile (a removed mod) go too, unless a mod of the launcher's
    # own (a real folder in NVForever's mods folder, not one of FOLM's links) has that plugin
    known = {n.lower() for n, _ in rows} | {n.lower() for n in managed}
    theirs = _launcher_plugins(nvf_home)
    gone = [n for n in _last_written(path) if n not in known and n not in theirs]
    os.makedirs(nvf_home, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(rows, existing, [*managed, *gone]))
    os.replace(tmp, path)
    with open(path + ".folm-written", "w", encoding="utf-8") as fh:
        fh.write("".join(n + "\n" for n in sorted(known)))
    return path


def _last_written(path):
    try:
        with open(path + ".folm-written", encoding="utf-8") as fh:
            return [l.strip() for l in fh if l.strip()]
    except OSError:
        return []


def _launcher_plugins(nvf_home):
    """Lower-case names of the plugins in the real folders of NVForever's mods folder (the launcher's own mods)."""
    out, d = set(), os.path.join(nvf_home, "mods")
    try:
        names = os.listdir(d)
    except OSError:
        return out
    for n in names:
        p = os.path.join(d, n)
        if os.path.isdir(p) and not os.path.islink(p):
            try:
                out |= {f.lower() for f in os.listdir(p) if f.lower().endswith((".esp", ".esm", ".esl"))}
            except OSError:
                pass
    return out


def link_mods(mods_dir, enabled, nvf_home=None):
    """NVForever only takes plugins from the game's Data folder and its own mods folder (fnv-install
    `present_plugins`); a plugin in a --mod-layer folder elsewhere is skipped, and so are its archives. So
    each FOLM mod gets a link of the same name in NVForever's mods folder (NVForever follows links). `enabled`
    is the names to link: every mod of the profile, so the launcher's Mods page can show (and tick) the ones
    that are off; whether a mod is on is mod-order.txt's business. Links to other FOLM mods are taken away.
    Anything else there (NVForever's own mods, a real folder with the same name) is never touched. Returns
    (linked names, names skipped because something else is there)."""
    nvf_mods = os.path.join(nvf_home or home(), "mods")
    os.makedirs(nvf_mods, exist_ok=True)
    root = os.path.realpath(mods_dir)
    ours = lambda p: os.path.islink(p) and os.path.dirname(os.path.realpath(p)) == root
    want = {n for n in enabled if os.path.isdir(os.path.join(mods_dir, n))}
    for n in os.listdir(nvf_mods):
        p = os.path.join(nvf_mods, n)
        if ours(p) and (n not in want or os.path.realpath(p) != os.path.join(root, n)):
            os.remove(p)
    linked, skipped = [], []
    for n in sorted(want):
        p = os.path.join(nvf_mods, n)
        if os.path.lexists(p):
            (linked if ours(p) else skipped).append(n)
            continue
        os.symlink(os.path.join(root, n), p)
        linked.append(n)
    return linked, skipped


def retarget_links(old_root, new_root, nvf_home=None):
    """After FOLM's folder moved: links in NVForever's mods folder that pointed into FOLM's old mods folder
    point into the new one (else they'd dangle and block the new links). Returns how many."""
    nvf_mods = os.path.join(nvf_home or home(), "mods")
    roots = {os.path.abspath(old_root), os.path.realpath(old_root)}   # FOLM links with real paths
    n = 0
    try:
        names = os.listdir(nvf_mods)
    except OSError:
        return 0
    for name in names:
        p = os.path.join(nvf_mods, name)
        if not os.path.islink(p):
            continue
        t = os.readlink(p)
        if os.path.dirname(os.path.abspath(os.path.join(nvf_mods, t))) in roots:
            os.remove(p)
            os.symlink(os.path.join(new_root, os.path.basename(t)), p)
            n += 1
    return n


# ------------------------------------------------------------ the launcher's mod list (mod-order.txt)
def ours_in_mods(mods_dir, nvf_home=None):
    """Names in NVForever's mods folder that are links to FOLM's mods folder."""
    nvf_mods = os.path.join(nvf_home or home(), "mods")
    root = os.path.realpath(mods_dir)
    try:
        names = os.listdir(nvf_mods)
    except OSError:
        return set()
    return {n for n in names if os.path.islink(os.path.join(nvf_mods, n))
            and os.path.dirname(os.path.realpath(os.path.join(nvf_mods, n))) == root}


def launcher_only_mods(mods_dir, nvf_home=None):
    """Mod folders in NVForever's mods folder that FOLM didn't put there (installed with the launcher)."""
    nvf_mods = os.path.join(nvf_home or home(), "mods")
    ours = ours_in_mods(mods_dir, nvf_home)
    try:
        names = os.listdir(nvf_mods)
    except OSError:
        return []
    return sorted(n for n in names if n not in ours and not n.startswith(".")
                  and os.path.isdir(os.path.join(nvf_mods, n)))


def launcher_mod_rows(mods_dir, nvf_home=None):
    """[(name, on)] for the mods installed with NVForever's launcher (`launcher_only_mods`), in the launcher's
    order (lowest priority first) and with its ticks from mod-order.txt; a folder the list doesn't name is off
    (the launcher adds new folders unticked). FOLM shows them but leaves them to the launcher."""
    extra = launcher_only_mods(mods_dir, nvf_home)
    if not extra:
        return []
    try:
        with open(os.path.join(nvf_home or home(), "mod-order.txt"), encoding="utf-8", errors="replace") as fh:
            rows = [r for r in read_mod_order(fh.read()) if not r[2]]
    except OSError:
        rows = []
    ticks = {n.lower(): on for n, on, _ in rows}
    place = {n.lower(): i for i, (n, _, _) in enumerate(rows)}
    return [(n, ticks.get(n.lower(), False)) for n in sorted(extra, key=lambda n: (place.get(n.lower(), len(place)), n.lower()))]


def read_mod_order(text):
    """[(name, on, separator)], lowest priority first, from the launcher's mod-order.txt: MO2's form ("+Name"
    on, "-Name" off, "-Name_separator", the winning mod on top), or the launcher's earlier form (top = lowest,
    "*Name" on, "% Name" a separator, ";" comments). As fnv-install's `mod_order::read_mod_order` (v0.9.1)."""
    lines = [l.strip().lstrip("\ufeff") for l in text.splitlines()]
    lines = [l for l in lines if l and not l.startswith("#")]
    old = any(l.startswith(";") or not l.lstrip("=").lstrip().startswith(("+", "-", "%")) for l in lines)
    rows = []
    for l in lines:
        if l.startswith(";"):
            continue
        if l.startswith("%"):
            if l[1:].strip():
                rows.append((l[1:].strip(), False, True))
            continue
        l = l[1:].lstrip() if l.startswith("=") else l           # "=" marks a locked mod
        if old:
            on = l.startswith("*")
            name = l[1:].strip() if on else l
            if name:
                rows.append((name, on, False))
        elif l[0] in "+-":
            name = l[1:]
            if name.endswith("_separator"):
                rows.append((name[:-len("_separator")], False, True))
            elif name:
                rows.append((name, l[0] == "+", False))
    return rows if old else rows[::-1]


def mod_order_text(rows):
    """rows [(name, on, separator)], lowest priority first, in MO2's form as the launcher writes it: the
    winning mod first, CRLF line ends, no header."""
    out = []
    for name, on, sep in reversed(rows):
        if "/" in name or "\\" in name or not name:
            continue
        out.append(f"-{name}_separator" if sep else ("+" if on else "-") + name)
    return "".join(l + "\r\n" for l in out)


def read_mod_order_file(nvf_home=None):
    try:
        with open(os.path.join(nvf_home or home(), MOD_ORDER_FILE), encoding="utf-8", errors="replace") as fh:
            return read_mod_order(fh.read())
    except OSError:
        return []


def write_mod_order(folm_rows, ours, nvf_home=None):
    """The launcher's mod-order.txt from FOLM's mods [(name, on)] (FOLM's order: a later mod wins). Rows FOLM
    doesn't own (mods installed with the launcher, its separators) are kept, in their order, above FOLM's:
    they were put on top in the launcher. `ours`: every name FOLM links. Returns the file's path."""
    nvf_home = nvf_home or home()
    ours_lc = {n.lower() for n in ours}
    nvf_mods = os.path.join(nvf_home, "mods")
    there = {n.lower() for n in os.listdir(nvf_mods)} if os.path.isdir(nvf_mods) else set()
    # a launcher row stays if its folder is there and isn't FOLM's (a row for a FOLM mod that was unlinked,
    # renamed or removed would otherwise stay on top for good)
    keep = [r for r in read_mod_order_file(nvf_home)
            if r[2] or (r[0].lower() not in ours_lc and r[0].lower() in there)]
    rows = [(n, on, False) for n, on in folm_rows] + keep
    path = os.path.join(nvf_home, MOD_ORDER_FILE)
    os.makedirs(nvf_home, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="") as fh:
        fh.write(mod_order_text(rows))
    os.replace(path + ".tmp", path)
    return path


def launcher_app(launcher):
    """NVForever's graphical launcher beside the game's own launcher script, or None."""
    if not launcher:
        return None
    for name in (LAUNCHER_APP, LAUNCHER_APP + ".sh"):
        p = os.path.join(os.path.dirname(os.path.abspath(launcher)), name)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def ensure_game_path(game_dir, nvf_home=None):
    """NVForever asks for the game folder in a dialog on its first start. If it has no settings file yet,
    FOLM writes one pointing at the profile's game, marked as a first start the way NVForever marks its own.
    An existing NVForever.ini is never changed. True if one was written."""
    nvf_home = nvf_home or home()
    path = os.path.join(nvf_home, INI_FILE)
    if any(f.lower() == INI_FILE.lower() for f in (os.listdir(nvf_home) if os.path.isdir(nvf_home) else [])):
        return False
    os.makedirs(nvf_home, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("; NVForever settings. Path is your Fallout: New Vegas folder (the one holding Data).\n"
                 "; Written by FOLM because NVForever had none yet; NVForever keeps it from here on.\n"
                 f"[Game]\nPath={game_dir}\nFirstStart=1\n")
    return True


def ini_value(section, key, nvf_home=None):
    """A value from NVForever.ini (section and key case-insensitive), or None."""
    nvf_home = nvf_home or home()
    try:
        names = os.listdir(nvf_home)
    except OSError:
        return None
    for f in names:
        if f.lower() == INI_FILE.lower():
            cur = None
            with open(os.path.join(nvf_home, f), encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    t = line.strip()
                    if t.startswith("["):
                        cur = t.strip("[]").strip().lower()
                    elif cur == section.lower() and "=" in t and t.split("=", 1)[0].strip().lower() == key.lower():
                        return t.split("=", 1)[1].strip() or None
    return None


def game_path(nvf_home=None):
    """[Game] Path from NVForever.ini, or None."""
    return ini_value("Game", "Path", nvf_home)


TTW_START = 0x1FFFF8          # TTW's start quest (its guide: SCharGenQuest=001FFFF8, SIntroMovie= empty)


def ttw_start_set(nvf_home=None):
    """Is NVForever's new game set to TTW's start? NVForever reads sCharGenQuest from its own NVForever.ini
    ([General], written by its launcher's Mods page, 'New game start'), never from Fallout.ini or
    FalloutCustom.ini, so the line TTW's guide puts there doesn't reach it."""
    v = ini_value("General", "sCharGenQuest", nvf_home)
    try:
        return v is not None and int(v.lower().removeprefix("0x"), 16) == TTW_START
    except ValueError:
        return False


# ------------------------------------------------------------ what won't work there
def mod_dlls(mod_dir):
    """(dll names (lowercase), has other game content) for a staged mod folder."""
    dlls, content = [], False
    for root, _dirs, files in os.walk(mod_dir):
        for f in files:
            low = f.lower()
            if low.endswith(".dll"):
                dlls.append(low)
            elif not low.endswith(DOCS) and not (low.endswith((".ini", ".toml", ".json"))
                                                  and "nvse" in root.lower()):
                content = True              # plugins, archives, meshes, textures, sounds, menus, scripts...
    return dlls, content


def dll_report(mods_dir, enabled):
    """For the enabled mods (names, in order): [(mod, kind, dlls)] where kind is
    'builtin'  - only extender DLLs NVForever has built in (xNVSE, JIP LN, JohnnyGuitar): fine there;
    'dll-only' - only DLLs (engine patches and NVSE plugins): does nothing in NVForever;
    'partly'   - DLLs plus plugins/assets: the files load, the DLL part doesn't run.
    Mods without DLLs aren't listed."""
    out = []
    for name in enabled:
        d = os.path.join(mods_dir, name)
        if not os.path.isdir(d):
            continue
        dlls, content = mod_dlls(d)
        if not dlls:
            continue
        foreign = [x for x in dlls if x not in BUILTIN_DLLS]
        kind = "builtin" if not foreign else ("partly" if content else "dll-only")
        out.append((name, kind, sorted(set(foreign or dlls))))
    return out


def info_lines(report):
    """Plain lines for the CLI and the app: an info list, not a warning."""
    lines = []
    for name, kind, dlls in report:
        if kind == "dll-only":
            lines.append(f"• {name}: won't do anything in NVForever (it only brings {', '.join(dlls)}; "
                         "NVForever doesn't load DLLs)")
        elif kind == "partly":
            lines.append(f"• {name}: its files load, but {', '.join(dlls)} won't run in NVForever")
    builtin = [n for n, k, _ in report if k == "builtin"]
    if builtin:
        lines.append(f"• Built into NVForever, not needed there: {', '.join(builtin)}")
    return lines


# ------------------------------------------------------------ will the scripts run there
# NVForever's releases ship `fnvtool`, its own inspection tool, beside the launcher. Two of its read-only
# checks answer "will this mod's scripts work in NVForever" with NVForever's own compiler and function list:
#   fnvtool ext report         per plugin: scripts that won't compile, functions NVForever has no entry for
#   fnvtool ext script-runner  JIP Script Runner files (NVSE\plugins\scripts) and, with --udf, the function
#                              files (NVSE\user_defined_functions): each one's compile result, unknown calls
# Both print JSON (fnv.ext.report/1, fnv.ext.script_runner/1) and run nothing in a game (facts from its
# --help and crates/fnvtool/src/ext_cmd.rs, v0.9.1, 2026-12-05).
class ToolError(Exception):
    pass


def fnvtool_for(launcher):
    """(fnvtool, schemas/fnv folder) of the release the launcher belongs to, or None."""
    if not launcher:
        return None
    folder = os.path.dirname(os.path.abspath(launcher))
    for sub in ("", "bin", ".."):
        tool = os.path.normpath(os.path.join(folder, sub, "fnvtool"))
        schema = os.path.normpath(os.path.join(folder, sub, "schemas", "fnv"))
        if os.path.isfile(tool) and os.access(tool, os.X_OK) and os.path.isdir(schema):
            return tool, schema
    return None


def nvf_env():
    """The environment to start NVForever's programs in: told where its home is. FOLM's Flatpak runs them inside
    its sandbox, where NVForever's own default would be ~/.var/app/<FOLM>/data/nvforever, an empty second home
    without the mod list FOLM wrote (the mod list that "didn't load", 2026-12-12)."""
    return dict(os.environ, NVFOREVER_HOME=home())


def _run_json(cmd, timeout=600):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=nvf_env())
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ToolError(f"fnvtool didn't run: {e}")
    if p.returncode != 0:
        said = [x.strip() for x in p.stderr.splitlines() if x.strip() and " WARN " not in x]
        raise ToolError("fnvtool: " + (said[-1] if said else f"stopped with code {p.returncode}"))
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise ToolError("fnvtool's answer wasn't the JSON FOLM expected (a newer NVForever?)")


def _script_files(layers):
    """{relative path (lowercase, backslashes): mod} for Script Runner and function files; later layers win."""
    out = {}
    for layer in layers:
        mod = os.path.basename(layer)
        for root, _dirs, files in os.walk(layer):
            rel = os.path.relpath(root, layer).replace(os.sep, "\\").lower()
            for base in ("nvse\\plugins\\scripts", "nvse\\user_defined_functions"):
                if rel == base or rel.startswith(base + "\\"):
                    sub = rel[len(base) + 1:]
                    for f in files:
                        out[(sub + "\\" if sub else "") + f.lower()] = mod
    return out


def check_scripts(tool, schema, data_dir, plugins, layers):
    """Run fnvtool's two script checks over a load order. `plugins` [(name, path or None, mod or None)] in
    load order (None path: the game's own plugin, found in data_dir by name); `layers` the enabled mod
    folders, lowest priority first. Returns the two reports plus who owns what, and the mods with problems.
    Raises ToolError with fnvtool's own reason (e.g. a missing master)."""
    order = [path or name for name, path, _ in plugins]
    report = _run_json([tool, "ext", "report", "--schema", schema, data_dir, *order])
    roots = [a for layer in layers for a in ("--root", layer)]
    runner = _run_json([tool, "ext", "script-runner", "--schema", schema, "--no-data-files", "--udf",
                        *roots, data_dir, *order])
    r = {"report": report, "runner": runner,
         "plugin_mod": {name.lower(): mod for name, _, mod in plugins if mod},
         "file_mod": _script_files(layers)}
    r["problem_mods"] = sorted({m for m, _ in _problems(r) if m})
    return r


def _names(unknown):
    return [u["name"] if isinstance(u, dict) else str(u) for u in unknown or []]


def _problems(r):
    """[(mod or None, line)] for everything that won't fully work."""
    out = []
    for row in r["report"].get("per_plugin", []):
        mod = r["plugin_mod"].get(row.get("plugin", "").lower())
        who = f"{mod} ({row['plugin']})" if mod else row.get("plugin", "?")
        failed = row.get("failed") or []
        total = row.get("units_from_source", 0) + row.get("units_kept_bytes", len(failed))
        if failed:
            first = failed[0]
            out.append((mod, f"• {who}: {len(failed)} of {total} script(s) won't compile in NVForever "
                             f"(first: {first.get('unit', '?')}, line {first.get('line', '?')}, "
                             f"{first.get('kind', 'error')}); those keep the original's bytes"))
        unknown = row.get("unknown_functions") or []
        if unknown:
            calls = ", ".join(f"{u['name']} ({u.get('units', '?')} script(s))" if isinstance(u, dict) else str(u)
                              for u in unknown)
            out.append((mod, f"• {who}: calls functions NVForever doesn't have yet: {calls}"))
    runner = r["runner"] or {}
    for row in runner.get("compile") or []:
        if not row.get("ok", True):
            mod = r["file_mod"].get(row["file"].lower())
            out.append((mod, f"• {mod or '?'}: Script Runner file {row['file']} won't compile "
                             f"({row.get('error', 'error')})"))
    for row in (runner.get("udf") or {}).get("rows") or []:
        mod = r["file_mod"].get(row["file"].lower())
        if not row.get("ok", True):
            out.append((mod, f"• {mod or '?'}: {row['file']} won't compile ({row.get('error', 'error')})"))
        elif row.get("unknown"):
            out.append((mod, f"• {mod or '?'}: {row['file']} calls functions NVForever doesn't have yet: "
                             f"{', '.join(_names(row['unknown']))}"))
    return out


def script_lines(r):
    """Plain lines for the CLI and the app."""
    report, runner = r["report"], r["runner"] or {}
    plugins = len(report.get("per_plugin", []))
    files = runner.get("files", 0) + (runner.get("udf") or {}).get("files", 0)
    probs = _problems(r)
    head = (f"Checked with NVForever's own fnvtool: scripts of {plugins} plugin(s), {files} Script Runner / "
            f"function file(s).")
    if not probs:
        return [head, "• All clear: every script compiles there and calls only functions NVForever has. (That says the "
                      "scripts will run, not that every effect matches the original.)"]
    return [head, *[line for _, line in probs],
            "A function NVForever doesn't have yet does nothing there, so that part of the mod won't work."]


def early_exit(proc, wait=8.0):
    """None while NVForever keeps running for `wait` seconds (it started); else what it printed before it stopped
    with an error (folm-launch.log). A clean exit (code 0) within that time counts as started."""
    import time
    if proc is None:
        return None
    end = time.monotonic() + wait
    while time.monotonic() < end:
        code = proc.poll()
        if code is not None:
            if code == 0:
                return None
            try:
                with open(os.path.join(home(), "folm-launch.log"), encoding="utf-8", errors="replace") as fh:
                    return fh.read()[-1500:].strip() or f"exit code {code}"
            except OSError:
                return f"exit code {code}"
        time.sleep(0.25)
    return None


def start_failure(output, flatpak=False):
    """The message for NVForever stopping right after Play. 2026-12-14: a FOLM Flatpak left open for days kept
    the graphics drivers it started with; Flatpak updated them meanwhile, and NVForever's window then got no
    OpenGL setup (NoGlutinConfigs)."""
    gl = any(k in output for k in ("NoGlutinConfigs", "Glutin", "BadConfig", "EGL", "GLX", "OpenGL"))
    if gl and flatpak:
        return ("NVForever couldn't open its window: the graphics drivers FOLM was started with are out of date "
                "(Flatpak updates them while apps stay open). Close FOLM completely and open it again, then Play.")
    msg = "NVForever stopped right after it started. What it printed:\n" + output
    if gl:
        msg += "\nIt couldn't set up OpenGL for its window: check the graphics drivers (folm.py doctor)."
    return msg


def launch(launcher, extra=(), guard=True):
    """Start NVForever from its own folder (nvforever.sh finds its schemas beside itself). Returns the
    process. With no arguments NVForever opens on its main menu and reads its own plugins.txt. FOLM's memory
    guard watches it while FOLM runs (guard=False: not)."""
    folder = os.path.dirname(os.path.abspath(launcher))
    out = subprocess.DEVNULL
    try:                                    # what NVForever prints, for when it stops before its own log
        os.makedirs(home(), exist_ok=True)
        out = open(os.path.join(home(), "folm-launch.log"), "wb")
    except OSError:
        pass
    try:
        proc = subprocess.Popen([launcher, *extra], cwd=folder, stdout=out, stderr=subprocess.STDOUT, env=nvf_env(),
                                start_new_session=True)
        if guard:               # closes the game before a runaway one freezes the PC (folm_core/memguard.py)
            from . import memguard, memwatch
            memguard.Guard(proc, log_dir=home(), notify=memwatch.notify).start()
        return proc
    finally:
        if out is not subprocess.DEVNULL:
            out.close()
