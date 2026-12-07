"""Central configuration. Secrets come from environment variables only."""
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass

CATALOG = "banking_sys_depi"
GOLD = f"{CATALOG}.gold"
DEFAULT = f"{CATALOG}.default"

CREDENTIALS_TABLE = f"{DEFAULT}.demo_customer_credentials"
CUSTOMER_TABLE = f"{GOLD}.dim_customer"
ACCOUNT_TABLE = f"{GOLD}.dim_account"
TRANSACTION_TABLE = f"{GOLD}.fact_transactions"
CREDIT_SCORE_TABLE = f"{GOLD}.gold_customer_credit_score"

# Session policy
SESSION_IDLE_TIMEOUT_SECONDS = int(os.getenv("SESSION_IDLE_TIMEOUT", "900"))        # 15 min
SESSION_ABSOLUTE_TIMEOUT_SECONDS = int(os.getenv("SESSION_MAX_AGE", "28800"))        # 8 h

# Login throttling
MAX_FAILED_LOGINS = int(os.getenv("MAX_FAILED_LOGINS", "5"))
LOCKOUT_SECONDS = int(os.getenv("LOCKOUT_SECONDS", "300"))

# Pagination
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# Password hashing sanity bounds (protects against tampered rows)
MIN_ITERATIONS = 1
MAX_ITERATIONS = 2_000_000

# AI (used in Phase 3)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
