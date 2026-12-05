"""nvforever - play a FOLM profile in NVForever, the open-source New Vegas engine (GPL-3, native Linux).

NVForever (github.com/LootJunkieAzza/NVForever) reads the game's own Data folder, so the files FOLM
hard-links there on deploy are already what it loads. What it does NOT read is the game's plugins.txt or
the plugin file dates the original engine uses for load order: it keeps its own list in its home folder,

    $NVFOREVER_HOME, else $XDG_DATA_HOME/nvforever, else ~/.local/share/nvforever   (Linux)

one plugin a line, a `*` in front of each one that loads, line order = load order. FOLM writes that list
from the profile's load order before it starts NVForever. NVForever never writes into the game folder and
never loads NVSE plugin DLLs: xNVSE, JIP LN and JohnnyGuitar are built into its engine, so mods that only
bring a DLL (engine patches such as NVHR, Second Wind, Stewie's Tweaks, Enhanced Camera) do nothing there.

Facts above are from NVForever's README and its source (crates/fnv-install: plugins.rs, lib.rs), read
2026-12-04; nothing here runs NVForever's code except the launcher the player chose.
"""

import os
import subprocess

PLUGINS_FILE = "plugins.txt"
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
DOCS = (".txt", ".md", ".pdf", ".html", ".htm", ".rtf", ".png", ".jpg", ".url")


def home(env=None):
    """NVForever's home folder (where its plugins.txt, NVForever.ini, saves and mods live)."""
    env = os.environ if env is None else env
    if env.get("NVFOREVER_HOME"):
        return os.path.expanduser(env["NVFOREVER_HOME"])
    # Inside FOLM's Flatpak, XDG_DATA_HOME is the sandbox's own folder; NVForever runs outside it.
    flatpak = env.get("FLATPAK_ID") or (env is os.environ and os.path.exists("/.flatpak-info"))
    xdg = (env.get("HOST_XDG_DATA_HOME") if flatpak else env.get("XDG_DATA_HOME")) \
        or os.path.join(os.path.expanduser(env.get("HOME") or "~"), ".local/share")
    return os.path.join(xdg, "nvforever")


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


def find_launcher(saved=None):
    """The saved launcher if it's still there, else one found in the usual folders, else None."""
    p = launcher_in(saved)
    if p:
        return p
    for folder in candidates():
        p = launcher_in(folder)
        if p:
            return p
    return None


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


def render(rows, existing=()):
    """The list FOLM writes: `rows` [(name, active)] in FOLM's load order, then any plugin in the `existing`
    list that FOLM doesn't know, as it was (on or off), so NVForever's own Mods page keeps its choices."""
    known = {n.lower() for n, _ in rows}
    keep = [(n, a) for n, a in existing if n.lower() not in known]
    return HEADER + "".join(("*" if a else "") + n + "\n" for n, a in [*rows, *keep])


def write_plugins(rows, nvf_home=None):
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
    os.makedirs(nvf_home, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(rows, existing))
    os.replace(tmp, path)
    return path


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


def game_path(nvf_home=None):
    """[Game] Path from NVForever.ini, or None."""
    nvf_home = nvf_home or home()
    try:
        names = os.listdir(nvf_home)
    except OSError:
        return None
    for f in names:
        if f.lower() == INI_FILE.lower():
            section = None
            with open(os.path.join(nvf_home, f), encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    t = line.strip()
                    if t.startswith("["):
                        section = t.strip("[]").strip().lower()
                    elif section == "game" and "=" in t and t.split("=", 1)[0].strip().lower() == "path":
                        return t.split("=", 1)[1].strip() or None
    return None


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


def launch(launcher, extra=()):
    """Start NVForever from its own folder (nvforever.sh finds its schemas beside itself). Returns the
    process. With no arguments NVForever opens on its main menu and reads its own plugins.txt."""
    folder = os.path.dirname(os.path.abspath(launcher))
    out = subprocess.DEVNULL
    try:                                    # what NVForever prints, for when it stops before its own log
        os.makedirs(home(), exist_ok=True)
        out = open(os.path.join(home(), "folm-launch.log"), "wb")
    except OSError:
        pass
    try:
        return subprocess.Popen([launcher, *extra], cwd=folder, stdout=out, stderr=subprocess.STDOUT,
                                start_new_session=True)
    finally:
        if out is not subprocess.DEVNULL:
            out.close()
