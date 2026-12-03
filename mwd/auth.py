"""Sign-in. You pick a password on the first run; only a salted PBKDF2 hash of it is kept, in data/auth.json.

Sessions live in memory, so restarting the dashboard signs you out.
"""
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

ITERATIONS = 240_000
SESSION_SECONDS = 7 * 24 * 3600
MIN_LENGTH = 8


class Auth:
    def __init__(self, store):
        self.store = store
        self.path = store.data / "auth.json"
        self.sessions = {}
        self.lock = threading.Lock()

    def _load(self):
        if not self.path.exists():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))

    def has_password(self):
        return bool(self._load())

    @staticmethod
    def _hash(password, salt, iterations):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()

    def set_password(self, password):
        with self.lock:
            if self.has_password():
                raise ValueError("a password is already set")
            if not isinstance(password, str) or len(password) < MIN_LENGTH:
                raise ValueError("use at least %d characters" % MIN_LENGTH)
            salt = os.urandom(16)
            rec = {"scheme": "pbkdf2-sha256", "iterations": ITERATIONS, "salt": salt.hex(),
                   "hash": self._hash(password, salt, ITERATIONS)}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(rec), encoding="utf-8")

    def check(self, password):
        rec = self._load()
        if not rec or not isinstance(password, str):
            return False
        got = self._hash(password, bytes.fromhex(rec["salt"]), rec["iterations"])
        return hmac.compare_digest(got, rec["hash"])

    def new_session(self):
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.sessions[token] = time.time() + SESSION_SECONDS
        return token

    def valid(self, token):
        if not token:
            return False
        with self.lock:
            exp = self.sessions.get(token)
            if exp and exp > time.time():
                return True
            self.sessions.pop(token, None)
            return False

    def end(self, token):
        with self.lock:
            self.sessions.pop(token, None)

    def reset(self):
        with self.lock:
            self.sessions.clear()
            if self.path.exists():
                self.path.unlink()
