# FOLM Discord: setup plan and texts

You make the server yourself (Discord: **+** → Create My Own → For a club or community). Then follow this.
Keep it small: a few channels that get used beat twenty empty ones.

## Server settings

- **Name:** FOLM: Fallout Linux Manager · **Icon:** `~/FOLM-nexus/folm-logo.png`
- **Server Settings → Safety Setup:** verification level *Medium* (account older than 5 minutes); explicit
  media filter *for all members*; turn on AutoMod's spam filter.
- **Enable Community** (Server Settings → Enable Community): gives you a Rules screen new members must accept,
  and the Announcement channel type.
- **Invite link:** never-expiring, put it in the Nexus sticky, the Steam thread, the Steam guide and README.

## Roles

| Role | Who | Can |
|---|---|---|
| **Maintainer** | you | everything |
| **Helper** | trusted regulars, later | manage messages, timeout members |
| **Tester** | people who test pre-releases (self-pick in #roles or on request) | see #testing |
| **Distro roles** (optional) | Mint, Fedora, Arch, Steam Deck, Other | nothing; helps when answering bugs |

## Channels

**INFO**
- `#rules` (read-only)
- `#announcements` (announcement channel, read-only): new versions, the "Coming soon" list
- `#start-here` (read-only): links, how to get help

**HELP**
- `#help` (a **Forum** channel, one post per problem; tags: New Vegas, TTW, Fallout 3, NVForever, Flatpak,
  AppImage, Solved)
- `#bug-reports` (Forum; tags: Confirmed, Fixed in next version, Can't reproduce)

**COMMUNITY**
- `#general`
- `#load-orders` (share setups and `.folmlist` files)
- `#screenshots`
- `#ideas`

**TESTING** (Tester role only)
- `#testing`: pre-release builds and what to check

No voice channels to start with.

## Texts to paste

### #rules

> 1. Be kind. Everyone here was new to modding once.
> 2. No piracy: FOLM is for games you own on Steam or GOG. No links to cracked games or reuploaded mods.
> 3. Mods are their authors' work: link to their pages, don't share their files.
> 4. Adult mods are fine to talk about in text, but no explicit pictures anywhere.
> 5. One problem per post in #help, with your FOLM version, distro, game, and FOLM's crash report or
>    `--cli doctor` output.
> 6. No spam or advertising. Other Linux tools and mod managers are fine to talk about.
> 7. Follow Discord's Terms of Service.

### #start-here

> **Welcome to FOLM's Discord!**
> FOLM is a free, open-source mod manager for Fallout: New Vegas, TTW and Fallout 3 on Linux.
>
> **Download:** Nexus https://www.nexusmods.com/newvegas/mods/100583 · GitHub https://github.com/JuneXenvette/FOLM
> **Guide:** https://steamcommunity.com/sharedfiles/filedetails/?id=3852519298
>
> **Got a problem?**
> 1. Run **Health check** in FOLM, and look in its **FAQ tab**.
> 2. Still stuck? Make a post in #help with your FOLM version (AppImage or Flatpak), distro, game, and FOLM's
>    crash report or the output of `--cli doctor`.
> 3. Found a bug? Post it in #bug-reports (or on GitHub Issues).
>
> FOLM is made part-time by a fan of the series, so answers can take a while. Helping each other is very welcome!

### #announcements (first post)

> **FOLM's Discord is open!** 🎉
> This is the place for help, bug reports, load orders and ideas. What's coming in the next version:
> - The Flatpak runs Windows installers for real: the TTW installer and old FOMM script installers (BOG and friends)
> - NVForever: Play opens NVForever's launcher, and its Mods page and FOLM share one mod list
> - BAIN wizard fixes, xEdit saying when it waits on a locked screen, a window that stays responsive with big setups
> - A memory gauge that works with the Heap Replacer (NVHR)
>
> Want to test pre-releases? Ask for the **Tester** role.

## Later, if it grows

- A bot for roles (e.g. Discord's own *Onboarding* questions can hand out distro roles, no bot needed).
- A GitHub webhook into `#announcements` for new releases (Server Settings → Integrations → Webhooks; in the
  GitHub repo: Settings → Webhooks, URL + `/github`, only "Releases").
