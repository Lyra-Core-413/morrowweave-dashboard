import json
import unittest

from mwd.auth import Auth
from tests.helpers import cleanup, fresh_store


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()
        self.auth = Auth(self.store)

    def tearDown(self):
        cleanup(self.store)

    def test_first_run_has_no_password(self):
        self.assertFalse(self.auth.has_password())

    def test_set_once_then_check(self):
        self.auth.set_password("correct horse")
        self.assertTrue(self.auth.check("correct horse"))
        self.assertFalse(self.auth.check("wrong horse!"))
        with self.assertRaises(ValueError):
            self.auth.set_password("another one")

    def test_short_password_refused(self):
        with self.assertRaises(ValueError):
            self.auth.set_password("short")

    def test_only_a_hash_is_kept(self):
        self.auth.set_password("correct horse")
        raw = (self.store.data / "auth.json").read_text(encoding="utf-8")
        self.assertNotIn("correct horse", raw)
        self.assertIn("pbkdf2", json.loads(raw)["scheme"])

    def test_sessions(self):
        self.auth.set_password("correct horse")
        token = self.auth.new_session()
        self.assertTrue(self.auth.valid(token))
        self.assertFalse(self.auth.valid("forged"))
        self.assertFalse(self.auth.valid(None))
        self.auth.end(token)
        self.assertFalse(self.auth.valid(token))

    def test_reset_clears_password_and_sessions(self):
        self.auth.set_password("correct horse")
        token = self.auth.new_session()
        self.auth.reset()
        self.assertFalse(self.auth.has_password())
        self.assertFalse(self.auth.valid(token))


if __name__ == "__main__":
    unittest.main()
