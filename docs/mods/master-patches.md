# Master patch: the CoreOut Patch (plan, 2026-11-28)

**Idea (user):** one plugin that holds every compatibility change CoreOut needs with the other mods. Instead of
eight separate patch plugins, one.

## What goes where (Personal today)

CoreOut Patch:

- FOLM Conflict Patch (the 3-way merge of the whole load order)
- FOLM Merge Fix (dialogue topics, form lists)
- Readius TTW Patch
- Forno VK Icons - TTW Patch
- MercWanderer - TTW Patch
- epock - TTW Patch
- Homes and Crowds - TTW Patch
- Delilah - TTW Patch (see below)

Third-party patches (NVWillow - TTW Patch, ...) stay separate: they aren't ours.

## How

- **One command** (`folm patch build`, later the built-in patcher): deploy, then run every patch builder in order,
  then fold the results into the one plugin, then deploy again. Today's rebuild order (merge fix, deploy, conflict
  patch, deploy) becomes one step.
- **Folding:** each builder still makes its own plugin in a scratch folder. The combiner copies their records into
  one plugin with renumbered masters. When two builders touch the same record, the later step wins: the Conflict
  Patch runs last over everything, as it does now.
- **Built on your PC, never shipped:** the patches carry records from other people's mods. For a public release,
  what ships is the builders (FOLM runs them on each player's load order), which is the recipes/patcher plan.

## Things to check while building it

- **Load order position.** A patch that has to sit right after one plugin today, folded into
  a patch at the end, would would also win over later mods that touch them. The combiner checks every such
  record against later plugins; anything that would lose a later change goes through the Conflict Patch's 3-way
  merge instead of a plain copy.
- **Plugin count:** eight patch plugins become one.
