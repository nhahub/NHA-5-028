"""Typed result objects returned by the banking service."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, Generic, List, Optional, Tuple, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class CustomerProfile:
    customer_id: int
    full_name: str
    city: Optional[str]
    country: Optional[str]


@dataclass(frozen=True)
class Account:
    customer_id: int
    account_id: Any
    account_type: Optional[str]
    currency: Optional[str]
    is_active: Optional[bool]
    account_status: Optional[str]
    overdraft_limit_usd: Optional[float]


@dataclass(frozen=True)
class Transaction:
    transaction_id: Any
    account_id: Any
    posted_at: Optional[datetime]
    transaction_type: Optional[str]
    direction: Optional[str]
    amount: Optional[float]
    currency: Optional[str]
    description: Optional[str]


@dataclass(frozen=True)
class CreditScore:
    """Whatever columns the credit-score table really has (minus identifiers)."""
    fields: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TransactionFilter:
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    direction: Optional[str] = None
    transaction_types: Tuple[str, ...] = ()


@dataclass(frozen=True)
class SummaryRow:
    direction: Optional[str]
    currency: Optional[str]
    txn_count: int
    total_amount: Optional[float]
    total_amount_usd: Optional[float]


@dataclass(frozen=True)
class Page(Generic[T]):
    items: List[T]
    page: int
    page_size: int
    total_items: int

    @property
    def total_pages(self) -> int:
        return max(1, math.ceil(self.total_items / self.page_size))

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages

    @property
    def has_prev(self) -> bool:
        return self.page > 1
