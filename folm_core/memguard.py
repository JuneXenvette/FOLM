"""memguard - close a runaway game before it freezes the whole PC.

A 64-bit game (NVForever) that gets stuck taking memory fills the RAM, then the swap, and the desktop stops
answering until the PC is switched off (seen 2026-12-10 on a 7.6 GB PC). The original game can't do that: it's
a 32-bit program and stops at about 4 GB.

While the game runs, FOLM checks every second:
- how much the game takes: the resident and swapped-out memory of every process FOLM started for it (the
  session it was started in, and everything started from there: NVForever's launcher and the game itself);
- how much RAM the PC has left (MemAvailable).

The game is closed (SIGKILL: it can't answer anything else by then) when it takes more than the PC's RAM less
DESKTOP_ROOM, or when the PC has under LOW_AVAILABLE of its RAM left for SUSTAIN checks in a row while the game
takes at least MIN_GAME. Either way the player loses what they did since their last save, not their desktop.
FOLM says why in a desktop notification and in GUARD_LOG in NVForever's folder.

The guard runs inside FOLM: closing FOLM while playing stops it.
"""
import os
import signal
import threading
import time

DESKTOP_ROOM = 1536 * 1024 * 1024     # what the desktop keeps for itself, out of the PC's RAM
LOW_AVAILABLE = 0.03                  # the PC is nearly out of RAM below this share left
SUSTAIN = 3                           # checks in a row (seconds) before the low-RAM rule closes the game
MIN_GAME = 1024 * 1024 * 1024         # the low-RAM rule only blames a game that takes at least this
INTERVAL = 1.0
GUARD_LOG = "folm-memory-guard.log"


def meminfo(path="/proc/meminfo"):
    """{name: bytes} from /proc/meminfo (the host's figures, also inside the Flatpak)."""
    out = {}
    try:
        with open(path) as fh:
            for line in fh:
                name, _, rest = line.partition(":")
                parts = rest.split()
                if parts:
                    out[name] = int(parts[0]) * (1024 if parts[1:] == ["kB"] else 1)
    except (OSError, ValueError):
        pass
    return out


def _stat(pid, proc="/proc"):
    """(parent pid, session id) of a process, or None."""
    try:
        with open(os.path.join(proc, str(pid), "stat")) as fh:
            s = fh.read()
        f = s[s.rindex(")") + 2:].split()             # state, ppid, pgrp, session, ...
        return int(f[1]), int(f[3])
    except (OSError, ValueError, IndexError):
        return None


def _memory(pid, proc="/proc"):
    """Resident plus swapped-out bytes of one process (0 if it's gone)."""
    total = 0
    try:
        with open(os.path.join(proc, str(pid), "status")) as fh:
            for line in fh:
                if line.startswith(("VmRSS:", "VmSwap:")):
                    total += int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return 0
    return total


def session_memory(root, proc="/proc"):
    """[(pid, bytes)], biggest first, for `root` (a session leader) and every process in its session or below it
    (a launcher may start the game in a session of its own)."""
    stats = {}
    try:
        names = os.listdir(proc)
    except OSError:
        return []
    for n in names:
        if n.isdigit():
            st = _stat(n, proc)
            if st:
                stats[int(n)] = st
    mine = {pid for pid, (_, sid) in stats.items() if sid == root} | ({root} & stats.keys())
    grew = True
    while grew:                                        # children of what's already in, until nothing new
        new = {pid for pid, (ppid, _) in stats.items() if ppid in mine} - mine
        mine |= new
        grew = bool(new)
    return sorted(((pid, _memory(pid, proc)) for pid in mine), key=lambda p: -p[1])


def verdict(game, info, low_checks):
    """Why to close the game now, or None. `game`: the session's bytes; `info`: meminfo(); `low_checks`: how
    many checks in a row before this one the PC was nearly out of RAM. Returns (reason or None, low_checks)."""
    total, avail = info.get("MemTotal", 0), info.get("MemAvailable")
    if not total or avail is None:
        return None, 0
    cap = total - DESKTOP_ROOM
    if cap > MIN_GAME and game > cap:
        return (f"the game took {game / 2**30:.1f} GB, more than this PC's {total / 2**30:.1f} GB of RAM can give it "
                f"and keep the desktop running"), 0
    low = avail < total * LOW_AVAILABLE and game >= MIN_GAME
    low_checks = low_checks + 1 if low else 0
    if low_checks >= SUSTAIN:
        return (f"the PC had only {avail / 2**20:.0f} MB of RAM left for {low_checks} seconds while the game took "
                f"{game / 2**30:.1f} GB"), low_checks
    return None, low_checks


class Guard:
    """Watches the session of `proc` (a Popen started with start_new_session=True) until it ends."""

    def __init__(self, proc, log_dir=None, notify=None, interval=INTERVAL, proc_root="/proc", kill=os.kill):
        self.proc, self.log_dir, self.interval, self.proc_root, self.kill = proc, log_dir, interval, proc_root, kill
        self.notify = notify
        self.sid = proc.pid                    # a new session's id is its leader's pid
        self.closed = None                     # the reason, once the guard closed the game
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="folm-memguard").start()
        return self

    def stop(self):
        self._stop.set()

    def check(self, low_checks=0):
        """One check. Returns the new low_checks, or None when the session has ended or the game was closed."""
        procs = session_memory(self.sid, self.proc_root)
        if not procs:
            return None
        # the biggest process, not the sum: on a save load NVForever hands over to a new run of itself, and for a
        # moment both runs are up and share their game files, so a sum counts the game twice. Real RAM trouble
        # with two runs still shows up in the PC's own free RAM, which the low-RAM rule watches.
        why, low_checks = verdict(procs[0][1], meminfo(os.path.join(self.proc_root, "meminfo")), low_checks)
        if why:
            self._close(procs, why)
            return None
        return low_checks

    def _close(self, procs, why):
        for pid, _ in procs:                   # the biggest first: that's the game
            try:
                self.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        self.closed = why
        text = f"FOLM closed the game: {why}. Your last save is safe."
        if self.log_dir:
            try:
                with open(os.path.join(self.log_dir, GUARD_LOG), "a", encoding="utf-8") as fh:
                    fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
            except OSError:
                pass
        if self.notify:
            try:
                self.notify("FOLM: game closed to save the PC", text, critical=True)
            except Exception:                  # a notification must never stop the guard's work
                pass

    def _run(self):
        low = 0
        while not self._stop.wait(self.interval):
            low = self.check(low)
            if low is None:
                return
