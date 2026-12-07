"""Domain exceptions. Messages are safe to show to end users."""


class BankingError(Exception):
    """Base class."""


class AuthenticationRequired(BankingError):
    """No valid authenticated session for a private-data request."""


class SessionExpired(AuthenticationRequired):
    """The session existed but has timed out."""


class InvalidCredentials(BankingError):
    """Wrong customer ID or password (deliberately not distinguished)."""


class AccountLocked(BankingError):
    """Too many failed attempts."""

    def __init__(self, retry_after_seconds: int):
        super().__init__("Too many failed attempts. Please try again later.")
        self.retry_after_seconds = retry_after_seconds


class DataUnavailable(BankingError):
    """The requested information does not exist in the data model."""
