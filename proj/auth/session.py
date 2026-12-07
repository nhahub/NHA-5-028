"""Authenticated session. Holds the customer ID only - never a password."""
from __future__ import annotations

import time
from typing import Optional

from config import SESSION_ABSOLUTE_TIMEOUT_SECONDS, SESSION_IDLE_TIMEOUT_SECONDS
from exceptions import AuthenticationRequired, SessionExpired


class AuthSession:
    """The single source of truth for *who* is logged in.

    `customer_id` is read-only. All banking services take an AuthSession,
    never a raw customer ID, so neither the UI text nor the AI can choose one.
    """

    __slots__ = ("_customer_id", "_created", "_last_active", "_idle", "_absolute")

    def __init__(
        self,
        customer_id: int,
        *,
        now: Optional[float] = None,
        idle_timeout: int = SESSION_IDLE_TIMEOUT_SECONDS,
        absolute_timeout: int = SESSION_ABSOLUTE_TIMEOUT_SECONDS,
    ):
        if isinstance(customer_id, bool) or not isinstance(customer_id, int):
            raise ValueError("Customer ID must be an integer.")
        now = time.time() if now is None else now
        self._customer_id = customer_id
        self._created = now
        self._last_active = now
        self._idle = idle_timeout
        self._absolute = absolute_timeout

    @property
    def customer_id(self) -> int:
        return self._customer_id

    def is_valid(self, now: Optional[float] = None) -> bool:
        now = time.time() if now is None else now
        return (
            now - self._last_active <= self._idle
            and now - self._created <= self._absolute
        )

    def touch(self, now: Optional[float] = None) -> None:
        self._last_active = time.time() if now is None else now

    def require_valid(self, now: Optional[float] = None) -> int:
        """Return the customer ID, or raise if the session is not usable."""
        if not self.is_valid(now):
            raise SessionExpired("Your session has expired. Please log in again.")
        self.touch(now)
        return self._customer_id

    def __repr__(self) -> str:  # no sensitive data
        return "AuthSession(customer_id=<hidden>)"


def require_session(session: Optional[AuthSession]) -> int:
    """Validate an optional session; used at the top of every private service."""
    if session is None:
        raise AuthenticationRequired("Please log in to access your banking information.")
    return session.require_valid()
