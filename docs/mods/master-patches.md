# Master patches: CoreOut Patch and GrimOut Patch (plan, 2026-11-28)

**Idea (user):** one plugin that holds every compatibility change CoreOut needs with the other mods, and one for
GrimOut. Instead of 13 separate patch plugins, two.

## What goes where (Personal today)

| CoreOut Patch (no adult content) | GrimOut Patch (adult) |
|---|---|
| FOLM Conflict Patch (the 3-way merge of the whole load order) | Sexout Merge Patch |
| FOLM Merge Fix (dialogue topics, form lists) | Sexout Script Merge (the six merged vanilla scripts) |
| Readius TTW Patch | Struggle Mash Fix |
| Forno VK Icons - TTW Patch | Sex Assault Karma Fix |
| MercWanderer - TTW Patch | Slave - TTW Patch |
| epock - TTW Patch | |
| Homes and Crowds - TTW Patch | |
| Delilah - TTW Patch (which side? see below) | |

Third-party patches (Kidnapped by Fiends - Sexout Patch, NVWillow - TTW Patch, ...) stay separate: they aren't ours.

## How

- **One command** (`folm patch build`, later the built-in patcher): deploy, then run every patch builder in order,
  then fold the results into the two plugins, then deploy again. Today's rebuild order (merge fix, deploy, conflict
  patch, deploy) becomes one step.
- **Folding:** each builder still makes its own plugin in a scratch folder. The combiner copies their records into
  one plugin with renumbered masters. When two builders touch the same record, the later step wins: the Conflict
  Patch runs last over everything, as it does now.
- **Built on your PC, never shipped:** the patches carry records from other people's mods. For a public release,
  what ships is the builders (FOLM runs them on each player's load order), which is the recipes/patcher plan.

## Things to check while building it

- **Load order position.** Sexout Script Merge has to sit right after SexoutSoliciting-DLC.esp today. Folded into
  a patch at the end, its six scripts would also win over later mods that touch them. The combiner checks every such
  record against later plugins; anything that would lose a later change goes through the Conflict Patch's 3-way
  merge instead of a plain copy.
- **Sexout Merge Patch** is built by an FNVEdit script (13 minutes to load TTW). It can stay that way; the combiner
  just reads its output.
- **Plugin count:** 13 patch plugins become 2.
