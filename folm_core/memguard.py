"""memguard - close a runaway game before it freezes the whole PC.

A 64-bit game (NVForever) that gets stuck taking memory fills the RAM, then the swap, and the desktop stops
answering until the PC is switched off (seen 2026-12-10 on a 7.6 GB PC). The original game can't do that: it's
a 32-bit program and stops at about 4 GB.

While the game runs, FOLM checks every second:
- how much the game takes: the resident and swapped-out memory of every process FOLM started for it (the
  session it was started in, and everything started from there: NVForever's launcher and the game itself);
- how much room the PC has left: free RAM (MemAvailable) plus free swap.

The game is closed (SIGKILL: it can't answer anything else by then) only when that room is under LOW_AVAILABLE of
the PC's RAM for SUSTAIN checks in a row while the game takes at least MIN_GAME: RAM and swap are both nearly
full, which is what froze the PC. A big game alone is no reason: a 64-bit game's memory rises and falls, and with
swap to spare the desktop keeps running (an earlier size limit, RAM less 1.5 GB, closed healthy games on 8 GB PCs). Either way the player loses what they did since their last save, not their desktop.
FOLM says why in a desktop notification and in GUARD_LOG in NVForever's folder.

The guard runs inside FOLM: closing FOLM while playing stops it.
"""
import os
import signal
import threading
import time

LOW_AVAILABLE = 0.04                  # the PC is nearly out of room (free RAM + free swap) below this share of its RAM
SUSTAIN = 3                           # checks in a row (seconds) before the low-RAM rule closes the game
MIN_GAME = 1024 * 1024 * 1024         # the low-RAM rule only blames a game that takes at least this
INTERVAL = 1.0
GUARD_LOG = "folm-memory-guard.log"
WARN_AVAILABLE = 0.12                 # below this share of RAM left (free RAM + free swap): tell the player to save

# The in-game messages. NVForever runs JIP Script Runner files, so FOLM gives it one more mod folder, LAYER in
# NVForever's home, given last with --mod-layer. It holds a script that every 5 seconds of play looks for two files
# FOLM writes next to it, and shows a message in the corner of the screen (like "Autosaved") once per file:
# LOW_FILE while memory is running low, CLOSED_FILE in the run after the guard closed the game.
LAYER = "folm-ingame"
LOW_FILE = "FOLM/memory-low.txt"
CLOSED_FILE = "FOLM/memory-closed.txt"
SCRIPT_FILE = "NVSE/plugins/scripts/gr_folm_memory.txt"
LOW_MESSAGE = "FOLM: memory is running low. Save your game now."
CLOSED_MESSAGE = "FOLM closed the game last time: the PC ran out of RAM and swap."
SCRIPT = f"""; FOLM: memory messages in the corner of the screen. Written by FOLM, which also writes the files this checks.
SetGameMainLoopCallback (begin function {{}}
    if player.GetDead == 0
        if FileExists "FOLM\\memory-low.txt"
            if player.AuxVarGetFlt "*FOLMMemLow" == 0
                player.AuxVarSetFlt "*FOLMMemLow" 1
                MessageEx "{LOW_MESSAGE}"
            endif
        else
            player.AuxVarSetFlt "*FOLMMemLow" 0
        endif
        if FileExists "FOLM\\memory-closed.txt"
            if player.AuxVarGetFlt "*FOLMMemClosed" == 0
                player.AuxVarSetFlt "*FOLMMemClosed" 1
                MessageEx "{CLOSED_MESSAGE}"
            endif
        endif
    endif
end) 1 300 1
"""


def prepare_layer(folder):
    """Write the in-game script into `folder` (FOLM's own mod layer), clear a stale low-memory note, and return
    the folder. A closed-game note stays: this run shows it."""
    path = os.path.join(folder, SCRIPT_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(SCRIPT)
    _flag(folder, LOW_FILE, False)
    return folder


def _flag(folder, rel, on):
    if not folder:
        return
    path = os.path.join(folder, rel)
    try:
        if on:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
        elif os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def running_low(info):
    """True when free RAM plus free swap is under WARN_AVAILABLE of the PC's RAM."""
    total, avail = info.get("MemTotal", 0), info.get("MemAvailable")
    return bool(total) and avail is not None and avail + info.get("SwapFree", 0) < total * WARN_AVAILABLE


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
    room = avail + info.get("SwapFree", 0)
    low = room < total * LOW_AVAILABLE and game >= MIN_GAME
    low_checks = low_checks + 1 if low else 0
    if low_checks >= SUSTAIN:
        return (f"the PC had only {room / 2**20:.0f} MB of RAM and swap left for {low_checks} seconds while the game "
                f"took {game / 2**30:.1f} GB"), low_checks
    return None, low_checks


class Guard:
    """Watches the session of `proc` (a Popen started with start_new_session=True) until it ends."""

    def __init__(self, proc, log_dir=None, notify=None, interval=INTERVAL, proc_root="/proc", kill=os.kill,
                 layer=None):
        self.proc, self.log_dir, self.interval, self.proc_root, self.kill = proc, log_dir, interval, proc_root, kill
        self.layer = layer                     # FOLM's in-game layer (prepare_layer), or None: no in-game messages
        self._low_seen = 0                     # checks in a row with memory running low
        self._shown_closed = bool(layer) and os.path.exists(os.path.join(layer, CLOSED_FILE))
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
            self._ended()
            return None
        # the biggest process, not the sum: on a save load NVForever hands over to a new run of itself, and for a
        # moment both runs are up and share their game files, so a sum counts the game twice. Real trouble with
        # two runs still shows up in the PC's own free RAM and swap, which is what the verdict goes by.
        info = meminfo(os.path.join(self.proc_root, "meminfo"))
        why, low_checks = verdict(procs[0][1], info, low_checks)
        self._low_seen = self._low_seen + 1 if running_low(info) else 0
        if self.layer and self._low_seen in (0, SUSTAIN):    # tell the game: memory low (3 s in a row), or fine again
            _flag(self.layer, LOW_FILE, bool(self._low_seen))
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
        _flag(self.layer, LOW_FILE, False)
        _flag(self.layer, CLOSED_FILE, True)           # the next run says so in the game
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

    def _ended(self):
        """The game ended by itself: its low-memory note goes, and a closed-game note it has shown too."""
        _flag(self.layer, LOW_FILE, False)
        if self._shown_closed:
            _flag(self.layer, CLOSED_FILE, False)

    def _run(self):
        low = 0
        while not self._stop.wait(self.interval):
            low = self.check(low)
            if low is None:
                return
