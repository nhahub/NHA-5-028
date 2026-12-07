import inspect, unittest
from datetime import date
from unittest import mock
from tests import conftest_stubs  # noqa
import banking.service as svc
from auth.session import AuthSession
from banking.models import Page, TransactionFilter
from exceptions import AuthenticationRequired, DataUnavailable, SessionExpired

class FakeDB:
    """Records queries; answers COUNT queries and page queries from a list."""
    def __init__(self, rows, total=None):
        self.rows, self.total, self.calls = rows, total, []
    def __call__(self, query, params=None):
        self.calls.append((query, list(params or [])))
        if "COUNT(*)" in query:
            return [{"total": len(self.rows) if self.total is None else self.total}]
        if "fact_transactions" in query and self.rows and "transaction_id" not in self.rows[0]:
            return [txn(1)]          # shape rows to the table being queried
        return self.rows

def acct(i):
    return dict(customer_id=7, account_id=i, account_type="Savings", currency="USD",
                is_active=True, account_status="Open", overdraft_limit_usd=0.0)

def txn(i):
    return dict(transaction_id=i, account_id=1, posted_at=None, transaction_type="Deposit",
                direction="Credit", amount=10.0, currency="USD", description="x")

class OwnershipTests(unittest.TestCase):
    def setUp(self): self.session = AuthSession(7)

    def test_no_public_function_accepts_customer_id(self):
        for name, fn in inspect.getmembers(svc, inspect.isfunction):
            if name.startswith("_") or fn.__module__ != svc.__name__: continue
            self.assertNotIn("customer_id", inspect.signature(fn).parameters, name)

    def test_every_private_function_rejects_missing_session(self):
        for fn in (svc.get_profile, svc.count_accounts, svc.get_accounts_page,
                   svc.get_transactions_page, svc.get_recent_transactions,
                   svc.get_credit_score, svc.get_balance_info):
            with mock.patch.object(svc, "fetch_all") as db:
                with self.assertRaises(AuthenticationRequired): fn(None)
                db.assert_not_called()          # no DB access without auth

    def test_expired_session_returns_no_data(self):
        old = AuthSession(7, now=0, idle_timeout=1, absolute_timeout=2)
        with mock.patch.object(svc, "fetch_all") as db:
            with self.assertRaises(SessionExpired): svc.get_accounts_page(old)
            db.assert_not_called()

    def test_queries_use_session_id_and_are_parameterized(self):
        db = FakeDB([acct(1)])
        with mock.patch.object(svc, "fetch_all", db):
            svc.get_accounts_page(self.session)
            svc.get_transactions_page(self.session, flt=TransactionFilter(direction="x'; DROP--"))
        for query, params in db.calls:
            self.assertEqual(params[0], 7)                    # customer_id first, from session
            self.assertIn("customer_id = ?", query)
            self.assertNotIn("DROP", query)                    # values never in SQL text

    def test_other_customer_cannot_be_requested(self):
        # The only way to pick a customer is to hold their session.
        db = FakeDB([acct(1)])
        with mock.patch.object(svc, "fetch_all", db):
            svc.get_accounts_page(AuthSession(8))
        self.assertTrue(all(p[0] == 8 for _, p in db.calls))

class PaginationTests(unittest.TestCase):
    def setUp(self): self.session = AuthSession(7)

    def test_page_math(self):
        p = Page([], 1, 20, 45)
        self.assertEqual((p.total_pages, p.has_next, p.has_prev), (3, True, False))
        self.assertEqual(Page([], 1, 20, 0).total_pages, 1)
        self.assertEqual(Page([], 3, 20, 45).has_next, False)

    def test_offsets_and_clamping(self):
        db = FakeDB([acct(i) for i in range(5)], total=45)
        with mock.patch.object(svc, "fetch_all", db):
            r = svc.get_accounts_page(self.session, page=2)
            self.assertEqual(db.calls[-1][1], [7, 20, 20])     # OFFSET 20
            r = svc.get_accounts_page(self.session, page=99)   # beyond last page
            self.assertEqual((r.page, db.calls[-1][1][-1]), (3, 40))
        self.assertEqual(r.total_items, 45)

    def test_ordering_is_deterministic(self):
        db = FakeDB([acct(1)])
        with mock.patch.object(svc, "fetch_all", db):
            svc.get_accounts_page(self.session)
            svc.get_transactions_page(self.session)
        self.assertIn("ORDER BY account_id", db.calls[1][0])
        self.assertIn("ORDER BY posted_at DESC, transaction_id DESC", db.calls[3][0])

    def test_invalid_paging(self):
        for page, size in ((0, 20), (1, 0), (1, 10_000), ("1", 20), (True, 20)):
            with self.assertRaises(ValueError): svc.get_accounts_page(self.session, page, size)

class TransactionTests(unittest.TestCase):
    def setUp(self): self.session = AuthSession(7)

    def test_date_filters_and_param_order(self):
        db = FakeDB([txn(1)])
        flt = TransactionFilter(date(2024, 1, 1), date(2024, 1, 31), "credit", ("Salary", "Transfer In"))
        with mock.patch.object(svc, "fetch_all", db):
            svc.get_transactions_page(self.session, flt=flt)
        q, params = db.calls[0]
        self.assertEqual(params, [7, date(2024, 1, 1), date(2024, 1, 31), "credit", "Salary", "Transfer In"])
        self.assertEqual(q.count("?"), 6)

    def test_reversed_dates_rejected(self):
        with self.assertRaises(ValueError):
            svc.get_transactions_page(self.session,
                flt=TransactionFilter(date(2024, 2, 1), date(2024, 1, 1)))

    def test_empty_result_is_empty_not_invented(self):
        with mock.patch.object(svc, "fetch_all", FakeDB([])):
            self.assertEqual(svc.get_transactions_page(self.session).items, [])

class CreditAndBalanceTests(unittest.TestCase):
    def setUp(self): self.session = AuthSession(7)

    def test_credit_score_returns_only_real_columns_without_id(self):
        row = [dict(customer_id=7, full_name="A", country="UK", risk_score=71, risk_tier="Low")]
        with mock.patch.object(svc, "fetch_all", FakeDB(row)):
            cs = svc.get_credit_score(self.session)
        self.assertEqual(cs.fields, {"risk_score": 71, "risk_tier": "Low"})

    def test_credit_score_missing(self):
        with mock.patch.object(svc, "fetch_all", FakeDB([])):
            with self.assertRaises(DataUnavailable): svc.get_credit_score(self.session)

    def test_balance_is_never_fabricated(self):
        self.assertIn("aren't available", svc.get_balance_info(self.session))

    def test_profile_missing(self):
        with mock.patch.object(svc, "fetch_all", FakeDB([])):
            with self.assertRaises(DataUnavailable): svc.get_profile(self.session)

class SummaryTests(unittest.TestCase):
    def test_summary_scoped_and_grouped(self):
        rows = [dict(direction="debit", currency="GBP", txn_count=3, total_amount=30.0, total_amount_usd=38.0)]
        calls = []
        def fake(query, params=None):
            calls.append((query, list(params))); return rows
        with mock.patch.object(svc, "fetch_all", fake):
            out = svc.get_transaction_summary(AuthSession(7), TransactionFilter(direction="debit"))
        self.assertEqual(out[0].txn_count, 3)
        self.assertEqual(calls[0][1][0], 7)
        self.assertIn("GROUP BY direction, currency", calls[0][0])

    def test_summary_requires_auth(self):
        with self.assertRaises(AuthenticationRequired): svc.get_transaction_summary(None)

class DatabaseFailureTests(unittest.TestCase):
    def test_db_error_propagates_for_ui_to_handle(self):
        with mock.patch.object(svc, "fetch_all", side_effect=RuntimeError("down")):
            with self.assertRaises(RuntimeError): svc.get_profile(AuthSession(7))

if __name__ == "__main__":
    unittest.main()
