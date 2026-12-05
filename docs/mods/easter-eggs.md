# CoreOut / GrimOut easter eggs (decided and built 2026-12-05, not played yet)

**Wild Wasteland only (user, 2026-12-05):** both eggs need the Wild Wasteland trait. Without it nothing here
happens; it's a secret easier mode. They are left out of CoreOut's README on purpose.

**Where:** `tools/make_coreout_esp.py` (`easter_eggs()`: the package, chip and purifier items) and
`tools/make_coreout.py` (`Mail.gek`, `Package.gek`, `PkgPick.gek`, `Purify.gek`, `Winter.gek`, the stat line in
`Open.gek` and the MCM front page). Tests: `tests/test_coreout_eggs.py`. All five scripts compile in NVForever
v0.9.1's fnvtool with no missing functions (`MessageBoxExAlt` included).

## "Undeliverable": the Vault 13 water chip (CoreOut)
- **When:** in-game December 5, 7:21 AM (the Vault Dweller left Vault 13 on December 5, 2161, at 7:21 AM,
  with 150 days of water). New Vegas starts October 2281, so this is a few in-game weeks in: the 120th
  anniversary.
- **Where:** a package waits at the Mojave Express office in Primm.
- **Label:** "ATTN: Overseer, Vault 13. URGENT: 150 DAYS. Status: delivery attempt failed (120 years). Do not
  open near time portals." (The time-portal line is Fallout 2's Guardian of Forever, which lets the Chosen One
  break the original chip.)
- **Lore:** Vault 13 *did* get its chip (the Vault Dweller, 2162). This one is a spare that never arrived.
  Vault 13 itself ended later (Fallout 2: intelligent deathclaws, then the Enclave). The text must not say
  they died for want of this chip.
- **Delivery:** the first time you're inside the Mojave Express office (PrimmNashResidence, Johnson and Ruby
  Nash's house) on or after that date, the package goes into your inventory with a short message. Once per save.
- **Opening it:** use it from the Pip-Boy's Aid list (it's handed back, so it never gets used up by accident).
  A choice window, like Megaton's bomb (JIP `MessageBoxExAlt`):
  - **Rewire it into a water purifier (Repair 50).** Below Repair 50 the button isn't there (a window can't
    grey one out); a line says Repair 50 could make something of it. Come back later.
  - **Keep it as it is.** A Water Purification Chip (Vault 13): heavy, worthless, a piece of history.
  - **Leave it for now.**
- **The purifier:** turns Dirty Water into Purified Water anywhere, no campfire needed.
  - CoreOut difficulty: **unlimited**.
  - GrimOut difficulty: **3 bottles per in-game day** (CoreOut's thirst is about three bottles a day).
- The purifier is used from the Aid list too and handed back each time. Value 150 caps, weight 2. Dirty Water
  only (Irradiated Water stays as it is).

## "Wished for Winter" (GrimOut difficulty)
- A rare thought line, only when the player is in a truly terrible state (several bad things at once:
  for example starving, sick and badly hurt), at night in the desert:
  "You catch yourself wishing for a nuclear winter. At least it'd be cool."
- **Stat:** "Times Wished for a Nuclear Winter: N", worded like the Pip-Boy's own Misc Statistics. The
  Pip-Boy's stat list can't take new rows cleanly (and NVForever draws its own UI), so it goes on a stats line
  in CoreOut's MCM menu.
- Because it has a counter, it can happen more than once, but with a long cooldown (once per in-game week at
  most) so it stays rare.

## Later (CoreOut): empty bottles
Drinking leaves an empty bottle; refill at water sources (dirty), boil or purify to clean. Not designed yet.
