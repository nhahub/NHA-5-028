"""Rule-based fallback used when no OpenAI key is set or the API fails.

It uses the SAME tool executor, so authentication rules are identical.
Public knowledge answers are generic and make no claims about this bank's products.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from ai.tools import Block, execute_tool
from auth.session import AuthSession

AUTH_MSG = ("I can help with that, but I need to verify your identity first. "
            "Please log in with your Customer ID and password.")

_DEFINITIONAL = re.compile(
    r"^\s*(what is|what's|what are|what does|explain|define|how (do|does|can|to)|"
    r"difference between|tell me about)\b", re.I)

# (pattern, answer, allowed even when the message says 'my')
_KB: List[Tuple[str, str, bool]] = [
    (r"difference.*(current|checking).*savings|savings.*(vs|versus).*(current|checking)",
     "A **current (checking) account** is for everyday spending and payments, usually with "
     "easy access and little or no interest. A **savings account** is for setting money aside "
     "and typically earns interest, often with limits on withdrawals.", False),
    (r"\bsavings account", "A **savings account** helps you set money aside and usually earns "
     "interest. It is meant for money you don't need day to day, and may limit how often you "
     "can withdraw.", False),
    (r"\bcurrent account|\bchecking account", "A **current (checking) account** is for everyday "
     "banking: receiving salary, paying bills, card payments and transfers.", False),
    (r"\btransfers?\b.*\bwork|how.*\btransfer", "A **bank transfer** moves money from one account "
     "to another. You provide the recipient's details and an amount; the bank debits your "
     "account and credits theirs. Timing depends on the transfer type and the banks involved.", False),
    (r"\batm withdrawal|what.*\batm\b", "An **ATM withdrawal** means taking cash out of your account "
     "at a cash machine. It is recorded as a debit, and some banks charge fees for certain machines.", False),
    (r"credit scores?", "A **credit score** is a number lenders use to estimate how reliably you "
     "repay debt. It is typically based on payment history, amounts owed, length of credit history "
     "and new credit.", False),
    (r"protect|secure|fraud|scam|safe", "To protect your account: never share your password or "
     "one-time codes, use a unique strong password, be wary of unexpected calls, emails or links "
     "asking for details, check your transactions regularly, and report anything suspicious "
     "to your bank straight away.", True),
    (r"services.*(offer|provide)|what.*(bank|you).*(offer|do)",
     "I can explain general banking topics, and after you log in I can show your accounts, "
     "transactions, spending totals and risk score.", False),
]


def _reply(text, blocks=None, auth=False):
    from ai.orchestrator import AssistantReply
    return AssistantReply(text=text, blocks=blocks or [], auth_required=auth, used_fallback=True)


def _kind(text: str) -> Optional[str]:
    for pattern, kind in ((r"deposit|income|received", "deposits"), (r"withdraw|atm", "withdrawals"),
                          (r"transfer", "transfers"), (r"\bfees?\b", "fees"),
                          (r"card payment", "card_payments"), (r"salary", "salary"),
                          (r"spen[dt]|spending|expenses?", "spending")):
        if re.search(pattern, text):
            return kind
    return None


def respond(message: str, session: Optional[AuthSession]):
    text = message.lower().strip()
    personal = bool(re.search(r"\b(my|mine|me|i)\b", text))

    if re.match(r"^\s*(hello|hi|hey|good (morning|afternoon|evening))\b", text):
        return _reply("Hello! Welcome to your banking assistant. How can I help you today?")

    for pattern, answer, even_if_personal in _KB:
        if re.search(pattern, text) and (even_if_personal or not re.search(r"\bmy\b", text)) \
                and (_DEFINITIONAL.match(text) or not personal or even_if_personal):
            return _reply(answer)

    tool, args, label = None, {}, ""
    if re.search(r"credit score|risk", text) and personal:
        tool, label = "get_my_credit_score", "Here is your risk score information."
    elif re.search(r"\bbalance\b", text) and personal:
        tool, label = "get_my_balance", ""
    elif re.search(r"profile|my name|my details|who am i", text):
        tool, label = "get_my_profile", "Here is your profile."
    elif re.search(r"how much|total|spent|spend|spending", text) and personal:
        tool, label = "get_my_spending_summary", "Here are your totals (not an account balance)."
        k = _kind(text); args = {"kind": k} if k else {}
    elif re.search(r"transaction|activity|history|deposit|withdraw|transfer|payment|\bfees?\b", text) and personal:
        tool, label = "get_my_transactions", "Here are your latest transactions."
        k = _kind(text); args = {"kind": k} if k else {}
    elif re.search(r"\baccounts?\b", text) and personal and not _DEFINITIONAL.match(text.replace("my", "")) \
            or re.search(r"\b(my|show).*\baccounts?\b", text):
        tool, label = "get_my_accounts", "Here are your accounts."

    if tool is None:
        return _reply("I can answer general banking questions, and once you're logged in I can show "
                      "your accounts, transactions, spending totals and risk score. "
                      "Try: **Show me my recent transactions**.")

    result = execute_tool(tool, args, session)
    if result.auth_required:
        return _reply(AUTH_MSG, auth=True)
    if result.payload.get("status") != "ok" or result.block is None:
        return _reply(result.payload.get("message", "That information isn't available right now."))
    return _reply(label, [result.block])
