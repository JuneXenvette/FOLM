"""deploy - put staged mods into the game folder with hard links, and take them out again.

Each mod lives in its own staging folder:
    <mods_dir>/<Mod Name>/            -> goes into the game's Data folder
    <mods_dir>/<Mod Name>/_root/      -> goes next to the game .exe
Mods later in the list win file conflicts.

Hard links make the file appear in both places while using the disk space once,
so deploying 17 GB of TTW is instant and free. Every change is recorded in a
manifest, so `undeploy` puts the game folder back exactly as it was.
"""

import json
import os
import shutil
import time

ROOT_DIR = "_root"


class CaseResolver:
    """Map a relative path onto existing folders case-insensitively.

    If the game already has 'Textures/' and a mod ships 'textures/', the mod's
    files go into the existing 'Textures/' instead of creating a twin folder.
    """

    def __init__(self, base):
        self.base = base
        self.cache = {}

    def _listing(self, d):
        if d not in self.cache:
            try:
                self.cache[d] = {n.lower(): n for n in os.listdir(d)}
            except FileNotFoundError:
                self.cache[d] = {}
        return self.cache[d]

    def resolve(self, rel):
        cur = self.base
        parts = rel.split("/")
        for i, part in enumerate(parts):
            existing = self._listing(cur).get(part.lower())
            name = existing or part
            nxt = os.path.join(cur, name)
            if existing is None and i < len(parts) - 1:
                os.makedirs(nxt, exist_ok=True)
                self._listing(cur)[part.lower()] = name
                self.cache[nxt] = {}
            elif existing is None:
                self._listing(cur)[part.lower()] = name
            cur = nxt
        return cur


def mod_files(mod_dir):
    """Yield (relative_path, is_root) for every file in a staged mod."""
    for dp, dn, fn in os.walk(mod_dir):
        rel_dir = os.path.relpath(dp, mod_dir).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        for f in fn:
            rel = f"{rel_dir}/{f}".strip("/")
            if rel.split("/")[0] == ROOT_DIR:
                yield rel.split("/", 1)[1], True
            else:
                yield rel, False


def place(src, dst):
    """Hard link src to dst; fall back to copying across drives."""
    try:
        os.link(src, dst)
        return "link"
    except OSError as e:
        if e.errno in (18, 1, 95):   # EXDEV, EPERM, EOPNOTSUPP
            shutil.copy2(src, dst)
            return "copy"
        raise


def walk_rel(base):
    """Every file under base, as '/'-separated relative paths."""
    out = set()
    for dp, dn, fn in os.walk(base):
        rel = os.path.relpath(dp, base).replace(os.sep, "/")
        for f in fn:
            out.add(f if rel == "." else f"{rel}/{f}")
    return out


def exists_ci(base, rel):
    """Find rel under base ignoring letter case; return the real path or None."""
    cur = base
    for part in rel.split("/"):
        try:
            names = {n.lower(): n for n in os.listdir(cur)}
        except (FileNotFoundError, NotADirectoryError):
            return None
        if part.lower() not in names:
            return None
        cur = os.path.join(cur, names[part.lower()])
    return cur


# ---------------------------------------------------------------- manifest + journal
#
# A deploy records every placed file and every backed-up game file in a journal next to the manifest
# (one JSON line each) as it goes, and folds it into the manifest at the end. If FOLM is stopped
# half-way, the next deploy, undeploy or catch folds the journal in first, so no file FOLM placed is
# later taken for one the game made (and caught into Overwrite, or backed up as an original).

def _journal(manifest_path):
    return manifest_path + ".journal"


def _save(manifest_path, m):
    os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
    tmp = manifest_path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(m, fh, indent=1)
    os.replace(tmp, manifest_path)


def recover(manifest_path):
    """Fold a stopped deploy's journal into its manifest. Returns how many entries were recovered."""
    j = _journal(manifest_path)
    if not os.path.exists(j):
        return 0
    if not os.path.exists(manifest_path):
        os.remove(j)
        return 0
    with open(manifest_path) as fh:
        m = json.load(fh)
    at = {r["target"]: i for i, r in enumerate(m["files"])}
    have_bak = {b["target"] for b in m["backups"]}
    n = 0
    with open(j) as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except ValueError:
                continue                          # the line being written when it stopped
            if "file" in e:
                r = e["file"]
                if r["target"] in at:
                    m["files"][at[r["target"]]] = r
                else:
                    at[r["target"]] = len(m["files"])
                    m["files"].append(r)
                n += 1
            elif "backup" in e and e["backup"]["target"] not in have_bak:
                m["backups"].append(e["backup"])
                have_bak.add(e["backup"]["target"])
                n += 1
    _save(manifest_path, m)
    os.remove(j)
    return n


def _restored_originals(m):
    """Targets whose backed-up game file is back in place (an undeploy got that far)."""
    return {b["target"] for b in m.get("backups", []) if not os.path.lexists(b["backup"])}


def _untouched(rec):
    """The game folder still holds the very file deploy placed there (its inode, recorded at deploy), even if
    the mod's own copy was since replaced: a rebuild or reinstall writes a new file into the mod folder, and
    that is the mod changing, not the game or a tool. A copy (not a link) must still be the same file with the
    size and time it had at deploy: an edit made in place to a copy doesn't reach the mod's folder, so an edited
    copy is kept. Manifests from before that was recorded compare with the mod's copy, as before."""
    t = rec["target"]
    if rec["how"] == "link" and "ino" in rec:
        st = os.lstat(t)
        return (st.st_ino, st.st_dev) == (rec["ino"], rec["dev"])
    if rec["how"] == "copy" and "size" in rec:
        # the copy deploy made, as it made it: not compared with the mod's file, which may have been edited or
        # removed since (audit, 2026-12-13: such a copy stayed in the game and became a "game file")
        st = os.lstat(t)
        return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns) == (rec["ino"], rec["dev"], rec["size"], rec["mtime"])
    s = rec["source"]
    return os.path.exists(s) and (os.path.samefile(t, s) if rec["how"] == "link"
                                  else os.path.getsize(t) == os.path.getsize(s))


# ---------------------------------------------------------------- overwrite catcher

def find_strays(m):
    """Files the game or tools created/changed since deploy.

    new:     files that exist now but weren't there before deploy and weren't deployed by us
    changed: files we hard-linked that a tool replaced with its own version
    Root-folder *.log files are ignored (script extenders write them every launch).
    """
    game_dir = m["game_dir"]
    baseline = set(m.get("baseline", []))
    restored = _restored_originals(m)
    ours = {os.path.relpath(t, game_dir).replace(os.sep, "/") for t in
            [r["target"] for r in m["files"]] + list(restored)}
    data_name = (m.get("data_dir_name") or "Data").lower() + "/"
    # Log files outside Data (game folder, its logs/ subfolder) are written every launch: leave them.
    new = sorted(p for p in walk_rel(game_dir) - baseline - ours
                 if not (p.lower().endswith(".log") and not p.lower().startswith(data_name)))
    changed = []
    for r in m["files"]:
        t, s = r["target"], r["source"]
        if t in restored:
            continue                   # the original game file, put back by an undeploy that was cut off
        if r["how"] != "link" or not os.path.lexists(t) or ("ino" not in r and not os.path.exists(s)):
            continue
        if not _untouched(r):          # a tool replaced the game's copy (a mod's own rebuild doesn't count)
            changed.append(r)
    return new, changed


def catch(manifest_path, overwrite_dir, log=print):
    """Move stray files into the Overwrite mod so the game folder stays clean."""
    recover(manifest_path)
    if not os.path.exists(manifest_path):
        return 0
    with open(manifest_path) as fh:
        m = json.load(fh)
    new, changed = find_strays(m)
    game_dir, data_name = m["game_dir"], m.get("data_dir_name", "Data")

    def dest_for(rel):
        head, _, rest = rel.partition("/")
        if head.lower() == data_name.lower() and rest:
            return os.path.join(overwrite_dir, rest)
        return os.path.join(overwrite_dir, ROOT_DIR, rel)

    moved = 0
    for rel in new:
        d = dest_for(rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.move(os.path.join(game_dir, rel), d)
        moved += 1
    for r in changed:
        rel = os.path.relpath(r["target"], game_dir).replace(os.sep, "/")
        d = dest_for(rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if os.path.lexists(d):
            os.remove(d)
        shutil.move(r["target"], d)
        m["files"].remove(r)
        moved += 1
    _save(manifest_path, m)
    if moved:
        log(f"Overwrite: caught {len(new)} new and {len(changed)} changed file(s) -> {overwrite_dir}")
    return moved


def _same_bytes(a, b):
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def overwrite_shadows(mods_dir, enabled_mods, overwrite_dir):
    """Files in Overwrite that an enabled mod also has. Overwrite always wins, so each one replaces that mod's
    copy (the last mod's, if several have it). [{"path": path inside Overwrite, "mod": the mod it beats,
    "kind": "same" (identical: no effect now, but it would beat the mod's next version) | "older" (the mod's
    copy is newer: usually a stale copy beating an update) | "newer" (changed after the mod's copy: usually
    the player's or a tool's own edit)}]"""
    if not os.path.isdir(overwrite_dir):
        return []
    name = os.path.basename(overwrite_dir)
    ow = {(r, rel.lower()): rel for rel, r in mod_files(overwrite_dir)}
    beats = {}
    for mod in enabled_mods:
        d = os.path.join(mods_dir, mod)
        if mod == name or not os.path.isdir(d):
            continue
        for rel, r in mod_files(d):
            if (r, rel.lower()) in ow:
                beats[(r, rel.lower())] = (mod, os.path.join(d, ROOT_DIR, rel) if r else os.path.join(d, rel))
    landed = {}                                         # when each mod's files were put in place: 7z keeps the
    for mod in enabled_mods:                            # archive's dates, so a fresh update can look years old
        try:
            landed[mod] = os.stat(os.path.join(mods_dir, mod)).st_ctime
        except OSError:
            landed[mod] = 0
    out = []
    for key, (mod, theirs) in sorted(beats.items()):
        rel = ow[key]
        path = f"{ROOT_DIR}/{rel}" if key[0] else rel
        mine = os.path.join(overwrite_dir, path)
        if _same_bytes(mine, theirs):
            kind = "same"
        else:
            kind = "older" if os.path.getmtime(mine) < max(os.path.getmtime(theirs), landed[mod]) else "newer"
        out.append({"path": path, "mod": mod, "kind": kind})
    return out


def set_aside(overwrite_dir, paths, dest):
    """Move these files out of Overwrite into dest (same layout), so nothing is lost. Returns how many."""
    n = 0
    for rel in paths:
        src = os.path.join(overwrite_dir, rel)
        if not os.path.lexists(src):
            continue
        d = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.move(src, d)
        n += 1
        parent = os.path.dirname(src)                       # drop folders left empty
        while parent != overwrite_dir and parent.startswith(overwrite_dir):
            try:
                os.rmdir(parent)
            except OSError:
                break
            parent = os.path.dirname(parent)
    return n


def forget_mod(manifest_path, mod):
    """Before a mod's staged files are replaced (an update): take its deployed files out of the game folder
    and the manifest. A hard link still points at the old file, so after the update it would no longer
    match its source and the next deploy would take it for the user's own edit and catch it into
    Overwrite, where it would win over the new version. Files the user really changed are left alone.
    Returns how many were removed."""
    recover(manifest_path)
    if not os.path.exists(manifest_path):
        return 0
    with open(manifest_path) as fh:
        m = json.load(fh)
    keep, removed = [], 0
    for r in m["files"]:
        if r["mod"] == mod and os.path.lexists(r["target"]) and _untouched(r):
            os.remove(r["target"])
            removed += 1
        else:
            keep.append(r)
    if removed:
        m["files"] = keep
        _save(manifest_path, m)
    return removed


def rename_mod(manifest_path, old_dir, new_dir, old, new):
    """A staged mod's folder was renamed: point its deployed files at the new folder, so undeploy still
    knows them as FOLM's (a rename keeps the hard links, so nothing in the game folder changes)."""
    recover(manifest_path)
    if not os.path.exists(manifest_path):
        return 0
    with open(manifest_path) as fh:
        m = json.load(fh)
    n = 0
    for r in m["files"]:
        if r["mod"] == old and (r["source"] + os.sep).startswith(old_dir + os.sep):
            r["mod"], r["source"] = new, new_dir + r["source"][len(old_dir):]
            n += 1
    if n:
        _save(manifest_path, m)
    return n


# ---------------------------------------------------------------- conflicts

_DOC_EXTS = (".txt", ".md", ".pdf", ".html", ".htm", ".rtf", ".url", ".docx", ".doc")


def is_doc(rel):
    """A readme or other document the game never reads: a 'readme...' file anywhere, or a document at the
    top of Data / the game folder. Two mods' Readme.txt aren't a conflict worth showing."""
    name = rel.rsplit("/", 1)[-1].lower()
    return name.startswith("readme") or ("/" not in rel and name.endswith(_DOC_EXTS))


def conflicts(game_dir, data_dir, mods_dir, enabled_mods, baseline=None):
    """Return {path: [providers in order]} for every file provided more than once.

    Providers are mod names, plus '(game)' when the file already exists in the
    game folder. The last provider wins. Files packed inside BSA archives aren't
    compared; loose files always beat BSA contents.
    """
    providers = {}
    shown = {}
    # The game folder's files, listed once (a lookup per mod file re-listed its folders: 80% of a scan)
    data_prefix = os.path.relpath(data_dir, game_dir).replace(os.sep, "/") + "/"   # "Data/"
    if baseline is not None:
        base_ci = {b.lower() for b in baseline}
    else:
        base_ci = {b.lower() for b in walk_rel(game_dir)}
        if data_prefix.startswith("../") or os.path.islink(data_dir):   # outside, or a link os.walk won't enter
            base_ci |= {(data_prefix + b).lower() for b in walk_rel(data_dir)}
    for mod in enabled_mods:
        mdir = os.path.join(mods_dir, mod)
        if not os.path.isdir(mdir):
            continue
        for rel, is_root in mod_files(mdir):
            if is_doc(rel):
                continue
            key = ("<root>/" if is_root else "") + rel.lower()
            if key not in providers:
                shown[key] = ("(game folder) " if is_root else "") + rel
                rel_game = rel if is_root else data_prefix + rel
                in_game = rel_game.lower() in base_ci
                providers[key] = ["(game)"] if in_game else []
            providers[key].append(mod)
    return {shown[k]: v for k, v in sorted(providers.items()) if len(v) > 1}


# ---------------------------------------------------------------- deploy / undeploy

def deploy(game_dir, data_dir, mods_dir, enabled_mods, manifest_path, backup_dir, log=print,
           overwrite_dir=None):
    """Deploy enabled mods (in order). Undeploys any previous deployment first."""
    recover(manifest_path)
    if os.path.exists(manifest_path):
        undeploy(manifest_path, log=lambda *a: None, overwrite_dir=overwrite_dir)

    manifest = {"created": time.ctime(), "game_dir": game_dir, "files": [], "backups": [],
                "data_dir_name": os.path.basename(data_dir), "baseline": sorted(walk_rel(game_dir))}
    data_res, root_res = CaseResolver(data_dir), CaseResolver(game_dir)
    ours = {}            # target -> index in manifest["files"]
    stats = {"link": 0, "copy": 0, "replaced": 0, "overrode_game": 0}
    _save(manifest_path, manifest)                    # the baseline, before anything moves
    jfh = open(_journal(manifest_path), "w")

    def note(kind, entry):
        jfh.write(json.dumps({kind: entry}) + "\n")
        jfh.flush()

    try:
        for mod in enabled_mods:
            mdir = os.path.join(mods_dir, mod)
            if not os.path.isdir(mdir):
                log(f"  ! missing staged mod: {mod}")
                continue
            for rel, is_root in mod_files(mdir):
                src = os.path.join(mdir, ROOT_DIR, rel) if is_root else os.path.join(mdir, rel)
                dst = (root_res if is_root else data_res).resolve(rel)
                if dst in ours:                       # an earlier mod placed it: later mod wins
                    os.remove(dst)
                    stats["replaced"] += 1
                    entry = manifest["files"][ours[dst]]
                elif os.path.lexists(dst):            # a game file: back it up first
                    bak = os.path.join(backup_dir, os.path.relpath(dst, game_dir))
                    os.makedirs(os.path.dirname(bak), exist_ok=True)
                    if os.path.lexists(bak):
                        # The original is already backed up (it wasn't put back because something stood in
                        # its place). Never overwrite it: set the newcomer aside, the original stays the backup.
                        aside = os.path.join(os.path.dirname(backup_dir), "displaced",
                                             os.path.relpath(dst, game_dir) + f".{int(time.time())}")
                        os.makedirs(os.path.dirname(aside), exist_ok=True)
                        os.rename(dst, aside)
                        log(f"  ! {os.path.relpath(dst, game_dir)} was in the way; moved to {aside}")
                    else:
                        os.rename(dst, bak)
                    manifest["backups"].append({"target": dst, "backup": bak})
                    note("backup", manifest["backups"][-1])
                    stats["overrode_game"] += 1
                    entry = None
                else:
                    entry = None
                how = place(src, dst)
                stats[how] += 1
                st = os.lstat(dst)
                rec = {"target": dst, "source": src, "mod": mod, "how": how, "ino": st.st_ino, "dev": st.st_dev}
                if how == "copy":                 # what the copy looked like, to tell later whether it was edited
                    rec.update(size=st.st_size, mtime=st.st_mtime_ns)
                if entry is not None:
                    entry.update(rec)
                else:
                    ours[dst] = len(manifest["files"])
                    manifest["files"].append(rec)
                note("file", rec)
    finally:                                  # finished or an error: the manifest holds it all
        jfh.close()
        _save(manifest_path, manifest)
        os.remove(_journal(manifest_path))
    log(f"Deployed {len(manifest['files'])} files from {len(enabled_mods)} mod(s): "
        f"{stats['link']} hard-linked, {stats['copy']} copied, "
        f"{stats['replaced']} conflicts won by a later mod, {stats['overrode_game']} game files backed up.")
    return manifest


def undeploy(manifest_path, log=print, overwrite_dir=None):
    """Remove everything a deployment added and restore backed-up game files.

    With overwrite_dir, stray files are caught into the Overwrite mod first.
    """
    recover(manifest_path)
    if not os.path.exists(manifest_path):
        log("Nothing is deployed.")
        return
    if overwrite_dir:
        catch(manifest_path, overwrite_dir, log)
    with open(manifest_path) as fh:
        m = json.load(fh)
    removed, kept = 0, []
    for rec in m["files"]:
        t = rec["target"]
        if not os.path.lexists(t):
            continue
        # The very file we placed, even if the mod's copy was since replaced or moved (a reinstall):
        # edits through a hard link land in the mod's copy too, so removing it loses nothing.
        if _untouched(rec):
            os.remove(t)
            removed += 1
        else:
            kept.append(t)               # changed since deploy: never delete the user's work
    # Each phase is saved, so an undeploy cut off half-way leaves a manifest that tells the truth.
    tidy = list(m["files"])
    m["files"] = [r for r in m["files"] if r["target"] in kept]
    _save(manifest_path, m)
    for b in reversed(m["backups"]):
        if os.path.lexists(b["backup"]) and not os.path.lexists(b["target"]):
            os.makedirs(os.path.dirname(b["target"]), exist_ok=True)
            os.rename(b["backup"], b["target"])
    # tidy folders the deployment created and left empty
    for rec in sorted(tidy, key=lambda r: -r["target"].count("/")):
        d = os.path.dirname(rec["target"])
        while d.startswith(m["game_dir"]) and d != m["game_dir"]:
            try:
                os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)
    os.remove(manifest_path)
    log(f"Undeployed: removed {removed} files, restored {len(m['backups'])} game files.")
    for t in kept[:10]:
        log(f"  ! left in place (changed since deploy): {t}")
