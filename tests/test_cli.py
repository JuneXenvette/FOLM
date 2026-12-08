"""The command-line tool's own behaviour (folm.py). No game or Steam needed.

Run from the project folder:  .venv/bin/python -m unittest tests.test_cli
"""
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import folm  # noqa: E402
from folm_core.manager import FolmError  # noqa: E402

GROUP = {"name": "Run FNV BSA Decompressor.exe?", "type": "SelectExactlyOne",
         "plugins": [{"name": "Run it", "type": "Recommended", "description": ""},
                     {"name": "Cancel", "type": "Optional", "description": ""}]}


class TerminalChooser(unittest.TestCase):
    def test_no_keyboard_is_a_clear_error_not_a_traceback(self):
        with mock.patch("sys.stdin", io.StringIO("")), mock.patch("sys.stdout", io.StringIO()):
            with self.assertRaises(FolmError) as e:
                folm.terminal_chooser("Windows installer", GROUP)
        self.assertIn("--auto", str(e.exception))

    def test_enter_takes_the_default(self):
        with mock.patch("sys.stdin", io.StringIO("\n")), mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(folm.terminal_chooser("Windows installer", GROUP), [0])

    def test_a_typed_choice(self):
        with mock.patch("sys.stdin", io.StringIO("2\n")), mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(folm.terminal_chooser("Windows installer", GROUP), [1])


if __name__ == "__main__":
    unittest.main()
