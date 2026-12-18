"""Cheat Terminal Challenges page (perk stage A3): the page layout and Chal.gek's option numbers agree."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import make_cheat_terminal as ct  # noqa: E402


class ChallengesPage(unittest.TestCase):
    def setUp(self):
        self.page = ct.pages()["Challenges"]
        self.chal = ct.udfs()["Chal.gek"]

    def test_the_handler_matches_the_layout(self):
        titles = [o["title"] for o in self.page]
        self.assertEqual(titles[3:5], ["< Previous page", "Next page >"])        # options 4 and 5
        first_slot = next(i for i, o in enumerate(self.page, 1) if o["title"] == ct.live("ht0"))
        self.assertIn(f"iOption >= {first_slot}", self.chal)
        self.assertIn(f"iOption - {first_slot}", self.chal)
        per = len(self.page) - first_slot + 1
        self.assertIn(f'"h" iPage {per} 6', ct.udfs()["RefChal.gek"])
        self.assertEqual(len(re.findall(rf'"chpage" \(?-?1\)? {per}', self.chal)), 2)

    def test_the_menu_fits_and_opens_the_page(self):
        menu = ct.menu_json()
        self.assertIn("Challenges", [s["listTitle"] for s in menu["submenus"].values()])
        self.assertIn('FOLMCheat\\RefChal.gek', ct.udfs()["Open.gek"])
        self.assertIn("ModChallenge", self.chal)


if __name__ == "__main__":
    unittest.main()
