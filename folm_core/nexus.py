"""nexus - Nexus Mods "Mod Manager Download" (nxm://) links (FOLM 1.0's module, back for 1.5).

Clicking "Mod Manager Download" on Nexus opens a link like

    nxm://newvegas/mods/66537/files/1000123456?key=abc&expires=1763400000&user_id=42

The key/expires pair is a one-time download ticket from the website, so free accounts
work as well as Premium. FOLM asks the Nexus API for the real download address, signed in
with the player's Nexus login (nexus_oauth: OAuth with PKCE, no personal API key),
downloads the file into FOLM's library, and installs it with the right installer.
"""

import http.client
import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.nexusmods.com/v1"
from .version import APP_NAME, VERSION as APP_VERSION
GAMES = {"newvegas": "courier", "fallout3": "wanderer", "ttw": "courier"}
NXM_RE = re.compile(r"^nxm://(?P<game>[a-z0-9]+)/mods/(?P<mod>\d+)/files/(?P<file>\d+)/?(?:\?(?P<query>.*))?$", re.I)


class NexusError(Exception):
    pass


def parse(url):
    """nxm:// link -> {"game", "edition", "mod_id", "file_id", "key", "expires", "user_id"}."""
    url = url.strip()
    if url.lower().startswith("nxm://") and "/collections/" in url.lower():
        raise NexusError("That's a Nexus Collection link. FOLM installs single mods for now; "
                         "use each mod's own Mod Manager Download button.")
    mm = NXM_RE.match(url)
    if not mm:
        raise NexusError(f"Not a Nexus mod download link: {url[:80]}")
    game = mm.group("game").lower()
    if game not in GAMES:
        raise NexusError(f"That link is for another game ({game}); FOLM manages Fallout: New Vegas and Fallout 3.")
    q = urllib.parse.parse_qs(mm.group("query") or "")
    return {"game": game, "edition": GAMES[game], "mod_id": int(mm.group("mod")), "file_id": int(mm.group("file")),
            "key": (q.get("key") or [None])[0], "expires": (q.get("expires") or [None])[0],
            "user_id": (q.get("user_id") or [None])[0]}


# ------------------------------------------------------------------ API calls

def _get(path, token, params=None, opener=urllib.request.urlopen):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/json",
        "Application-Name": APP_NAME, "Application-Version": APP_VERSION,
        "User-Agent": f"{APP_NAME}/{APP_VERSION} (Linux)"})
    try:
        with opener(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("message", "")
        except Exception:
            msg = ""
        if e.code == 401:
            raise NexusError("Nexus didn't accept FOLM's sign-in. Sign in to Nexus again in FOLM's settings.")
        if e.code == 403 and "premium" in msg.lower():
            raise NexusError("Nexus only gives direct downloads to Premium members. Use the website's "
                             "'Mod Manager Download' button instead (it works with free accounts).")
        if e.code == 410 or "expired" in msg.lower():
            raise NexusError("That download link has expired. Click 'Mod Manager Download' on Nexus again.")
        if e.code == 429:
            raise NexusError("Nexus says too many requests for now. Try again in a little while.")
        raise NexusError(f"Nexus answered {e.code}{': ' + msg if msg else ''}")
    except (urllib.error.URLError, socket.timeout) as e:
        raise NexusError(f"Couldn't reach Nexus Mods ({getattr(e, 'reason', e)}). Check your internet connection.")


def file_info(link, token, opener=urllib.request.urlopen):
    g, mod, f = link["game"], link["mod_id"], link["file_id"]
    info = _get(f"/games/{g}/mods/{mod}/files/{f}.json", token, opener=opener)
    try:
        mod_info = _get(f"/games/{g}/mods/{mod}.json", token, opener=opener)
    except NexusError:
        mod_info = {}
    return {"file_name": info.get("file_name"), "name": info.get("name"), "version": info.get("version")
            or mod_info.get("version"), "size": (info.get("size_in_bytes") or (info.get("size_kb") or 0) * 1024),
            "mod_name": mod_info.get("name") or info.get("name"), "category": info.get("category_name"),
            "md5": info.get("md5")}


def download_url(link, token, opener=urllib.request.urlopen):
    params = {k: link[k] for k in ("key", "expires") if link.get(k)}
    if not params:
        pass                                    # Premium accounts can download without a website ticket
    elif link.get("expires") and link["expires"].isdigit() and int(link["expires"]) < time.time():
        raise NexusError("That download link has expired. Click 'Mod Manager Download' on Nexus again.")
    r = _get(f"/games/{link['game']}/mods/{link['mod_id']}/files/{link['file_id']}/download_link.json",
             token, params, opener=opener)
    if not r:
        raise NexusError("Nexus didn't return a download server for that file.")
    return r[0]["URI"]


def safe_url(url):
    """Percent-encode characters a URL can't carry as-is (Nexus CDN paths contain the file name, spaces and all)."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/@!$&'()*+,;=:~-._")
    query = urllib.parse.quote(parts.query, safe="=&%+/:@!$'()*,;~-._?")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))


def _safe_name(name):
    name = os.path.basename(name or "").strip()
    name = re.sub(r'[\x00-\x1f/\\:*?"<>|]', "_", name)
    return name or "download"


def download(url, dest_dir, file_name, size=None, log=lambda *a: None, opener=urllib.request.urlopen, md5=None):
    """Stream a file into dest_dir (via a .part file). Returns the final path."""
    import hashlib
    os.makedirs(dest_dir, exist_ok=True)
    final = os.path.join(dest_dir, _safe_name(file_name))
    part = final + ".part"
    url = safe_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION} (Linux)"})
    h = hashlib.md5()
    try:
        with opener(req, timeout=60) as r, open(part, "wb") as out:
            total = int(r.headers.get("Content-Length") or size or 0)
            got, last = 0, 0.0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if time.time() - last > 1.5:
                    last = time.time()
                    log(f"Downloading {os.path.basename(final)}: {got >> 20} MB"
                        + (f" of {total >> 20} MB ({got * 100 // total}%)" if total else ""))
    except (ValueError, http.client.HTTPException) as e:          # e.g. a malformed address
        raise NexusError(f"FOLM couldn't use the download address Nexus gave ({e}).")
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        raise NexusError(f"The download stopped ({getattr(e, 'reason', e)}). Click the Nexus button again to retry.")
    bad = None
    if total and got != total:
        bad = f"The download was incomplete ({got >> 20} of {total >> 20} MB). Try again."
    elif md5 and h.hexdigest().lower() != md5.lower():
        bad = "The downloaded file doesn't match Nexus's checksum (damaged download). Try again."
    if bad:
        os.remove(part)
        raise NexusError(bad)
    os.replace(part, final)
    log(f"Downloaded {os.path.basename(final)} ({got >> 20} MB).")
    return final


# ------------------------------------------------------------------ handing links to a running FOLM

def socket_path(home):
    """A short path (sockets are limited to 108 characters): $XDG_RUNTIME_DIR/folm-<id>.sock."""
    import hashlib
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/folm-{os.getuid()}"
    if os.environ.get("FLATPAK_ID"):       # each Flatpak instance has its own runtime folder; this one is shared
        run = os.path.join(run, "app", os.environ["FLATPAK_ID"])
    os.makedirs(run, mode=0o700, exist_ok=True)
    return os.path.join(run, f"folm-{hashlib.sha1(os.path.abspath(home).encode()).hexdigest()[:10]}.sock")


def send_to_running_app(home, url):
    """True if a running FOLM app accepted the link."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.settimeout(3)
        s.connect(socket_path(home))
        s.sendall(url.encode("utf-8") + b"\n")
        return True
    except OSError:
        return False
    finally:
        s.close()
