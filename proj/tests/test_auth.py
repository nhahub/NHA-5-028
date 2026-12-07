import hashlib, secrets, unittest
from tests import conftest_stubs  # noqa
from auth.service import authenticate, LoginRateLimiter
from auth.session import AuthSession, require_session
from exceptions import (AccountLocked, AuthenticationRequired, InvalidCredentials, SessionExpired)

ITER = 1000  # fast for tests; production data uses 600k

def make_record(password):
    salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITER).hex()
    return salt.hex(), h, ITER

class AuthTests(unittest.TestCase):
    def setUp(self):
        self.rec = make_record("correct-horse")
        self.fetch = lambda cid: self.rec if cid == 42 else None
        self.limiter = LoginRateLimiter(max_failures=3, lockout=60)

    def login(self, cid, pw):
        return authenticate(cid, pw, fetch_credentials=self.fetch, limiter=self.limiter)

    def test_successful_login(self):
        s = self.login(42, "correct-horse")
        self.assertEqual(s.customer_id, 42)
        self.assertNotIn("42", repr(s))          # repr hides the ID
        self.assertFalse(hasattr(s, "password"))

    def test_wrong_password(self):
        with self.assertRaises(InvalidCredentials): self.login(42, "nope")

    def test_unknown_customer_same_error(self):
        with self.assertRaises(InvalidCredentials): self.login(999, "x")

    def test_empty_password(self):
        with self.assertRaises(InvalidCredentials): self.login(42, "")

    def test_bad_id_type(self):
        for bad in ("42", True, 0, -1, None):
            with self.assertRaises(ValueError): self.login(bad, "x")

    def test_lockout_after_failures_blocks_even_correct_password(self):
        for _ in range(3):
            with self.assertRaises(InvalidCredentials): self.login(42, "bad")
        with self.assertRaises(AccountLocked): self.login(42, "correct-horse")

    def test_lockout_expires(self):
        for _ in range(3): self.limiter.record_failure(42, now=1000)
        with self.assertRaises(AccountLocked): self.limiter.check(42, now=1010)
        self.limiter.check(42, now=1100)  # no raise

    def test_malformed_record_fails_safely(self):
        self.rec = ("zz-not-hex", "abc", ITER)
        with self.assertRaises(InvalidCredentials): self.login(42, "x")
        self.rec = (self.rec[0], "abc", 10**9)  # absurd iteration count
        with self.assertRaises(InvalidCredentials): self.login(42, "x")

class SessionTests(unittest.TestCase):
    def test_idle_expiry(self):
        s = AuthSession(1, now=0, idle_timeout=10, absolute_timeout=1000)
        self.assertTrue(s.is_valid(now=5))
        self.assertFalse(s.is_valid(now=11))
        with self.assertRaises(SessionExpired): s.require_valid(now=11)

    def test_activity_extends_idle_but_not_absolute(self):
        s = AuthSession(1, now=0, idle_timeout=10, absolute_timeout=25)
        s.require_valid(now=8); s.require_valid(now=16)
        self.assertFalse(s.is_valid(now=26))

    def test_none_session_requires_login(self):
        with self.assertRaises(AuthenticationRequired): require_session(None)

    def test_customer_id_read_only(self):
        s = AuthSession(1)
        with self.assertRaises(AttributeError): s.customer_id = 2
        with self.assertRaises(AttributeError): s.extra = "x"   # __slots__

if __name__ == "__main__":
    unittest.main()
