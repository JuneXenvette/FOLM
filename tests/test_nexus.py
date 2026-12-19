"""FOLM 1.5 Nexus downloads: nxm links, API calls with the sign-in token, and OAuth + PKCE sign-in."""

import base64
import hashlib
import io
import json
import os
import stat
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request

from folm_core import nexus, nexus_oauth as oauth


class Reply(io.BytesIO):
    def __init__(self, data, headers=None):
        super().__init__(data if isinstance(data, bytes) else json.dumps(data).encode())
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Opener:
    """Records requests; answers each with the next reply."""
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        return self.replies.pop(0)


class Links(unittest.TestCase):
    def test_a_mod_manager_download_link(self):
        link = nexus.parse("nxm://newvegas/mods/66537/files/1000123456?key=abc&expires=1763400000&user_id=42")
        self.assertEqual((link["edition"], link["mod_id"], link["file_id"], link["key"], link["expires"]),
                         ("courier", 66537, 1000123456, "abc", "1763400000"))

    def test_fallout_3_goes_to_wanderer(self):
        self.assertEqual(nexus.parse("nxm://fallout3/mods/1/files/2")["edition"], "wanderer")

    def test_other_games_and_collections_are_refused(self):
        for url in ("nxm://skyrim/mods/1/files/2", "nxm://newvegas/collections/abc/revisions/3", "https://x"):
            with self.assertRaises(nexus.NexusError):
                nexus.parse(url)


class Api(unittest.TestCase):
    def test_the_download_address_is_asked_with_the_token_and_ticket(self):
        op = Opener(Reply([{"URI": "https://cdn.example/f.7z"}]))
        link = nexus.parse(f"nxm://newvegas/mods/5/files/6?key=k&expires={int(time.time()) + 600}")
        self.assertEqual(nexus.download_url(link, "TOKEN", opener=op), "https://cdn.example/f.7z")
        req = op.requests[0]
        self.assertEqual(req.get_header("Authorization"), "Bearer TOKEN")
        self.assertIn("/games/newvegas/mods/5/files/6/download_link.json?key=k", req.full_url)
        self.assertIsNone(req.get_header("Apikey"))

    def test_an_expired_ticket_is_refused_before_asking(self):
        link = nexus.parse("nxm://newvegas/mods/5/files/6?key=k&expires=1000")
        with self.assertRaises(nexus.NexusError):
            nexus.download_url(link, "TOKEN", opener=Opener())

    def test_a_download_is_checked_against_its_md5(self):
        data = b"mod archive"
        with tempfile.TemporaryDirectory() as d:
            path = nexus.download("https://cdn.example/a b.7z", d, "a b.7z", opener=Opener(Reply(data)),
                                  md5=hashlib.md5(data).hexdigest())
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), data)
            with self.assertRaises(nexus.NexusError):
                nexus.download("https://cdn.example/c.7z", d, "c.7z", opener=Opener(Reply(data)), md5="0" * 32)
            self.assertEqual(sorted(os.listdir(d)), ["a b.7z"])          # no .part left behind


class SignIn(unittest.TestCase):
    def test_not_registered_yet_says_so(self):
        with self.assertRaises(oauth.OAuthError) as e:
            oauth.begin(1234)
        self.assertIn("isn't registered", str(e.exception))

    def test_the_sign_in_url_carries_an_s256_challenge_of_the_verifier(self):
        start = oauth.begin(4321, client_id="folm")
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(start["url"]).query))
        self.assertTrue(start["url"].startswith(oauth.AUTHORIZE))
        self.assertEqual((q["client_id"], q["code_challenge_method"], q["state"], q["redirect_uri"]),
                         ("folm", "S256", start["state"], "http://127.0.0.1:4321/"))
        want = base64.urlsafe_b64encode(hashlib.sha256(start["verifier"].encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(q["code_challenge"], want)
        self.assertGreaterEqual(len(start["verifier"]), 43)

    def _redirect(self, query):
        server = oauth.listener()
        port = server.server_address[1]
        threading.Thread(target=lambda: urllib.request.urlopen(f"http://127.0.0.1:{port}/?{query}").read(),
                         daemon=True).start()
        return server

    def test_the_listener_hands_back_the_code(self):
        self.assertEqual(oauth.catch_redirect(self._redirect("code=C1&state=S"), "S", timeout=10), "C1")

    def test_a_redirect_with_the_wrong_state_is_refused(self):
        with self.assertRaises(oauth.OAuthError):
            oauth.catch_redirect(self._redirect("code=C1&state=EVIL"), "S", timeout=10)

    def test_a_cancelled_sign_in_says_so(self):
        with self.assertRaises(oauth.OAuthError) as e:
            oauth.catch_redirect(self._redirect("error=access_denied&state=S"), "S", timeout=10)
        self.assertIn("cancelled", str(e.exception))

    def test_the_cancel_button_stops_the_wait_quickly(self):
        """Closing the browser tab used to leave FOLM waiting 5 minutes; Cancel ends it within a second."""
        import time
        stop = threading.Event()
        threading.Timer(0.3, stop.set).start()
        t = time.time()
        with self.assertRaises(oauth.OAuthError) as e:
            oauth.catch_redirect(oauth.listener(), "S", timeout=60, cancel=stop)
        self.assertEqual(str(e.exception), oauth.CANCELLED)
        self.assertLess(time.time() - t, 5)

    def test_the_listener_is_on_this_pc_only(self):
        server = oauth.listener()
        self.assertEqual(server.server_address[0], "127.0.0.1")
        server.server_close()

    def test_the_code_is_swapped_with_the_verifier(self):
        start = oauth.begin(4321, client_id="folm")
        op = Opener(Reply({"access_token": "A", "refresh_token": "R", "expires_in": 3600}))
        tokens = oauth.exchange("C1", start, opener=op)
        form = dict(urllib.parse.parse_qsl(op.requests[0].data.decode()))
        self.assertEqual((form["grant_type"], form["code"], form["code_verifier"], form["redirect_uri"]),
                         ("authorization_code", "C1", start["verifier"], start["redirect_uri"]))
        self.assertEqual(tokens["access_token"], "A")
        self.assertGreater(tokens["expires_at"], time.time() + 3000)


class Tokens(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_tokens_are_readable_by_you_only(self):
        oauth.save(self.home, {"access_token": "A"})
        mode = stat.S_IMODE(os.stat(os.path.join(self.home, oauth.TOKEN_FILE)).st_mode)
        self.assertEqual(mode, 0o600)
        self.assertTrue(oauth.signed_in(self.home))
        oauth.sign_out(self.home)
        self.assertFalse(oauth.signed_in(self.home))

    def test_not_the_file_folm_deletes_on_start(self):
        self.assertNotEqual(oauth.TOKEN_FILE, "nexus.json")

    def test_a_fresh_token_is_used_as_is(self):
        oauth.save(self.home, {"access_token": "A", "refresh_token": "R", "expires_at": time.time() + 3600})
        self.assertEqual(oauth.access_token(self.home, "folm", opener=Opener()), "A")

    def test_a_running_out_token_is_refreshed_and_saved(self):
        oauth.save(self.home, {"access_token": "OLD", "refresh_token": "R", "expires_at": time.time() + 10})
        op = Opener(Reply({"access_token": "NEW", "expires_in": 3600}))
        self.assertEqual(oauth.access_token(self.home, "folm", opener=op), "NEW")
        form = dict(urllib.parse.parse_qsl(op.requests[0].data.decode()))
        self.assertEqual((form["grant_type"], form["refresh_token"]), ("refresh_token", "R"))
        self.assertEqual(oauth.load(self.home)["refresh_token"], "R")      # kept when Nexus sends none

    def test_not_signed_in_says_how(self):
        with self.assertRaises(oauth.OAuthError) as e:
            oauth.access_token(self.home, "folm")
        self.assertIn("Sign in", str(e.exception))


class ManagerDownload(unittest.TestCase):
    """A Mod Manager Download link, end to end through the Manager, with Nexus faked."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        from folm_core.manager import Manager, home
        game = os.path.join(self.tmp, "game")
        os.makedirs(os.path.join(game, "Data"))
        self.m = Manager("wanderer")
        self.m.init(game_dir=game, prefix=os.path.join(self.tmp, "pfx"))
        self.home = home()

    def tearDown(self):
        import shutil
        os.environ.pop("FOLM_HOME", None)
        os.environ.pop("FOLM_OFFLINE", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_not_signed_in_says_how(self):
        from folm_core.manager import FolmError
        with self.assertRaises(FolmError) as e:
            self.m.nexus_download("nxm://fallout3/mods/7/files/8?key=k&expires=9999999999", opener=Opener())
        self.assertIn("Sign in", str(e.exception))

    def test_a_link_for_the_other_game_is_refused(self):
        from folm_core.manager import FolmError
        with self.assertRaises(FolmError):
            self.m.nexus_download("nxm://newvegas/mods/7/files/8", opener=Opener())

    def test_the_file_lands_in_the_library_with_its_nexus_record(self):
        oauth.save(self.home, {"access_token": "A", "refresh_token": "R", "expires_at": time.time() + 3600})
        data = b"archive bytes"
        op = Opener(Reply({"file_name": "Cool Mod-7-1-0.7z", "version": "1.0", "size_in_bytes": len(data),
                           "md5": hashlib.md5(data).hexdigest()}),
                    Reply({"name": "Cool Mod"}),
                    Reply([{"URI": "https://cdn.example/Cool Mod-7-1-0.7z"}]),
                    Reply(data, {"Content-Length": str(len(data))}))
        path, name, source = self.m.nexus_download("nxm://fallout3/mods/7/files/8?key=k&expires=9999999999",
                                                   opener=op)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), data)
        self.assertEqual(name, "Cool Mod 1.0")
        self.assertEqual((source["mod_id"], source["file_id"], source["game"]), (7, 8, "fallout3"))
        self.assertIn(os.path.dirname(path), self.m.library_folders())
        self.assertTrue(all(r.get_header("Authorization") == "Bearer A" for r in op.requests[:3]))


class Socket(unittest.TestCase):
    def test_inside_the_flatpak_the_socket_is_in_the_folder_all_instances_share(self):
        run = tempfile.mkdtemp()
        old = dict(os.environ)
        try:
            os.environ.update(XDG_RUNTIME_DIR=run, FLATPAK_ID="io.github.JuneXenvette.FOLM")
            self.assertEqual(os.path.dirname(nexus.socket_path("/h")),
                             os.path.join(run, "app", "io.github.JuneXenvette.FOLM"))
            del os.environ["FLATPAK_ID"]
            self.assertEqual(os.path.dirname(nexus.socket_path("/h")), run)
        finally:
            os.environ.clear()
            os.environ.update(old)


class LinkHandler(unittest.TestCase):
    """nxm:// links open in FOLM through folm-nexus.desktop; a fake xdg-mime keeps the default in a file."""

    def setUp(self):
        from folm_core import desktop
        self.desktop = desktop
        self.tmp = tempfile.mkdtemp()
        self.home = os.path.join(self.tmp, "home")
        self.state = os.path.join(self.tmp, "nxm-default")
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir)
        with open(os.path.join(bin_dir, "xdg-mime"), "w") as fh:
            fh.write('#!/bin/sh\nS="%s"\n'
                     'if [ "$1" = query ]; then cat "$S" 2>/dev/null; else printf "%%s\\n" "$2" > "$S"; fi\n'
                     % self.state)
        os.chmod(os.path.join(bin_dir, "xdg-mime"), 0o755)
        with open(self.state, "w") as fh:
            fh.write("other-manager.desktop\n")
        self.old_env = dict(os.environ)
        os.environ.update(XDG_DATA_HOME=os.path.join(self.tmp, "share"),
                          PATH=bin_dir + os.pathsep + os.environ.get("PATH", ""))

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old_env)

    def entry(self):
        with open(os.path.join(self.desktop.apps_dir(), self.desktop.LINKS)) as fh:
            return fh.read()

    def test_take_remembers_the_previous_handler_and_give_back_restores_it(self):
        d = self.desktop
        self.assertEqual(d.take_nexus_links(self.home, exe="/apps/FOLM.AppImage"), "other-manager.desktop")
        self.assertTrue(d.handles_nexus())
        self.assertIn('Exec="/apps/FOLM.AppImage" --nxm %u', self.entry())
        self.assertIn("MimeType=x-scheme-handler/nxm;", self.entry())
        self.assertIsNone(d.take_nexus_links(self.home, exe="/apps/FOLM.AppImage"))  # again: keeps the note
        self.assertEqual(d.give_back_nexus_links(self.home), "other-manager.desktop")
        self.assertFalse(d.handles_nexus())
        self.assertFalse(os.path.exists(os.path.join(d.apps_dir(), d.LINKS)))
        self.assertFalse(os.path.exists(os.path.join(self.home, d.PREVIOUS)))

    def test_the_1_0_clean_up_on_every_start_leaves_the_new_handler_alone(self):
        d = self.desktop
        d.take_nexus_links(self.home, exe="/apps/FOLM.AppImage")
        d.retire_nexus_links(self.home)
        self.assertTrue(d.handles_nexus())
        self.assertTrue(os.path.exists(os.path.join(self.home, d.PREVIOUS)))

    def test_the_handler_follows_a_moved_appimage(self):
        d = self.desktop
        d.take_nexus_links(self.home, exe="/apps/FOLM-1.5.AppImage")
        d.write_entries("/apps/FOLM-1.5.1.AppImage")
        self.assertIn('Exec="/apps/FOLM-1.5.1.AppImage" --nxm %u', self.entry())

    def test_no_handler_is_written_unless_links_were_taken(self):
        d = self.desktop
        d.write_entries("/apps/FOLM.AppImage")
        self.assertFalse(os.path.exists(os.path.join(d.apps_dir(), d.LINKS)))


if __name__ == "__main__":
    unittest.main()
