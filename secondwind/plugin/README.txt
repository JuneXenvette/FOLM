Second Wind (plugin) - layer 1 - by the FOLM Team
https://github.com/JuneXenvette/FOLM   (GPL-3.0)

An xNVSE plugin for Fallout: New Vegas and Tale of Two Wastelands. Layer 1 changes nothing in the
game: it only writes down how your session goes, so problems can be found from facts.

secondwind.log in the game folder (the previous session's is kept as secondwind-previous.log):
  - every minute: FPS, the worst frame, hitches (frames over 100 ms), the room left in the game's
    4 GB (the largest piece of memory it can still get) and the memory in use;
  - loads (and how long they took), saves, new game, back to the main menu, quitting;
  - NVSE script errors while playing (the first 30; the rest are counted).
If the log ends without a "game exited" line, the game crashed or was killed.

Needs: xNVSE 6.x. Works next to NVHR / Second Wind NVHR (they write their own logs).
Setting: NVSE\plugins\SecondWind.ini, IntervalSeconds (default 60).

Later layers will add Distance (pull in far clutter during fights), the low-memory save, and
commands other mods can use to ask how much room is left.
