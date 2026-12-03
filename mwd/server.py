"""The web server: the page, and the JSON routes it calls.

It listens on this PC only (127.0.0.1) and refuses three things:
  - a request from any address that is not this PC,
  - a request whose Host is not this PC (that blocks DNS-rebinding tricks from a web page),
  - a write sent from another site.
Everything under /api needs you signed in, except the sign-in routes themselves.
"""
import datetime as dt
import ipaddress
import json
import mimetypes
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mwd import agents, ambient, brain, memory, tasks, vault
from mwd.auth import Auth

APP = Path(__file__).resolve().parent.parent
WEB = APP / "web"
COOKIE = "mwd_session"
MAX_BODY = 64 * 1024
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml",
         ".png": "image/png", ".ico": "image/x-icon", ".txt": "text/plain", ".woff2": "font/woff2"}


def is_local_client(addr):
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    return ip.is_loopback


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class App:
    def __init__(self, store, today=None):
        self.store = store
        self.auth = Auth(store)
        self.today = today or dt.date.today
        self._agents = (0, None)

    def agent_list(self, fresh=False):
        at, found = self._agents
        if fresh or found is None or time.time() - at > 30:
            found = agents.detect()
            self._agents = (time.time(), found)
        return found


def make_server(store, host="127.0.0.1", port=8840, today=None):
    if host == "localhost":
        host = "127.0.0.1"
    try:
        if not ipaddress.ip_address(host).is_loopback:
            raise ValueError
    except ValueError:
        raise ValueError("MorrowWeave only listens on this PC (127.0.0.1), never on %r" % host)
    app = App(store, today=today)

    class Handler(BaseHTTPRequestHandler):
        server_version = "MorrowWeave"
        sys_version = ""

        def log_message(self, *args):
            pass

        # -- plumbing -----------------------------------------------------
        def _send(self, status, body, ctype="application/json", extra=None):
            if not isinstance(body, (bytes, bytearray)):
                body = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("text", "application/json")) else ""))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _hosts(self):
            port = self.server.server_address[1]
            return {"127.0.0.1:%d" % port, "localhost:%d" % port, "[::1]:%d" % port}

        def _gate(self):
            if not is_local_client(self.client_address[0]):
                raise Problem(403, "this dashboard answers this PC only")
            if self.headers.get("Host", "") not in self._hosts():
                raise Problem(403, "unknown host")

        def _token(self):
            for part in self.headers.get("Cookie", "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == COOKIE:
                    return v
            return None

        def _signed_in(self):
            return app.auth.valid(self._token())

        def _body(self):
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                raise Problem(415, "send JSON")
            origin = self.headers.get("Origin")
            if origin and urllib.parse.urlsplit(origin).netloc not in self._hosts():
                raise Problem(403, "writes from other sites are refused")
            if self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
                raise Problem(403, "writes from other sites are refused")
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise Problem(413, "too big")
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                raise Problem(400, "bad JSON")
            if not isinstance(data, dict):
                raise Problem(400, "send a JSON object")
            return data

        def _session_cookie(self, token, clear=False):
            if clear:
                return {"Set-Cookie": "%s=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0" % COOKIE}
            return {"Set-Cookie": "%s=%s; Path=/; HttpOnly; SameSite=Strict" % (COOKIE, token)}

        # -- verbs --------------------------------------------------------
        def do_GET(self):
            self._handle("GET")

        def do_HEAD(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def _handle(self, method):
            try:
                self._gate()
                url = urllib.parse.urlsplit(self.path)
                path, query = url.path, urllib.parse.parse_qs(url.query)
                if not path.startswith("/api/"):
                    if method != "GET":
                        raise Problem(405, "no")
                    return self._static(path)
                if path.startswith("/api/auth/"):
                    return self._auth(method, path)
                if not self._signed_in():
                    raise Problem(401, "sign in first")
                if method == "GET":
                    return self._send(200, self._get(path, query))
                return self._send(200, self._post(path, self._body()))
            except Problem as p:
                self._send(p.status, {"error": p.message})
            except KeyError:
                self._send(404, {"error": "not found"})
            except ValueError as e:
                self._send(400, {"error": str(e)})
            except RuntimeError as e:
                self._send(502, {"error": str(e)})
            except Exception:
                self._send(500, {"error": "something went wrong; see the console"})
                raise

        # -- static files -----------------------------------------------------
        def _static(self, path):
            if path == "/":
                path = "/web/index.html"
            if path == "/favicon.ico":
                path = "/web/icon.svg"
            if path.startswith("/vendor/"):
                path = "/web" + path
            if not path.startswith("/web/"):
                raise Problem(404, "not found")
            rel = urllib.parse.unquote(path[len("/web/"):])
            full = (WEB / rel).resolve()
            if WEB not in full.parents or not full.is_file():
                raise Problem(404, "not found")
            ctype = TYPES.get(full.suffix.lower()) or mimetypes.guess_type(full.name)[0] or "application/octet-stream"
            self._send(200, full.read_bytes(), ctype)

        # -- sign-in ----------------------------------------------------------
        def _auth(self, method, path):
            if method == "GET" and path == "/api/auth/state":
                profile = app.store.read("profile", default={})
                return self._send(200, {"has_password": app.auth.has_password(), "signed_in": self._signed_in(),
                                        "name": profile.get("name", "")})
            if method != "POST":
                raise Problem(404, "not found")
            data = self._body()
            if path == "/api/auth/setup":
                app.auth.set_password(data.get("password"))
                return self._send(200, {"ok": True}, extra=self._session_cookie(app.auth.new_session()))
            if path == "/api/auth/signin":
                if not app.auth.check(data.get("password")):
                    time.sleep(0.4)
                    raise Problem(401, "that password is not right")
                return self._send(200, {"ok": True}, extra=self._session_cookie(app.auth.new_session()))
            if path == "/api/auth/signout":
                app.auth.end(self._token())
                return self._send(200, {"ok": True}, extra=self._session_cookie(None, clear=True))
            raise Problem(404, "not found")

        # -- reads ------------------------------------------------------------
        def _get(self, path, q):
            store, today = app.store, app.today()
            if path == "/api/home":
                return {"today": tasks.today(store, today=today), "agents": app.agent_list(),
                        "latest": vault.latest_by_agent(store), "waiting": memory.lists(store)["waiting"][:3]}
            if path == "/api/today":
                return tasks.today(store, today=today)
            if path == "/api/board":
                return {"lanes": tasks.board(store, today=today)}
            if path == "/api/memory":
                ambient.import_all(store)
                return memory.lists(store)
            if path == "/api/agents":
                return {"agents": app.agent_list(fresh="fresh" in q)}
            if path == "/api/ambient":
                return ambient.day(store, (q.get("date") or [today.isoformat()])[0])
            if path == "/api/brain":
                return brain.nodes(store)
            if path == "/api/notes":
                return {"notes": vault.list_notes(store),
                        "obsidian": "obsidian://open?path=" + urllib.parse.quote(str(store.vault), safe="")}
            if path == "/api/notes/read":
                rel = (q.get("path") or [""])[0]
                return {"path": rel, "text": vault.read(store, rel)}
            if path == "/api/notes/search":
                return {"results": vault.search(store, (q.get("q") or [""])[0])}
            raise KeyError(path)

        # -- writes -----------------------------------------------------------
        def _post(self, path, d):
            store, today = app.store, app.today()
            if path == "/api/board/add":
                return {"item": tasks.add(store, d.get("title"), lane=d.get("lane", "sort"),
                                          owner=str(d.get("owner") or ""), due=d.get("due") or None)}
            if path.startswith("/api/board/"):
                action = path.rsplit("/", 1)[1]
                if action not in tasks.ACTIONS:
                    raise KeyError(action)
                return {"item": tasks.act(store, action, str(d.get("id")), today=today,
                                          who=d.get("who"), chase=d.get("chase") or None)}
            if path == "/api/memory/suggest":
                return {"item": memory.suggest(store, d.get("text"), tags=d.get("tags") or (), by="you")}
            if path.startswith("/api/memory/"):
                move = path.rsplit("/", 1)[1]
                if move not in memory.MOVES:
                    raise KeyError(move)
                return {"item": getattr(memory, move)(store, str(d.get("id")))}
            if path == "/api/ambient/refresh":
                return ambient.import_all(store)
            if path in ("/api/ambient/keep_out", "/api/ambient/let_back_in"):
                return {"item": getattr(ambient, path.rsplit("/", 1)[1])(store, str(d.get("id")))}
            if path == "/api/ambient/summarise":
                return ambient.summarise(store, str(d.get("id")), agents.run_ollama)
            if path == "/api/agents/chat":
                history = d.get("history") if isinstance(d.get("history"), list) else []
                return agents.chat(store, str(d.get("agent")), d.get("message"), history=history, today=today,
                                   chat_id=str(d.get("chat_id") or "") or None, model=d.get("model"))
            if path == "/api/agents/stop":
                return {"stopped": agents.stop(str(d.get("chat_id") or ""))}
            raise KeyError(path)

    return ThreadingHTTPServer((host, port), Handler)
