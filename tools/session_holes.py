#!/usr/bin/env python3
"""Find the holes in what a play session recorded: every stretch, event or log that slipped through.

Reads one FOLM session folder (~/Games/FOLM/<edition>/sessions/<time>) and the logs kept with it
(<session>/logs, or the game folder for the latest session), and lists:
  - sources:   which logs exist for this session, which are missing, stale or only quoted in the report;
  - watcher:   whether FOLM's watcher saw the game at all, and stretches where it stopped writing;
  - periodic:  gaps in the once-a-minute lines (Second Wind plugin, Second Wind NVHR), and the blind
               stretch between the last line and the end;
  - events:    loads that never finished, script errors counted but not logged, no quit line;
  - ending:    how the session ended, and whether the logs agree.

usage: tools/session_holes.py [SESSION_DIR ...]      (default: the latest session)
       tools/session_holes.py --all                   (every session, one summary line each)
"""
import datetime
import glob
import json
import os
import re
import sys

GAME_LOGS = ["nvse.log", "secondwind.log", "secondwind-heap.log", "hr.log", "falloutnv_error.log"]
CRASH_LOGS = ["CobbCrashLogger.log", "Crash Logs", "crashlogs"]
WATCH_INTERVAL = 5


def read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return ""


class Clock:
    """hh:mm:ss lines -> datetimes, starting on the session's day and stepping over midnight."""

    def __init__(self, start):
        self.day = datetime.datetime.fromtimestamp(start).replace(hour=0, minute=0, second=0, microsecond=0)
        self.start = datetime.datetime.fromtimestamp(start)

    def times(self, lines):
        out, last = [], None
        day = self.day
        for line in lines:
            m = re.match(r"(\d\d):(\d\d):(\d\d) ", line)
            if not m:
                continue
            t = day.replace(hour=int(m[1]), minute=int(m[2]), second=int(m[3]))
            if last and t < last - datetime.timedelta(hours=1):
                day += datetime.timedelta(days=1)
                t += datetime.timedelta(days=1)
            if not last and t < self.start - datetime.timedelta(hours=1):
                day += datetime.timedelta(days=1)          # a session that began just before midnight
                t += datetime.timedelta(days=1)
            out.append((t, line))
            last = t
        return out


def hhmm(t):
    return t.strftime("%H:%M:%S")


def gaps(timed, expect_s, factor, label):
    """Stretches where a periodic log went quiet for over factor x its interval."""
    out = []
    for (a, _), (b, _) in zip(timed, timed[1:]):
        d = (b - a).total_seconds()
        if d > expect_s * factor:
            out.append(f"{label}: nothing for {int(d)} s ({hhmm(a)} -> {hhmm(b)})")
    return out


def scan(session, game_dir=None, until=None):
    """until: when the next session began (a later launch's logs aren't this session's)."""
    snap = json.loads(read(os.path.join(session, "session.json")) or "{}")
    if not snap:
        return {"session": session, "holes": ["no session.json: nothing to go on"], "notes": []}
    clock = Clock(snap["started"])
    game_dir = game_dir or snap.get("game_dir", "")
    holes, notes = [], []
    kept = os.path.join(session, "logs")
    mem_path = os.path.join(session, "memory.log")
    end_guess = os.path.getmtime(mem_path) if os.path.exists(mem_path) else snap["started"]

    # ---- the watcher (memory.log) ----
    mem = clock.times(read(mem_path).splitlines())
    up = [(t, l) for t, l in mem if " game=up" in l]
    if not mem:
        holes.append("memory.log missing: no watcher record at all")
    elif not up:
        later = [f for f in ("nvse.log", "secondwind-heap.log", "secondwind.log")
                 if os.path.exists(os.path.join(game_dir, f))
                 and snap["started"] - 5 <= os.path.getmtime(os.path.join(game_dir, f))
                 <= min(until or 9e18, snap["started"] + 3 * 3600)]
        waited = (mem[-1][0] - mem[0][0]).total_seconds()
        if later and not os.path.isdir(kept):
            t = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(game_dir, later[0])))
            holes.append(f"the game ran (its {later[0]} was written at {hhmm(t)}) but FOLM's watcher never saw it: "
                         f"it waited {int(waited)} s and stopped at {hhmm(mem[-1][0])}"
                         + (" (gave up before the game started: launch took longer than its wait)"
                            if t > mem[-1][0] else " (the game was running: the process wasn't matched)"))
        else:
            notes.append(f"the game never started (watcher waited {int(waited)} s)")
    else:
        notes.append(f"game watched {hhmm(up[0][0])} -> {hhmm(up[-1][0])} "
                     f"({int((up[-1][0] - up[0][0]).total_seconds() / 60)} min)")
        holes += gaps(up, WATCH_INTERVAL, 3, "watcher (memory.log)")
        if mem[-1] is up[-1]:
            holes.append(f"memory.log ends with the game still up ({hhmm(up[-1][0])}): PC froze, was "
                         "restarted, or FOLM was closed mid-session")
        if not any(" used=" in l for _, l in up):
            holes.append("the memory gauge never reported (no used=/largest= on any line): no 4 GB figures")
        start_lag = (up[0][0] - mem[0][0]).total_seconds()
        if start_lag > 120:
            notes.append(f"the game took {int(start_lag)} s to appear after Play")
    stopped = re.findall(r"^# watcher stopped: (.*)$", read(mem_path), re.M)
    if stopped:
        notes.append("watcher: " + stopped[-1])
    game_end = up[-1][0] if up else None

    # ---- which logs exist for this session ----
    if os.path.isdir(kept):
        src, where = kept, "kept with the session"
    else:
        src, where = game_dir, "game folder"
        fresh = [f for f in GAME_LOGS if os.path.exists(os.path.join(game_dir, f))
                 and snap["started"] - 5 <= os.path.getmtime(os.path.join(game_dir, f)) <= end_guess + 300]
        if up and not fresh:
            holes.append("this session's game logs are gone (overwritten by a later launch); only the excerpts "
                         "in report.txt survive. Sessions from now on keep a copy in logs/")
            src = None
    logs = {}
    if src:
        for f in GAME_LOGS:
            p = os.path.join(src, f)
            if os.path.exists(p) and (src == kept or os.path.getmtime(p) >= snap["started"] - 5):
                logs[f] = read(p)
        notes.append(f"logs from the {where}: " + (", ".join(sorted(logs)) or "none"))
        if up:
            for f in ("nvse.log",):
                if f not in logs:
                    holes.append(f"{f} missing for a session where the game ran")
            crash = [c for c in CRASH_LOGS if os.path.exists(os.path.join(src, c))]
            if not crash:
                holes.append("no crash logger output kept: a crash would have no call trace")

    # ---- Second Wind NVHR: secondwind-heap.log ----
    heap = clock.times(logs.get("secondwind-heap.log", "").splitlines())
    hmin = [(t, l) for t, l in heap if " min=" in l]
    if hmin:
        holes += gaps(hmin, 60, 2.5, "heap log minute lines")
        if game_end and (game_end - hmin[-1][0]).total_seconds() > 90:
            holes.append(f"heap log: blind for the last {int((game_end - hmin[-1][0]).total_seconds())} s "
                         f"(last minute line {hhmm(hmin[-1][0])}, game gone at {hhmm(game_end)})")
        if not any(" game exited after " in l for _, l in heap):
            notes.append("heap log has no quit line (crash, or NVTF's fast exit skipped it)")

    # ---- Second Wind plugin: secondwind.log ----
    plug_text = logs.get("secondwind.log", "")
    plug = clock.times(plug_text.splitlines())
    if plug:
        m = re.search(r"log every (\d+) s", plug_text)
        every = int(m[1]) if m else 60
        pmin = [(t, l) for t, l in plug if " min=" in l]
        loading = False
        for t, l in plug:
            if " loading " in l:
                if loading:
                    holes.append(f"plugin: a load at {hhmm(t)} began before the last one finished")
                loading = True
            elif " loaded" in l:
                loading = False
        if loading:
            holes.append("plugin: the last load never finished (crashed or hung on a loading screen)")
        holes += gaps(pmin, every, 2.5, "plugin minute lines")
        if game_end and pmin and (game_end - pmin[-1][0]).total_seconds() > every * 1.5:
            holes.append(f"plugin: blind for the last {int((game_end - pmin[-1][0]).total_seconds())} s")
        for t, l in plug:
            if " no frames for " in l:
                holes.append(f"plugin: the game stopped sending frames at {hhmm(t)} (freeze, or minimized)")
        if "secondwind-last60.log" not in os.listdir(src):
            holes.append("plugin: no last-60-seconds file: the minute before the end is only in minute lines")
        n_err = re.findall(r"script_errors=(\d+)", plug_text)
        if n_err and int(n_err[-1]) > 30:
            holes.append(f"plugin: {n_err[-1]} script errors, only the first 30 logged")
        if not any(" game exited after " in l for _, l in plug):
            holes.append("plugin: no quit line: the game crashed, hung, or was killed")
        if pmin:
            fps = [float(x) for x in re.findall(r" fps=([\d.]+)", " ".join(l for _, l in pmin))]
            if fps and min(fps) == 0:
                holes.append("plugin: a minute with 0 frames (game frozen, or MainGameLoop not sent)")
    elif up:
        notes.append("no Second Wind plugin log (not installed in this session)")

    # ---- the ending ----
    report = read(os.path.join(session, "report.txt"))
    if up and not report:
        holes.append("no report.txt: the session ended without FOLM writing its report (FOLM closed first?)")
    return {"session": session, "holes": holes, "notes": notes}


def main():
    args = sys.argv[1:]
    home = os.path.expanduser("~/Games/FOLM")
    sessions = sorted(glob.glob(os.path.join(home, "*", "sessions", "*")))
    starts = []
    for s in sessions:
        snap = json.loads(read(os.path.join(s, "session.json")) or "{}")
        starts.append(snap.get("started", 0))
    nxt = {s: min([t for t in starts if t > a] or [None], key=lambda x: x or 9e18) for s, a in zip(sessions, starts)}
    if args == ["--all"]:
        for s in sorted(sessions, key=lambda x: os.path.basename(x)):
            r = scan(s, until=nxt[s])
            print(f"{os.path.basename(s)}  {len(r['holes'])} hole(s)  " + "; ".join(r["notes"][:1]))
            for h in r["holes"]:
                print(f"    - {h}")
        return
    for s in args or sorted(sessions, key=lambda x: os.path.basename(x))[-1:]:
        r = scan(s, until=nxt.get(s.rstrip("/")))
        print(f"Session {os.path.basename(s.rstrip('/'))}")
        for n in r["notes"]:
            print(f"  . {n}")
        print(f"  {len(r['holes'])} hole(s)" + (":" if r["holes"] else ""))
        for h in r["holes"]:
            print(f"  - {h}")


if __name__ == "__main__":
    main()
