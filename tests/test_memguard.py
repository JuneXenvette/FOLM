"""The memory guard: closes a runaway game before it freezes the PC (folm_core/memguard.py)."""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from folm_core import memguard

GB = 2**30


def info(total_gb, avail_gb, swap_free_gb=0):
    return {"MemTotal": int(total_gb * GB), "MemAvailable": int(avail_gb * GB), "SwapFree": int(swap_free_gb * GB)}


class Verdict(unittest.TestCase):
    def test_a_normal_game_is_left_alone(self):
        self.assertEqual(memguard.verdict(3 * GB, info(7.6, 3), 0), (None, 0))

    def test_a_big_game_with_swap_to_spare_is_left_alone(self):
        # 2026-12-14: 6.2 GB on a 7.6 GB PC with 8 GB of swap free was closed by the old size limit. It was fine.
        low = 0
        for _ in range(10):
            why, low = memguard.verdict(int(6.2 * GB), info(7.6, 0.1, 8), low)
            self.assertIsNone(why)

    def test_ram_and_swap_both_full_closes_the_game(self):
        low = 0
        for _ in range(memguard.SUSTAIN):
            why, low = memguard.verdict(int(6.5 * GB), info(7.6, 0.1, 0.05), low)
        self.assertIn("6.5 GB", why)
        self.assertIn("swap", why)

    def test_low_ram_closes_the_game_only_after_three_seconds_in_a_row(self):
        low = 0
        for _ in range(memguard.SUSTAIN - 1):
            why, low = memguard.verdict(4 * GB, info(7.6, 0.1), low)
            self.assertIsNone(why)
        why, low = memguard.verdict(4 * GB, info(7.6, 0.1), low)
        self.assertIn("only", why)

    def test_one_good_second_starts_the_count_again(self):
        _, low = memguard.verdict(4 * GB, info(7.6, 0.1), 2)
        why, low = memguard.verdict(4 * GB, info(7.6, 2), low)
        self.assertEqual((why, low), (None, 0))

    def test_a_small_game_is_not_blamed_for_low_ram(self):
        low = 0
        for _ in range(10):
            why, low = memguard.verdict(200 * 2**20, info(7.6, 0.1), low)
        self.assertIsNone(why)

    def test_no_meminfo_means_no_verdict(self):
        self.assertEqual(memguard.verdict(9 * GB, {}, 5), (None, 0))


class FakeProc(unittest.TestCase):
    """A /proc with a launcher (session leader 100), its game (in its own session, started from it) and a stranger."""

    def setUp(self):
        self.root = tempfile.mkdtemp()

        def proc(pid, ppid, sid, rss_kb, swap_kb=0):
            d = os.path.join(self.root, str(pid))
            os.makedirs(d)
            with open(os.path.join(d, "stat"), "w") as fh:
                fh.write(f"{pid} (some (odd) name) S {ppid} {pid} {sid} 0 0\n")
            with open(os.path.join(d, "status"), "w") as fh:
                fh.write(f"Name:\tx\nVmRSS:\t{rss_kb} kB\nVmSwap:\t{swap_kb} kB\n")

        proc(100, 1, 100, 50_000)                         # the launcher
        proc(101, 100, 101, 6_000_000, 1_000_000)        # the game, in a session of its own
        proc(200, 1, 200, 9_000_000)                     # someone else's program
        with open(os.path.join(self.root, "meminfo"), "w") as fh:
            fh.write(f"MemTotal:        {int(7.6 * 2**20)} kB\nMemAvailable:     300000 kB\n")

    def test_the_launcher_and_what_it_started_count_strangers_not(self):
        got = memguard.session_memory(100, self.root)
        self.assertEqual([p for p, _ in got], [101, 100])
        self.assertEqual(got[0][1], 7_000_000 * 1024)

    def test_the_guard_kills_the_game_and_says_why(self):
        killed, notes = [], []

        class P:
            pid = 100
        g = memguard.Guard(P(), log_dir=self.root, notify=lambda *a, **k: notes.append(a), proc_root=self.root,
                           kill=lambda pid, sig: killed.append((pid, sig)))
        low = 0
        for _ in range(memguard.SUSTAIN - 1):          # the PC is out of RAM and has no swap: 3 seconds of that
            low = g.check(low)
            self.assertEqual(killed, [])
        self.assertIsNone(g.check(low))
        self.assertEqual(killed, [(101, signal.SIGKILL), (100, signal.SIGKILL)])
        self.assertIn("6.7 GB", g.closed)
        with open(os.path.join(self.root, memguard.GUARD_LOG)) as fh:
            self.assertIn("FOLM closed the game", fh.read())
        self.assertEqual(len(notes), 1)

    def test_a_save_load_handover_is_not_counted_twice(self):
        # NVForever loads a save by starting a new run of itself: for a moment the old run (4 GB) and the new one
        # (3 GB) are both up. Together 7 GB, more than 7.6 GB less the desktop's 1.5 GB, but neither is a runaway.
        root = tempfile.mkdtemp()
        for pid, ppid, rss in ((300, 1, 4_000_000), (301, 300, 3_000_000)):
            os.makedirs(os.path.join(root, str(pid)))
            with open(os.path.join(root, str(pid), "stat"), "w") as fh:
                fh.write(f"{pid} (nvforever) S {ppid} 300 300 0 0\n")
            with open(os.path.join(root, str(pid), "status"), "w") as fh:
                fh.write(f"VmRSS:\t{rss} kB\nVmSwap:\t0 kB\n")
        with open(os.path.join(root, "meminfo"), "w") as fh:
            fh.write(f"MemTotal:        {int(7.6 * 2**20)} kB\nMemAvailable:     3000000 kB\n")

        class P:
            pid = 300
        g = memguard.Guard(P(), proc_root=root, kill=lambda *a: self.fail("killed"))
        self.assertEqual(g.check(), 0)
        self.assertIsNone(g.closed)

    def test_a_session_that_ended_stops_the_guard(self):
        class P:
            pid = 999
        g = memguard.Guard(P(), proc_root=self.root, kill=lambda *a: self.fail("killed"))
        self.assertIsNone(g.check())
        self.assertIsNone(g.closed)


class RealProcess(unittest.TestCase):
    def test_a_real_child_is_found_and_left_alone_when_small(self):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(5)"], start_new_session=True)
        try:
            time.sleep(0.2)
            got = memguard.session_memory(p.pid)
            self.assertIn(p.pid, [pid for pid, _ in got])
            g = memguard.Guard(p, kill=lambda *a: self.fail("killed"))
            self.assertEqual(g.check(), 0)
        finally:
            p.kill()
            p.wait()


if __name__ == "__main__":
    unittest.main()


class InGame(unittest.TestCase):
    """The corner messages: FOLM's own mod layer with a script, and the notes the guard leaves for it."""

    def setUp(self):
        self.layer = memguard.prepare_layer(os.path.join(tempfile.mkdtemp(), memguard.LAYER))
        self.root = tempfile.mkdtemp()
        d = os.path.join(self.root, "300")
        os.makedirs(d)
        with open(os.path.join(d, "stat"), "w") as fh:
            fh.write("300 (nvforever) S 1 300 300 0 0\n")
        with open(os.path.join(d, "status"), "w") as fh:
            fh.write("VmRSS:\t5000000 kB\nVmSwap:\t0 kB\n")

    def meminfo(self, avail_kb, swap_free_kb):
        with open(os.path.join(self.root, "meminfo"), "w") as fh:
            fh.write(f"MemTotal: {8 * 2**20} kB\nMemAvailable: {avail_kb} kB\nSwapFree: {swap_free_kb} kB\n")

    def has(self, rel):
        return os.path.exists(os.path.join(self.layer, rel))

    def guard(self, killed=None):
        class P:
            pid = 300
        return memguard.Guard(P(), proc_root=self.root, layer=self.layer,
                              kill=lambda pid, sig: (killed if killed is not None else []).append(pid))

    def test_the_layer_holds_the_script(self):
        with open(os.path.join(self.layer, memguard.SCRIPT_FILE)) as fh:
            text = fh.read()
        self.assertIn('FileExists "FOLM\\memory-low.txt"', text)
        self.assertIn(memguard.LOW_MESSAGE, text)
        self.assertNotIn("%", memguard.LOW_MESSAGE + memguard.CLOSED_MESSAGE)   # MessageEx format codes

    def test_running_low_for_three_seconds_tells_the_game_and_fine_again_takes_it_back(self):
        g = self.guard()
        self.meminfo(300_000, 400_000)              # 0.7 GB of 8 left: low, not yet out
        low = 0
        for i in range(memguard.SUSTAIN):
            self.assertFalse(self.has(memguard.LOW_FILE), i)
            low = g.check(low)
        self.assertTrue(self.has(memguard.LOW_FILE))
        self.meminfo(3_000_000, 4_000_000)
        g.check(low)
        self.assertFalse(self.has(memguard.LOW_FILE))

    def test_a_closed_game_is_told_next_run_and_the_note_goes_after_that_run(self):
        killed = []
        g = self.guard(killed)
        self.meminfo(10_000, 0)                     # out of RAM and swap
        low = 0
        while low is not None:
            low = g.check(low)
        self.assertEqual(killed, [300])
        self.assertTrue(self.has(memguard.CLOSED_FILE))
        self.assertFalse(self.has(memguard.LOW_FILE))
        memguard.prepare_layer(self.layer)          # the next Play
        self.assertTrue(self.has(memguard.CLOSED_FILE))
        g2 = self.guard()
        os.remove(os.path.join(self.root, "300", "stat"))   # that run ends by itself
        self.assertIsNone(g2.check())
        self.assertFalse(self.has(memguard.CLOSED_FILE))
