"""Import a Mod Organizer 2 profile into a new FOLM profile.

Reads an MO2 instance (the folder with ModOrganizer.ini, mods/ and profiles/) and one of its profiles:
modlist.txt (which mods, in which order, on or off, separators), plugins.txt (which plugins are on) and
meta.ini (Nexus id and version, kept as a note). Each mod folder is brought into FOLM's mods folder with
hard links when both are on the same drive (no extra space, nothing moved), else copied. The MO2 folder is
only read, never changed, so MO2 keeps working as before.

Part of FOLM, GPL-3.0."""
import configparser
import os
import re
import shutil

SKIP_FILES = {"meta.ini"}          # MO2's own bookkeeping at a mod's top level; not a game file


class Mo2Error(Exception):
    pass


def _ini(path):
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            cp.read_string(fh.read())
    except (OSError, configparser.Error):
        pass
    return cp


def _unwine(value, instance):
    """A folder from ModOrganizer.ini as a Linux path. MO2 under Wine/Proton writes Windows paths:
    Z:\\home\\... is the Linux root; %BASE_DIR% is the instance's base folder; @ByteArray(...) wraps values."""
    if not value:
        return None
    v = value.strip()
    m = re.fullmatch(r"@ByteArray\((.*)\)", v)
    if m:
        v = m.group(1)
    v = v.replace("\\\\", "\\").replace("%BASE_DIR%", instance)
    if re.match(r"^[zZ]:[\\/]", v):
        v = "/" + v[3:]
    elif re.match(r"^[A-Za-z]:[\\/]", v):
        return None                                   # another Wine drive: can't tell where it is from here
    return os.path.normpath(v.replace("\\", "/"))


def instance_info(instance):
    """{'instance', 'game', 'mods_dir', 'overwrite_dir', 'profiles': [names]} for an MO2 instance folder."""
    instance = os.path.abspath(os.path.expanduser(instance))
    ini = os.path.join(instance, "ModOrganizer.ini")
    cp = _ini(ini)
    get = lambda sec, key: cp.get(sec, key, fallback=None) if cp.has_section(sec) else None
    base = _unwine(get("Settings", "base_directory"), instance) or instance
    mods = _unwine((get("Settings", "mod_directory") or "").replace("%BASE_DIR%", base), instance)
    over = _unwine((get("Settings", "overwrite_directory") or "").replace("%BASE_DIR%", base), instance)
    prof = _unwine((get("Settings", "profiles_directory") or "").replace("%BASE_DIR%", base), instance)
    mods = mods if mods and os.path.isdir(mods) else os.path.join(base, "mods")
    over = over if over and os.path.isdir(over) else os.path.join(base, "overwrite")
    prof = prof if prof and os.path.isdir(prof) else os.path.join(base, "profiles")
    if not os.path.isdir(mods) or not os.path.isdir(prof):
        raise Mo2Error(f"{instance} doesn't look like a Mod Organizer 2 folder: it needs a 'mods' and a "
                       "'profiles' folder (the folder with ModOrganizer.ini in it)")
    names = sorted(n for n in os.listdir(prof) if os.path.isfile(os.path.join(prof, n, "modlist.txt")))
    if not names:
        raise Mo2Error(f"no MO2 profiles in {prof} (none has a modlist.txt)")
    game = (get("General", "gameName") or "").replace("@ByteArray(", "").rstrip(")") or None
    return {"instance": instance, "game": game, "mods_dir": mods, "overwrite_dir": over,
            "profiles_dir": prof, "profiles": names}


def read_modlist(text):
    """[(name, on, separator)], lowest priority first, from MO2's modlist.txt: the winning mod on top,
    "+Name" on, "-Name" off, "-Name_separator" a separator, "*Name" a game or DLC file MO2 doesn't manage
    (left out: those are the game's own), "#" comments."""
    rows = []
    for line in text.splitlines():
        l = line.strip().lstrip("﻿")
        if not l or l[0] not in "+-":
            continue
        name = l[1:].strip()
        if name.endswith("_separator"):
            rows.append((name[:-len("_separator")], False, True))
        elif name:
            rows.append((name, l[0] == "+", False))
    return rows[::-1]


def _size(folder):
    n = b = 0
    for r, _, fs in os.walk(folder):
        for f in fs:
            if r == folder and f.lower() in SKIP_FILES:
                continue
            n += 1
            try:
                b += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return n, b


def _meta_note(folder):
    cp = _ini(os.path.join(folder, "meta.ini"))
    if not cp.has_section("General"):
        return ""
    g = lambda k: (cp.get("General", k, fallback="") or "").strip()
    bits = []
    if g("modid") not in ("", "0", "-1"):
        bits.append(f"Nexus mod {g('modid')}")
    if g("version"):
        bits.append(f"version {g('version').lstrip('d')}")
    inst = g("installationFile")
    if inst:
        bits.append(f"from {os.path.basename(inst.replace(chr(92), '/'))}")
    return ", ".join(bits)


def _read_list(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return [l.strip() for l in fh if l.strip() and not l.strip().startswith("#")]
    except OSError:
        return []


def _plugins(profile_dir):
    """(on, off) plugin names from an MO2 profile. Skyrim SE/Fallout 4 style: plugins.txt lists every plugin,
    '*Name.esp' on and a bare name off. New Vegas/Fallout 3 style (no '*' anywhere): plugins.txt lists only the
    active plugins, and loadorder.txt holds the full order, so what's only in loadorder.txt is off (audit,
    2026-12-13: every plugin was imported as off)."""
    lines = _read_list(os.path.join(profile_dir, "plugins.txt"))
    if any(l.startswith("*") for l in lines):
        on = [l[1:] for l in lines if l.startswith("*")]
        return on, [l for l in lines if not l.startswith("*")]
    on_lower = {l.lower() for l in lines}
    off = [l for l in _read_list(os.path.join(profile_dir, "loadorder.txt")) if l.lower() not in on_lower]
    return lines, off


def scan(instance, profile):
    """What an import of this MO2 profile would bring: for the prompt, before anything is copied."""
    info = instance_info(instance)
    if profile not in info["profiles"]:
        raise Mo2Error(f"no MO2 profile {profile!r} (there's {', '.join(info['profiles'])})")
    pdir = os.path.join(info["profiles_dir"], profile)
    with open(os.path.join(pdir, "modlist.txt"), encoding="utf-8-sig", errors="replace") as fh:
        rows = read_modlist(fh.read())                         # lowest priority first, MO2's top = winner
    mods, group = [], None
    for name, on, sep in rows[::-1]:                           # top-down, so a separator heads the mods below it
        if sep:
            group = name
            continue
        src = os.path.join(info["mods_dir"], name)
        exists = os.path.isdir(src)
        files, size = _size(src) if exists else (0, 0)
        mods.append({"name": name, "on": on, "group": group, "exists": exists, "files": files, "bytes": size})
    mods.reverse()                                             # FOLM's order: lowest priority first
    ov_files, ov_bytes = _size(info["overwrite_dir"]) if os.path.isdir(info["overwrite_dir"]) else (0, 0)
    on, off = _plugins(pdir)
    return {**info, "profile": profile, "mods": mods, "overwrite_files": ov_files, "overwrite_bytes": ov_bytes,
            "plugins_on": on, "plugins_off": off}


def _bring(src, dst, link=True):
    """src's files into dst: hard links when the drive allows, else copies. Returns 'linked'/'copied'."""
    how = "linked" if link else "copied"
    for r, _, fs in os.walk(src):
        rel = os.path.relpath(r, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in fs:
            if rel == "." and f.lower() in SKIP_FILES:
                continue
            a, b = os.path.join(r, f), os.path.join(dst, rel, f)
            if os.path.exists(b):
                continue
            if how == "linked":
                try:
                    os.link(a, b)
                    continue
                except OSError:
                    how = "copied"                      # another drive (or a file system without hard links)
            shutil.copy2(a, b)
    return how


def run(m, instance, profile, new_name=None, only_enabled=False, include_overwrite=True,
        keep_plugin_state=True, link=True, log=print):
    """Make a new FOLM profile from an MO2 profile. Returns a summary dict. The MO2 folder isn't changed."""
    m.need()
    s = scan(instance, profile)
    new_name = (new_name or f"{profile} (from MO2)").strip()
    m.create_profile(new_name)                                   # checks the name before anything is copied
    lib = m.mods_dir
    os.makedirs(lib, exist_ok=True)
    entries, reused, missing, linked, copied = [], [], [], 0, 0
    try:
        todo = [x for x in s["mods"] if x["on"] or not only_enabled]
        for i, x in enumerate(todo, 1):
            if not x["exists"]:
                missing.append(x["name"])
                continue
            dst = os.path.join(lib, x["name"])
            if os.path.isdir(dst):
                reused.append(x["name"])                         # already in FOLM's library (an earlier import)
            else:
                log(f"[{i}/{len(todo)}] {x['name']}")
                how = _bring(os.path.join(s["mods_dir"], x["name"]), dst, link)
                linked += how == "linked"
                copied += how == "copied"
            note = "From MO2" + (f" profile {profile!r}" if profile else "")
            meta = _meta_note(os.path.join(s["mods_dir"], x["name"]))
            entries.append({"name": x["name"], "enabled": x["on"], "type": "folder",
                            "notes": note + (f": {meta}" if meta else ""),
                            "tags": [f"MO2: {x['group']}"] if x["group"] else []})
        if include_overwrite and s["overwrite_files"]:
            name = f"MO2 Overwrite ({profile})"
            dst = os.path.join(lib, name)
            if not os.path.isdir(dst):
                how = _bring(s["overwrite_dir"], dst, link)
                linked += how == "linked"
                copied += how == "copied"
            entries.append({"name": name, "enabled": True, "type": "folder", "tags": [],
                            "notes": "MO2's Overwrite folder: files tools and the game wrote while running "
                                     "through MO2 (generated LOD, patches, configs). Last, so it wins, as in MO2."})
        p = m.data["profiles"][new_name]
        p["mods"] = entries
        if keep_plugin_state:
            on = {n.lower() for n in s["plugins_on"]}
            p["disabled_plugins"] = sorted({n for n in s["plugins_off"] if n.lower() not in on})
        m.save()
    except BaseException:
        if not entries:                                         # nothing usable: don't leave an empty profile
            m.data["profiles"].pop(new_name, None)
            m.save()
        raise
    return {"profile": new_name, "mods": len(entries), "on": sum(e["enabled"] for e in entries),
            "linked": linked, "copied": copied, "reused": reused, "missing": missing,
            "plugins_off": len(m.data["profiles"][new_name].get("disabled_plugins", []))}
