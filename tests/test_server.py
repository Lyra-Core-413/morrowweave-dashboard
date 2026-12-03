"""Promise 3: the server answers this PC only. Also: the sign-in gate, and the routes the page uses."""
import http.client
import json
import threading
import unittest

from mwd import server
from tests.helpers import TODAY, cleanup, fresh_store

PASSWORD = "test-password-123"


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = fresh_store()
        cls.httpd = server.make_server(cls.store, "127.0.0.1", 0, today=lambda: TODAY)
        cls.port = cls.httpd.server_address[1]
        cls.origin = "http://127.0.0.1:%d" % cls.port
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        status, _, headers = cls.req(cls, "POST", "/api/auth/setup", {"password": PASSWORD})
        assert status == 200, status
        cls.cookie = headers["Set-Cookie"].split(";")[0]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cleanup(cls.store)

    def req(self, method, path, body=None, cookie=None, host=None, origin="same", ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": host or "127.0.0.1:%d" % self.port}
        if cookie:
            headers["Cookie"] = cookie
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = ctype
        if method == "POST" and origin:
            headers["Origin"] = self.origin if origin == "same" else origin
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = raw.decode("utf-8", "replace")
        return r.status, payload, r.headers

    # -- promise 3 --------------------------------------------------------
    def test_only_loopback_clients_are_allowed(self):
        for ok in ("127.0.0.1", "127.5.0.1", "::1", "::ffff:127.0.0.1"):
            self.assertTrue(server.is_local_client(ok), ok)
        for bad in ("192.168.1.20", "10.0.0.3", "0.0.0.0", "fe80::1", "8.8.8.8", "not-an-ip"):
            self.assertFalse(server.is_local_client(bad), bad)

    def test_will_not_listen_on_the_network(self):
        for host in ("0.0.0.0", "192.168.1.20", "::", ""):
            with self.assertRaises(ValueError, msg=host):
                server.make_server(self.store, host, 0)

    def test_foreign_host_header_refused(self):
        status, _, _ = self.req("GET", "/api/auth/state", host="evil.example:%d" % self.port)
        self.assertEqual(status, 403)

    def test_cross_site_write_refused(self):
        status, _, _ = self.req("POST", "/api/memory/approve", {"id": "m6"}, cookie=self.cookie,
                                origin="https://evil.example")
        self.assertEqual(status, 403)

    def test_write_needs_json(self):
        status, _, _ = self.req("POST", "/api/memory/approve", {"id": "m6"}, cookie=self.cookie, ctype="text/plain")
        self.assertEqual(status, 415)

    # -- sign-in ----------------------------------------------------------
    def test_api_needs_sign_in(self):
        status, _, _ = self.req("GET", "/api/home")
        self.assertEqual(status, 401)

    def test_setup_only_once(self):
        status, _, _ = self.req("POST", "/api/auth/setup", {"password": "another-password"})
        self.assertEqual(status, 400)

    def test_sign_in(self):
        self.assertEqual(self.req("POST", "/api/auth/signin", {"password": "wrong-password"})[0], 401)
        status, _, headers = self.req("POST", "/api/auth/signin", {"password": PASSWORD})
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)

    def test_sign_out_ends_session(self):
        _, _, headers = self.req("POST", "/api/auth/signin", {"password": PASSWORD})
        cookie = headers["Set-Cookie"].split(";")[0]
        self.assertEqual(self.req("GET", "/api/home", cookie=cookie)[0], 200)
        self.req("POST", "/api/auth/signout", {}, cookie=cookie)
        self.assertEqual(self.req("GET", "/api/home", cookie=cookie)[0], 401)

    # -- pages and routes ---------------------------------------------------
    def test_page_and_headers(self):
        status, body, headers = self.req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("MorrowWeave", body)
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        self.assertEqual(headers["X-Frame-Options"], "DENY")

    def test_static_cannot_escape(self):
        for path in ("/web/../data/auth.json", "/web/%2e%2e/data/auth.json", "/vendor/../../data/auth.json"):
            self.assertEqual(self.req("GET", path)[0], 404, path)

    def test_home(self):
        status, body, _ = self.req("GET", "/api/home", cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertIn("memories_waiting", body["today"]["counts"])
        self.assertIn("agents", body)
        self.assertIn("latest", body)

    def test_board_round_trip(self):
        status, body, _ = self.req("POST", "/api/board/add", {"title": "Water plants", "lane": "mine"}, cookie=self.cookie)
        self.assertEqual(status, 200)
        tid = body["item"]["id"]
        self.req("POST", "/api/board/done", {"id": tid}, cookie=self.cookie)
        board = self.req("GET", "/api/board", cookie=self.cookie)[1]
        self.assertIn(tid, [t["id"] for t in board["lanes"]["done"]])

    def test_keep_out_through_the_page_empties_the_brain(self):
        item = self.req("POST", "/api/memory/suggest", {"text": "Sam's middle name is Lou"}, cookie=self.cookie)[1]["item"]
        self.req("POST", "/api/memory/approve", {"id": item["id"]}, cookie=self.cookie)
        self.assertIn("Lou", json.dumps(self.req("GET", "/api/brain", cookie=self.cookie)[1]))
        self.req("POST", "/api/memory/keep_out", {"id": item["id"]}, cookie=self.cookie)
        self.assertNotIn("Lou", json.dumps(self.req("GET", "/api/brain", cookie=self.cookie)[1]))

    def test_notes(self):
        listing = self.req("GET", "/api/notes", cookie=self.cookie)[1]
        self.assertTrue(listing["notes"])
        self.assertIn("obsidian", listing)
        status, body, _ = self.req("GET", "/api/notes/read?path=CURRENT.md", cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertIn("Read this first", body["text"])
        self.assertEqual(self.req("GET", "/api/notes/read?path=../data/auth.json", cookie=self.cookie)[0], 400)

    def test_ambient(self):
        status, body, _ = self.req("GET", "/api/ambient?date=" + TODAY.isoformat(), cookie=self.cookie)
        self.assertEqual(status, 200)
        conv = [c for c in body["conversations"] if c["title"] == "Morning standup"][0]
        self.assertTrue(conv["lines"])
        self.assertEqual(self.req("POST", "/api/ambient/keep_out", {"id": conv["id"]}, cookie=self.cookie)[0], 200)
        body = self.req("GET", "/api/ambient?date=" + TODAY.isoformat(), cookie=self.cookie)[1]
        self.assertNotIn(conv["id"], [c["id"] for c in body["conversations"]])
        self.assertIn(conv["id"], [c["id"] for c in body["kept_out"]])
        self.req("POST", "/api/ambient/let_back_in", {"id": conv["id"]}, cookie=self.cookie)
        home = self.req("GET", "/api/home", cookie=self.cookie)[1]
        self.assertIn("heard", home["today"]["counts"])

    def test_demo_chat(self):
        status, body, _ = self.req("POST", "/api/agents/chat", {"agent": "demo", "message": "what's on today?"},
                                   cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertEqual(body["agent"], "demo")
        self.assertIn("Next up", body["reply"])

    def test_bad_input_is_a_400_not_a_crash(self):
        self.assertEqual(self.req("POST", "/api/memory/approve", {"id": "nope"}, cookie=self.cookie)[0], 404)
        self.assertEqual(self.req("POST", "/api/board/explode", {"id": "t1"}, cookie=self.cookie)[0], 404)
        self.assertEqual(self.req("POST", "/api/agents/chat", {"agent": "skynet", "message": "hi"}, cookie=self.cookie)[0], 400)


if __name__ == "__main__":
    unittest.main()
