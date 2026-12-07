"""Banking business logic.

Every private-data function takes an `AuthSession` - there is deliberately no
`customer_id` parameter anywhere in this module's public API. Ownership is
enforced by taking the ID from the validated session and putting it in the
WHERE clause of every query.
"""
from __future__ import annotations

import logging
from typing import List, Optional

from auth.session import AuthSession, require_session
from banking.models import (
    Account, CreditScore, CustomerProfile, Page, SummaryRow, Transaction, TransactionFilter,
)
from config import (
    ACCOUNT_TABLE, CREDIT_SCORE_TABLE, CUSTOMER_TABLE, DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE, TRANSACTION_TABLE,
)
from database import fetch_all
from exceptions import DataUnavailable

logger = logging.getLogger(__name__)

_IDENTIFIER_COLUMNS = {"customer_id", "full_name", "country"}


def _validate_paging(page: int, page_size: int) -> None:
    if not isinstance(page, int) or not isinstance(page_size, int) or isinstance(page, bool):
        raise ValueError("Page and page size must be integers.")
    if page < 1 or page_size < 1:
        raise ValueError("Page and page size must be positive.")
    if page_size > MAX_PAGE_SIZE:
        raise ValueError(f"Page size cannot exceed {MAX_PAGE_SIZE}.")


def _clamp_page(page: int, page_size: int, total: int) -> int:
    last = max(1, -(-total // page_size))
    return min(page, last)


# ---------------- Profile ----------------

def get_profile(session: Optional[AuthSession]) -> CustomerProfile:
    customer_id = require_session(session)
    rows = fetch_all(
        f"""
        SELECT customer_id, full_name, city, country
        FROM {CUSTOMER_TABLE}
        WHERE customer_id = ?
        LIMIT 1
        """,
        [customer_id],
    )
    if not rows:
        raise DataUnavailable("Customer profile not found.")
    return CustomerProfile(**rows[0])


# ---------------- Accounts ----------------

def count_accounts(session: Optional[AuthSession]) -> int:
    customer_id = require_session(session)
    rows = fetch_all(
        f"SELECT COUNT(*) AS total FROM {ACCOUNT_TABLE} WHERE customer_id = ?",
        [customer_id],
    )
    return int(rows[0]["total"])


def get_accounts_page(
    session: Optional[AuthSession],
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> Page[Account]:
    """One page of accounts with true totals. Out-of-range pages are clamped.

    ORDER BY account_id gives a deterministic order, so pages never overlap
    or skip rows (as long as account_id is unique per customer).
    """
    customer_id = require_session(session)
    _validate_paging(page, page_size)

    total = count_accounts(session)
    page = _clamp_page(page, page_size, total)

    rows = fetch_all(
        f"""
        SELECT customer_id, account_id, account_type, currency, is_active,
               account_status, overdraft_limit_usd
        FROM {ACCOUNT_TABLE}
        WHERE customer_id = ?
        ORDER BY account_id
        LIMIT ? OFFSET ?
        """,
        [customer_id, page_size, (page - 1) * page_size],
    )
    return Page([Account(**r) for r in rows], page, page_size, total)


# ---------------- Transactions ----------------

def _transaction_where(customer_id: int, flt: TransactionFilter):
    clauses = ["customer_id = ?"]
    params: List = [customer_id]
    if flt.start_date:
        clauses.append("CAST(posted_at AS DATE) >= ?")
        params.append(flt.start_date)
    if flt.end_date:
        clauses.append("CAST(posted_at AS DATE) <= ?")
        params.append(flt.end_date)
    if flt.direction:
        clauses.append("LOWER(direction) = LOWER(?)")
        params.append(flt.direction)
    if flt.transaction_types:
        placeholders = ", ".join("LOWER(?)" for _ in flt.transaction_types)
        clauses.append(f"LOWER(transaction_type) IN ({placeholders})")
        params.extend(flt.transaction_types)
    return " AND ".join(clauses), params


def get_transactions_page(
    session: Optional[AuthSession],
    page: int = 1,
    page_size: int = 10,
    flt: Optional[TransactionFilter] = None,
) -> Page[Transaction]:
    """Newest-first transactions, optionally filtered. Stable tie-break on ID."""
    customer_id = require_session(session)
    _validate_paging(page, page_size)
    flt = flt or TransactionFilter()
    if flt.start_date and flt.end_date and flt.start_date > flt.end_date:
        raise ValueError("Start date must not be after end date.")

    where, params = _transaction_where(customer_id, flt)

    total = int(fetch_all(
        f"SELECT COUNT(*) AS total FROM {TRANSACTION_TABLE} WHERE {where}", params
    )[0]["total"])
    page = _clamp_page(page, page_size, total)

    rows = fetch_all(
        f"""
        SELECT transaction_id, account_id, posted_at, transaction_type,
               direction, amount, currency, description
        FROM {TRANSACTION_TABLE}
        WHERE {where}
        ORDER BY posted_at DESC, transaction_id DESC
        LIMIT ? OFFSET ?
        """,
        params + [page_size, (page - 1) * page_size],
    )
    return Page([Transaction(**r) for r in rows], page, page_size, total)


def get_recent_transactions(session: Optional[AuthSession], limit: int = 10) -> List[Transaction]:
    return get_transactions_page(session, 1, limit).items


def get_transaction_summary(
    session: Optional[AuthSession], flt: Optional[TransactionFilter] = None
) -> List[SummaryRow]:
    """Totals per direction and currency (never mixes currencies silently)."""
    customer_id = require_session(session)
    flt = flt or TransactionFilter()
    if flt.start_date and flt.end_date and flt.start_date > flt.end_date:
        raise ValueError("Start date must not be after end date.")
    where, params = _transaction_where(customer_id, flt)
    rows = fetch_all(
        f"""
        SELECT direction, currency, COUNT(*) AS txn_count,
               SUM(amount) AS total_amount, SUM(amount_usd) AS total_amount_usd
        FROM {TRANSACTION_TABLE}
        WHERE {where}
        GROUP BY direction, currency
        ORDER BY direction, currency
        """,
        params,
    )
    return [SummaryRow(**r) for r in rows]


# ---------------- Credit score ----------------

def get_credit_score(session: Optional[AuthSession]) -> CreditScore:
    """Return only the columns that actually exist in the credit-score table
    (verified: it is a risk score/tier, not a bureau-style credit score).
    Nothing is computed or invented here."""
    customer_id = require_session(session)
    rows = fetch_all(
        f"SELECT * FROM {CREDIT_SCORE_TABLE} WHERE customer_id = ? LIMIT 1",
        [customer_id],
    )
    if not rows:
        raise DataUnavailable("No credit score is available for your profile.")
    data = {k: v for k, v in rows[0].items() if k not in _IDENTIFIER_COLUMNS}
    return CreditScore(fields=data)


# ---------------- Balance ----------------

def get_balance_info(session: Optional[AuthSession]) -> str:
    """Honest limitation message until a reliable balance field is confirmed."""
    require_session(session)
    return (
        "Account balances aren't available: the data model has no verified balance "
        "or opening-balance field, so any figure would be a guess. I can show your "
        "transactions and account details instead."
    )
