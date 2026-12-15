#!/usr/bin/env python3
"""folm - The FOLM Project command-line mod manager (v1.4.1).

Setup
  folm.py init                        find the game and its Proton prefix
Mods (in the active profile)
  folm.py install ARCHIVE [--name] [--auto]   stage a mod (FOMOD installers ask, or --auto for defaults)
  folm.py add NAME                    register a mod already in the mods folder (e.g. TTW output)
  folm.py list                        show mods in order (later mods win file conflicts)
  folm.py enable|disable NAME
  folm.py move NAME --after OTHER     (or --before OTHER)
  folm.py note NAME "text"            attach a note to a mod
  folm.py tag NAME TAG [TAG...]       tag a mod (e.g. fixes, weapons, ours)
  folm.py sort [--preview]            arrange mods by category (never changes who wins a conflict)
  folm.py category NAME "Category"    put a mod in a section ("auto" = let FOLM decide)
Profiles (separate setups sharing one mod library)
  folm.py profile list|create NAME [--copy-from P]|switch NAME|delete NAME
Game
  folm.py deploy                      put enabled mods into the game and set the load order
  folm.py undeploy                    take everything back out, exactly as it was
  folm.py order                       show the plugin load order (sorted with LOOT's rules)
  folm.py loot [--update]             LOOT's warnings for your setup (--update: refresh the masterlist)
  folm.py conflicts [NAME]            which mods overwrite which files, and who wins
  folm.py catch                       move files the game/tools created into the Overwrite mod
  folm.py overwrite [--set-aside-old] which Overwrite files replace a mod's own (older copies: set aside)
  folm.py health                      are mods really working? (deployed files, plugins, what loaded)
  folm.py settings                    show FOLM's settings
  folm.py set archive-invalidation on|off   loose mod files override the game's archives (default on)
  folm.py play [--no-watch]           launch through Steam; FOLM watches and writes a crash report
  folm.py crash-report                rebuild the report for the last play session (e.g. after a freeze)
Mod lists (.folmlist: which downloads to install, in what order)
  folm.py modlist check LIST [--from DIR]    which of the list's downloads are in DIR (default ~/Downloads)
  folm.py modlist install LIST [--from DIR]  install the ones that are there, in the list's order
  folm.py modlist save LIST [--name N]       save this profile as a list (names, links, settings; no files)
Making mods
  folm.py geck [--edit MOD]           open GECK with your mods; collect what you save when it closes
  folm.py keep NAME                   turn what you saved (Overwrite) into a new mod called NAME
Fallout 3 -> New Vegas converter
  folm.py convert-check PLUGIN        report everything converting this FO3 plugin needs

Edition: --edition courier (default, New Vegas/TTW), wanderer (Fallout 3) or nvforever (New Vegas in the
open-source NVForever engine: its own mods and profiles).
FOLM_HOME (default ~/Games/FOLM) holds profiles, staged mods and backups.
The app (folm_gui.py) uses the same engine: folm_core/manager.py.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from folm_core.manager import Manager, FolmError                      # noqa: E402


def cmd_init(a, m):
    r = m.init(a.game_dir, a.prefix)
    print(f"{m.edition} ready (profile {m.active!r})\n  game:   {r['game_dir']}\n"
          f"  prefix: {r['prefix']}\n  mods:   {m.mods_dir}")
    if not r["prefix_exists"]:
        print("  ! The game's Wine prefix isn't there yet: start the game once (Steam), or give its prefix with --prefix"
              " (Lutris, Bottles, Wine).")


def terminal_chooser(step, group):
    """Ask in the terminal. Enter = the installer's defaults."""
    from folm_core import fomod
    default = fomod.default_choice(group)
    print(f"\n[{step}] {group['name']}  ({group['type']})")
    for i, p in enumerate(group["plugins"], 1):
        mark = "*" if i - 1 in default else " "
        print(f"  {mark}{i}. {p['name']}  [{p['type']}]")
        if p["description"]:
            print("       " + p["description"].splitlines()[0][:110])
    while True:
        try:
            raw = input(f"  choose (e.g. 1 or 1,3; Enter = {','.join(str(d + 1) for d in default) or 'none'}): ")
        except EOFError:                             # no keyboard (a script, a pipe): say so instead of a traceback
            print()
            raise FolmError(f"{group['name']}: no answer given (nothing to type into). Run it in a terminal, "
                            "or add --auto to take the installer's default choices.")
        raw = raw.strip()
        if not raw:
            return default
        try:
            picked = [int(x) - 1 for x in raw.replace(" ", ",").split(",") if x]
            fomod.validate(group, picked)
            return picked
        except (ValueError, fomod.FomodError) as e:
            print(f"  ! {e}")


def cmd_install(a, m):
    chooser = None if a.auto else terminal_chooser
    name, r = m.install(a.archive, a.name, chooser=chooser, log=print)
    print(f"{os.path.basename(a.archive)}: {r['type']}")
    for w in r.get("warnings", []):
        print(f"  ! {w}")
    entry = next((x for x in m.mods() if x["name"] == name), None)
    state = "enabled" if entry is None or entry.get("enabled") else "disabled"
    print(f"  staged as {name!r} ({state} in profile {m.active!r}). Run 'folm.py deploy'.")


def cmd_nexus_login(a, m):
    import webbrowser
    from folm_core import nexus_oauth as oauth
    from folm_core.manager import home
    try:
        server = oauth.listener()
        start = oauth.begin(server.server_address[1])
    except oauth.OAuthError as e:
        server.server_close()
        raise FolmError(str(e))
    print("Opening Nexus's sign-in page in your browser. If it doesn't open, visit:\n  " + start["url"])
    webbrowser.open(start["url"])
    try:
        oauth.save(home(), oauth.exchange(oauth.catch_redirect(server, start["state"]), start))
    except oauth.OAuthError as e:
        raise FolmError(str(e))
    print("Signed in to Nexus. The sign-in is stored only on this PC ('folm.py nexus-logout' removes it).")


def cmd_nexus_logout(a, m):
    from folm_core import nexus_oauth
    from folm_core.manager import home
    nexus_oauth.sign_out(home())
    print("Signed out of Nexus: FOLM's sign-in was removed from this PC.")


def cmd_nxm(a, m):
    from folm_core import nexus
    try:
        link = nexus.parse(a.url)
    except nexus.NexusError as e:
        raise FolmError(str(e))
    if link["edition"] != m.edition:
        m = Manager(link["edition"])
    path, name, source = m.nexus_download(a.url, log=print)
    name, r = m.install(path, name, chooser=None if a.auto else terminal_chooser, log=print)
    m.set_source(name, source)
    print(f"Installed {name!r} ({r['type']}) in profile {m.active!r}. Run 'folm.py deploy'.")


def cmd_add(a, m):
    m.add_folder(a.name)
    print(f"Added {a.name!r} to profile {m.active!r} (enabled).")


def cmd_list(a, m):
    m.need()
    print(f"{m.data['game']} | profile {m.active!r} | {'deployed' if m.deployed else 'not deployed'}")
    pending = m.pending_changes()
    if pending and m.deployed:
        print("  Not in the game yet (run 'folm.py deploy', or just 'folm.py play'):")
        for p in pending:
            print(f"    • {p}")
    for i, mod in enumerate(m.mods(), 1):
        tags = f"  #{' #'.join(mod.get('tags', []))}" if mod.get("tags") else ""
        print(f"  {i:2}. [{'x' if mod['enabled'] else ' '}] {mod['name']}  ({mod.get('type', '?')}){tags}")
        if mod.get("notes"):
            print(f"        note: {mod['notes']}")
    if m.overwrite_count():
        print(f"   *. [x] {m.overwrite_name}  ({m.overwrite_count()} caught file(s), always last)")
    if not m.mods():
        print("  (no mods yet)")


def cmd_toggle(a, m, on):
    if not on:
        need = m.saves_needing(m.mod_plugins(a.name))
        if need and not a.force:
            for save, used in need:
                print(f"  ! Save '{save}' uses {', '.join(used)}")
            raise FolmError(f"{a.name!r} is used by your recent saves; removing it mid-playthrough can break "
                            "quests and scripts. Use --force to disable it anyway.")
    m.set_enabled(a.name, on)
    print(f"{'Enabled' if on else 'Disabled'} {a.name!r}. Run 'folm.py deploy' to apply.")


def cmd_move(a, m):
    if a.before:
        m.move_before(a.name, a.before)
    else:
        m.move_after(a.name, a.after)
    cmd_list(a, m)


def cmd_note(a, m):
    m.set_note(a.name, a.text)
    print(f"Note saved for {a.name!r}.")


def cmd_journal(a, m):
    from folm_core import journal
    m.need()
    if a.action == "note":
        if not a.text:
            sys.exit("folm: journal note needs the text: what was done and why")
        journal.record(m, "note", mod=a.mod, text=a.text, by_hand=True)
        print("Written down.")
        return
    if a.action == "edit":
        if not a.file:
            sys.exit("folm: journal edit needs --file")
        journal.record(m, "edit", mod=a.mod, file=a.file, key=a.key, value=a.value, old=a.old, why=a.why or a.text)
        print("Written down.")
        return
    rows = journal.read(m.dir, m.active, a.last or None)
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    if not rows:
        print(f"Nothing in the journal for profile {m.active!r} yet.")
    for e in rows:
        print(journal.describe(e))


def cmd_tag(a, m):
    print(f"{a.name!r} tags: {', '.join(m.add_tags(a.name, a.tags))}")


def cmd_sort(a, m):
    old = [x["name"] for x in m.mods()]
    new = m.sorted_order() if a.preview else m.sort_mods()[1]
    sec = m.sections()
    last = None
    for i, n in enumerate(new, 1):
        cat = sec[n]
        if cat != last:
            print(f"  -- {cat} --")
            last = cat
        moved = "" if old.index(n) == i - 1 else f"   (was {old.index(n) + 1})"
        print(f"  {i:2}. {n}{moved}")
    print("\nPreview only; run 'folm.py sort' to apply." if a.preview else
          ("\nSorted. Run 'folm.py deploy' to apply." if new != old else "\nAlready sorted."))


def cmd_category(a, m):
    m.set_category(a.name, None if a.category.lower() == "auto" else a.category)
    print(f"{a.name!r} -> {m.category_of(m.mod(a.name))}")


def cmd_profile(a, m):
    m.need()
    if a.action == "list":
        for n in m.profiles():
            p = m.data["profiles"][n]
            on = sum(x["enabled"] for x in p["mods"])
            print(f"  {'*' if n == m.active else ' '} {n}  ({on}/{len(p['mods'])} mods enabled)")
        return
    if not a.name:
        raise FolmError("give a profile name")
    if a.action == "create":
        m.create_profile(a.name, a.copy_from)
        print(f"Created profile {a.name!r}" + (f" from {a.copy_from!r}." if a.copy_from else " (empty)."))
    elif a.action == "switch":
        r = m.switch_profile(a.name, log=print)
        print(f"Active profile: {a.name!r}")
        if r:
            print(f"Load order set: {len(r['active'])} active plugin(s) of {len(r['order'])}.")
    elif a.action == "rename":
        if not a.new_name:
            raise FolmError("give the new name: profile rename OLD NEW")
        m.rename_profile(a.name, a.new_name, log=print)
        print(f"Renamed profile {a.name!r} to {a.new_name!r}.")
    elif a.action == "delete":
        saves, kept = m.delete_profile(a.name)
        print(f"Deleted profile {a.name!r} (its mods stay in the shared library).")
        if saves:
            print(f"Its saves are still in {saves}")
        if kept:
            print(f"Files it caught are now the staged mod {kept!r}.")


def cmd_deploy(a, m):
    r = m.deploy(log=print)
    if not m.nvf:
        print(f"Load order set: {len(r['active'])} active plugin(s) of {len(r['order'])} (profile {m.active!r}), sorted with LOOT's rules.")
    errs = [x for x in r.get("loot", []) if x[0] in ("error", "warn")]
    if errs:
        print("LOOT says:")
        print_loot(errs)
    if r["problems"]:
        print("  Fix the problems above before playing.")
    for save, miss in r.get("save_warnings", []):
        print(f"  ! Save '{save}' needs {', '.join(miss)}, which isn't active now.")


def cmd_undeploy(a, m):
    m.undeploy(log=print)


def cmd_catch(a, m):
    n = m.catch(log=print)
    print(f"Caught {n} file(s)." if n else "Game folder is clean: nothing to catch.")


def cmd_overwrite(a, m):
    if a.set_aside_old:
        m.set_aside_overwrite(log=print)
        return 0
    rows = m.overwrite_shadows()
    label = {"older": "older than the mod's (beats its newer file)", "newer": "changed after the mod's (your/a tool's edit)",
             "same": "identical (set aside at the next Deploy)"}
    for kind in ("older", "newer", "same"):
        hits = [x for x in rows if x["kind"] == kind]
        if hits:
            print(f"{len(hits)} {label[kind]}:")
            for x in hits[:15]:
                print(f"  {x['path']}  (beats {x['mod']})")
            if len(hits) > 15:
                print(f"  … and {len(hits) - 15} more")
    if not rows:
        print(f"Nothing in {m.overwrite_name} replaces a mod's own file.")
    elif any(x["kind"] == "older" for x in rows):
        print("Older copies are usually left over from an earlier version: folm.py overwrite --set-aside-old")
    return 0


def print_loot(msgs):
    icon = {"error": "✖ ERROR", "warn": "⚠ WARN ", "handled": "✔ done ", "say": "ℹ note "}
    for sev in ("error", "warn", "handled", "say"):
        for s, plugin, text in msgs:
            if s == sev:
                print(f"  {icon[s]}  {plugin + ': ' if plugin else ''}{text}")


def cmd_order(a, m):
    rows, problems = m.plugin_order()
    for n, on, idx, _ in rows:
        print(f"  {f'{idx:02X}' if on else '--'}  {n}")
    for p in problems:
        print(f"  ! {p}")
    if m.last_loot_messages:
        print("\nLOOT says:")
        print_loot(m.last_loot_messages)


def cmd_loot(a, m):
    m.need()
    m.loot_masterlist(log=print, force=a.update)
    lc = m.loot_check()
    msgs = lc[2] if lc else []
    print(f"LOOT checked {len(m.game_view()[1])} plugins: "
          f"{sum(1 for x in msgs if x[0] == 'error')} error(s), {sum(1 for x in msgs if x[0] == 'warn')} warning(s), "
          f"{sum(1 for x in msgs if x[0] == 'say')} note(s)"
          + (f", {sum(1 for x in msgs if x[0] == 'handled')} marked as handled." if any(x[0] == 'handled' for x in msgs) else "."))
    print_loot(msgs)
    print("\nLoad-order data: LOOT masterlist (public domain, https://loot.github.io)")


def cmd_handled(a, m):
    m.need()
    if a.action == "list":
        if not m.handled():
            print(f"Nothing marked as handled in profile {m.active!r}.")
        enabled = set(m.enabled())
        for h in m.handled():
            state = "" if not h.get("by") or h["by"] in enabled else "  (that mod is off: warning is back)"
            print(f"  {h.get('plugin') or '(general)'}: {h['text']}\n      by: {h.get('by') or 'checked by you'}"
                  f"{' · ' + h['note'] if h.get('note') else ''}{state}")
        return
    if not a.plugin or not a.text:
        raise FolmError("give the plugin and (part of) the LOOT message, e.g. "
                        "handled add \"EVE FNV - ALL DLC.esp\" incompatible --by \"EVE TTW Patch\"")
    lc = m.loot_check()
    found = [(p, t.split("  [")[0]) for sev, p, t in (lc[2] if lc else [])
             if (p or "").lower() == a.plugin.lower() and a.text.lower() in t.lower()]
    if a.action == "remove":
        found = found or [(a.plugin, h["text"]) for h in m.handled()
                          if (h.get("plugin") or "").lower() == a.plugin.lower() and a.text.lower() in h["text"].lower()]
        for p, t in found:
            m.unmark_handled(p, t)
            print(f"Showing as a problem again: {p}: {t}")
        return
    if not found:
        raise FolmError("no current LOOT message matches that (see 'folm.py loot')")
    for p, t in found:
        m.mark_handled(p, t, a.by, a.note or "")
        print(f"Marked as handled: {p}: {t}" + (f" (by {a.by})" if a.by else ""))


def cmd_conflicts(a, m):
    c = m.conflicts(a.name)
    if not c:
        print("No file conflicts." + (f" ({a.name} doesn't overlap with anything)" if a.name else ""))
        return
    by_pair = {}
    for path, provs in c.items():
        by_pair.setdefault((tuple(provs[:-1]), provs[-1]), []).append(path)
    for (losers, winner), paths in sorted(by_pair.items(), key=lambda x: -len(x[1])):
        print(f"{winner}  wins over  {', '.join(losers)}  ({len(paths)} file(s))")
        for p in paths[:a.limit]:
            print(f"    {p}")
        if len(paths) > a.limit:
            print(f"    ... and {len(paths) - a.limit} more")
    print("\nLater mods win. Reorder with: folm.py move NAME --after OTHER (or --before OTHER)")


def cmd_geck(a, m):
    got = m.geck(edit_mod=a.edit, log=print)
    for f in got[:20]:
        print(f"    {f}")
    if got and not a.edit:
        print("\nKeep it as a mod with:  folm.py keep \"My Mod Name\"")


def cmd_keep(a, m):
    print(f"Made mod {m.keep_as_mod(a.name)!r} (in 'Our mods'). It's enabled and deployed.")


def print_preflight(items):
    for sev, msg in items:
        print(f"  {'✖' if sev == 'error' else '!'} {msg}")


def cmd_doctor(a, m):
    from folm_core import setupcheck
    from folm_core.manager import steam_libraries
    lines = setupcheck.report()
    print("\n".join(setupcheck.environment()))
    if setupcheck.wayland():
        lines.append("ℹ Wayland session: the game runs fine, but window fixes (borderless) need X11 or XWayland.")
    if setupcheck.in_flatpak():
        from folm_core import wintool
        if not wintool.has_32bit():
            lines.append("✖ Windows installers and most modding tools (xEdit, GECK, the TTW installer) are 32-bit and "
                         "need Flatpak's 32-bit extension: flatpak install flathub "
                         "org.freedesktop.Platform.Compat.i386//26.08 (64-bit tools like FNVEdit64 run without it).")
        lines.append("ℹ In the Flatpak, old FOMM script installers and the crash watch don't run (no Mono, and the "
                     "sandbox can't see the game's process). The AppImage does both.")
    # The game folder must be reachable; inside the Flatpak a Steam library it wasn't given looks missing.
    want = ([m.data["game_dir"]] if m.ready else []) + (steam_libraries() if setupcheck.in_flatpak() else [])
    bad = setupcheck.unreachable(want)
    if m.ready and not bad:
        try:
            linked = setupcheck.hardlinks_ok(m.mods_dir, m.data_dir)
        except OSError:
            linked = None
        if linked is False:
            lines.append("ℹ FOLM can't hard-link from " + m.mods_dir + " into the game, so deploy copies files "
                         "(works, but uses disk space twice). Keep FOLM's folder on the game's drive"
                         + (", and give the Flatpak one folder holding both (it has your home)"
                            if setupcheck.in_flatpak() else "") + ".")
    for path, fix in bad:
        lines.append(f"✖ FOLM can't open {path}" + (f": give it access with  {fix}" if fix else
                                                     " (check it exists and you own it)"))
    print("\n".join(lines) if lines else "All the system tools FOLM uses are installed.")
    return 1 if bad or any(i["required"] for i in setupcheck.missing()) else 0


def cmd_preflight(a, m):
    items = m.preflight()
    if not items:
        print("All checks passed. Ready to play.")
    print_preflight(items)


def cmd_health(a, m):
    from folm_core import health
    findings = health.check(m)
    icon = {"ok": "✔", "warn": "!", "error": "✖", "info": "i"}
    for area in health.AREAS:
        rows = [f for f in findings if f["area"] == area]
        if rows:
            print(area)
        for f in rows:
            print(f"  {icon[f['status']]} {f['text']}")
            if f["fix"] and f["status"] != "ok":
                print(f"      → {f['fix']}")
    print(health.summary(findings) + ".")
    return 1 if any(f["status"] == "error" for f in findings) else 0


def cmd_updates(a, m):
    from folm_core import updates
    updates.check(m, log=print)
    m.save()                                    # keeps the download sizes it learned (renamed archives)
    return 0


def cmd_requires(a, m):
    from folm_core import requires
    if a.not_needed or a.needed:
        if not a.mod:
            raise FolmError("name the mod: folm.py requires MOD --not-needed \"REQUIREMENT\"")
        left = m.set_requirement_needed(a.mod, a.not_needed or a.needed, needed=bool(a.needed))
        print(f"{a.mod!r}: " + (f"not needed here: {', '.join(left)}" if left else "every requirement is checked again"))
        return 0
    items = requires.check(m, online=not a.offline, only=a.mod)
    icon = {"error": "✖", "warn": "⚠", "info": "ℹ"}
    for r in items:
        print(f"  {icon[r['severity']]} {requires.describe(r)}")
    hidden = sorted((x["name"], n) for x in m.mods() if not a.mod or x["name"] == a.mod for n in x.get("not_needed", []))
    if hidden:
        print(f"  ({len(hidden)} requirement(s) you marked not needed aren't shown: "
              + "; ".join(f"{mod}: {n}" for mod, n in hidden[:5]) + ("…" if len(hidden) > 5 else "") + ")")
    if not items:
        print("Every mod has what it needs.")
    else:
        print("✖ = the plugin itself won't run   ⚠ = its Nexus page lists it as required   ℹ = only for some setups")
    return 1 if any(r["severity"] == "error" for r in items) else 0


def cmd_play(a, m):
    if m.nvf and not a.no_deploy:           # NVForever: deploy only writes its plugin list, so always
        cmd_deploy(a, m)
    pending = [] if m.nvf else m.pending_changes()
    if pending and not a.no_deploy:
        print("Putting your changes in the game first:")
        for p in pending:
            print(f"  • {p}")
        cmd_deploy(a, m)
    items = m.preflight()
    if items:
        print("Before you play:")
        print_preflight(items)
        if any(sev == "error" for sev, _ in items) and not a.force:
            raise FolmError("fix the problems marked ✖, or use --force to play anyway")
    if a.no_watch or m.nvf:
        r = m.launch()
        print(f"Started NVForever with {len(r['layers'])} mod folder(s)." if m.nvf else f"Launching Steam app {r}...")
        if m.nvf:
            from folm_core import nvforever
            for line in nvforever.info_lines(r["dlls"]):
                print("  " + line)
        return
    r = m.play_watched(log=print)
    for f in r["findings"]:
        print(f"  * {f}")


def cmd_nvforever(a, m):
    """Where NVForever is, and (in the NVForever edition) which mods have DLLs it won't run."""
    from folm_core import nvforever
    from folm_core.manager import Manager
    nv = m if m.nvf else Manager("nvforever")
    if a.set_path:
        print(f"NVForever launcher: {nv.set_nvforever_launcher(a.set_path)}")
    print(f"  Launcher:    {nv.nvforever_launcher() or 'not found (unpack a release, then --set-path <folder>)'}")
    print(f"  Its folder:  {nvforever.home()}  (plugins.txt, NVForever.ini, saves, logs)")
    print(f"  Game folder: {nvforever.game_path() or 'not set yet (FOLM sets it on the first play)'}")
    if not nv.ready:
        print("The NVForever edition isn't set up yet:  folm.py --edition nvforever init")
        return
    lines = nvforever.info_lines(nvforever.dll_report(nv.mods_dir, nv.enabled()))
    if lines:
        print("Mods with DLLs in the NVForever edition (NVForever runs without them):")
        print("\n".join("  " + x for x in lines))
    if a.check_scripts:
        print("Checking the scripts with NVForever's fnvtool (read-only, takes a minute on a big list)...")
        r = nv.nvf_script_check()
        print("\n".join("  " + x for x in nvforever.script_lines(r)))
    print("Play:  folm.py --edition nvforever play")


def cmd_import_mo2(a, m):
    from folm_core import mo2import
    try:
        if not a.profile:
            info = mo2import.instance_info(a.instance)
            print(f"MO2 profiles in {info['instance']}:")
            for n in info["profiles"]:
                print("  " + n)
            print("Import one:  folm.py import-mo2 FOLDER --profile NAME")
            return
        s = mo2import.scan(a.instance, a.profile)
        if a.dry_run:
            for x in s["mods"][::-1]:
                print(f"  {'+' if x['on'] else '-'} {x['name']}" + ("" if x["exists"] else "   (folder missing)"))
            print(f"{len(s['mods'])} mods, {sum(x['on'] for x in s['mods'])} on; Overwrite: {s['overwrite_files']} files")
            return
        r = mo2import.run(m, a.instance, a.profile, a.name, only_enabled=a.only_enabled,
                          include_overwrite=not a.no_overwrite, keep_plugin_state=not a.no_plugin_state,
                          link=not a.copy, log=print)
    except mo2import.Mo2Error as e:
        raise FolmError(str(e))
    print(f"Made profile {r['profile']!r}: {r['mods']} mods ({r['on']} on), {r['linked']} linked, {r['copied']} copied"
          + (f", {len(r['reused'])} already in FOLM's library" if r["reused"] else ""))
    if r["missing"]:
        print("Not brought over (no folder in MO2's mods folder): " + ", ".join(r["missing"]))
    print(f"Next:  folm.py profile switch {r['profile']!r}, then sort and deploy. MO2's folder wasn't changed.")


def cmd_folders(a, m):
    from folm_core import location
    from folm_core.manager import home, move_home, use_home
    if a.action == "show":
        gd = m.data.get("game_dir") if m.ready else None
        print(f"  Game folder ({m.edition}):  {gd or '(not set up yet)'}")
        print(f"  FOLM's folder:  {home()}" + ("  (moved; default ~/Games/FOLM)" if location.chosen() else ""))
        nvf = m.nvforever_launcher()
        print(f"  NVForever:  {os.path.dirname(nvf) if nvf else '(not found)'}")
        return
    if not a.path:
        raise FolmError(f"give a folder: folders {a.action} /some/folder")
    if a.action == "game":
        m.change_game_dir(a.path, log=print)
    elif a.action == "nvforever":
        print(f"NVForever: {m.set_nvforever_launcher(a.path)}")
    elif a.action == "move":
        new = location.target_for(a.path)
        if location.is_folm_folder(new) and os.path.realpath(new) != os.path.realpath(home()):
            use_home(new, log=print)
            print(f"{new} already holds a FOLM setup: using it from now on (nothing was moved). "
                  "Run `play` (or deploy) to put its mods in the game.")
            return
        r = move_home(new, log=print)
        print(f"FOLM's folder is now {r['new']}. Run `play` (or deploy) to put your mods back in the game.")
        if r["copied"]:
            print(f"The old copy is still at {r['old']}: delete it yourself once you've checked the new one.")


def cmd_settings(a, m):
    m.need()
    for key, (default, label) in m.SETTINGS.items():
        v = m.setting(key)
        shown = ("on" if v else "off") if isinstance(v, bool) else (str(v) if v else "off")
        print(f"  {key.replace('_', '-'):24} {shown:4} {label}")


def cmd_set(a, m):
    m.need()
    key = a.key.replace("-", "_")
    if key not in m.SETTINGS:
        raise FolmError(f"unknown setting; choose from: {', '.join(k.replace('_', '-') for k in m.SETTINGS)}")
    v = a.value.lower()
    if isinstance(m.SETTINGS[key][0], bool):
        if v not in ("on", "off"):
            raise FolmError("use on or off")
        m.set_setting(key, v == "on")
    else:
        m.set_setting(key, 0 if v == "off" else v)
    print(f"{a.key} is now {a.value.lower()}.")
    if m.deployed:
        m.deploy(log=print)


def cmd_plugins_txt(a, m):
    """Show the plugins.txt FOLM writes, or set it by hand (a Lutris or other Wine prefix FOLM doesn't find)."""
    m.need()
    if a.path:
        path = m.set_plugins_txt(a.path)
        print(f"plugins.txt is now {path}" + (" (found automatically)." if a.path == "auto" else "."))
        if m.deployed:
            m.deploy(log=print)
    else:
        path = m.plugins_txt
        how = "set by hand" if m.data.get("plugins_txt_override") else "found in the game's Wine prefix"
        print(f"plugins.txt: {path}  ({how}{'' if os.path.exists(path) else '; not there yet'})")
        print("  Set it with: folm.py plugins-txt <file or folder>    Back to automatic: folm.py plugins-txt auto")


def cmd_crash_report(a, m):
    path, crashed, findings = m.crash_report()
    print(f"{'Crash / abnormal exit' if crashed else 'No crash detected'} in the last session.")
    for f in findings:
        print(f"  * {f}")
    print(f"Report: {path}")


def cmd_convert_check(a, m):
    from folm_core import fo3convert
    rep = fo3convert.check(a.plugin)
    print(json.dumps(rep, indent=1) if a.json else fo3convert.format_report(rep))


def cmd_modlist(a, m):
    from folm_core import modlist
    m.need()
    try:
        if a.action == "save":
            path, lst, left_out = modlist.save(m, a.file, a.name)
            print(f"Saved {len(lst['mods'])} mod(s) from profile {m.active!r} to {path}")
            if left_out:
                print("  Not in the list (they didn't come from a downloaded file): " + ", ".join(left_out))
            return
        lst = modlist.load(a.file)
        folder = [os.path.expanduser(f) for f in (a.source or ["~/Downloads"])]
        if a.action == "check":
            rows = modlist.status(m, lst, folder)
            print(f"{lst['name']}: {len(rows)} mod(s), looking in {', '.join(folder)}")
            for i, r in enumerate(rows, 1):
                e = r["entry"]
                mark = {"installed": "✔ installed", "ready": "● ready", "missing": "✖ missing"}[r["state"]]
                extra = f"as {r['installed_as']!r}" if r["state"] == "installed" and r["installed_as"] != e["name"] \
                    else os.path.basename(r["file"]) if r["state"] == "ready" else (r["link"] or "")
                print(f"  {i:2}. {mark:12} {e['name']}  {extra}".rstrip())
            counts = {s: sum(r["state"] == s for r in rows) for s in ("installed", "ready", "missing")}
            print(f"{counts['ready']} ready to install, {counts['missing']} missing, {counts['installed']} already installed.")
            return 1 if counts["missing"] else 0
        chooser = None if a.auto else terminal_chooser
        done, skipped, missing, failed = modlist.install(m, lst, folder, log=print, chooser=chooser)
        print(f"Installed {len(done)}, already there {len(skipped)}, missing {len(missing)}, failed {len(failed)}.")
        for n in missing:
            print(f"  missing: {n}")
        if done:
            print("Run 'folm.py deploy' to put them in the game.")
        return 1 if failed else 0
    except modlist.ListError as e:
        raise FolmError(str(e))


def main(argv=None):
    from folm_core.version import VERSION
    p = argparse.ArgumentParser(prog="folm.py", description=f"The FOLM Project mod manager (v{VERSION})")
    p.add_argument("--edition", default="courier", choices=["courier", "wanderer", "nvforever"])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("--game-dir"); s.add_argument("--prefix")
    s = sub.add_parser("install"); s.add_argument("archive"); s.add_argument("--name")
    s.add_argument("--auto", action="store_true", help="FOMOD: take the installer's default choices without asking")
    s = sub.add_parser("add"); s.add_argument("name")
    sub.add_parser("list")
    s = sub.add_parser("enable"); s.add_argument("name")
    s = sub.add_parser("disable"); s.add_argument("name")
    s.add_argument("--force", action="store_true", help="disable even if recent saves use it")
    s = sub.add_parser("move"); s.add_argument("name")
    g = s.add_mutually_exclusive_group(required=True); g.add_argument("--after"); g.add_argument("--before")
    s = sub.add_parser("note"); s.add_argument("name"); s.add_argument("text")
    s = sub.add_parser("tag"); s.add_argument("name"); s.add_argument("tags", nargs="+")
    s = sub.add_parser("sort"); s.add_argument("--preview", action="store_true")
    s = sub.add_parser("category"); s.add_argument("name"); s.add_argument("category")
    s = sub.add_parser("profile"); s.add_argument("action", choices=["list", "create", "switch", "rename", "delete"])
    s.add_argument("name", nargs="?"); s.add_argument("new_name", nargs="?", help="rename: the new name")
    s.add_argument("--copy-from")
    for c in ("deploy", "undeploy", "order", "catch", "crash-report"):
        sub.add_parser(c)
    s = sub.add_parser("play"); s.add_argument("--no-watch", action="store_true")
    s.add_argument("--force", action="store_true", help="play even if the pre-Play checks find problems")
    s.add_argument("--no-deploy", action="store_true", help="don't deploy changes first")
    s = sub.add_parser("nvforever", help="where NVForever (the open-source New Vegas engine) is; the "
                                         "NVForever edition's DLL mods")
    s.add_argument("--set-path", metavar="FOLDER", help="where NVForever is unpacked (nvforever.sh)")
    s.add_argument("--check-scripts", action="store_true",
                   help="check the enabled mods' scripts with NVForever's own fnvtool: what won't compile there "
                        "and which functions it doesn't have yet")
    s = sub.add_parser("overwrite", help="which Overwrite files replace a mod's own file")
    s.add_argument("--set-aside-old", action="store_true",
                   help="move copies older than the mod's own into a backup folder (nothing is deleted)")
    sub.add_parser("preflight", help="run the pre-Play checks")
    sub.add_parser("doctor", help="check this PC has the system tools FOLM uses")
    sub.add_parser("health", help="are mods really working? (deployed files, plugins, what loaded last time)")
    sub.add_parser("nexus-login", help="sign in to Nexus Mods in your browser (for Mod Manager Download links)")
    sub.add_parser("nexus-logout", help="remove FOLM's Nexus sign-in from this PC")
    s = sub.add_parser("nxm", help="download + install a Nexus 'Mod Manager Download' link")
    s.add_argument("url"); s.add_argument("--auto", action="store_true", help="FOMOD: take the defaults")
    rq = sub.add_parser("requires", help="what mods need that isn't installed (plugin checks + Nexus requirement lists)")
    rq.add_argument("mod", nargs="?", help="only this mod")
    rq.add_argument("--offline", action="store_true", help="don't ask Nexus; use the saved lists")
    g = rq.add_mutually_exclusive_group()
    g.add_argument("--not-needed", metavar="REQUIREMENT", help="MOD doesn't need this here: stop naming it")
    g.add_argument("--needed", metavar="REQUIREMENT", help="check this requirement of MOD again")
    sub.add_parser("updates", help="check for a newer FOLM and newer files for your Nexus mods")
    s = sub.add_parser("import-mo2", help="make a FOLM profile from a Mod Organizer 2 profile (MO2's folder isn't changed)")
    s.add_argument("instance", help="MO2's folder (the one with ModOrganizer.ini, mods and profiles)")
    s.add_argument("--profile", help="MO2 profile to import; leave out to list them")
    s.add_argument("--name", help="name of the new FOLM profile (default: 'PROFILE (from MO2)')")
    s.add_argument("--only-enabled", action="store_true", help="leave out mods that are off in MO2")
    s.add_argument("--no-overwrite", action="store_true", help="leave out MO2's Overwrite folder")
    s.add_argument("--no-plugin-state", action="store_true", help="don't copy which plugins are off")
    s.add_argument("--copy", action="store_true", help="copy files instead of hard-linking them")
    s.add_argument("--dry-run", action="store_true", help="only show what would come over")
    s = sub.add_parser("folders", help="where the game, FOLM's own folder and NVForever are; change them")
    s.add_argument("action", nargs="?", default="show", choices=["show", "game", "move", "nvforever"],
                   help="show (default); game FOLDER: use the game in another folder (this --edition); "
                        "move FOLDER: move FOLM's folder there; nvforever FOLDER: where NVForever is unpacked")
    s.add_argument("path", nargs="?")
    sub.add_parser("settings")
    s = sub.add_parser("set"); s.add_argument("key"); s.add_argument("value")
    s = sub.add_parser("plugins-txt", help="show or set the plugins.txt FOLM writes (for Lutris/other Wine prefixes)")
    s.add_argument("path", nargs="?", help="the plugins.txt file or its folder; 'auto' to find it again")
    s = sub.add_parser("geck"); s.add_argument("--edit", metavar="MOD")
    s = sub.add_parser("keep"); s.add_argument("name")
    s = sub.add_parser("loot"); s.add_argument("--update", action="store_true")
    s = sub.add_parser("handled", help="LOOT messages you've dealt with (e.g. with a patch)")
    s.add_argument("action", choices=["list", "add", "remove"]); s.add_argument("plugin", nargs="?")
    s.add_argument("text", nargs="?", help="part of the LOOT message"); s.add_argument("--by", help="the mod that handles it")
    s.add_argument("--note")
    s = sub.add_parser("conflicts"); s.add_argument("name", nargs="?"); s.add_argument("--limit", type=int, default=5)
    s = sub.add_parser("convert-check"); s.add_argument("plugin"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("modlist", help="install a mod list from your downloads, or save this profile as one")
    s.add_argument("action", choices=["check", "install", "save"])
    s.add_argument("file", help="the .folmlist file")
    s.add_argument("--from", dest="source", action="append",
                   help="folder with the downloads, subfolders too (default ~/Downloads); give it again for more folders")
    s.add_argument("--name", help="save: the list's name")
    s.add_argument("--auto", action="store_true", help="FOMOD: take the installer's default choices without asking")
    s = sub.add_parser("journal", help="what changed in this profile, and write down a change made by hand")
    s.add_argument("action", nargs="?", default="show", choices=["show", "note", "edit"])
    s.add_argument("text", nargs="?", help="note: what was done and why")
    s.add_argument("--last", type=int, default=30, help="show: how many entries (0 = all)")
    s.add_argument("--json", action="store_true", help="show: the raw entries")
    s.add_argument("--mod", help="the mod it's about")
    s.add_argument("--file", help="edit: the file changed (relative to the mod or the game)")
    s.add_argument("--key", help="edit: the setting"); s.add_argument("--value", help="edit: its new value")
    s.add_argument("--old", help="edit: its old value"); s.add_argument("--why", help="edit: why")
    a = p.parse_args(argv)
    try:
        from folm_core import desktop
        from folm_core.manager import home
        desktop.retire_nexus_links(home())             # undo FOLM 1.0's Nexus sign-in (see desktop.py)
    except OSError:
        pass
    m = Manager(a.edition)
    cmds = {"init": cmd_init, "install": cmd_install, "add": cmd_add, "list": cmd_list,
            "enable": lambda a, m: cmd_toggle(a, m, True), "disable": lambda a, m: cmd_toggle(a, m, False),
            "move": cmd_move, "note": cmd_note, "tag": cmd_tag, "profile": cmd_profile,
            "sort": cmd_sort, "category": cmd_category,
            "deploy": cmd_deploy, "undeploy": cmd_undeploy, "order": cmd_order, "conflicts": cmd_conflicts,
            "catch": cmd_catch, "overwrite": cmd_overwrite, "play": cmd_play, "nvforever": cmd_nvforever, "preflight": cmd_preflight, "doctor": cmd_doctor, "health": cmd_health, "requires": cmd_requires, "nexus-login": cmd_nexus_login, "nexus-logout": cmd_nexus_logout, "nxm": cmd_nxm, "updates": cmd_updates, "loot": cmd_loot, "handled": cmd_handled, "folders": cmd_folders, "import-mo2": cmd_import_mo2, "settings": cmd_settings, "set": cmd_set, "plugins-txt": cmd_plugins_txt, "crash-report": cmd_crash_report, "geck": cmd_geck, "keep": cmd_keep, "convert-check": cmd_convert_check, "modlist": cmd_modlist, "journal": cmd_journal}
    try:
        sys.exit(cmds[a.cmd](a, m) or 0)
    except FolmError as e:
        sys.exit(f"folm: {e}")


if __name__ == "__main__":
    main()
