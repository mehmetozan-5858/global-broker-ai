"""Turn source text into a readable, admin-only brief without completing evidence gates."""
from src.ted_828220_review import REVIEW
from src.ted_source_snapshot import NOTICES
import re

_CODE_TAIL = re.compile(r"\s*\.?\s*Kategori\s*/\s*ürün grubu\s*:.*$", re.I | re.S)
_CPV = re.compile(r"\d{8}(?:-\d)?")
_GENERIC = re.compile(r"^(?:makine\s*/\s*ekipman|medikal ürün|uluslararası satın alma talebi|fiziksel ürün|atölye ekipmanı)(?:\s+alımı)?[.!]?$", re.I)


def _texts(value):
    if isinstance(value, str):
        value = " ".join(value.split())
        if value:
            yield value
    elif isinstance(value, (list, tuple, dict)):
        for child in (value.values() if isinstance(value, dict) else value):
            yield from _texts(child)


def _first(value):
    return next(_texts(value), "")


def _useful(value):
    return bool(value and not all(_CPV.fullmatch(token) for token in re.split(r"[\s,;/·]+", value.strip(" ,;/·"))) and not _GENERIC.fullmatch(value))


def _lot(row):
    fields = row.get("fields")
    if not isinstance(fields, dict):
        return None
    lot_id = row.get("lot_id")
    if not isinstance(lot_id, str) or not re.fullmatch(r"LOT-[\w-]{1,80}", lot_id):
        return None
    result = {"id": lot_id}
    for key in ("product", "description", "quantity", "deadline", "delivery_city", "delivery_country", "estimated_budget"):
        fact = fields.get(key)
        if not isinstance(fact, dict):
            continue
        value = _first(fact.get("value"))[:600]
        if value:
            suffix = _first(fact.get("unit") or fact.get("currency"))[:15] if key in ("quantity", "estimated_budget") else ""
            label = {"delivery_city":"city", "delivery_country":"country", "estimated_budget":"budget"}.get(key,key)
            result[label] = (value + " " + suffix).strip()
    return result


def build_procurement_brief(row):
    # A reviewed brief enriches display only; never overwrite commercial or notice gates.
    if (row.get("source") == "TED" and
        row.get("publication-number") == "828220-2026" and
        row.get("form-type") == "competition"):
        return REVIEW
    native = _first(row.get("title_original") or row.get("notice-title"))[:270]
    localized = _first(row.get("title_tr"))
    title = localized if _useful(localized) else native or localized
    clean = _CODE_TAIL.sub("", _first(row.get("demand_summary_tr") or row.get("detail_tr"))).strip(" .")
    details = list(dict.fromkeys(x[:600] for x in _texts(row.get("description-lot") or row.get("detail_original") or row.get("description")) if _useful(x)))
    number = row.get("publication-number")
    snapshot = NOTICES.get(number) if row.get("source") == "TED" and isinstance(number, str) else None
    if snapshot and snapshot["form_type"] != row.get("form-type"):
        snapshot = None
    raw_lots = row.get("ted_lots")
    lots = [x for r in raw_lots[:100] if isinstance(r, dict) and (x := _lot(r)) is not None] if isinstance(raw_lots, list) else []
    clean = clean if _useful(clean) and clean.lower() != title.lower() else ""
    brief = {"title":title, "summary":clean or (details[0] if len(details) == 1 else native or ""),
             "source_details":details[:60] if not lots and (len(details)>1 or (clean and details and clean != details[0])) else [],
             "lots":lots}
    if snapshot:
        if not _useful(localized) and snapshot["title"]:
            brief["title"] = snapshot["title"]
        if not clean and snapshot["description"]:
            brief["summary"] = snapshot["description"]
        if not lots:
            brief["lots"] = snapshot["lots"]
            lots = snapshot["lots"]
        brief["source_url"] = snapshot["source_url"]
        brief["review_scope"] = ("Resmî TED belgesi okundu; özgün dildeki kalemler gösteriliyor. "
                                 "İhale eklerinin eksiksiz okunduğu anlamına gelmez.")
    line_items = row.get("source_line_items")
    if not lots and isinstance(line_items, list) and isinstance(row.get("source_line_items_evidence"), dict):
        brief["source_items"] = [{"product":_first(x.get("product") or x.get("description"))[:450],
                                  "quantity":_first(x.get("quantity"))[:80],
                                  "unit":_first(x.get("unit"))[:40]} for x in line_items[:100]
                                 if isinstance(x, dict) and _first(x.get("product") or x.get("description"))]
    return brief
