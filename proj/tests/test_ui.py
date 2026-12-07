import unittest
from datetime import datetime
from types import SimpleNamespace as NS
from unittest import mock
from tests import conftest_stubs  # noqa
from auth.session import AuthSession
from banking.models import Account, Page
from ai.tools import Block
from exceptions import AuthenticationRequired
from ui import state, components, chat


class SS(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v
    def update_attr(self, **kw): self.update(kw)


class FakeSt:
    def __init__(self):
        self.session_state = SS()
        self.html = []
    def markdown(self, html, **kw): self.html.append(html)
    def info(self, *a, **k): pass
    def columns(self, spec):
        btn = NS(button=lambda *a, **k: None, markdown=lambda h, **k: self.html.append(h))
        return [btn for _ in spec]


class StateTests(unittest.TestCase):
    def setUp(self):
        self.st = FakeSt()
        p = mock.patch.object(state, "st", self.st); p.start(); self.addCleanup(p.stop)
        state.init_state()

    def test_init_creates_chat(self):
        ss = self.st.session_state
        self.assertIn(ss.current_id, ss.conversations); self.assertIsNone(ss.session)

    def test_new_chat_reuses_empty(self):
        before = self.st.session_state.current_id
        state.new_chat()
        self.assertEqual(self.st.session_state.current_id, before)

    def _login_with_chats(self):
        ss = self.st.session_state
        ss.session, ss.profile = AuthSession(7), object()
        public_id = ss.current_id
        ss.conversations[public_id]["messages"].append({"role": "user", "content": "hi", "blocks": []})
        state.new_chat(force=True)
        private_id = ss.current_id
        ss.conversations[private_id].update(private=True, messages=[{"role": "assistant", "content": "x", "blocks": [1]}])
        return public_id, private_id

    def test_logout_clears_session_and_private_chats(self):
        public_id, private_id = self._login_with_chats()
        ss = self.st.session_state
        state.logout()
        self.assertIsNone(ss.session); self.assertIsNone(ss.profile)
        self.assertIn(public_id, ss.conversations); self.assertNotIn(private_id, ss.conversations)
        self.assertIn(ss.current_id, ss.conversations)
        self.assertFalse(any(c["private"] for c in ss.conversations.values()))
        self.assertEqual(ss.flash[0], "success")

    def test_expiry_clears_everything_sensitive(self):
        _, private_id = self._login_with_chats()
        ss = self.st.session_state
        ss.pending_after_login, ss.replay = "q", "q"
        ss.session = AuthSession(7, now=0, idle_timeout=1, absolute_timeout=2)
        state.check_session_expiry()
        self.assertIsNone(ss.session); self.assertNotIn(private_id, ss.conversations)
        self.assertIsNone(ss.pending_after_login); self.assertIsNone(ss.replay)
        self.assertEqual(ss.flash[0], "warning")

    def test_valid_session_not_expired(self):
        self.st.session_state.session = AuthSession(7)
        state.check_session_expiry()
        self.assertIsNotNone(self.st.session_state.session)


class ComponentTests(unittest.TestCase):
    def test_database_text_is_escaped(self):
        fake = FakeSt()
        evil = Account(7, 1, "<script>alert(1)</script>", "USD", True, "<img onerror=x>", 5.0)
        with mock.patch.object(components, "st", fake):
            components.render_accounts(Page([evil], 1, 20, 1), "k", None)
        html = " ".join(fake.html)
        self.assertNotIn("<script>", html); self.assertNotIn("<img", html)
        self.assertIn("&lt;script&gt;", html)

    def test_pager_shows_totals(self):
        fake = FakeSt()
        acct = Account(7, 1, "Savings", "USD", True, "Open", None)
        with mock.patch.object(components, "st", fake):
            components.render_accounts(Page([acct], 2, 20, 1950), "k", lambda d: None)
        self.assertIn("Page 2 of 98", " ".join(fake.html)); self.assertIn("1,950 total", " ".join(fake.html))


class PaginationCallbackTests(unittest.TestCase):
    def setUp(self):
        self.st = FakeSt()
        for mod in (state, chat):
            p = mock.patch.object(mod, "st", self.st); p.start(); self.addCleanup(p.stop)
        state.init_state()
        ss = self.st.session_state
        ss.session = AuthSession(7)
        page = Page([], 1, 20, 100)
        state.current_chat()["messages"].append({"role": "assistant", "content": "", "blocks": [Block("accounts", page)]})

    def test_next_uses_session_not_block_data(self):
        new_page = Page([], 2, 20, 100)
        with mock.patch.object(chat.svc, "get_accounts_page", return_value=new_page) as m:
            chat.go_to_page(0, 0, 1)
        args = m.call_args[0]
        self.assertIsInstance(args[0], AuthSession); self.assertEqual(args[1:], (2, 20))
        self.assertEqual(state.current_chat()["messages"][0]["blocks"][0].data.page, 2)

    def test_expired_during_paging_logs_out(self):
        with mock.patch.object(chat.svc, "get_accounts_page", side_effect=AuthenticationRequired("x")):
            chat.go_to_page(0, 0, 1)
        self.assertIsNone(self.st.session_state.session)

    def test_db_error_shows_message_and_keeps_page(self):
        with mock.patch.object(chat.svc, "get_accounts_page", side_effect=RuntimeError("down")):
            chat.go_to_page(0, 0, 1)
        self.assertEqual(self.st.session_state.flash[0], "error")
        self.assertEqual(state.current_chat()["messages"][0]["blocks"][0].data.page, 1)


if __name__ == "__main__":
    unittest.main()
