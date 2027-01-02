"""Conservative public facts from one exact, revision-matched World Bank notice."""
from datetime import datetime
from decimal import Decimal
import re

_FLAGS = re.I
_OPEN_TYPES = {"Invitation for Bids", "Request for Quotations"}
_BID = r"(?:bids?|quotations?|tenders?)"
_NEGATED_ELECTRONIC = r"\belectronic\s+(?:bids?|bidding|submission)\s+(?:(?:will|shall)\s+not\s+be|(?:is|are)\s+not)\s+(?:permitted|accepted|allowed)\b"
_AFFIRMATIVE_ELECTRONIC = r"\belectronic\s+(?:bids?|bidding|submission)\s+(?:(?:will|shall)\s+be|is|are)\s+(?:permitted|accepted|allowed|required)\b"
_PHYSICAL_BIDS = rf"\b(?:sealed\s+{_BID}|{_BID}\s+(?:must|shall)\s+be\s+(?:hand[- ]delivered|delivered\s+in\s+person)|{_BID}\s+(?:must|shall)\s+be\s+deposited\s+in\s+the\s+(?:bid|tender)\s+box)\b"
_REQUIRED_SECURITY = rf"\b(?:all\s+)?{_BID}\s+(?:must|shall)\s+be\s+accompanied\s+by\s+(?:a\s+)?bid[- ]securing\s+declaration\b"
_NEGATIVE_SECURITY = r"\bbid[- ]securing\s+declaration\s+(?:is|was|will\s+be)\s+not\s+required\b"
_GUARANTEE = rf"\b{_BID}\s+(?:must|shall)\s+be\s+accompanied\s+by\s+(?:a\s+)?(?:tender|bid)\s+security\s*\(\s*in\s+(?:the|a)\s+form\s+of\s+(?:a\s+)?bank\s+guarantee\s*\)"
_NEGATIVE_GUARANTEE = r"\bbank\s+guarantee\s+(?:is|was|will\s+be)\s+not\s+required\b"
_AMOUNT_SZL = r"(?:SZL\s*|E\s*)([0-9]{1,9}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)\b(?![.,][0-9])"
_CLOSURE_CUE = r"\b(?:at|on)\s+or\s+before\b"
_CLOSING = re.compile(
    rf"\b{_BID}\s+must\s+be\s+(?:delivered|submitted)"
    rf"(?:(?!{_CLOSURE_CUE})[^.!?]){{0,140}}{_CLOSURE_CUE}\s+"
    r"([01]?\d|2[0-3])[:.]([0-5]\d)(?:\s*(am|pm|hours?|hrs?))?\s+on\s+"
    r"(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*,\s*)?"
    r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})\b", _FLAGS,
)


_SMALL = {name: index for index, name in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
)}
_TENS = {name: index * 10 for index, name in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2
)}


def _words_amount(words):
    tokens = re.findall(r"[a-z]+", words.casefold())
    if tokens[-2:] == ["emalangeni", "only"]:
        tokens = tokens[:-2]
    elif tokens[-1:] == ["emalangeni"]:
        tokens = tokens[:-1]
    else:
        return None
    tokens = [word for word in tokens if word != "and"]
    if not 1 <= len(tokens) <= 20:
        return None
    total = 0
    group = 0
    previous_scale = 10**12
    previous = ""
    for word in tokens:
        if word in _SMALL:
            number = _SMALL[word]
            if previous in _SMALL or (previous in _TENS and number not in range(1, 10)):
                return None
            group += number
        elif word in _TENS:
            if previous in _SMALL or previous in _TENS:
                return None
            group += _TENS[word]
        elif word == "hundred":
            if previous not in _SMALL or not 1 <= group <= 9:
                return None
            group *= 100
        elif word in ("thousand", "million"):
            scale = 1_000 if word == "thousand" else 1_000_000
            if not 0 < group < 1_000 or scale >= previous_scale:
                return None
            total += group * scale
            group = 0
            previous_scale = scale
        else:
            return None
        previous = word
    return total + group


def _money_with_words(pattern, text):
    figures = re.findall(pattern + r"\s*\(\s*([a-z ,\-]{3,110})\s*\)", text, _FLAGS)
    if not figures:
        return None, False
    approved = set()
    for digits, words in figures:
        value = Decimal(digits.replace(",", ""))
        if not 0 < value <= 999_999_999 or value != _words_amount(words):
            return None, True
        approved.add(value)
    if len(approved) != 1:
        return None, True
    return format(approved.pop().normalize(), "f"), False


def extract(text, *, expected_day=None, country=None):
    if not isinstance(text, str) or not text or len(text) > 250_000:
        return {}
    text = " ".join(text.split())
    out = {}
    closes = list(_CLOSING.findall(text))
    excludes_electronic = bool(re.search(_NEGATED_ELECTRONIC, text, _FLAGS))
    allows_electronic = bool(re.search(_AFFIRMATIVE_ELECTRONIC, text, _FLAGS))
    if excludes_electronic and not allows_electronic and re.search(_PHYSICAL_BIDS, text, _FLAGS):
        out["bid_submission_mode"] = "physical_only"
    elif not allows_electronic and closes and re.search(_PHYSICAL_BIDS, text, _FLAGS) and re.search(r"\btender box\b", text, _FLAGS):
        out["bid_submission_mode"] = "physical_submission_stated"

    declaration = bool(re.search(_REQUIRED_SECURITY, text, _FLAGS))
    guarantee = bool(re.search(_GUARANTEE, text, _FLAGS))
    if declaration and not guarantee and not re.search(_NEGATIVE_SECURITY, text, _FLAGS):
        out["bid_security_type"] = "declaration_required"
    if guarantee and not declaration and not re.search(_NEGATIVE_GUARANTEE, text, _FLAGS):
        out["bid_security_type"] = "bank_guarantee_required"

    # A bare E denotes emalangeni only for a source-confirmed Eswatini notice.
    if isinstance(country, str) and country.strip().upper() in {"ESWATINI", "SZ", "SWZ"}:
        document_fee, fee_conflict = _money_with_words(r"\bnon[- ]refundable\s+fee\s+of\s+" + _AMOUNT_SZL, text)
        guarantee_amount, _ = _money_with_words(_GUARANTEE + r"\s+of\s+" + _AMOUNT_SZL, text)
        if document_fee and re.search(r"\btender documents\b", text, _FLAGS):
            out["document_fee_szl"] = document_fee
        if fee_conflict and re.search(r"\btender documents\b", text, _FLAGS):
            out["document_fee_conflict"] = True
        if guarantee_amount and out.get("bid_security_type") == "bank_guarantee_required":
            out["bid_security_szl"] = guarantee_amount

    matches = set()
    for h, m, marker, raw in closes:
        hour = int(h)
        if marker.lower() in {"am", "pm"}:
            if not 1 <= hour <= 12:
                return out
            hour = hour % 12 + (12 if marker.lower() == "pm" else 0)
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                day = datetime.strptime(raw, fmt).date().isoformat()
                matches.add((day, f"{hour:02d}:{m}"))
                break
            except ValueError:
                continue
        else:
            return out
    if len(matches) == 1:
        day, clock = matches.pop()
        if expected_day is None or expected_day == day:
            out["bid_closing_time_local"] = clock
    return out


def customer_safe_terms(value):
    if not isinstance(value, dict):
        return {}
    out = {}
    if value.get("bid_submission_mode") in ("physical_only", "physical_submission_stated"):
        out["bid_submission_mode"] = value["bid_submission_mode"]
    if value.get("bid_security_type") in ("declaration_required", "bank_guarantee_required"):
        out["bid_security_type"] = value["bid_security_type"]
    clock = value.get("bid_closing_time_local")
    if isinstance(clock, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock):
        out["bid_closing_time_local"] = clock
    for key in ("document_fee_szl", "bid_security_szl"):
        amount = value.get(key)
        if isinstance(amount, str) and re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", amount) and Decimal(amount) > 0:
            out[key] = amount
    if value.get("document_fee_conflict") is True:
        out["document_fee_conflict"] = True
        out.pop("document_fee_szl", None)
    if out.get("bid_security_type") != "bank_guarantee_required":
        out.pop("bid_security_szl", None)
    return out


def _revision(row):
    notice_id = row.get("id") or row.get("opportunity_id")
    version = row.get("notice_version_no")
    date = row.get("submission_deadline_date")
    country = row.get("project_ctry_name") or row.get("buyer-country")
    if (not isinstance(notice_id, str) or not re.fullmatch(r"OP[0-9]{8}", notice_id)
            or row.get("notice_status") != "Published" or row.get("notice_type") not in _OPEN_TYPES
            or not re.fullmatch(r"[0-9]{1,4}", str(version))
            or not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", date)
            or not isinstance(country, str) or not re.fullmatch(r"[A-Za-z .'-]{1,70}", country)):
        return None
    return notice_id, str(version), date, country.strip().casefold()


def annotate(item, exact_notice, text):
    """Caller must already have checked the official endpoint and unique ID."""
    item.pop("source_world_bank_bid_terms", None)
    if item.get("source") != "WORLD_BANK":
        return
    identity = _revision(item)
    if not identity or identity != _revision(exact_notice):
        return
    notice, version, date, country = identity
    terms = customer_safe_terms(extract(text, expected_day=date[:10], country=country))
    if terms:
        item["source_world_bank_bid_terms"] = {
            "notice_id": notice, "notice_version": version, "deadline": date, "terms": terms,
        }


def customer_bid_terms(row):
    if (row.get("source") or row.get("source_name")) != "WORLD_BANK":
        return {}
    identity = _revision(row)
    fact = row.get("source_world_bank_bid_terms")
    if not identity or not isinstance(fact, dict) or set(fact) != {"notice_id", "notice_version", "deadline", "terms"}:
        return {}
    if identity[:3] != (fact["notice_id"], fact["notice_version"], fact["deadline"]):
        return {}
    terms = customer_safe_terms(fact["terms"])
    if identity[3] not in {"eswatini", "sz", "swz"}:
        terms.pop("document_fee_szl", None)
        terms.pop("document_fee_conflict", None)
        terms.pop("bid_security_szl", None)
    return terms
