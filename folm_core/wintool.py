"""wintool - run a mod's Windows installer or patcher (.exe) the way it would run on Windows, and turn
what it produced into a normal FOLM mod.

Covers installers and tools such as Tale of Two Wastelands, FNV BSA Decompressor, Ultimate Edition ESM
Fixes, the Fallout 3 Anniversary Patcher and the Unofficial Fallout 3 ESM Patcher. The player downloads
them; FOLM only runs them.

How it stays safe and reversible:
  * The game folder is mounted copy-on-write (overlayfs in an unprivileged user namespace). The tool sees
    the real game and may change, add or delete files, but every write lands in a separate folder; the
    real game folder is never touched. Those writes become the mod (Data/... -> data, the rest -> files
    next to the game's exe), so Undeploy takes them back out.
  * The tool runs in bubblewrap with no network, only the folders it needs, and its own Wine prefix
    (not the game's), using Proton's Wine.
  * Drive O: in the tool's file dialogs is "FOLM output": anything saved there also becomes the mod
    (e.g. TTW's destination folder).

Inside FOLM's Flatpak there is no bubblewrap and no nested user namespace (so no overlay). There the tool
runs in Flatpak's own sub-sandbox (`flatpak-spawn --sandbox`, no network, only the exposed folders). A
tool that only reads the game (the TTW installer) sees the real game folder read-only; one that changes
it in place (BSA decompressors, patchers, ESM fixers) works on a copy (reflinked where the filesystem
can, so instant and free), and what differs afterwards becomes the mod. See docs/flatpak-windows-tools.md.
"""

import filecmp
import glob
import os
import re
import shlex
import shutil
import stat
import subprocess
import time

from . import deploy as dep

SKIP_EXE = re.compile(r"unins\d*|uninstall|vc_?redist|dotnet|ndp\d|directx|dxsetup|xdelta|oggenc|7za?\.exe|"
                      r"crashpad|helper|updater", re.I)
GOOD_EXE = re.compile(r"install|setup|patch|decompress|fix|convert", re.I)
DOCS = (".txt", ".md", ".pdf", ".html", ".htm", ".rtf", ".url", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".docx")


class ToolError(Exception):
    pass


# ---------------------------------------------------------------- Wine

# Compatibility tools installed for every user by the distro's packages (CachyOS's proton-cachyos, Arch's
# proton-ge-custom): Steam reads these as well as each Steam folder's own compatibilitytools.d.
SYSTEM_COMPAT_DIRS = ("/usr/share/steam/compatibilitytools.d", "/usr/local/share/steam/compatibilitytools.d")


def find_wine(steam_roots, libraries, system_compat=SYSTEM_COMPAT_DIRS):
    """Proton's wine: GE-Proton or another custom Proton first (newest; the user's own, then the system's),
    then Steam's Proton (newest), then the system's wine. Returns (wine, proton_dir or None)."""
    def ver(p):
        return [int(x) for x in re.findall(r"\d+", os.path.basename(p))] or [0]
    ge = []
    for root in steam_roots:
        ge += glob.glob(os.path.join(root, "compatibilitytools.d", "*", "files", "bin", "wine"))
    ge.sort(key=lambda w: ver(os.path.dirname(os.path.dirname(os.path.dirname(w)))), reverse=True)
    system = []
    for d in system_compat:
        system += glob.glob(os.path.join(d, "*", "files", "bin", "wine"))
    system.sort(key=lambda w: ver(os.path.dirname(os.path.dirname(os.path.dirname(w)))), reverse=True)
    ge += system
    valve = []
    for lib in libraries:
        valve += glob.glob(os.path.join(lib, "common", "Proton*", "files", "bin", "wine"))
    numbered = [w for w in valve if re.search(r"Proton \d", w)]
    numbered.sort(key=lambda w: ver(os.path.dirname(os.path.dirname(os.path.dirname(w)))), reverse=True)
    others = [w for w in valve if w not in numbered]
    for w in ge + numbered + others:
        if os.access(w, os.X_OK):
            return os.path.realpath(w), os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(w))))
    sys_wine = shutil.which("wine")
    if sys_wine:
        return sys_wine, None
    raise ToolError("couldn't find Wine: install Proton in Steam (any game's Properties > Compatibility), "
                    "or your distro's wine package")


def in_flatpak():
    return os.path.exists("/.flatpak-info")


def pe_bits(exe):
    """32 or 64 for a Windows program, None if it isn't one."""
    try:
        with open(exe, "rb") as fh:
            head = fh.read(4096)
        off = int.from_bytes(head[0x3C:0x40], "little")
        if head[:2] != b"MZ" or head[off:off + 4] != b"PE\0\0":
            return None
        machine = int.from_bytes(head[off + 4:off + 6], "little")
    except (OSError, ValueError):
        return None
    return 64 if machine in (0x8664, 0xAA64) else 32 if machine == 0x14C else None


def has_32bit():
    """Can 32-bit Linux programs (Proton's `wine`) start here? In the Flatpak only with the runtime's
    i386 extension (org.freedesktop.Platform.Compat.i386)."""
    return os.path.exists("/lib/ld-linux.so.2")       # follows the link: broken without the extension


NEED_32BIT = ("needs 32-bit support, which FOLM's Flatpak gets from Flatpak's 32-bit runtime extension. "
              "Install it once with:  flatpak install flathub org.freedesktop.Platform.Compat.i386//26.08  "
              "and start FOLM again.")


def wine_for(wine, exe):
    """The Wine program that can run `exe` here. Proton's `wine` is a 32-bit program that hands 64-bit .exe
    files on to `wine64`; without 32-bit libraries it can't start at all, but `wine64` still runs 64-bit
    tools (FNVEdit64, xLODGenx64). A 32-bit tool then has no way to run: ToolError says what's missing."""
    if has_32bit():
        return wine
    w64 = os.path.join(os.path.dirname(wine), "wine64")
    if pe_bits(exe) == 64 and os.access(w64, os.X_OK):
        return w64
    raise ToolError(f"{os.path.basename(exe)} is a 32-bit Windows program and "
                    + (NEED_32BIT if in_flatpak() else "this system has no 32-bit libraries for Wine "
                       "(install your distro's 32-bit Wine support, e.g. the i386 libc6 package)."))


def win_path(p):
    return "Z:" + p.replace("/", "\\") + ("\\" if os.path.isdir(p) else "")


GAME_DRIVES = "ghijklmn"


def game_drives(dosdev, paths):
    """Give each game folder its own drive letter (G:, H:, ...) and return {path: "G:\\"}. Tools check free
    space on the drive's root: through Z: that's the sandbox's own root, a small in-memory folder (3.9 GB in
    the Flatpak), so the FNV BSA Decompressor refused to run ("8GB is required") on a disk with room to spare.
    A drive of its own measures the disk the game folder is on."""
    for letter in GAME_DRIVES:                       # a previous run's letters may point elsewhere
        link = os.path.join(dosdev, letter + ":")
        if os.path.islink(link):
            os.remove(link)
    out, letters = {}, iter(GAME_DRIVES)
    for path in paths:
        if path in out:
            continue
        letter = next(letters, None)
        if letter is None:                           # more games than letters: the old way still works
            out[path] = win_path(path)
            continue
        os.symlink(path, os.path.join(dosdev, letter + ":"))
        out[path] = letter.upper() + ":\\"
    return out


def seed_prefix(seed, prefix):
    """Copy Proton's ready-made prefix like Proton does: its relative links into Proton's DLLs become
    absolute (the sandbox mounts Proton at the same path), and the C: and Z: drives are added."""
    shutil.copytree(seed, prefix, symlinks=True, dirs_exist_ok=True)
    seed_real = os.path.realpath(seed)
    for dp, dn, fn in os.walk(prefix):
        for f in dn + fn:
            p = os.path.join(dp, f)
            if not os.path.islink(p):
                continue
            t = os.readlink(p)
            if os.path.isabs(t):
                continue
            src = os.path.join(seed_real, os.path.relpath(dp, prefix))
            real = os.path.normpath(os.path.join(src, t))
            if not real.startswith(seed_real + os.sep):          # one of Proton's DLLs: absolute link
                os.remove(p)                                     # (Proton does the same)
                os.symlink(real, p)
    dosdev = os.path.join(prefix, "dosdevices")
    os.makedirs(dosdev, exist_ok=True)
    for drive, target in (("c:", "../drive_c"), ("z:", "/")):  # Proton's script adds these at launch
        if not os.path.lexists(os.path.join(dosdev, drive)):
            os.symlink(target, os.path.join(dosdev, drive))


def ready_prefix(wine, prefix, log=lambda *a: None):
    """FOLM's installer prefix, up to date for this Wine. Wine rebuilds a prefix whose .update-timestamp
    doesn't match its wine.inf (10+ minutes on a slow PC); Proton ships an already-built one, so copy that
    and stamp it instead. The prefix holds nothing of the player's: re-making it loses nothing."""
    files = os.path.dirname(os.path.dirname(wine))
    seed = os.path.join(files, "share", "default_pfx")
    inf = os.path.join(files, "share", "wine", "wine.inf")
    if not (os.path.isdir(seed) and os.path.exists(inf)):
        os.makedirs(prefix, exist_ok=True)                   # system wine: let it build its own
        return
    want = str(int(os.stat(inf).st_mtime))
    stamp = os.path.join(prefix, ".update-timestamp")
    try:
        with open(stamp) as fh:
            have = fh.read().strip()
    except OSError:
        have = None
    if have == want and os.path.isdir(os.path.join(prefix, "drive_c")):
        return
    log("  preparing FOLM's Wine setup for installers" + (" (Proton was updated)" if have else ""))
    if os.path.isdir(prefix):
        shutil.rmtree(prefix)
    seed_prefix(seed, prefix)
    with open(stamp, "w") as fh:
        fh.write(want + "\n")


# ---------------------------------------------------------------- choosing what to run

def find_exes(folder):
    """Runnable .exe files in an unpacked download, best guess first."""
    found = []
    for dp, dn, fn in os.walk(folder):
        depth = os.path.relpath(dp, folder).count(os.sep) + (0 if dp == folder else 1)
        if depth > 2:
            dn[:] = []
            continue
        for f in fn:
            if f.lower().endswith(".exe") and not SKIP_EXE.search(f):
                score = (2 if GOOD_EXE.search(f) else 0) - depth
                found.append((score, os.path.join(dp, f)))
    found.sort(key=lambda x: (-x[0], x[1].lower()))
    return [p for _, p in found]


def runs_in_game_folder(exe, kind):
    """Patchers are made to sit in the game folder ("extract to the main game folder and run Patcher.exe");
    installers with their own path fields (TTW, decompressors, ESM fixers) run from their own folder."""
    return kind != "ttw-installer" and bool(re.search(r"patch", os.path.basename(exe), re.I)) \
        and not re.search(r"esm", os.path.basename(exe), re.I)


# ---------------------------------------------------------------- sandbox

def _esc(p):
    return p.replace("\\", "\\\\").replace(",", "\\,").replace(":", "\\:")


def sandbox_cmd(script, game_dir, upper, work, binds_rw, binds_ro):
    """unshare (user + mount namespace) mounts the game folder copy-on-write, then bubblewrap runs `script`."""
    bw = bwrap_cmd(script, binds_rw + [game_dir], binds_ro)
    opts = f"lowerdir={_esc(game_dir)},upperdir={_esc(upper)},workdir={_esc(work)}"
    mount = 'mount -t overlay overlay -o "$1" "$2" && shift 2 && exec "$@"'
    return ["unshare", "-rm", "--", "sh", "-c", mount, "sh", opts, game_dir] + bw


def bwrap_cmd(script, binds_rw, binds_ro):
    """bubblewrap running `script` with Wine: no network, no home folder, only the folders given."""
    bw = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session",
          "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc",
          "--proc", "/proc", "--dev", "/dev", "--dev-bind-try", "/dev/dri", "/dev/dri",
          "--tmpfs", "/tmp", "--tmpfs", "/home", "--tmpfs", "/run"]
    for d in ("/bin", "/sbin", "/lib", "/lib64", "/lib32", "/libx32"):
        if os.path.islink(d):
            bw += ["--symlink", os.readlink(d), d]
        elif os.path.isdir(d):
            bw += ["--ro-bind", d, d]
    for d in ("/opt", "/var/lib/flatpak"):
        if os.path.isdir(d):
            bw += ["--ro-bind", d, d]
    if os.path.isdir("/tmp/.X11-unix"):
        bw += ["--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    # Sound: installers like TTW's use the BASS audio library, which stops with "BASS Init error" when
    # there's no sound device at all (bug report 2026-12-21, Arch). Only the sound server's socket and
    # /dev/snd come in; the rest of /run stays empty.
    run = os.environ.get("XDG_RUNTIME_DIR")
    if run and os.path.isdir(run):
        for sock in ("pulse/native", "pipewire-0"):
            if os.path.exists(os.path.join(run, sock)):
                bw += ["--bind", os.path.join(run, sock), os.path.join(run, sock)]
        bw += ["--setenv", "XDG_RUNTIME_DIR", run]
    bw += ["--dev-bind-try", "/dev/snd", "/dev/snd"]
    xauth = os.environ.get("XAUTHORITY") or os.path.expanduser("~/.Xauthority")
    if os.path.exists(xauth):
        bw += ["--ro-bind", xauth, "/tmp/.Xauthority", "--setenv", "XAUTHORITY", "/tmp/.Xauthority"]
    for p in binds_ro:
        bw += ["--ro-bind", p, p]
    for p in binds_rw:
        bw += ["--bind", p, p]
    return bw + ["--setenv", "HOME", "/tmp", "--setenv", "DISPLAY", os.environ.get("DISPLAY", ":0"),
                 "--setenv", "WINEDEBUG", "-all,err+module,err+winediag", "sh", script]


def flatpak_sandbox_cmd(script, rw, ro, home):
    """Flatpak's sub-sandbox: the same app and runtime, no network, and only the folders given."""
    cmd = ["flatpak-spawn", "--sandbox", "--no-network", "--watch-bus",
           "--sandbox-flag=share-display", "--sandbox-flag=share-gpu", "--sandbox-flag=share-sound",
           f"--env=HOME={home}", "--env=WINEDEBUG=-all,err+module,err+winediag",
           f"--directory={home}"]           # else it keeps FOLM's own folder, which the sub-sandbox doesn't have
    for var in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "LANG"):
        if os.environ.get(var):
            cmd.append(f"--env={var}={os.environ[var]}")
    cmd += [f"--sandbox-expose-path={p}" for p in rw]
    cmd += [f"--sandbox-expose-path-ro={p}" for p in ro]
    return cmd + ["sh", script]


def shadow_game(game_dir, dest):
    """A writable stand-in for the game folder, for a tool that only reads the game (Flatpak, which has no
    overlay): the files at its top (exe, DLLs, INIs: a few MB) are copied, every folder in it (Data...) is a
    link to the real, read-only one. TTW's installer writes libvorbisfile.dll next to the game's exe and
    stops with "Access denied" on a read-only game folder."""
    os.makedirs(dest, exist_ok=True)
    for name in os.listdir(game_dir):
        src = os.path.join(game_dir, name)
        if os.path.isdir(src):
            os.symlink(os.path.realpath(src), os.path.join(dest, name))
        elif os.path.isfile(src):
            shutil.copy2(src, os.path.join(dest, name))


def copy_game(game_dir, dest, log=lambda *a: None):
    """A working copy of the game folder for a tool that changes it in place (Flatpak: no overlay). Reflinked
    where the filesystem can (btrfs, XFS: instant, no space used); else a real copy, if there's room."""
    size = _tree_size(game_dir)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    probe = next((os.path.join(dp, f) for dp, _, fn in os.walk(game_dir) for f in fn), None)
    reflink = False
    if probe:
        test = dest + ".reflink-test"
        reflink = subprocess.run(["cp", "--reflink=always", probe, test], capture_output=True).returncode == 0
        if os.path.lexists(test):
            os.remove(test)
    if not reflink:
        free = shutil.disk_usage(os.path.dirname(dest)).free
        if free < size + 1e9:
            raise ToolError(f"this tool changes the game folder, so FOLM's Flatpak runs it on a copy of the game: "
                            f"that needs {size / 1e9:.1f} GB free on the drive with FOLM's folder (about "
                            f"{free / 1e9:.1f} GB free now). Free some space, or use FOLM's AppImage, which needs "
                            "no copy.")
        log(f"  copying the game folder for the tool to work on ({size / 1e9:.1f} GB; your real game isn't touched)")
    r = subprocess.run(["cp", "-a", "--reflink=auto", game_dir, dest], capture_output=True, text=True)
    if r.returncode != 0:
        raise ToolError("couldn't copy the game folder for the tool: " + (r.stderr.strip()[-300:] or "cp failed"))


def available():
    """None if the sandbox can run here, else why not."""
    if in_flatpak():
        if not shutil.which("flatpak-spawn"):
            return "flatpak-spawn is missing from FOLM's Flatpak runtime, so Windows installers can't run sandboxed"
        if not os.environ.get("DISPLAY"):            # Wine opens its windows through X11 (XWayland on Wayland)
            return ("FOLM's Flatpak has no X11 display here, and Windows installers can't open their window without "
                    "one. If you changed FOLM's permissions (Flatseal), turn \"X11 windowing system\" on and "
                    "\"Fallback to X11\" off; on a Wayland desktop, XWayland must be on. Then start FOLM again.")
        return None
    for t in ("unshare", "bwrap"):
        if not shutil.which(t):
            return f"{t} is needed to run Windows installers safely (packages: util-linux, bubblewrap)"
    return None


# ---------------------------------------------------------------- run + collect

def run(exe, tool_dir, job, game_dir, other_games, prefix, wine, proton_dir, args=(), in_game_folder=False,
        registry=None, writes_game=True, log=lambda *a: None):
    """Run `exe` sandboxed. Returns the job's capture dirs: {"upper", "output", "tool_files"}.
    writes_game=False: the tool only reads the game (TTW's installer); in the Flatpak it then sees the real
    game folder read-only instead of a copy."""
    why = available()
    if why:
        raise ToolError(why)
    flat = in_flatpak()
    # real paths: a sandbox only sees the folders exposed to it, not links leading there (~/.steam/steam)
    wine = wine_for(os.path.realpath(wine), exe)
    proton_dir = os.path.realpath(proton_dir) if proton_dir else None
    upper, work, output = (os.path.join(job, d) for d in ("upper", "work", "output"))
    for d in (output,) if flat else (upper, work, output):
        os.makedirs(d, exist_ok=True)
    ready_prefix(wine, prefix, log)
    real_game, copy_of = game_dir, None
    if flat:
        if writes_game or in_game_folder:
            copy_game(game_dir, upper, log)          # the tool works on (and the mod is collected from) this
        else:
            shadow_game(game_dir, upper)             # reads the game, writes a few files next to its exe
        game_dir, copy_of = upper, real_game
        registry = {k: (upper if v == real_game else v) for k, v in (registry or {}).items()}

    tool_files = set()
    run_dir = os.path.dirname(exe)
    if in_game_folder:                       # place the tool in the game folder (its upper layer) by hard link
        for dp, _, fn in os.walk(tool_dir):
            for f in fn:
                src = os.path.join(dp, f)
                rel = os.path.relpath(src, tool_dir)
                dst = os.path.join(upper, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if os.path.lexists(dst):             # (Flatpak copy) the game's own file of that name
                    os.remove(dst)
                try:
                    os.link(src, dst)
                except OSError:
                    shutil.copy2(src, dst)
                tool_files.add(rel)
        run_dir = os.path.join(game_dir, os.path.relpath(os.path.dirname(exe), tool_dir))
        exe = os.path.join(game_dir, os.path.relpath(exe, tool_dir))

    # drive O: = FOLM output
    dosdev = os.path.join(prefix, "dosdevices")
    os.makedirs(dosdev, exist_ok=True)
    o_drive = os.path.join(dosdev, "o:")
    if os.path.lexists(o_drive):
        os.remove(o_drive)
    os.symlink(output, o_drive)
    drives = game_drives(dosdev, (registry or {}).values())

    wineserver = os.path.join(os.path.dirname(wine), "wineserver")
    lines = ["#!/bin/sh", f"export WINEPREFIX={shlex.quote(prefix)}", f"cd {shlex.quote(run_dir)}"]
    for key, path in (registry or {}).items():
        lines.append(f"{shlex.quote(wine)} reg add {shlex.quote(key)} /v 'Installed Path' /d "
                     f"{shlex.quote(drives[path])} /f /reg:32 >/dev/null 2>&1")
    lines.append(" ".join(shlex.quote(x) for x in [wine, exe, *args]))
    lines.append("rc=$?")
    if os.path.exists(wineserver):
        lines.append(f"{shlex.quote(wineserver)} -w")       # an installer that hands off to a child process
    lines.append("exit $rc")
    script = os.path.join(job, "run.sh")
    with open(script, "w") as fh:
        fh.write("\n".join(lines) + "\n")

    ro = [p for p in other_games if os.path.isdir(p)] + ([proton_dir] if proton_dir else [])
    rw = [prefix, job] + ([tool_dir] if not in_game_folder else [])
    if flat:
        if not (writes_game or in_game_folder):
            ro.append(real_game)                     # read-only, behind the shadow's folder links
        if not proton_dir:
            ro.append(os.path.dirname(os.path.dirname(wine)))
        home = os.path.join(job, "home")
        os.makedirs(home, exist_ok=True)
        cmd = flatpak_sandbox_cmd(script, rw, ro, home)
    else:
        cmd = sandbox_cmd(script, game_dir, upper, work, rw, ro)
    log(f"  running {os.path.basename(exe)} with Wine (sandboxed: no network; your game folder is protected)")
    started = time.time()
    errf = os.path.join(job, "wine-output.txt")
    with open(errf, "w") as eh:
        proc = subprocess.Popen(cmd, stdout=eh, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL)    # "Press any key to continue" returns at once
        shown, last = None, started
        while proc.poll() is None:
            time.sleep(2)
            if time.time() - last >= 30:                # live progress: a busy tool's window may not redraw
                last = time.time()
                gb = (_tree_size(upper) + _tree_size(output)) / 1e9
                mins = int((last - started) / 60)
                text = (f"  still working ({mins} min): {gb:.1f} GB written so far. The installer's window may "
                        "look blank or frozen while it works; that's normal, let it finish.") if gb >= 0.05 else \
                       (f"  waiting for {os.path.basename(exe)} ({mins} min): finish its steps in its own window.")
                if text != shown:
                    log(text)
                    shown = text

    class _R:
        pass
    r = _R()
    r.returncode = proc.returncode
    with open(errf, errors="replace") as eh:
        r.stderr, r.stdout = eh.read()[-20000:], ""
    try:
        os.remove(o_drive)
    except OSError:
        pass
    remove_tree(work)
    err = (r.stderr or "").strip()
    setup_err = [l for l in err.splitlines() if re.match(r"^(bwrap|unshare|mount|sh|flatpak-spawn|Portal call failed)\b:?", l)]
    if r.returncode != 0 and setup_err:                 # the sandbox itself failed (not the tool)
        raise ToolError("couldn't set up the sandbox: " + setup_err[-1][:300])
    log(f"  {os.path.basename(exe)} finished after {int(time.time() - started)} s (exit code {r.returncode})")
    tail = [l for l in (r.stderr or "").splitlines() + (r.stdout or "").splitlines() if l.strip()][-8:]
    if r.returncode not in (0,) and tail:
        log("  Wine said: " + " | ".join(tail)[:600])
    return {"upper": upper, "output": output, "tool_files": tool_files, "exit": r.returncode, "messages": tail,
            "copy_of": copy_of}


def nothing_made(name, cap):
    """The error for an installer that left no files: what it really said, not a guess, when it failed."""
    if cap.get("exit"):
        said = " | ".join(cap.get("messages") or [])[:600]
        return (f"{name} stopped with exit code {cap['exit']} and made no files. "
                + (f"Wine said: {said}" if said else "Wine gave no reason."))
    return (f"{name} finished without changing or adding any files "
            "(cancelled, or it saved somewhere other than the game folder or drive O:).")


def remove_tree(path):
    """rmtree that also removes overlayfs's work folder (left with no permissions)."""
    def fix(func, p, _exc):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
        except OSError:
            pass
        try:
            func(p)
        except OSError:
            pass
    if os.path.lexists(path):
        for dp, dn, _ in os.walk(path):
            for d in dn:
                try:
                    os.chmod(os.path.join(dp, d), 0o700)
                except OSError:
                    pass
        shutil.rmtree(path, onerror=fix)


def _tree_size(path):
    n = 0
    for dp, _, fn in os.walk(path):
        for f in fn:
            try:
                n += os.lstat(os.path.join(dp, f)).st_size
            except OSError:
                pass
    return n


def _is_whiteout(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISCHR(st.st_mode) and st.st_rdev == 0


def collect(cap, game_dir, dest, log=lambda *a: None):
    """Turn what the tool wrote into a mod folder at `dest`. Returns {"files", "deleted", "unchanged"}."""
    files, deleted, unchanged = 0, [], 0
    root_dir = os.path.join(dest, dep.ROOT_DIR)

    def put(src, rel_data=None, rel_root=None):
        nonlocal files
        target = os.path.join(dest, rel_data) if rel_data is not None else os.path.join(root_dir, rel_root)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.move(src, target)
        files += 1

    upper = cap["upper"]
    if cap.get("copy_of"):                            # Flatpak: a whole copy, not an overlay's upper layer
        for dp, _, fn in os.walk(game_dir):
            for f in fn:
                rel = os.path.relpath(os.path.join(dp, f), game_dir)
                if not os.path.lexists(os.path.join(upper, rel)):
                    deleted.append(rel)
    for dp, _, fn in os.walk(upper):
        for f in fn:
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, upper)
            if _is_whiteout(src):
                deleted.append(rel)
                continue
            if rel in cap["tool_files"]:
                continue                                 # the tool's own files, placed there to run it
            orig = os.path.join(game_dir, rel)
            if cap.get("copy_of") and os.path.isfile(orig):
                a, b = os.stat(orig), os.lstat(src)
                if (a.st_size, a.st_mtime_ns) == (b.st_size, b.st_mtime_ns):
                    unchanged += 1                       # the copy as made (cp -a keeps the times)
                    continue
            if os.path.isfile(orig) and os.path.getsize(orig) == os.path.getsize(src) \
                    and filecmp.cmp(orig, src, shallow=False):
                unchanged += 1                           # rewritten with the same contents
                continue
            parts = rel.split(os.sep, 1)
            if parts[0].lower() == "data" and len(parts) == 2:
                put(src, rel_data=parts[1])
            elif not f.lower().endswith((".log",)) or os.sep in rel:
                put(src, rel_root=rel)

    out = cap["output"]
    if os.path.isdir(out) and os.listdir(out):
        top = {e.lower(): e for e in os.listdir(out)}
        mirror = "data" in top and os.path.isdir(os.path.join(out, top["data"]))
        for dp, _, fn in os.walk(out):
            for f in fn:
                src = os.path.join(dp, f)
                rel = os.path.relpath(src, out)
                parts = rel.split(os.sep, 1)
                if mirror and parts[0].lower() == "data" and len(parts) == 2:
                    put(src, rel_data=parts[1])
                elif mirror:
                    put(src, rel_root=rel)
                else:
                    put(src, rel_data=rel)
    return {"files": files, "deleted": sorted(deleted), "unchanged": unchanged}
