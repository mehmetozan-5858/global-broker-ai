"""Allowlisted World Bank notice metadata, never prices extracted from prose."""
from decimal import Decimal, InvalidOperation
import re

_FIELDS = {"notice_id", "notice_version", "deadline", "estimated_budget", "budget_currency"}
_OPEN_NOTICES = {"Invitation for Bids", "Request for Quotations"}


def _identity(row):
    notice = row.get("id") or row.get("opportunity_id")
    version = row.get("notice_version_no")
    if type(version) is int:
        version = str(version)
    if not isinstance(notice, str) or not re.fullmatch(r"OP[0-9]{8}", notice):
        return None
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,4}", version):
        return None
    if row.get("notice_type") not in _OPEN_NOTICES or row.get("notice_status") != "Published":
        return None
    deadline = row.get("submission_deadline_date")
    if not isinstance(deadline, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", deadline):
        return None
    return notice, version, deadline


def _money(amount, currency):
    if type(amount) is int:
        amount = str(amount)
    if not isinstance(amount, str) or not re.fullmatch(r"[0-9]{1,13}(?:\.[0-9]{1,4})?", amount):
        return None
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency) or currency in {"XXX", "XTS"}:
        return None
    try:
        if Decimal(amount) <= 0:
            return None
    except InvalidOperation:
        return None
    return {"estimated_budget": amount, "budget_currency": currency}


def estimate_from_official_search(notice):
    """Called only for records returned by the official World Bank search API."""
    identity = _identity(notice)
    values = _money(notice.get("bid_estimate_amount"), notice.get("bid_currency_code"))
    if identity and values:
        return dict(values, notice_id=identity[0], notice_version=identity[1], deadline=identity[2])
    return None


def customer_estimate(row):
    """Revalidate before exposing a persisted estimate to the customer view."""
    if (row.get("source") or row.get("source_name")) != "WORLD_BANK":
        return None
    identity = _identity(row)
    fact = row.get("world_bank_notice_estimate")
    if (
        identity and isinstance(fact, dict) and set(fact) == _FIELDS
        and (fact.get("notice_id"), fact.get("notice_version"), fact.get("deadline")) == identity
    ):
        return _money(fact.get("estimated_budget"), fact.get("budget_currency"))
    return None
