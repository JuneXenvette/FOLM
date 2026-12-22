"""Running Windows installers and patchers (folm_core/wintool.py): the parts that need no Wine.

Run from the project folder:  .venv/bin/python -m unittest tests.test_wintool
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import wintool  # noqa: E402


class GameDrives(unittest.TestCase):
    def test_each_game_gets_its_own_drive(self):
        with tempfile.TemporaryDirectory() as tmp:
            dosdev = os.path.join(tmp, "dosdevices")
            nv, fo3 = os.path.join(tmp, "Fallout New Vegas"), os.path.join(tmp, "Fallout 3 goty")
            for d in (dosdev, nv, fo3):
                os.makedirs(d)
            drives = wintool.game_drives(dosdev, [nv, fo3, nv])
            self.assertEqual(drives, {nv: "G:\\", fo3: "H:\\"})
            self.assertEqual(os.readlink(os.path.join(dosdev, "g:")), nv)
            self.assertEqual(os.readlink(os.path.join(dosdev, "h:")), fo3)

    def test_old_letters_are_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            dosdev, game = os.path.join(tmp, "dosdevices"), os.path.join(tmp, "game")
            os.makedirs(dosdev)
            os.makedirs(game)
            os.symlink("/somewhere/else", os.path.join(dosdev, "g:"))
            os.symlink("/old/second", os.path.join(dosdev, "h:"))
            wintool.game_drives(dosdev, [game])
            self.assertEqual(os.readlink(os.path.join(dosdev, "g:")), game)
            self.assertFalse(os.path.lexists(os.path.join(dosdev, "h:")))

    def test_no_games(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(wintool.game_drives(tmp, []), {})


class SandboxSound(unittest.TestCase):
    """Bug report 2026-12-21 (Arch): TTW's installer stopped with "BASS Init error" because FOLM's sandbox had
    no sound at all. The sound server's socket and /dev/snd must come in; nothing else from /run."""

    def test_the_sound_socket_and_devices_come_in(self):
        with tempfile.TemporaryDirectory() as run:
            os.makedirs(os.path.join(run, "pulse"))
            for s in ("pulse/native", "pipewire-0"):
                open(os.path.join(run, s), "w").close()
            old = os.environ.get("XDG_RUNTIME_DIR")
            os.environ["XDG_RUNTIME_DIR"] = run
            try:
                cmd = wintool.bwrap_cmd("x.sh", [], [])
            finally:
                if old is None:
                    os.environ.pop("XDG_RUNTIME_DIR")
                else:
                    os.environ["XDG_RUNTIME_DIR"] = old
        pairs = list(zip(cmd, cmd[1:], cmd[2:]))
        for s in ("pulse/native", "pipewire-0"):
            p = os.path.join(run, s)
            self.assertIn(("--bind", p, p), pairs, f"{s} isn't in the sandbox: installers get no sound")
        self.assertIn(("--dev-bind-try", "/dev/snd", "/dev/snd"), pairs)
        self.assertIn(("--setenv", "XDG_RUNTIME_DIR", run), pairs)
        self.assertNotIn(("--bind", run, run), pairs, "only the sound sockets, not all of /run/user")


class FlatpakOnWayland(unittest.TestCase):
    """Bug report 2026-12-22 (Steam Deck, Flatpak): TTW's installer quit after 4 s with exit code 1 and no window.
    With --socket=fallback-x11 a Wayland desktop gives the Flatpak no X11, and Wine can't open a window without it."""
    HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packaging", "flatpak")

    def test_the_flatpak_always_gets_x11(self):
        for f in ("io.github.JuneXenvette.FOLM.json", "flathub/io.github.JuneXenvette.FOLM.json"):
            with open(os.path.join(self.HERE, f), encoding="utf-8") as fh:
                args = json.load(fh)["finish-args"]
            self.assertIn("--socket=x11", args, f"{f}: Wine needs X11, on Wayland desktops too")
            self.assertNotIn("--socket=fallback-x11", args, f"{f}: fallback-x11 wins over x11 and takes X11 away on Wayland")

    def test_no_x11_is_said_before_the_installer_runs(self):
        with mock.patch.object(wintool, "in_flatpak", return_value=True), \
                mock.patch.object(wintool.shutil, "which", return_value="/usr/bin/flatpak-spawn"):
            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0"}):
                os.environ.pop("DISPLAY", None)
                self.assertIn("X11", wintool.available() or "")
            with mock.patch.dict(os.environ, {"DISPLAY": ":0"}):
                self.assertIsNone(wintool.available())


class NothingInstalled(unittest.TestCase):
    """The same report: FOLM said "cancelled, or it saved somewhere other than..." though the installer had crashed."""

    def test_a_failed_installer_is_not_called_cancelled(self):
        text = wintool.nothing_made("TTW Install.exe", {"exit": 1, "messages": ["err:winediag:nodrv_CreateWindow no driver"]})
        self.assertIn("exit code 1", text)
        self.assertIn("nodrv_CreateWindow", text)
        self.assertNotIn("cancelled", text)

    def test_a_clean_exit_still_names_the_output_drive(self):
        text = wintool.nothing_made("TTW Install.exe", {"exit": 0, "messages": []})
        self.assertIn("cancelled", text)
        self.assertIn("O:", text)


if __name__ == "__main__":
    unittest.main()
