# NCR dollars and Legion coins as favoured currency (user, 2026-12-11; not built)

## Values
- **1 NCR dollar = 100 caps** at vendors (user shaved a zero off the first 1000). The game's NCR money is bills,
  so the $5 bill is worth 500 caps, the $20 bill 2,000, the $100 bill 10,000.
- **1 Legion denarius = 100 caps**, the same as a dollar.
- **The aureus: 100 caps too.** One flat scale for every unit of both currencies (user, 2026-12-11): 1 = 100 caps,
  10 = 1,000, 100 = 10,000, 500 = 50,000.
- Both warring sides bring a lot of money into the Strip, which is why their money is worth so much.

## Quest rewards
- **Every NCR quest pays 50-500 NCR dollars**, scaled to the quest (errands 50, faction-defining quests 500).
- **Every Legion quest pays the same in Legion coins**: the two sides are parallels.

## Merchants refusing money (user's question: "if not, that's chill")
Doable: a vendor's faction has a buy/sell list (the faction's vendor form list, with "buy/sell everything not in
the list"). A list holding the other side's money makes them refuse it. Plan: Legion vendors refuse NCR dollars,
NCR vendors refuse Legion coins; everyone else takes both. To check at build time: how each vendor faction's list is
set up today, so ours doesn't change what else they trade.

## The Sunset Sarsaparilla plant (late-development hook)
- Starts when the player has picked up 100 caps: some **Sunset Sarsaparilla caps** turn up in a bag, valued at 1
  cap each. That leads to a **raider hole making fake caps**.
- The user remembers a vanilla quest that touches this (likely "The Legend of the Star", the Sunset Sarsaparilla
  headquarters quest with the star caps): to look up and tie in.
- Something to play with towards the end of CoreOut's development (user).

## Ties in with
Book and magazine prices (very expensive, perk-stages.md "Prices and trade goods"), perk books at 25,000-50,000
caps, the Economy package (haggling), the faction stores (bear-store.md) and the NVForever code-mod layer (prices).
To work out at build time: whether vendors pay out caps for bills at that rate or only take them as payment, the
quest list with amounts, and how much loose NCR/Legion money lies around the Mojave today (very valuable loot now).
