"""setupcheck - which system tools FOLM needs, which are missing, and how to install them.

Used by `folm.py doctor`, the app's first start, and ./setup.sh. Only reports; installs nothing.
"""

import os
import shutil

# (command(s) that must all exist, what it's for, required?, package per distro family)
TOOLS = [
    (("7z",), "unpacking mod archives (.7z, .zip, most .rar)", True,
     {"apt": "p7zip-full", "dnf": "p7zip p7zip-plugins", "pacman": "7zip", "zypper": "7zip"}),
    (("steam",), "launching the game", True,
     {"apt": "steam", "dnf": "steam", "pacman": "steam", "zypper": "steam"}),
    (("pgrep", "ps"), "seeing whether Steam and the game are running (crash watch)", True,
     {"apt": "procps", "dnf": "procps-ng", "pacman": "procps-ng", "zypper": "procps"}),
    (("xdg-open",), "opening folders, crash reports and links from the app", False,
     {"apt": "xdg-utils", "dnf": "xdg-utils", "pacman": "xdg-utils", "zypper": "xdg-utils"}),
    (("unrar",), "RAR files 7-Zip can't unpack (RAR5 with some settings)", False,
     {"apt": "unrar", "dnf": "unrar", "pacman": "unrar", "zypper": "unrar"}),
    (("mono", "mcs"), "old FOMM script installers (e.g. BOG)", False,
     {"apt": "mono-complete", "dnf": "mono-complete", "pacman": "mono", "zypper": "mono-complete"}),
    (("bwrap",), "running old FOMM installers and Windows installers in a sandbox", False,
     {"apt": "bubblewrap", "dnf": "bubblewrap", "pacman": "bubblewrap", "zypper": "bubblewrap"}),
    (("xdotool", "xprop"), "borderless window and window fixes (X11 only)", False,
     {"apt": "xdotool x11-utils", "dnf": "xdotool xprop", "pacman": "xdotool xorg-xprop",
      "zypper": "xdotool xprop"}),
    (("wmctrl",), "borderless fullscreen", False,
     {"apt": "wmctrl", "dnf": "wmctrl", "pacman": "wmctrl", "zypper": "wmctrl"}),
]

INSTALL = {"apt": "sudo apt install", "dnf": "sudo dnf install", "pacman": "sudo pacman -S",
           "zypper": "sudo zypper install"}


def family():
    """apt / dnf / pacman / zypper, or None if we can't tell."""
    for f in ("apt", "dnf", "pacman", "zypper"):
        if shutil.which(f):
            return f
    return None


STEAM_KINDS = (("~/.var/app/com.valvesoftware.Steam/.local/share/Steam", "Flatpak Steam"),
               ("~/.var/app/com.valvesoftware.Steam/data/Steam", "Flatpak Steam"),
               ("~/snap/steam/common/.local/share/Steam", "Snap Steam"),
               ("~/.steam/debian-installation", "Steam (Debian/Ubuntu package)"),
               ("~/.local/share/Steam", "Steam"), ("~/.steam/steam", "Steam"))


def steam_kinds():
    """How Steam is installed here: ["Steam", "Flatpak Steam", ...], each once, by the folders it keeps."""
    out, seen = [], set()
    for p, kind in STEAM_KINDS:
        full = os.path.expanduser(p)
        if os.path.isdir(os.path.join(full, "steamapps")) and os.path.realpath(full) not in seen:
            seen.add(os.path.realpath(full))
            if kind not in out:
                out.append(kind)
    return out


def steam_present():
    """Steam can be installed as a Flatpak or Snap, which have no `steam` command on PATH."""
    return bool(shutil.which("steam") or steam_kinds() or any(
        os.path.isdir(os.path.expanduser(p)) for p, _ in STEAM_KINDS))


def missing():
    """[{tools, why, required, package}] for everything not found."""
    fam = family()
    out = []
    for cmds, why, required, pkgs in TOOLS:
        if in_flatpak() and not required:
            continue        # host programs the sandbox can't use anyway; `doctor` says what that leaves out
        if cmds == ("steam",):
            ok = steam_present()
        elif cmds == ("7z",):
            from folm_core.archive import seven_zip       # the AppImage brings its own
            ok = bool(seven_zip())
        else:
            ok = all(shutil.which(c) for c in cmds)
        if not ok:
            out.append({"tools": cmds, "why": why, "required": required, "package": pkgs.get(fam)})
    return out


def in_flatpak():
    return os.path.exists("/.flatpak-info")


def distro():
    """PRETTY_NAME from os-release (inside a Flatpak, the runtime's, so say so)."""
    for p in ("/run/host/os-release", "/etc/os-release", "/usr/lib/os-release"):
        try:
            with open(p) as fh:
                for line in fh:
                    if line.startswith("PRETTY_NAME="):
                        return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            continue
    return "unknown Linux"


def unreachable(paths):
    """Of these folders (Steam libraries, the game), the ones FOLM can't open: inside the Flatpak that
    means it wasn't given access. [(path, fix command or None)]."""
    out = []
    for p in paths:
        if os.path.isdir(p) and os.access(p, os.R_OK | os.W_OK | os.X_OK):
            continue
        fix = (f"flatpak override --user --filesystem={p} io.github.JuneXenvette.FOLM"
               if in_flatpak() else None)
        out.append((p, fix))
    return out


def hardlinks_ok(src_dir, dst_dir):
    """Can FOLM hard-link from its mods folder into the game's Data? (Different drives, or two folders a
    Flatpak was given one by one, can't: deploy then copies, which works but takes space and time.)
    None if either folder isn't there."""
    import errno
    import tempfile
    if not (os.path.isdir(src_dir) and os.path.isdir(dst_dir)):
        return None
    fd, src = tempfile.mkstemp(prefix=".folm-linktest-", dir=src_dir)
    os.close(fd)
    dst = os.path.join(dst_dir, os.path.basename(src))
    try:
        os.link(src, dst)
        os.remove(dst)
        return True
    except OSError as e:
        if e.errno in (errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP):
            return False
        raise
    finally:
        os.remove(src)


def environment():
    """Info lines about this PC for `folm.py doctor`: what FOLM is running on."""
    kinds = steam_kinds()
    lines = [f"ℹ {distro()}, {'Wayland' if wayland() else 'X11' if os.environ.get('DISPLAY') else 'no display'}"
             f"{', FOLM running as a Flatpak' if in_flatpak() else ''}",
             f"ℹ Steam: {', '.join(kinds) if kinds else 'no Steam library folder found yet'}"]
    if len(kinds) > 1:
        lines.append("ℹ More than one Steam is installed: FOLM uses the one the game is in (folm.py init "
                     "--game-dir to pick).")
    return lines


def wayland():
    return os.environ.get("XDG_SESSION_TYPE") == "wayland" or (
        os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"))


def report(items=None):
    """Plain-text lines for the terminal or a dialog. Empty list = all good."""
    items = missing() if items is None else items
    if not items:
        return []
    lines = []
    for it in items:
        tag = "needed" if it["required"] else "optional"
        lines.append(f"{'✖' if it['required'] else '•'} {' + '.join(it['tools'])} ({tag}): {it['why']}")
    pkgs = " ".join(it["package"] for it in items if it["package"])
    fam = family()
    if pkgs and fam:
        lines.append(f"Install with:  {INSTALL[fam]} {pkgs}")
    elif pkgs:
        lines.append("Install these with your distro's package manager.")
    return lines
