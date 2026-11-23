# Second Wind: road map, requirements, tests and blind spots (2026-11-23)

Second Wind is FOLM's mod for the game's 4 GB problem. It works for every player of New Vegas and TTW,
on Windows or Linux, with any mod manager. This file is the working plan: what it needs, what it must do,
what we still don't know, how we'll stress test it, and where our data still has holes. The day-to-day
checklist stays in [guide.md](guide.md).

**Status:** layer 1 is built and tested outside the game. Nothing is installed yet: we finish the
plan first.

---

**Linux first.** Second Wind is built and tested on Linux until it's stable; Windows comes after
(layer 6), so bug reports come from one platform at a time. Windows notes: [../windows-edition-notes.md](../windows-edition-notes.md).

**Standalone first.** Second Wind is its own mod for every player, on Windows with any mod manager.
FOLM bundles it and sets it up on Linux, but every feature lives in Second Wind's own files. FOLM only
installs it, configures it, and reads and shows what it reports.

## 1. Where it comes from, and how we credit NVHR

Second Wind started from **NVHR (New Vegas Heap Replacer) by iranrmrf**. Its public source (GPL-2.0)
is what our measuring builds were made from. Those builds showed us *why* long sessions crash: the 4 GB
fills up with reserved-but-unused space until a big request finds no gap. NVHR was the first to solve the
game's memory problem in a modern way, and that work kick-started this idea.

NVHR's author hasn't been active for years. The last commit is from October 2022 (4.3). We sent them
our two 4.3 bug fixes on 2026-11-22 and have had no reply. So Second Wind doesn't take NVHR over,
repackage it or overrule it. It's a new mod that does the same job in its own way and goes further:

- **Credit, up front, everywhere** (README, Nexus page, GitHub, in-game log header). Draft wording:
  > Second Wind owes its start to NVHR by iranrmrf. NVHR replaced the game's memory manager and made
  > modern New Vegas modding possible; measuring it is how we found where the 4 GB really goes. Second
  > Wind does the same job (it replaces the game's heap) with a different plan for the 4 GB, and then
  > moves work out of the 32-bit game into a 64-bit helper. If you prefer NVHR, Second Wind's
  > companion mode runs alongside it.
- **Two ways to run it:**
  - **Full:** Second Wind replaces the heap. Don't use NVHR at the same time; only one program can
    own the game's memory.
  - **Companion (the "support patch"):** NVHR keeps the heap, and Second Wind adds everything else
    (logging, low-memory save, Distance, the helper). Second Wind detects NVHR and switches its heap
    off by itself.
- **License:** NVHR's files don't name a GPL version, and GPL-2.0 §9 says such a program may be used
  under any version. So code that builds on NVHR's ideas or hook list can live in Second Wind (GPL-3.0,
  like FOLM). We still name NVHR as the source of every hook address we take from it.
- **The bigger idea:** the game is a 32-bit program, boxed into 4 GB, on 64-bit PCs with plenty of
  room. Second Wind first makes the 4 GB breathe: give back what isn't used, keep room for the big
  requests. Then it moves work out to a 64-bit helper next to the game, so the game can breathe out
  into the rest of the PC.

## 2. What you need (requirements)

| | What | Why | Layer |
|---|---|---|---|
| **Required** | Fallout: New Vegas **1.4.0.525** (the current Steam / GOG version; TTW runs on it) | All hook addresses are for this exact build; Second Wind refuses any other | all |
| **Required** | **xNVSE 6.x** | Loads `SecondWind.dll`, sends it the game's events (load, save, quit, frames, script errors) | 1+ |
| **Required for the heap** | **4 GB (LAA) patched game** (FNV 4GB Patcher) | Without it the game only gets 2 GB; NVHR refuses to run without it too | 2+ |
| **Required for the heap** | **Second Wind's loader** (`d3dx9_38.dll`, included) | The heap must be swapped before the game's first allocation, long before xNVSE loads plugins. xNVSE has no earlier hook (checked in its source) | 2+ |
| **Linux / Steam Deck only** | Wine override `d3dx9_38=n,b` | So Proton loads our loader instead of its own. FOLM sets it; by hand: `WINEDLLOVERRIDES="d3dx9_38=n,b" %command%` in Steam's launch options | 2+ |
| **Recommended** | A crash logger (Cobb Crash Logger or Yvile's) | Without it a crash leaves no call trace; Second Wind can say *when*, not *where* | – |
| **Not needed** | JIP LN NVSE, the GECK, NVHR | Second Wind doesn't use them (NVHR only for companion mode) | |
| **Choose one** | NVHR **or** Second Wind's heap (or any other heap replacer) | Two heap replacers would both try to own the memory: crash at start | 2+ |
| **Works with, note** | NVTF with `bFastExit=1` | It kills the game on quit; v4's quit line was lost. Layer 1 hears the quit through xNVSE first (to confirm in game) | 1+ |

## 3. Doing everything NVHR does (parity)

Second Wind's heap must do **all** of this before anyone is asked to use it instead of NVHR. From NVHR
4.3's source (`heap_replacer.h`, `apply_hr_hooks`, the FNV section):

| NVHR does | Second Wind's heap | How we prove it |
|---|---|---|
| Loads before the game's first allocation (d3dx9_38 loader → hooks `QueryPerformanceCounter`, swaps the heap on the game's first call) | Own loader, same trick | Log line at swap time; game starts; `hr.log`-style start log |
| Refuses a non-LAA exe, and the wrong game version, with a message | Same checks, plain-language message | Start with an unpatched copy: message, no crash |
| Replaces the C runtime's `malloc / calloc / realloc / _recalloc / _msize / free` (10 patch points) | Same entry points | Stress test: every block's contents checked |
| Replaces the game's heap (`MemoryHeap` allocate / reallocate ×2 / size / free) | Same | Same test; plus a full game session |
| Turns off the game's own heap setup and its periodic "compact / free unused" routines (10 functions made to return at once) | Same | Session with no stutter spikes at those moments |
| Replaces the **scrap heap** (per-thread temporary memory: init ×2, alloc, free, purge, get-thread's-own) | Same; one scrap heap per thread (the bug GCC's `__declspec(thread)` would have caused is already known) | Multi-thread stress test: each thread its own heap |
| Removes four calls and one jump the old heap needed (`patch_nop_call` ×4, `patch_bytes` at 0x0086EED4) | Same, each one explained in the code | Reviewed one by one against the game's code |
| Small-object pools (sizes 8–3584) + "dheap" of 16 MB blocks for bigger objects | Pools that **grow when needed** instead of 1.2 GB reserved up front; empty blocks **given back** | v2/v4 data: pools used ~260 of 1184 MB |
| Requests over 16 MB go straight to Windows | Same, plus a **reserve** kept aside for the 85 MB loading-screen request | v3/v4 data: the 85 MB pair |
| CPU-specific builds (ia32 … avx512) | One build (the allocator isn't CPU-bound); revisit only if a test says otherwise | Speed test against NVHR |
| `hr.log` | `secondwind-heap.log` (already in v4) plus layer 1's `secondwind.log` | |
| *(NVHR 4.3 bugs)* realloc of a >16 MB block loses its contents; a failed realloc copies into NULL | Fixed (already in v3/v4) | Stress test covers both |

Also for Fallout 3 (FOSE): NVHR has an FO3 section with its own addresses. That comes later, after New
Vegas works.

## 4. The layers

1. **Layer 1: the plugin** (built 2026-11-23). It writes down how a session goes and changes nothing.
   It's the base every later layer is added to.
2. **Layer 2: Second Wind Heap**, at full NVHR parity (section 3), with the 4 GB plan we measured:
   growing pools, give-back, a reserve for big requests, and the true largest gap reported every
   minute. Companion mode turns it off when NVHR is present.
3. **Layer 3: warnings that know the truth.** The low-memory save and the gauge move into the game and
   read the heap's own figures (largest gap, blocks free) instead of committed memory, which stayed
   quiet before every crash we saw.
4. **Layer 4: Distance.** Pull in far clutter during fights, open it back up after (guide step 12,
   needs its 5-minute console test first).
5. **Layer 5: for other mods.** `GetMemoryRoom`, an "OnMemoryLow" event, "always show this" marks.
   Needs an xNVSE opcode range: ask xNVSE's team for one.
6. **Layer 6: public.** Windows testers, Nexus and GitHub pages, NVHR credit, companion mode documented.
7. **Layer 7: the helper (breathing out).** A 64-bit program next to the game that does work outside
   the 4 GB. The first job is a simple one; physics later (guide Stage 5).

## 5. Questions I want answered (and how)

| # | Question | How we'll find out |
|---|---|---|
| Q1 | Does xNVSE send `ExitGame` before NVTF's fast exit kills the game? | Layer 1 in game: quit from the menu, look for "game exited (quit from the menu)" |
| Q2 | Is `MainGameLoop` sent during loading screens and menus? Does it make the FPS figures lie? | Layer 1: compare fps= during a long load with the "loaded in N ms" line |
| Q3 | Does the once-a-minute room probe cause a hitch? | Layer 1: hitches= in minutes with a probe vs a build with the probe off (IntervalSeconds=3600) |
| Q4 | Under Wine, why does a 1864 MB region at 0x80000000 look reserved but get handed out? | **Answered 2026-11-23** (`secondwind/research/vaprobe.c`): under Proton, Wine marks ~2.4 GB as reserved up front (0x68000000, 0x7BFF0000, 0x80000000) and hands it out on demand. The game does get its 4 GB; only asking measures it. See `secondwind/research/README.md` |
| Q5 | What makes the 85.3 MB request (0xAAAAB × 128 bytes)? | Crash logger trace from a failed one, or a breakpoint-free log of its caller's address in v5 |
| Q6 | Who took the 450 MB the pools gave back in v2 (va_reserved stayed ~2780)? | v4's map at minute 1 vs minute 30, by owner |
| Q7 | Why did the 2026-11-22 09:59 session's watcher wait 30 min and never see the game? | Rerun the same steps with FOLM's log open; check the process name Proton used |
| Q8 | How long can a launch take before the game appears (Steam updates, shader cache)? | Scanner note "the game took N s to appear" over many sessions |
| Q9 | Does GiveBackHeap=1 cause stutter when blocks go back? | v4 session with it on: hitches vs give-back times |
| Q10 | Can the heap's code be shared between NV and FO3 with only the address table swapped? | After layer 2 works on NV |
| Q11 | Can the game use the PC's RAM beyond its 4 GB? (Skipper, 2026-11-23) | Not directly: a 32-bit pointer can only name 4 GB. Two real ways: (a) **windows**: keep data in a big shared mapping that lives in the PC's RAM and map a view of it into the 4 GB only while it's used. Works only for data whose every use Second Wind controls (its own caches, the helper's results), never for memory the game holds a pointer to. Test: does `MapViewOfFile` on a >4 GB pagefile-backed mapping work under Proton? (b) **the helper** (layer 7): the work itself moves to a 64-bit program. Also check what DXVK already does to keep D3D9 texture copies out of the 4 GB |

## 6. Stress tests

Each test has what it does, how to run it, what we expect and why, and what counts as a pass.

**Outside the game (Wine, no player needed):**
1. **Allocator torture** (`secondwind/build/build.sh test 60`, extended for layer 2): 4+ threads,
   millions of random malloc / free / realloc / calloc / scrap-heap calls, every block's contents
   checked. *Expect* 0 errors. *Pass:* 0 errors, every counter back to 0.
2. **Full address space:** fill the 4 GB to its last gap, then ask for 85 MB. *Expect* the reserve
   to answer, and a third request to fail cleanly (NULL and a log line, not a crash), because that's
   what v3 did. *Pass:* same.
3. **Give-back under fire:** give-back running flat out against busy workers. *Expect* no
   use-after-free, because a block is only given back when all 16 MB of it is in the free list.
   *Pass:* 0 errors over 10M+ operations.
4. **Fake xNVSE session** (`secondwind/plugin/build.sh test`): refuses the GECK and wrong versions;
   load, frames with a hitch, save, script error, quit all logged. *Pass:* all checks pass (they do).
5. **Process-end path:** end the test host without `ExitGame`. *Expect* "game exited (process
   ended)" from DllMain. *Pass:* in the test since 2026-11-23, and it passes.

**In the game (one tester at a time, written up in guide.md's session table):**
6. **Smoke:** start, load, walk, quit. *Pass:* SecondWind loaded in nvse.log, one log line a minute,
   quit line present.
7. **The long session:** 90+ minutes, Mojave + TTW, several loading screens and autosaves. *Expect* no
   crash where NVHR 4.3 crashed at about an hour, because the reserve covers the 85 MB request. *Pass:*
   past 90 minutes, no new crash, hitches no worse than NVHR.
8. **Loading-screen hammer:** 30 fast travels in a row between big places (Strip, Hoover Dam, DC in
   TTW). *Expect* the 85 MB pair at each, taken from the reserve or Windows. *Pass:* no crash; the
   reserve is freed after each.
9. **Save / load loop:** load the same save 20 times without quitting. *Expect* memory to come back to
   about the same room each time; if it shrinks every time, something leaks. *Pass:* room after load 20
   is within 50 MB of load 1.
10. **Combat spike:** a big fight (e.g. Hoover Dam battle). *Expect* hitches without Distance, fewer
    with it (layer 4). *Pass:* fewer hitches with Distance on.
11. **Quit paths:** menu quit, `qqq`, Alt-F4, kill from FOLM. *Expect* menu and qqq through xNVSE;
    Alt-F4 through DllMain; a kill shows no line, which the scanner reports as a hole. *Pass:* each
    case logged as expected.
12. **Companion mode:** NVHR on, Second Wind's heap off. *Pass:* Second Wind says so in its log, game
    runs exactly as with NVHR alone.

## 7. What I expect, and why

- **Layer 1 costs nothing you can feel.** The frame counter is a few instructions; the probe took
  about 1 ms once a minute in v4, on its own thread.
- **The 85 MB request is what kills long sessions**, not "too much memory": two crashes, both NULL from
  the heap with ~1.4 GB committed. The reserve fixes that directly.
- **FPS lines may be low around loading screens** if xNVSE sends `MainGameLoop` while loading (Q2).
  That's a measuring quirk, not a problem.
- **The room figure will drop fast in the first minutes, then level off.** v4 showed 1584 MB at start
  and ~900 MB by minute 2, as the game and the plugins reserve space.
- **Script errors will show up from other mods**: many popular mods log a few. That's normal and stays
  evidence, not a warning (no noisy warnings).

## 8. Data holes: what slips through, and the scanner

`tools/session_holes.py` checks a session folder and the logs kept with it, and lists every gap:
missing logs, the watcher not seeing the game, quiet stretches in any once-a-minute log, the blind
time at the end, loads that never finished, script errors counted but not logged, and no quit line.
Run it after a session (`tools/session_holes.py`), or over everything (`--all`).

**First scan of all 25 sessions (2026-11-23) found:**

| Hole | Seen in | Status |
|---|---|---|
| **The game rewrites its logs on every launch.** Each earlier session kept only the excerpts in its report; the full nvse.log, heap log and crash log were gone | 20 sessions | **Fixed:** FOLM now copies this launch's logs into `<session>/logs` when the report is written, and rebuilt reports read that copy, so they can't mix in a later launch's logs |
| **The watcher gave up before the game started.** The game appeared 3+ minutes after Play, so nothing was watched | 2026-11-23 02:46 | **Fixed, to confirm:** besides Proton, the watcher now also counts Steam's own launch of the app (its args carry `AppId=22380`, found from the library's appmanifest) as "on its way", up to 30 min. memory.log now says why the watcher stopped, and the scanner shows it |
| **The watcher waited 30 min and never saw the game** | 2026-11-22 09:59 | Open (Q7) |
| **The memory gauge never reported** (no 4 GB figures) | the first 6 sessions (before the gauge existed) | Closed by later builds; the scanner keeps checking |
| **FOLM's memory gauge reads `free=` and `largest=` off VirtualQuery**, which under Wine counts placeholders as used (Q4): `largest=0` in a healthy game | every gauged session | Open: the gauge already warns by committed memory, not these. Layer 3 replaces them with the asked-for room (layer 1's `room=`) |
| **The heap log has no quit line** | every v4 session | Expected (NVTF fast exit); layer 1's quit line should cover it (Q1) |

**Blind spots no log covers yet** (to close in later layers):
- *Where the player was* (cell / worldspace) when a minute line or a crash happened. Layer 1 could log
  the cell on each load and each minute, through xNVSE.
- *What the 4 GB holds at the moment of a crash.* The map runs every 30 min; a crash between maps loses
  the last picture. Layer 2: write a short map when a big request fails.
- *Who asked for a failed request* (caller address). Layer 2: log the return address with every
  failed or >16 MB request (Q5).
- *VRAM and the GPU driver* under Wine: nothing records them. Maybe later through DXVK's HUD log.
- ~~*The last seconds before a freeze.*~~ **Closed in layer 1 (2026-11-23):** `secondwind-last60.log`
  is rewritten every second with the last 60 one-second lines (FPS, worst frame, hitch, committed,
  room every 10 s, loading), so it holds the minute before any crash, freeze or kill. A freeze (no
  frames for `HangSeconds`, default 10, outside loading screens) is logged in `secondwind.log`, and
  so is the moment frames return. FOLM's crash report quotes both. Cost: one 4 KB file write a second.
- *Proton's own messages:* only written if `PROTON_LOG=1` is set. FOLM could offer it for one session
  when chasing a crash.
