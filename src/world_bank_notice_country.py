"""Recover explicit procurement-header countries from exact World Bank notices."""
import re
import unicodedata

from src.portal_country_codes import ISO_ALPHA3_TO_ALPHA2

# Fixed canonical labels only. Unrecognized or regional labels remain unknown.
_CODES = {
    "angola": "AO", "armenia": "AM", "brazil": "BR", "brasil": "BR",
    "eswatini": "SZ", "ethiopia": "ET", "ethiopie": "ET", "india": "IN",
    "inde": "IN", "kenya": "KE", "madagascar": "MG", "malawi": "MW",
    "marshall islands": "MH", "mozambique": "MZ", "mocambique": "MZ", "nepal": "NP",
    "nigeria": "NG", "pakistan": "PK", "senegal": "SN", "tanzania": "TZ",
    "tanzanie": "TZ", "uganda": "UG", "ouganda": "UG", "zambia": "ZM",
    "zambie": "ZM", "zimbabwe": "ZW",
}
_HEADER = re.compile(
    r"\b(?:country|pais|pays)\s*:\s*([^:]{1,65}?)\s+"
    r"(?:name\s+of\s+(?:the\s+)?project|project\s+name|"
    r"nome\s+do\s+projec?t[o]|nom\s+du\s+projet)\s*:", re.I)
_ISO2 = set(ISO_ALPHA3_TO_ALPHA2.values())


def _fold(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(c))


def annotate(item, official, text):
    """Called only after exact-ID search endpoint and notice revision checks."""
    if (
        item.get("source") != "WORLD_BANK" or not re.fullmatch(r"OP[0-9]{8}", str(item.get("id")))
        or item.get("id") != official.get("id")
        or item.get("notice_status") != "Published" or official.get("notice_status") != "Published"
        or any(not item.get(k) or str(item[k]) != str(official.get(k)) for k in
               ("notice_version_no", "submission_deadline_date"))
        or any(item.get(k) for k in ("buyer-country", "country_code", "buyer_country_code",
                                     "country_name", "project_ctry_name", "country"))
    ):
        return
    values = {_fold(v.strip()) for v in _HEADER.findall(_fold(" ".join(text.split())))}
    if len(values) != 1:
        return
    label = values.pop()
    code = _CODES.get(label)
    if not code and label.upper() in _ISO2:
        code = label.upper()
    if not code:
        return
    item["buyer-country"] = code
    item["country_code"] = code
    fields = item.setdefault("world_bank_source_fields", {})
    if isinstance(fields, dict):
        fields["country"] = "official_notice_country_header"
