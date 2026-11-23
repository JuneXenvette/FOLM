# Second Wind research programs

Small Windows programs run in Wine to answer one question each. Not shipped.

## vaprobe.c: road map Q4 (2026-11-23)

What a 4 GB-aware 32-bit program's address space looks like under Wine, and whether space that
VirtualQuery calls "reserved" can still be had.

    i686-w64-mingw32-gcc -O1 -Wl,--large-address-aware -o vaprobe.exe vaprobe.c
    WINEPREFIX=<a throwaway prefix> "<Proton>/files/bin/wine" vaprobe.exe

**Proton Experimental (11.0), the game's Proton**, fresh process:

| Region | Size | VirtualQuery says | Can it be had? |
|---|---|---|---|
| 0x00AE1000 | 1653 MB | free | yes (handed out first, bottom-up) |
| 0x68000000 | 315 MB | reserved, private | **yes**: the 7th 256 MB request landed at 0x68000000 |
| 0x7BFF0000 | 48 MB | reserved, private | not tested |
| 0x80000000 | 2047 MB | reserved, private | **yes**: the 8th request landed there; asking for exactly 0x80000000 works |

VirtualQuery's totals: free 1668 MB, "reserved" 2413 MB. Really available: about 4 GB. These are Wine's
own placeholders (kept so Linux libraries don't map there), handed out when asked. Largest single piece
by asking: 1735 MB.

**Answer to Q4:** Wine marks most of the 4 GB as reserved up front and gives it out on demand. So under
Wine, anything that reads free space or the largest gap off VirtualQuery undercounts by up to ~2.4 GB.
That explains v3's `largest=15.9` while the 85 MB pair was granted at 0x80000000. Only asking
(reserve, release, halve) tells the truth. Second Wind NVHR v4 and the layer 1 plugin already ask.
FOLM's memory gauge reads `free=` and `largest=` off the map, so those two fields are wrong under Wine.
It warns by committed memory instead, but its "smallest largest block" summary is misleading.

System Wine 9.0 (not what the game uses) lays it out differently: 0x80000000 is plain free, and 947 MB
at 0x40000000 is reserved. Eight 256 MB requests never landed there, so it's unclear whether that
area can be had. It's not needed for the game.
