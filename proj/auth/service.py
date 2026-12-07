"""Customer authentication against the existing credentials table."""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import threading
import time
from typing import Callable, Dict, Optional, Tuple

from auth.session import AuthSession
from config import (
    CREDENTIALS_TABLE, LOCKOUT_SECONDS, MAX_FAILED_LOGINS,
    MAX_ITERATIONS, MIN_ITERATIONS,
)
from database import fetch_all
from exceptions import AccountLocked, InvalidCredentials

logger = logging.getLogger(__name__)

_DUMMY_SALT = secrets.token_bytes(16)
_DEFAULT_ITERATIONS = 600_000


class LoginRateLimiter:
    """In-memory per-customer lockout (process-wide, thread-safe)."""

    def __init__(self, max_failures: int = MAX_FAILED_LOGINS, lockout: int = LOCKOUT_SECONDS):
        self._max = max_failures
        self._lockout = lockout
        self._state: Dict[int, Tuple[int, float]] = {}
        self._lock = threading.Lock()

    def check(self, customer_id: int, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            _, locked_until = self._state.get(customer_id, (0, 0.0))
            if locked_until > now:
                raise AccountLocked(int(locked_until - now) + 1)

    def record_failure(self, customer_id: int, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            failures, locked_until = self._state.get(customer_id, (0, 0.0))
            if locked_until and locked_until <= now:
                failures = 0  # previous lockout finished
            failures += 1
            locked_until = now + self._lockout if failures >= self._max else 0.0
            self._state[customer_id] = (failures, locked_until)

    def record_success(self, customer_id: int) -> None:
        with self._lock:
            self._state.pop(customer_id, None)


_limiter = LoginRateLimiter()


def _fetch_credentials(customer_id: int):
    """Return (salt_hex, password_hash, iterations) or None."""
    rows = fetch_all(
        f"""
        SELECT salt, password_hash, iterations
        FROM {CREDENTIALS_TABLE}
        WHERE customer_id = ?
        LIMIT 1
        """,
        [customer_id],
    )
    if not rows:
        return None
    r = rows[0]
    return r["salt"], r["password_hash"], r["iterations"]


def _pbkdf2(password: str, salt: bytes, iterations: int) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()


def authenticate(
    customer_id: int,
    password: str,
    *,
    fetch_credentials: Callable = _fetch_credentials,
    limiter: LoginRateLimiter = _limiter,
) -> AuthSession:
    """Validate credentials and return a new AuthSession.

    Raises ValueError (bad ID type), AccountLocked, or InvalidCredentials.
    The password is never logged or stored.
    """
    if isinstance(customer_id, bool) or not isinstance(customer_id, int) or customer_id < 1:
        raise ValueError("Customer ID must be a positive integer.")
    if not isinstance(password, str) or not password:
        raise InvalidCredentials("Incorrect Customer ID or password.")

    limiter.check(customer_id)

    record = fetch_credentials(customer_id)
    if record is None:
        # Do equivalent work so timing doesn't reveal which IDs exist.
        _pbkdf2(password, _DUMMY_SALT, _DEFAULT_ITERATIONS)
        limiter.record_failure(customer_id)
        logger.info("Failed login attempt")
        raise InvalidCredentials("Incorrect Customer ID or password.")

    salt_hex, stored_hash, iterations = record
    try:
        iterations = int(iterations)
        if not (MIN_ITERATIONS <= iterations <= MAX_ITERATIONS):
            raise ValueError
        entered = _pbkdf2(password, bytes.fromhex(salt_hex), iterations)
    except (ValueError, TypeError):
        logger.error("Malformed credential record encountered")
        limiter.record_failure(customer_id)
        raise InvalidCredentials("Incorrect Customer ID or password.")

    if not hmac.compare_digest(entered, str(stored_hash)):
        limiter.record_failure(customer_id)
        logger.info("Failed login attempt")
        raise InvalidCredentials("Incorrect Customer ID or password.")

    limiter.record_success(customer_id)
    logger.info("Successful login")
    return AuthSession(customer_id)
