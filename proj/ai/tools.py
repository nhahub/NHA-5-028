"""Allow-listed tools the AI may call.

SECURITY: no tool has a customer/account-owner argument. The customer is taken
from the server-side AuthSession at execution time. Unknown arguments - including
anything that looks like a customer ID - are rejected, not ignored.
"""
from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import date
from typing import Any, Dict, Optional

import banking.service as svc
from auth.session import AuthSession
from banking.categories import KIND_FILTERS
from banking.models import TransactionFilter
from exceptions import AuthenticationRequired, DataUnavailable

logger = logging.getLogger(__name__)

_KINDS = sorted(KIND_FILTERS)

_PAGE = {"type": "integer", "minimum": 1, "description": "Page number, starting at 1."}
_KIND = {"type": "string", "enum": _KINDS,
         "description": "Optional category: deposits/income = money in, spending = money out, "
                        "withdrawals = ATM, transfers, fees, card_payments, salary."}
_DATE = lambda d: {"type": "string", "description": f"{d} in YYYY-MM-DD format."}


def _tool(name, description, properties=None):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties or {},
                       "additionalProperties": False}}}


TOOL_SCHEMAS = [
    _tool("get_my_profile", "Get the logged-in customer's profile (name, city, country)."),
    _tool("get_my_accounts", "List the logged-in customer's accounts, 20 per page, with totals.",
          {"page": _PAGE}),
    _tool("get_my_transactions", "List the logged-in customer's transactions, newest first, "
          "10 per page. Optional category and date range.",
          {"page": _PAGE, "kind": _KIND, "start_date": _DATE("Start date"), "end_date": _DATE("End date")}),
    _tool("get_my_spending_summary", "Totals of the logged-in customer's money in/out per "
          "currency. Optional category and date range. Not an account balance.",
          {"kind": _KIND, "start_date": _DATE("Start date"), "end_date": _DATE("End date")}),
    _tool("get_my_credit_score", "Get the logged-in customer's risk score and risk tier."),
    _tool("get_my_balance", "Explain whether account balances are available."),
]

_ALLOWED_ARGS = {t["function"]["name"]: set(t["function"]["parameters"]["properties"])
                 for t in TOOL_SCHEMAS}


@dataclass
class Block:
    """Structured data for the UI to render as cards/tables."""
    kind: str
    data: Any
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResult:
    payload: Dict[str, Any]
    block: Optional[Block] = None
    auth_required: bool = False


def _plain(obj: Any) -> Any:
    if is_dataclass(obj) and not isinstance(obj, type):
        return {k: _plain(v) for k, v in asdict(obj).items()}
    if isinstance(obj, list):
        return [_plain(x) for x in obj]
    return obj


def _page_payload(page) -> Dict[str, Any]:
    return {"items": _plain(page.items), "page": page.page, "total_pages": page.total_pages,
            "total_items": page.total_items, "page_size": page.page_size}


def _build_filter(args: Dict[str, Any]) -> TransactionFilter:
    direction, types = None, ()
    if args.get("kind"):
        if args["kind"] not in KIND_FILTERS:
            raise ValueError("Unknown transaction category.")
        direction, types = KIND_FILTERS[args["kind"]]
    def parse(key):
        value = args.get(key)
        return date.fromisoformat(value) if value else None
    return TransactionFilter(parse("start_date"), parse("end_date"), direction, types)


def _page_arg(args: Dict[str, Any]) -> int:
    page = args.get("page", 1)
    if isinstance(page, bool) or not isinstance(page, int):
        raise ValueError("Page must be an integer.")
    return page


def execute_tool(name: str, args: Optional[Dict[str, Any]], session: Optional[AuthSession]) -> ToolResult:
    """Run one tool. Never raises; failures become structured results."""
    args = args if isinstance(args, dict) else {}
    if name not in _ALLOWED_ARGS:
        return ToolResult({"status": "error", "message": "Unknown tool."})
    unexpected = set(args) - _ALLOWED_ARGS[name]
    if unexpected:
        logger.warning("Rejected tool call with unexpected arguments")
        return ToolResult({"status": "error",
                           "message": "Invalid arguments. Customer identity comes from the login session only."})
    try:
        if name == "get_my_profile":
            p = svc.get_profile(session)
            return ToolResult({"status": "ok", "profile": _plain(p)}, Block("profile", p))
        if name == "get_my_accounts":
            page = svc.get_accounts_page(session, _page_arg(args), 20)
            return ToolResult({"status": "ok", **_page_payload(page)}, Block("accounts", page))
        if name == "get_my_transactions":
            flt = _build_filter(args)
            page = svc.get_transactions_page(session, _page_arg(args), 10, flt)
            return ToolResult({"status": "ok", **_page_payload(page)},
                              Block("transactions", page, {"filter": flt}))
        if name == "get_my_spending_summary":
            rows = svc.get_transaction_summary(session, _build_filter(args))
            return ToolResult({"status": "ok", "rows": _plain(rows)}, Block("summary", rows))
        if name == "get_my_credit_score":
            cs = svc.get_credit_score(session)
            return ToolResult({"status": "ok", "fields": _plain(cs.fields),
                               "note": "This is a risk score and tier, not a bureau credit score."},
                              Block("credit_score", cs))
        if name == "get_my_balance":
            msg = svc.get_balance_info(session)
            return ToolResult({"status": "unavailable", "message": msg}, Block("note", msg))
    except AuthenticationRequired:
        return ToolResult({"status": "auth_required",
                           "message": "The user must log in before this information can be shown."},
                          auth_required=True)
    except DataUnavailable as exc:
        return ToolResult({"status": "unavailable", "message": str(exc)})
    except ValueError as exc:
        return ToolResult({"status": "invalid_arguments", "message": str(exc)})
    except Exception as exc:  # DB down etc. - log the type only, never data
        logger.error("Tool failed: %s", type(exc).__name__)
        return ToolResult({"status": "service_error",
                           "message": "The banking service is temporarily unavailable."})
    return ToolResult({"status": "error", "message": "Unhandled tool."})
