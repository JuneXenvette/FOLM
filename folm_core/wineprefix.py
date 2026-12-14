"""wineprefix - per-game Wine DLL overrides for mods that ship "proxy" DLLs.

Some mods work by putting a DLL that Windows normally provides next to the game's exe
(NVHR's d3dx9_38.dll, input/sound hooks as dinput8.dll or dsound.dll...). Windows loads the
copy in the game folder. Wine implements those DLLs itself and, by default, loads its own
built-in copy, so under Proton the mod silently does nothing.

FOLM fixes that by setting "native,builtin" for exactly those DLLs in the game's own Proton
prefix (HKCU\\Software\\Wine\\DllOverrides in user.reg), and undoes it on undeploy. Proton
already handles d3d9/dxgi/d3d11 itself (that's DXVK), so those are left alone.

user.reg is only edited while nothing is running in the prefix (Wine rewrites the file on exit).
"""

import getpass
import os
import re
import subprocess

# DLLs Wine provides that mods commonly replace with their own copy in the game folder.
PROXY_DLLS = re.compile(r"^(d3dx9_\d+|d3dx10_\d+|d3dx11_\d+|dinput8|dinput|dsound|xinput1_[1-4]|xinput9_1_0|"
                        r"winmm|version|winhttp|d3d8|ddraw|msacm32|binkw32)\.dll$", re.I)
SECTION = "[Software\\\\Wine\\\\DllOverrides]"
NATIVE_FIRST = "native,builtin"


def wine_dir(prefix):
    """The Wine prefix proper. Proton keeps it in <compatdata>/pfx; Lutris, Bottles and plain Wine prefixes are the
    folder itself (drive_c at the top)."""
    if not os.path.isdir(os.path.join(prefix, "pfx", "drive_c")) and os.path.isdir(os.path.join(prefix, "drive_c")):
        return prefix
    return os.path.join(prefix, "pfx")


def user_dir(prefix):
    """The Windows user's folder in the prefix (AppData, Documents). Proton's user is steamuser; Lutris and plain
    Wine name it after the Linux user."""
    users = os.path.join(wine_dir(prefix), "drive_c", "users")
    me = getpass.getuser()
    for name in ("steamuser", me):
        if os.path.isdir(os.path.join(users, name)):
            return os.path.join(users, name)
    try:
        others = sorted(d for d in os.listdir(users) if d.lower() != "public" and os.path.isdir(os.path.join(users, d)))
    except OSError:
        others = []
    if others:
        return os.path.join(users, others[0])
    return os.path.join(users, "steamuser" if wine_dir(prefix) != prefix else me)   # not made yet: the usual name


def containing_prefix(path):
    """The Wine prefix a folder is inside, or None. Lutris, Bottles and plain Wine install the game in the prefix
    (<prefix>/drive_c/...), so the game folder tells where the prefix is. A Proton prefix found this way is
    returned as its compatdata folder (the one holding pfx), the form FOLM keeps."""
    d = os.path.abspath(path)
    while True:
        if os.path.isdir(os.path.join(d, "drive_c")) and any(
                os.path.exists(os.path.join(d, f)) for f in ("system.reg", "user.reg")):
            return os.path.dirname(d) if os.path.basename(d) == "pfx" else d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def user_reg(prefix):
    return os.path.join(wine_dir(prefix), "user.reg")


def prefix_busy(prefix):
    """True if Wine is running in this prefix (then user.reg must not be edited)."""
    pfx = os.path.realpath(wine_dir(prefix))
    r = subprocess.run(["pgrep", "-a", "wineserver"], capture_output=True, text=True)
    if r.returncode != 0:
        return False
    for line in r.stdout.splitlines():
        pid = line.split()[0]
        try:
            env = open(f"/proc/{pid}/environ", "rb").read().split(b"\0")
        except OSError:
            return True                                      # can't tell: be safe
        for e in env:
            if e.startswith(b"WINEPREFIX=") and os.path.realpath(e[11:].decode(errors="replace")) == pfx:
                return True
    return False


def _read(path):
    with open(path, encoding="utf-8", errors="surrogateescape") as fh:
        return fh.read().split("\n")


def _write(path, lines):
    tmp = path + ".folm-tmp"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write("\n".join(lines))
    os.replace(tmp, path)


def _section(lines):
    """(start index of the section body, end index) or None."""
    start = None
    for i, l in enumerate(lines):
        if l.startswith("["):
            if start is not None:
                return start, i
            if l.split(" ")[0] == SECTION:
                start = i + 1
    return (start, len(lines)) if start is not None else None


def get(prefix, dll):
    lines = _read(user_reg(prefix))
    b = _section(lines)
    if not b:
        return None
    for l in lines[b[0]:b[1]]:
        m = re.match(r'^"([^"]+)"="([^"]*)"$', l.strip())
        if m and m.group(1).lower() == dll.lower():
            return m.group(2)
    return None


def set_overrides(prefix, values):
    """values {dll name without .dll: "native,builtin" or None (remove)}. Returns {dll: previous value}."""
    path = user_reg(prefix)
    lines = _read(path)
    b = _section(lines)
    if b is None:
        lines += ["", SECTION + " 0", "#time=0"]
        b = (len(lines), len(lines))
    previous = {}
    for dll, value in values.items():
        b = _section(lines)
        idx = None
        for i in range(*b):
            m = re.match(r'^"([^"]+)"="([^"]*)"$', lines[i].strip())
            if m and m.group(1).lower() == dll.lower():
                idx, previous[dll] = i, m.group(2)
                break
        else:
            previous[dll] = None
        if value is None:
            if idx is not None:
                del lines[idx]
        elif idx is not None:
            lines[idx] = f'"{dll}"="{value}"'
        else:
            at = b[0]
            while at < b[1] and lines[at].startswith("#"):          # after the #time= line
                at += 1
            lines.insert(at, f'"{dll}"="{value}"')
    _write(path, lines)
    return previous


def needed(game_dir, manifest):
    """Proxy DLLs that deployed mods put next to the game's exe: [(dll name, mod)]."""
    out = []
    for r in manifest.get("files", []):
        if os.path.dirname(r["target"]) == game_dir and PROXY_DLLS.match(os.path.basename(r["target"])):
            out.append((os.path.basename(r["target"])[:-4].lower(), r["mod"]))
    return out
