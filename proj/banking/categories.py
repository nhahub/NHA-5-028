"""Friendly transaction 'kinds' mapped to the REAL values in fact_transactions.

Verified values - direction: debit | credit. transaction_type: Card Payment,
Direct Debit, Transfer Out, Transfer In, Atm Withdrawal, Salary, Fee, Interest, Refund.
"""
from typing import Dict, Optional, Tuple

# kind -> (direction or None, transaction types)
KIND_FILTERS: Dict[str, Tuple[Optional[str], Tuple[str, ...]]] = {
    "deposits":      ("credit", ()),                         # all money coming in
    "income":        ("credit", ()),
    "spending":      ("debit", ()),                          # all money going out
    "withdrawals":   (None, ("Atm Withdrawal",)),
    "transfers":     (None, ("Transfer In", "Transfer Out")),
    "fees":          (None, ("Fee",)),
    "card_payments": (None, ("Card Payment",)),
    "salary":        (None, ("Salary",)),
}
