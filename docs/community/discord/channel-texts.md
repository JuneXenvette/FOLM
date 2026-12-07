# Discord: channel texts (paste in order)

Each block is one Discord message (under 2,000 characters). "Topic" goes in Edit Channel → Channel Topic.

## #rules
Topic: `Read before posting.`

```
# 📜 Rules
1. **Be kind.** Everyone here was new to modding once. No insults, slurs or harassment.
2. **No piracy.** FOLM is for games you own (Steam or GOG). No cracked games, no reuploaded mods.
3. **Mods belong to their authors.** Link to the mod's page; don't share its files.
4. **Keep it SFW.** Adult mods can be talked about in text, but no explicit images anywhere.
5. **Help and bug reports go in tickets**: press **Get help** in #help or **Report a bug** in #bug-reports. One problem per ticket.
6. **No spam or self-promo.** Other Linux tools and mod managers are fine to talk about; ads and invite links aren't.
7. **No DMs to the dev or helpers for support.** Open a ticket instead, so nothing gets lost.
8. Follow [Discord's Terms of Service](https://discord.com/terms).

9. **Harassed, or seen someone break a rule?** Press **Report a member** in #how-to-submit-a-ticket. Only you and the staff see the ticket. Screenshots help; don't argue back.

Breaking a rule gets a warning, then a timeout, then a ban. Harassment can mean an instant ban. Helpers and the Maintainer have the final say.
```

## #start-here
Topic: `What FOLM is, where to get it, how to get help.`

```
# 👋 Welcome to FOLM's Discord!
**FOLM (Fallout Linux Manager)** is a free, open-source mod manager for **Fallout: New Vegas**, **Tale of Two Wastelands** and **Fallout 3** on Linux, and for **NVForever**, the open-source New Vegas engine.

**📥 Download**
• Nexus: <https://www.nexusmods.com/newvegas/mods/100583>
• GitHub: <https://github.com/JuneXenvette/FOLM/releases>
**📖 Step-by-step guide:** <https://steamcommunity.com/sharedfiles/filedetails/?id=3852519298>

**🛠️ Got a problem?**
1. Run **Health check** in FOLM, and look in its **FAQ** tab: most answers are there.
2. Still stuck? Press **🛠️ Get help** in #help to open a private ticket.
3. Found a bug? Press **🐞 Report a bug** in #bug-reports (or open an issue on GitHub).

**💬 Hang out:** #general · share setups in #load-orders · show off in #screenshots · ideas in #ideas

FOLM is made part-time by a fan of the series, so answers can take a while. Helping each other is very welcome!
```

## #downloads (INFO, read-only)
Topic: `Where to get FOLM. Always the newest version.`

```
# 📥 Download FOLM
**AppImage** (easiest: one file, nothing to install)
• GitHub: <https://github.com/JuneXenvette/FOLM/releases/latest>
• Nexus: <https://www.nexusmods.com/newvegas/mods/100583?tab=files>
Make it runnable (right-click → Properties → Permissions → allow executing) and double-click it.

**Flatpak** (sandboxed)
• Nexus: <https://www.nexusmods.com/newvegas/mods/100583?tab=files>
Then: `flatpak install --user FOLM-<version>.flatpak` and start FOLM from your app menu.

**First time?** The step-by-step guide: <https://steamcommunity.com/sharedfiles/filedetails/?id=3852519298>
**Source code:** <https://github.com/JuneXenvette/FOLM>

Only download FOLM from these links. Nobody from the FOLM team will DM you a download.
```

## #announcements (first post)
Topic: `New FOLM versions and news. Get the Update pings role to be pinged.`

```
# 🎉 FOLM's Discord is open!
This is the place for help, bug reports, load orders and ideas. Start in #start-here.

**Coming in the next version (fixes, being tested now):**
• The Flatpak runs Windows installers for real: the TTW installer and old FOMM script installers (BOG and friends), no Mono needed
• NVForever: ▶ Play opens NVForever's own launcher, and its Mods page and FOLM share one mod list
• BAIN wizard fixes
• Coming after: xEdit saying when it waits on a locked screen, a window that stays responsive with big setups, and a memory gauge that works with the Heap Replacer (NVHR)

Want to try builds early? Ask for the **Tester** role. Want a ping for new versions? Grab **Update pings**.
```

## Tickets (Ticket Tool bot): #help and #bug-reports

Help and bug reports are private tickets. #help and #bug-reports are read-only channels that hold Ticket Tool's
panel (a button that opens a ticket). Tickets go into a private TICKETS category; transcripts into #ticket-logs.

Panel "Get help" (in #help), button label `🛠️ Get help`:
```
**Need help with FOLM?** Press the button below to open a private ticket.
Before you do: run **Health check** in FOLM and look in its **FAQ** tab: most answers are there.
In your ticket, please include:
• FOLM version, and AppImage or Flatpak
• Distro and desktop (e.g. Linux Mint 22, Cinnamon, X11), and GPU
• Game: New Vegas, TTW, Fallout 3 or NVForever
• What you did, what you expected, what happened
• FOLM's crash report or the output of `--cli doctor` (attach the file)
```

Panel "Report a bug" (in #bug-reports), button label `🐞 Report a bug`:
```
**Found a bug in FOLM?** Press the button below to open a private bug ticket. Not sure it's a bug? Use **Get help** in #help instead.
One bug per ticket, please.
```

Ticket welcome message (Get help):
```
Thanks for reaching out, {user}! A Helper or the Maintainer will be with you when they can (FOLM is part-time, so it may take a while).
Meanwhile, please post: FOLM version (AppImage/Flatpak) · distro, desktop, GPU · game · what happened · FOLM's crash report or `--cli doctor` output.
When it's sorted, press **Close**.
```

Ticket welcome message (Report a bug):
```
Thanks for the report, {user}! Please fill this in:
**FOLM version / AppImage or Flatpak:**
**Distro, desktop, GPU:**
**Game:**
**Steps to reproduce:** 1. … 2. … 3. …
**What should happen:**
**What happens instead:**
**Crash report / doctor output:** (attach the file)
```

## #general
Topic: `Anything Fallout, Linux and modding. Help questions go in #help.`

## #load-orders (Forum: one post per setup)
Post Guidelines:
```
One post per setup: give it a name (e.g. "TTW survival, 180 mods, low-end PC") and share:
• game and rough mod count, and what the setup is going for
• the mod list (link mods to their Nexus pages; don't upload the mods themselves)
• a `.folmlist` file if you like: Settings tab → **Save this profile as a mod list…**; others load it with **Install a mod list…**
• screenshots welcome
Questions and problems with a setup go in its post, so anyone can help and the next person can search for the answer. Got a problem with your own setup? Make a post for it here, and tag it **Help wanted**.
For bugs in FOLM itself, use **🐞 Report a bug** in #bug-reports.
```
Tags: `New Vegas` · `TTW` · `Fallout 3` · `NVForever` · `Vanilla+` · `Overhaul` · `Graphics` · `Low-end PC` · `Help wanted` · `✅ Solved`

## #screenshots
Topic: `Your modded wasteland. Images only, please: talk about them in threads.`

## #ideas
Topic: `Ideas for FOLM. One idea per message; react 👍 to the ones you want.`

## #testing (Tester only, chat)
Topic: `Tester chat: early builds and how they're going. Bugs → 🐞 Report a bug in #bug-reports.`

## #bot-commands
Topic: `Bot commands go here, to keep the other channels clean.`

## #ticket-logs (private: Maintainer + Helper)
Topic: `Ticket transcripts (Ticket Tool).`

## Ticket Tool panels (set up 2026-12-07)
One message in #how-to-submit-a-ticket with three buttons: **Report a bug** (red), **Get help** (blue),
**Report a member** (grey). Panel 1 carries the message; panels 2 and 3 are attached to it.
