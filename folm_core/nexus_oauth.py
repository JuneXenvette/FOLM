"""nexus_oauth - sign in to Nexus Mods with OAuth 2 + PKCE (FOLM 1.5).

Nexus lets only registered apps download for players, through OAuth with PKCE (Nexus support, 2026-12-09).
The flow:

    start = begin(port)              # PKCE verifier + challenge, state, the sign-in URL
    webbrowser.open(start["url"])    # the player signs in on Nexus's own page
    code = catch_redirect(server, start["state"])   # FOLM's one-shot listener on 127.0.0.1
    tokens = exchange(code, start)   # code + verifier -> access/refresh tokens
    save(home, tokens)

access_token(home) gives a valid token, refreshing it when it has run out. Tokens stay on this PC
(<FOLM home>/nexus-login.json, readable by you only) and go only to Nexus. FOLM never sees the password.
"""

import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import stat
import time
import urllib.error
import urllib.parse
import urllib.request

AUTHORIZE = "https://users.nexusmods.com/oauth/authorize"
TOKEN = "https://users.nexusmods.com/oauth/token"
CLIENT_ID = None                       # given by Nexus when FOLM is registered (see docs/nexus/1.5-nexus-downloads-plan.md)
SCOPES = "openid profile email"
TOKEN_FILE = "nexus-login.json"        # not nexus.json: FOLM deletes that one on start (FOLM 1.0's API key)
EARLY = 60                             # refresh this many seconds before the token runs out


class OAuthError(Exception):
    pass


def _client_id(client_id=None):
    cid = client_id or CLIENT_ID
    if not cid:
        raise OAuthError("FOLM isn't registered with Nexus yet, so it can't sign in. "
                         "Download mods from the Nexus website and install the file instead.")
    return cid


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def pkce_pair():
    """(verifier, challenge): a 43+ character random verifier and its S256 challenge (RFC 7636)."""
    verifier = _b64(secrets.token_bytes(48))
    return verifier, _b64(hashlib.sha256(verifier.encode("ascii")).digest())


def redirect_uri(port):
    return f"http://127.0.0.1:{port}/"


def begin(port, client_id=None):
    """Everything one sign-in needs: {"url", "verifier", "state", "redirect_uri", "client_id"}."""
    cid = _client_id(client_id)
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(24)
    uri = redirect_uri(port)
    q = {"response_type": "code", "client_id": cid, "redirect_uri": uri, "scope": SCOPES, "state": state,
         "code_challenge": challenge, "code_challenge_method": "S256"}
    return {"url": AUTHORIZE + "?" + urllib.parse.urlencode(q), "verifier": verifier, "state": state,
            "redirect_uri": uri, "client_id": cid}


# ------------------------------------------------------------------ the one-shot redirect listener

DONE_PAGE = (b"<!doctype html><meta charset=utf-8><title>FOLM</title>"
             b"<p style='font:16px sans-serif'>%s You can close this tab and go back to FOLM.</p>")


def listener(port=0):
    """A server on 127.0.0.1 only (port 0: any free port). Its port is server.server_address[1]."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.server.query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            ok = "code" in self.server.query
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(DONE_PAGE % (b"Signed in to Nexus." if ok else b"Nexus sign-in didn't finish."))

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    server.query = None
    return server


CANCELLED = "Nexus sign-in was cancelled."


def catch_redirect(server, state, timeout=300, cancel=None):
    """Wait for Nexus to send the browser back; returns the code. Checks state (a forged redirect is refused).
    cancel: a threading.Event; once set, the wait stops within a second (the window's Cancel button)."""
    deadline = time.time() + timeout
    try:
        while server.query is None:
            if cancel is not None and cancel.is_set():
                raise OAuthError(CANCELLED)
            left = deadline - time.time()
            if left <= 0:
                raise OAuthError("Nexus sign-in timed out. Try again.")
            server.timeout = min(left, 1.0)
            server.handle_request()
    finally:
        server.server_close()
    q = server.query
    if (q.get("state") or [None])[0] != state:
        raise OAuthError("The sign-in answer didn't match FOLM's request, so FOLM ignored it. Try again.")
    if "error" in q:
        why = (q.get("error_description") or q.get("error"))[0]
        raise OAuthError(CANCELLED if q["error"][0] == "access_denied" else f"Nexus sign-in failed: {why}")
    code = (q.get("code") or [None])[0]
    if not code:
        raise OAuthError("Nexus didn't send a sign-in code. Try again.")
    return code


# ------------------------------------------------------------------ tokens

def _post(form, opener=urllib.request.urlopen):
    from .version import APP_NAME, VERSION
    req = urllib.request.Request(TOKEN, data=urllib.parse.urlencode(form).encode("ascii"), headers={
        "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
        "User-Agent": f"{APP_NAME}/{VERSION} (Linux)"})
    try:
        with opener(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (400, 401):
            raise OAuthError("Nexus didn't accept the sign-in. Sign in to Nexus again.")
        raise OAuthError(f"Nexus answered {e.code} to the sign-in.")
    except (urllib.error.URLError, socket.timeout) as e:
        raise OAuthError(f"Couldn't reach Nexus Mods ({getattr(e, 'reason', e)}). Check your internet connection.")
    if not data.get("access_token"):
        raise OAuthError("Nexus didn't send a sign-in token.")
    data["expires_at"] = time.time() + int(data.get("expires_in") or 3600)
    return data


def exchange(code, start, opener=urllib.request.urlopen):
    return _post({"grant_type": "authorization_code", "client_id": start["client_id"], "code": code,
                  "redirect_uri": start["redirect_uri"], "code_verifier": start["verifier"]}, opener)


def refresh(tokens, client_id=None, opener=urllib.request.urlopen):
    if not tokens.get("refresh_token"):
        raise OAuthError("FOLM's Nexus sign-in ran out. Sign in to Nexus again.")
    new = _post({"grant_type": "refresh_token", "client_id": _client_id(client_id),
                 "refresh_token": tokens["refresh_token"]}, opener)
    new.setdefault("refresh_token", tokens["refresh_token"])       # Nexus may not send a new one
    return new


def _path(home):
    return os.path.join(home, TOKEN_FILE)


def save(home, tokens):
    os.makedirs(home, exist_ok=True)
    path = _path(home)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(tokens, fh)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def load(home):
    try:
        with open(_path(home)) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def sign_out(home):
    try:
        os.remove(_path(home))
    except FileNotFoundError:
        pass


def signed_in(home):
    return bool((load(home) or {}).get("access_token"))


def access_token(home, client_id=None, opener=urllib.request.urlopen, now=None):
    """A usable access token, refreshed (and saved) when it's about to run out. OAuthError if not signed in."""
    tokens = load(home)
    if not tokens or not tokens.get("access_token"):
        raise OAuthError("Sign in to Nexus first (⚙ Settings → Nexus account, or 'folm.py nexus-login').")
    if (now or time.time()) >= tokens.get("expires_at", 0) - EARLY:
        tokens = refresh(tokens, client_id, opener)
        save(home, tokens)
    return tokens["access_token"]
