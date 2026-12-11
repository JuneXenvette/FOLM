# NVForever code mods: what they are, and what FOLM and CoreOut do with them

Read from upstream main 65b5166 (2026-12-11; `docs/codemods/`, `docs/design/code-mods.md`). **Not in the
v0.9.1 release we run** (its binaries have no code-mod support); they come with a later release.

## What they are
NVForever's own way to mod the engine, replacing DLL plugins (which it never loads):

- **A package** = a folder with `codemod.toml` (id, version, `api`, permissions, function prefix) and either a
  WebAssembly component (Rust SDK, `nvforever-codemod` crate) or **Lua/Luau scripts** run by NVForever's script
  host (`runtime = "script-host"`, `scripts = ["main.lua"]`). Lua needs only a text editor.
- **Where it goes:** `<NVForever home>/codemods/<id>/`, or inside a mod as `Data/NVForever/CodeMods/<id>/`
  (read through the mod layers, which is how MO2 and FOLM install them). Same id in both: the home copy wins.
- **On/off is the player's, in NVForever:** a new package starts off; NVForever's Settings writes
  `codemods.ini` (`[CodeMods] <id>=0|1`, `[CodeModPermissions]` accepted list) after a permissions prompt.
  Order: `codemods.txt` plus `requires`/`after` in the manifest.
- **API 0.1 (frozen):** events, script functions (callable from game scripts, name must use the prefix), save
  storage, settings, UI fragments, game reads/writes, and six gameplay **hooks**: damage, hit chance, barter
  price, XP reward, loot roll, fall damage. Sandboxed: no filesystem or network, memory and time budgets.
  API 0.2/0.3 are unstable.
- Examples upstream: `examples/codemods/{hello, hello-script, bounty, cape}`.

## What FOLM needs (NVForever edition)
1. **Install:** recognise a code-mod archive (`codemod.toml` at the top, or `NVForever/CodeMods/<id>/` inside) and
   place it at `NVForever/CodeMods/<id>/` in the mod. Today a bare one reads as "unknown, may be for another game".
2. **Show it:** mark such mods "code mod" in the list; their on/off and permissions live in NVForever's
   `codemods.ini` (shown, never ticked by FOLM: the permissions prompt is the player's consent).
3. **Courier/Wanderer:** a code mod does nothing in the original game; grey it out there, like DLL-only mods in NVF.
4. **Health:** warn when a code mod's `requires` or `plugins` aren't in the profile.

## What it means for CoreOut on NVForever
The NVF build of CoreOut works around missing pieces (XP and skill points as hidden perks, script-length limits).
A small **CoreOut code mod in Lua** could do some of that directly: the XP-reward hook for quest XP, barter price,
loot rolls, damage, plus script functions our scripts call. CoreOut still has to run on the original game, so the
code mod would be an NVForever-only layer next to the normal plugin, not a replacement. Wait for a release that
ships code mods, and build on API 0.1 only.
