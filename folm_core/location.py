"""Where FOLM keeps its own folder (mods, profiles, downloads, tools), and moving it.

The default is ~/Games/FOLM. A player can move it (Settings → Folders → Move…), e.g. to a bigger drive:
FOLM then remembers the new place in ~/.config/folm/location, a path both the AppImage and the Flatpak read
(the Flatpak sees the real ~/.config with its home access). FOLM_HOME, when set, still wins (tests, the CLI).
"""
import json
import os
import shutil

DEFAULT = "~/Games/FOLM"
POINTER = "~/.config/folm/location"
EDITIONS_DIRS = ("courier", "wanderer", "nvforever")
JSON_FILES = ("profile.json", "ini-state.json", "deploy-state.json", "loadorder-state.json")


class MoveError(Exception):
    pass


def pointer_path():
    return os.path.expanduser(POINTER)


def chosen():
    """The folder the player moved FOLM to, or None (never moved)."""
    try:
        with open(pointer_path(), encoding="utf-8") as fh:
            p = fh.read().strip()
    except OSError:
        return None
    return os.path.expanduser(p) if p else None


def home():
    env = os.environ.get("FOLM_HOME")
    if env:
        return os.path.expanduser(env)
    return chosen() or os.path.expanduser(DEFAULT)


def missing():
    """The moved-to folder when it isn't there (a drive not plugged in), else None."""
    c = None if os.environ.get("FOLM_HOME") else chosen()
    return c if c and not os.path.isdir(c) else None


def remember(folder):
    """Make `folder` FOLM's folder from now on (the default folder: forget the setting)."""
    folder = os.path.abspath(os.path.expanduser(folder))
    p = pointer_path()
    if folder == os.path.abspath(os.path.expanduser(DEFAULT)):
        if os.path.exists(p):
            os.remove(p)
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(folder + "\n")
    os.replace(tmp, p)


def is_folm_folder(folder):
    """True if `folder` already holds a FOLM setup (so choosing it means "use this one", not "move here")."""
    return os.path.isfile(os.path.join(folder, "app.json")) or any(
        os.path.isfile(os.path.join(folder, e, "profile.json")) for e in EDITIONS_DIRS)


def target_for(picked):
    """Where FOLM's folder goes when the player picks `picked`: the folder itself when it doesn't exist yet,
    is empty or is a FOLM folder, else a new "FOLM" folder inside it."""
    picked = os.path.abspath(os.path.expanduser(picked))
    if not os.path.exists(picked):                  # a new folder: becomes FOLM's folder itself
        return picked
    if is_folm_folder(picked):
        return picked
    if os.path.isdir(picked) and not os.listdir(picked):
        return picked
    return os.path.join(picked, "FOLM")


def size_of(folder):
    """Bytes the folder takes (each hard-linked file once)."""
    total, seen = 0, set()
    for dp, _dn, fn in os.walk(folder):
        for f in fn:
            try:
                st = os.lstat(os.path.join(dp, f))
            except OSError:
                continue
            if (st.st_dev, st.st_ino) in seen:
                continue
            seen.add((st.st_dev, st.st_ino))
            total += st.st_size
    return total


def _existing_parent(path):
    while not os.path.exists(path):
        path = os.path.dirname(path)
    return path


def same_drive(a, b):
    return os.stat(_existing_parent(a)).st_dev == os.stat(_existing_parent(b)).st_dev


def check_move(old, new):
    """Why FOLM's folder can't go from `old` to `new` (a sentence), or None."""
    old, new = os.path.realpath(old), os.path.realpath(new)
    if old == new:
        return "That's where FOLM's folder already is."
    if new.startswith(old + os.sep):
        return "The new place is inside FOLM's current folder. Pick a folder outside it."
    if old.startswith(new + os.sep):
        return "FOLM's current folder is inside the new place. Pick an empty folder, or one outside it."
    if os.path.exists(new) and (not os.path.isdir(new) or os.listdir(new)):
        return f"{new} already exists and isn't empty."
    parent = _existing_parent(os.path.dirname(new))
    if not os.access(parent, os.W_OK):
        return f"FOLM can't write to {parent}."
    return None


def fix_paths(folder, old, new):
    """FOLM's own files that hold full paths into its folder (downloads library folder, settings backups)
    point to the new place."""
    o, n = json.dumps(old)[1:-1], json.dumps(new)[1:-1]
    files = [os.path.join(folder, "app.json")] + [os.path.join(folder, e, f) for e in EDITIONS_DIRS
                                                   for f in JSON_FILES]
    changed = 0
    for p in files:
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            continue
        if o in text:
            tmp = p + ".tmp-move"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(text.replace(o, n))
            os.replace(tmp, p)
            changed += 1
    return changed


def move(old, new, log=print):
    """Move FOLM's folder from `old` to `new` and remember it. Nothing may be deployed (the caller takes
    mods out of the game first). Same drive: a rename, instant. Another drive: a copy, then the new copy is
    used; the old one is left for the caller to offer to delete. Returns {"copied": bool, "old": path}."""
    why = check_move(old, new)
    if why:
        raise MoveError(why)
    if same_drive(old, new):
        os.makedirs(os.path.dirname(new), exist_ok=True)
        if os.path.isdir(new):
            os.rmdir(new)                           # an empty folder the player picked
        os.rename(old, new)
        copied = False
        log(f"Moved FOLM's folder to {new}.")
    else:
        need = size_of(old)
        free = shutil.disk_usage(_existing_parent(new)).free
        if need + (1 << 30) > free:
            raise MoveError(f"Not enough space there: FOLM's folder needs {need / 2**30:.1f} GB, "
                            f"the drive has {free / 2**30:.1f} GB free.")
        log(f"Copying FOLM's folder ({need / 2**30:.1f} GB) to {new}. This can take a while.")
        if os.path.isdir(new):
            os.rmdir(new)
        done = [0]
        first = {}                                  # (dev, inode) -> first copy: hard links stay hard links

        def copy(src, dst):
            st = os.lstat(src)
            key = (st.st_dev, st.st_ino)
            if st.st_nlink > 1 and key in first:
                os.link(first[key], dst)
            else:
                shutil.copy2(src, dst)
                if st.st_nlink > 1:
                    first[key] = dst
            done[0] += 1
            if done[0] % 2000 == 0:
                log(f"  {done[0]} files copied…")
        try:
            shutil.copytree(old, new, symlinks=True, copy_function=copy)
        except Exception as e:
            shutil.rmtree(new, ignore_errors=True)
            raise MoveError(f"Copying failed, nothing changed (FOLM still uses {old}): {e}") from e
        copied = True
        log(f"Copied {done[0]} files.")
    n = fix_paths(new, old, new)
    if n:
        log(f"Updated the folder paths in {n} of FOLM's files.")
    remember(new)
    return {"copied": copied, "old": old, "new": new}
