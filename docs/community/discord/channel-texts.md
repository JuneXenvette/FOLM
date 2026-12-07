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
5. **Help posts go in #help**, one problem per post, with your FOLM version, distro, game, and FOLM's crash report or `--cli doctor` output.
6. **No spam or self-promo.** Other Linux tools and mod managers are fine to talk about; ads and invite links aren't.
7. **No DMs to the dev or helpers for support.** Post in #help so the answer helps the next person too.
8. Follow [Discord's Terms of Service](https://discord.com/terms).

Breaking a rule gets a warning, then a timeout, then a ban. Helpers and the Maintainer have the final say.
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
2. Still stuck? Make a post in #help with your FOLM version (AppImage or Flatpak), distro, game, and FOLM's crash report.
3. Found a bug? Post it in #bug-reports, or open an issue on GitHub.

**💬 Hang out:** #general · share setups in #load-orders · show off in #screenshots · ideas in #ideas

FOLM is made part-time by a fan of the series, so answers can take a while. Helping each other is very welcome!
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

## #help (Forum)
Topic / Post Guidelines (Edit Channel → Post Guidelines):

```
One problem per post. Please include:
• FOLM version, and AppImage or Flatpak
• Distro and desktop (e.g. Linux Mint 22, Cinnamon, X11), and GPU (AMD / NVIDIA / Intel)
• Game: New Vegas, TTW, Fallout 3 or NVForever
• What you did, what you expected, what happened
• FOLM's crash report (FOLM offers one after a crash) or the output of `--cli doctor`
Tried Health check and the FAQ tab first? 🙂 Tag your post, and mark it Solved when it's fixed.
```

Tags: `New Vegas` · `TTW` · `Fallout 3` · `NVForever` · `AppImage` · `Flatpak` · `Installing mods` · `Crash` · `✅ Solved`
Default sort: Latest activity. Turn on "Require tags".

## #bug-reports (Forum)
Post Guidelines:

```
A bug is FOLM doing something wrong. (Not sure? Ask in #help first.) One bug per post:
**FOLM version / AppImage or Flatpak:**
**Distro, desktop, GPU:**
**Game:**
**Steps to reproduce:** 1. … 2. … 3. …
**What should happen:**
**What happens instead:**
**Crash report / doctor output:** (attach the file)
```

Tags (only Helpers/Maintainer set the status ones: Edit Channel → Tags → "Only allow moderators to apply"):
`New Vegas` · `TTW` · `Fallout 3` · `NVForever` · `Flatpak` · `AppImage` · status: `🔍 Confirmed` · `🛠️ Fixed in next version` · `❓ Can't reproduce`

## #general
Topic: `Anything Fallout, Linux and modding. Help questions go in #help.`

## #load-orders
Topic: `Share your setup: mod list, load order, .folmlist files, screenshots of FOLM.`

First message (pin it):
```
Share your setups here! A `.folmlist` file (Settings tab → **Save this profile as a mod list…**) lets others install the same list with **Install a mod list…**.
Please link mods to their Nexus pages; don't upload the mods themselves.
```

## #screenshots
Topic: `Your modded wasteland. Images only, please: talk about them in threads.`

## #ideas
Topic: `Ideas for FOLM. One idea per message; react 👍 to the ones you want.`

## #testing (Tester only)
Topic: `Early builds. Expect bugs: report what you find here.`

First message (pin it):
```
# 🧪 Testers
Early FOLM builds get posted here before release. When you test one, reply with:
• what you tried (install, deploy, Play, a tool…), on which distro and game
• ✅ worked / ❌ didn't, with FOLM's crash report or `--cli doctor` output
Back up your saves before testing. Thank you for helping! 💛
```
