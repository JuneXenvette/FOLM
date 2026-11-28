"""journal - what changed in a profile, when, and why: one line per change, kept for good.

Every change FOLM makes to a profile (installing, adding, turning mods and plugins on or off, moving them,
notes, removing, deploying) is appended to <FOLM folder>/journal/<profile>.jsonl. A change made by hand
outside FOLM's own actions (an INI edit, a file moved out of a mod) can be written down with `folm journal
note` / record(..., "edit"). Later this is the data for recipes (a whole setup rebuilt on another PC) and
for bug reports ("what changed since it last worked"); see docs/recipes-and-patcher.md.

Each line is a JSON object: {"t": "2026-11-27T22:41:05", "do": "<kind>", ...fields}. Kinds: install, add,
remove, enable, disable, move, note, tags, plugin_on, plugin_off, plugin_move, deploy, edit, profile.
Appending never fails the change itself: if the journal can't be written, the change still happens.
"""

import json
import os
import re
import time


def path_for(folm_dir, profile):
    safe = re.sub(r"[^\w .()+-]", "_", profile or "default").strip() or "default"
    return os.path.join(folm_dir, "journal", safe + ".jsonl")


def record(m, kind, **fields):
    """Append one change for the manager's active profile. Returns the entry (or None if not written)."""
    entry = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "do": kind}
    entry.update({k: v for k, v in fields.items() if v is not None})
    try:
        p = path_for(m.dir, m.active)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry
    except (OSError, TypeError, ValueError):
        return None


def read(folm_dir, profile, last=None):
    """The profile's entries, oldest first (the last `last` only, if given). Broken lines are skipped."""
    p = path_for(folm_dir, profile)
    out = []
    try:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    out.append(e)
    except FileNotFoundError:
        return []
    return out[-last:] if last else out


def describe(e):
    """One line of plain words for an entry."""
    d, g = e.get("do"), e.get
    words = {
        "install": lambda: f"installed {g('mod')!r}" + (f" from {g('archive')}" if g("archive") else ""),
        "add": lambda: f"added the folder {g('mod')!r}",
        "remove": lambda: f"removed {g('mod')!r} from the profile",
        "enable": lambda: f"turned on {g('mod')!r}",
        "disable": lambda: f"turned off {g('mod')!r}",
        "move": lambda: f"moved {g('mod')!r} after {g('after')!r}",
        "note": lambda: (f"note on {g('mod')!r}: " if g("mod") else "note: ") + str(g("text")),
        "tags": lambda: f"tags on {g('mod')!r}: {', '.join(g('tags') or [])}",
        "plugin_on": lambda: f"turned on the plugin {g('plugin')}",
        "plugin_off": lambda: f"turned off the plugin {g('plugin')}",
        "plugin_move": lambda: f"moved the plugin {g('plugin')} ({g('where')})",
        "deploy": lambda: f"deployed {g('mods')} mod(s), {g('active')} active plugin(s)",
        "edit": lambda: (f"edited {g('file')}" + (f" in {g('mod')!r}" if g("mod") else "") +
                         (f": {g('key')} {g('old')} -> {g('value')}" if g("key") else "") +
                         (f" ({g('why')})" if g("why") else "")),
        "profile": lambda: f"profile {g('action')}: {g('name')}",
    }
    text = words.get(d, lambda: f"{d}: " + ", ".join(f"{k}={v}" for k, v in e.items() if k not in ("t", "do", "by_hand")))()
    if d not in ("note", "edit") and g("why"):
        text += f" ({g('why')})"
    return f"{e.get('t', '?').replace('T', ' ')}  {text}"
