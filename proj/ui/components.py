"""Visual components for banking data. All database text is HTML-escaped."""
from html import escape as e
from typing import Callable, Optional

import streamlit as st

from ai.tools import Block

_SCORE_LABELS = {
    "original_risk_band": "Original risk band", "txn_count": "Transactions",
    "total_credit_usd": "Total credits (USD)", "total_debit_usd": "Total debits (USD)",
    "fee_count": "Fees charged", "atm_count": "ATM withdrawals", "spend_to_income": "Spend-to-income ratio",
    "fee_rate": "Fee rate", "atm_rate": "ATM rate", "n_accounts": "Accounts",
    "has_loan": "Has a loan", "has_credit_card": "Has a credit card", "overdraft_usd": "Overdraft (USD)",
}


def _num(value, digits: int = 2) -> str:
    return "—" if value is None else f"{value:,.{digits}f}"


def _usd(value) -> str:
    return "—" if value is None else f"{value:,.2f} USD"


def _fmt(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def _pager(page, key: str, on_page: Optional[Callable[[int], None]]) -> None:
    left, mid, right = st.columns([1, 2, 1])
    live = on_page is not None
    left.button("◀ Previous", key=f"{key}-prev", disabled=not (live and page.has_prev),
                on_click=on_page, args=(-1,))
    mid.markdown(f"<div class='pager'>Page {page.page} of {page.total_pages} · "
                 f"{page.total_items:,} total</div>", unsafe_allow_html=True)
    right.button("Next ▶", key=f"{key}-next", disabled=not (live and page.has_next),
                 on_click=on_page, args=(1,))


def render_profile(p) -> None:
    st.markdown(
        f"<div class='card'><div class='card-title'>👤 {e(p.full_name or 'Customer')}</div>"
        f"<div class='kv'><span>Customer ID</span><span>{e(str(p.customer_id))}</span>"
        f"<span>City</span><span>{e(p.city or '—')}</span>"
        f"<span>Country</span><span>{e(p.country or '—')}</span></div></div>", unsafe_allow_html=True)


def render_accounts(page, key: str, on_page) -> None:
    if not page.items:
        st.info("No accounts found.")
        return
    cards = "".join(
        f"<div class='card'><div class='card-title'>{e(a.account_type or 'Account')}</div>"
        f"<div class='muted'>Account ID {e(str(a.account_id))}</div>"
        f"<div class='pills'><span class='pill'>{e(a.currency or '—')}</span>"
        f"<span class='pill {'ok' if a.is_active else 'bad'}'>{'Active' if a.is_active else 'Inactive'}</span>"
        f"<span class='pill'>{e(a.account_status or 'Unknown')}</span></div>"
        f"<div class='muted'>Overdraft limit: {_usd(a.overdraft_limit_usd)}</div></div>"
        for a in page.items)
    st.markdown(f"<div class='grid'>{cards}</div>", unsafe_allow_html=True)
    _pager(page, key, on_page)


def render_transactions(page, key: str, on_page) -> None:
    if not page.items:
        st.info("No transactions match that request.")
        return
    import pandas as pd
    df = pd.DataFrame([{
        "Date": t.posted_at.strftime("%Y-%m-%d %H:%M") if t.posted_at else "—",
        "Transaction ID": t.transaction_id, "Account": t.account_id, "Type": t.transaction_type,
        "Direction": ("▲ Credit" if (t.direction or "").lower() == "credit" else "▼ Debit"),
        "Amount": t.amount, "Currency": t.currency, "Description": t.description,
    } for t in page.items])
    st.dataframe(df, hide_index=True)
    _pager(page, key, on_page)


def render_summary(rows) -> None:
    if not rows:
        st.info("No transactions match that request.")
        return
    import pandas as pd
    st.dataframe(pd.DataFrame([{
        "Direction": "▲ Money in" if (r.direction or "").lower() == "credit" else "▼ Money out",
        "Currency": r.currency, "Transactions": r.txn_count,
        "Total": r.total_amount, "≈ USD": r.total_amount_usd} for r in rows]), hide_index=True)
    st.caption("Totals per currency from your transactions. This is not an account balance.")


def render_credit_score(cs) -> None:
    f = cs.fields
    details = "".join(f"<span>{e(_SCORE_LABELS.get(k, k.replace('_', ' ').capitalize()))}</span>"
                      f"<span>{e(_fmt(v))}</span>"
                      for k, v in f.items() if k not in ("risk_score", "risk_tier"))
    st.markdown(
        f"<div class='card'><div class='muted'>Risk score</div>"
        f"<div class='big'>{e(_fmt(f.get('risk_score')))}</div>"
        f"<div class='pills'><span class='pill'>Tier: {e(_fmt(f.get('risk_tier')))}</span></div>"
        f"<div class='kv'>{details}</div></div>", unsafe_allow_html=True)
    st.caption("A risk score and tier from the bank's data — not a bureau credit score.")


def render_block(block: Block, key: str, on_page: Optional[Callable[[int], None]] = None) -> None:
    if block.kind == "profile":
        render_profile(block.data)
    elif block.kind == "accounts":
        render_accounts(block.data, key, on_page)
    elif block.kind == "transactions":
        render_transactions(block.data, key, on_page)
    elif block.kind == "summary":
        render_summary(block.data)
    elif block.kind == "credit_score":
        render_credit_score(block.data)
    elif block.kind == "note":
        st.info(block.data)
