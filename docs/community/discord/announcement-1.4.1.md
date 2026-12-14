# 🔧 FOLM 1.4.1 is out: fixes
@Update pings

**Fixed**
- **NVForever from the Flatpak now loads your mod list.** It used to start the plain game. After updating, **close FOLM completely and open it again.**
- **Lutris, Bottles or plain Wine instead of Steam?** FOLM now finds plugins.txt and the game's INIs in your prefix. If it still can't, Settings → Folders → **Choose plugins.txt…** sets it by hand.
- **NVForever updates:** a newer release unpacked next to the old one is picked up by itself, and a half-finished update gets a warning.
- **If NVForever stops right after ▶ Play, FOLM now says why** instead of saying it started.
- **Safer installs:** a FOMOD installer can no longer write outside its own mod folder.
- **Closing FOLM during a deploy** is refused until it's done (it used to stop halfway).
- Plus a dozen smaller fixes. Full list: <https://github.com/JuneXenvette/FOLM/releases/tag/v1.4.1>

**Download**
- GitHub: <https://github.com/JuneXenvette/FOLM/releases/latest>
- Nexus: <https://www.nexusmods.com/newvegas/mods/100583>
Replace the old AppImage, or install the new .flatpak the same way. Your mods and profiles stay.

Thanks to everyone who reported problems, the Lutris one came straight from a Nexus comment. 🐞 **Report a bug** in #bug-reports, 🛠️ **Get help** in #help.
