"""Customer-safe procurement facts. Never project raw tender text or buyer links."""
from decimal import Decimal
import re

from src.reviewed_world_bank_dossiers import reviewed_world_bank_dossier
from src.ted_828220_review import REVIEW
from src.ted_source_snapshot import NOTICES

# Only neutral, reviewer-checked descriptions. Source titles can name the buyer
# and must not go through directly, nor should raw IDs, documents or contacts.
_NAMES = {
    "828186-2026": ("İlaç tedariki", ("İvosidenib",)),
    "828187-2026": ("Çeşitli gıda ürünleri", (
        "Gıda iyileştiricileri", "Tatlı toz kırmızı biber", "Lor peyniri", "Telemea tipi salamura peynir",
        "Yarım domuz karkası", "Domuz sucukları", "Patates", "Soğan", "Kekik", "Sosis", "Defne yaprağı",
        "%2,8 yağlı yoğurt (175 g ambalaj)", "En az %1,8 yağlı UHT süt", "Selamotu yaprağı", "Dereotu",
        "Elma", "Havuç", "Yumurta", "Yarı beyaz ekmek", "Tavuk ezmesi", "Kök maydanoz", "Öğütülmüş karabiber",
        "Sırtsız tavuk budu", "Domuz salamı", "Tuz", "Tarhun", "Kök kereviz", "Sarımsak", "Taze lahana")),
    "828197-2026": ("Diş hekimliği artikülatörleri ve yedek parçaları", ("Diş hekimliği artikülatörleri ve ilgili parçalar",)),
    "828200-2026": ("Yemekhane için gıda ürünleri", (
        "Sebze ve meyve", "İşlenmiş et ürünleri", "Kanatlı eti, balık ve yumurta", "Sığır ve domuz eti",
        "Süt ürünleri", "Ekmek ve pastane ürünleri", "Temel gıda ürünleri", "Tatlılar ve içecekler")),
    "828209-2026": ("Soğutma sisteminin yenilenmesi", ("Fanlı kuru soğutucu değişimi ve ilgili soğutma devresinin yenilenmesi",)),
    "828212-2026": ("Eğitim mobilyası alımı", ("Eğitim mobilyaları", "Yeni bina için eğitim mobilyaları")),
    # Official notice does not identify the products by lot. Keep the names absent.
    "828213-2026": ("Mekanik, mekatronik ve elektromekanik ekipmanı", (None, None, None)),
    "828220-2026": ("Atölye ve mesleki eğitim ekipmanı", tuple(x["product"] for x in REVIEW["lots"])),
}

_REPROJECTED_IDS = {
    "gb_48421777c973eda88bb5a824a7021496": "828186-2026",
    "gb_99ece9d420224e3ca130fc7fcdd89ed8": "828187-2026",
    "gb_8db8e7a15461550a38de99faa60ce529": "828197-2026",
    "gb_f42d60b64a1ea80cccf6d8e056c67df0": "828200-2026",
    "gb_1b2aea30f30f2e8533a31039e6aaf59e": "828209-2026",
    "gb_51f7f006659a82e9ffe81e449e7cbf21": "828212-2026",
    "gb_0406b3d36ef986d900bfeb389788c70d": "828213-2026",
    "gb_9abdf6093b1978ac0c9c8933d68e4574": "828220-2026",
}

_UNITS = {
    "ea": "adet", "each": "adet", "pcs": "adet", "pc": "adet", "c62": "adet", "adet": "adet",
    "kg": "kg", "kgm": "kg", "tne": "ton", "ton": "ton", "m": "m", "mtr": "m",
    "ltr": "litre", "litre": "litre", "l": "litre", "set": "set",
}


def quantity_fact(value, unit=None):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return None
    match = re.fullmatch(r"([0-9]{1,12}(?:\.[0-9]{1,6})?)(?:\s+([A-Za-z0-9]{1,8}))?", str(value).strip())
    if not match or Decimal(match[1]) <= 0:
        return None
    raw_unit = unit if isinstance(unit, str) and unit else match[2]
    label = _UNITS.get((raw_unit or "").lower())
    if raw_unit and label is None:
        return None
    return match[1] + (f" {label}" if label else "")


def _lot_budget(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,4})? [A-Z]{3}", value):
        number, _ = value.split()
        if Decimal(number) > 0:
            return value
    return None


def _date(value):
    from datetime import date
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


# Matched directly against the official World Bank notice JSON on 2026-12-13.
# These are described product groups, not an assertion about lot numbering.
_WORLD_BANK = {
    "OP00481692": ("Majuro ve Ebeye için ağ altyapısı ekipmanı", (), "2027-01-13"),
    "OP00483345": ("Gümrük için yapay zekâ ve makine öğrenmesi yönetim sistemi", (), "2027-01-12"),
    "OP00483699": ("Laboratuvar ekipmanı, reaktifler ve temel laboratuvar sarf malzemeleri", ("Laboratuvar ekipmanı","Reaktifler","Laboratuvar sarf malzemeleri"), "2027-01-11"),
    "OP00483741": ("Aşı tedariki ve teslimatı", (), "2027-01-15"),
    "OP00485460": ("İş güvenliği malzemeleri ve el aletleri", ("İş güvenliği malzemeleri","El aletleri"), "2027-01-11"),
    "OP00485464": ("İş güvenliği malzemeleri ve el aletleri", ("İş güvenliği malzemeleri","El aletleri"), "2027-01-11"),
    "OP00485936": ("Parazit kontrolü için ilaç, enjeksiyon ve tıbbi sarf malzemeleri", ("Parazit karşıtı ilaçlar","Enjeksiyon ürünleri","Tıbbi sarf malzemeleri"), "2027-01-11"),
    "OP00486187": ("Mobilya ve donanım tedariki, imalat ve mekân yenileme", ("Mobilya ve donanım","İmalat ve mekân yenileme"), "2027-01-28"),
}


def malawi_scope_revision_changed(row, opportunity_id):
    expected_deadline = {"OP00484178": "2027-01-18T00:00:00Z",
                         "OP00487375": "2027-01-29T00:00:00Z",
                         "OP00487381": "2027-01-29T00:00:00Z",
                         "OP00487571": "2027-01-18T00:00:00Z"}.get(opportunity_id)
    if not expected_deadline or (row.get("source") or row.get("source_name")) != "WORLD_BANK":
        return False
    status = row.get("notice_status")
    version = row.get("notice_version_no")
    deadline = row.get("submission_deadline_date")
    return (row.get("reviewed_scope_stale") is True
            or (status is not None and status != "Published")
            or (version is not None and str(version) != "1")
            or (deadline is not None and deadline != expected_deadline))


# TED 828133-2026, buyer profile Z2026-064791. The TED Search arrays
# are ordered 1/3/2; use reviewed lot identities, never size/index guesses.
_OSTROV_PUBLICATION = "828133-2026"
_OSTROV_ID = "gb_48d76f699c8d07f7da6add929ed1710b"
_OSTROV_ITEMS = (
    (1, "Nakil sedyesi", 1), (1, "Duş sedyesi", 1), (1, "Rehabilitasyon sedyesi", 10),
    (2, "Sürgü yıkama cihazı", 2),
    (3, "Denge ve stabilite eğitim sistemi", 1), (3, "Taşınabilir elektroterapi cihazı", 1),
    (3, "Kombine rehabilitasyon cihazı", 1), (3, "Manyetoterapi cihazı", 1),
    (3, "Lenf drenaj cihazı", 1), (3, "Diz ve kalça için motorlu eklem hareket cihazı", 2),
    (3, "Üst ve alt uzuv egzersiz cihazı", 2),
)


def _ostrov_scope(row, opportunity_id, context, number):
    if (number or (_OSTROV_PUBLICATION if opportunity_id == _OSTROV_ID and row.get("buyer_masked") is True else None)) != _OSTROV_PUBLICATION:
        return None
    if (context.get("form_type") != "competition" or context.get("research_only") is True
            or row.get("competition-termination-proc") not in (None, False)):
        return None
    ids = row.get("identifier-lot")
    if ids is not None and (not isinstance(ids, list) or sorted(str(x) for x in ids) != ["LOT-0001", "LOT-0002", "LOT-0003"]):
        return None
    cutoffs = row.get("deadline-receipt-tender-date-lot")
    if cutoffs is not None and cutoffs != ["2026-12-29+01:00"] * 3:
        return None
    return {
        "title": "Rehabilitasyon sedyeleri, sürgü yıkama ve fizik tedavi ekipmanı",
        "basis": "reviewed_notice",
        "item_kind": "scope_groups",
        "scope_summary": "3 lot · 11 ürün kalemi",
        "deadline": "29 Aralık 2026, 10.00 (Çekya, UTC+1)",
        "total_estimate": "3.850.000 CZK (KDV hariç toplam ihale tahmini; birim fiyat değil)",
        "delivery_summary": "Çekya; kesin teslim adresi ve süresi bu incelemede doğrulanmadı.",
        "review_note": "Lot tahminleri: Lot 1: 740.000 CZK; Lot 2: 480.000 CZK; Lot 3: 2.630.000 CZK. Teknik uygunluk ve güncel ihale ekleri ayrıca doğrulanmalı.",
        "items": [{"index": i, "lot": lot, "product": product, "quantity": f"{qty} adet"}
                  for i, (lot, product, qty) in enumerate(_OSTROV_ITEMS, 1)],
    }


def _slovenia_scope(row, opportunity_id, context, number):
    # Official TED Search ACTIVE/latest, reviewed competition 868439-2026.
    stable_id = "gb_c477aeda79d702cd03a9c724c40441a7"
    if opportunity_id != stable_id or context.get("form_type") != "competition" or context.get("research_only") is True:
        return None
    if number is not None or row.get("publication-number") is not None:
        if (number != "868439-2026"
                or row.get("procedure-identifier") != "946b803a-91eb-4bed-8d9b-92a45263fe26"
                or row.get("competition-termination-proc") is not False
                or row.get("identifier-lot") != [f"LOT-{i:04d}" for i in range(1, 9)]
                or row.get("deadline-receipt-tender-date-lot") != ["2027-01-06+01:00"] * 8):
            return None
    elif row.get("buyer_masked") is not True:
        return None
    names = (
        "Makinede bulaşık yıkama ve durulama ürünleri",
        "Mutfak hijyen ürünleri",
        "Buharlı konveksiyon fırınları için katı ve sıvı temizleme ve durulama ürünleri",
        "Zemin koruma ürünleri",
        "Temizlik keçeleri",
        "Temizlik bezleri",
        "Diğer temizlik ürünleri",
        "Dozaj sistemli temizlik ürünleri",
    )
    return {
        "title": "Temizlik ürünleri ve gereçleri",
        "basis": "reviewed_notice",
        "item_kind": "scope_groups",
        "scope_summary": "8 lot · miktar ve lot bütçeleri doğrulanmadı",
        "deadline": "6 Ocak 2027 (Slovenya)",
        "delivery_summary": "Slovenya; kesin teslim yeri ve süresi doğrulanmadı.",
        "review_note": "Güncel resmî ilanın ürün grupları Türkçeleştirildi. Adet, bütçe, teknik uygunluk ve ihale ekleri bu incelemede doğrulanmadı.",
        "items": [{"index": i, "lot": i, "product": name} for i, name in enumerate(names, 1)],
    }


def matches_malawi_transformer_notice(row, opportunity_id):
    """Match the published notice before applying its country and reviewed table."""
    return (
        opportunity_id == "OP00487869"
        and (row.get("source") or row.get("source_name")) == "WORLD_BANK"
        and row.get("project_id") == "P502464"
        and row.get("notice_status") == "Published"
        and row.get("noticedate") == "16-Dec-2026"
        and str(row.get("notice_version_no") or "1") == "1"
        and (row.get("bid_reference_no") or "MW-ESCOM-561435-GO-RFB") == "MW-ESCOM-561435-GO-RFB"
        and row.get("submission_deadline_date") == "2027-01-18T00:00:00Z"
        and not row.get("reviewed_scope_stale")
        and all(
            not row.get(key) or str(row[key]).strip().upper() in {"MW", "MWI", "MALAWI"}
            for key in ("buyer-country", "country_code", "country_name", "project_ctry_name", "country")
        )
    )


_ESWATINI_REFERENCE = {
    "OP00487922": ("SZ-MOET-576885-GO-RFB", "mathematics"),
    "OP00487927": ("SZ-MOET-576891-GO-RFB", "siswati"),
}


def _matches_eswatini_print_notice(row, opportunity_id):
    reference, term = _ESWATINI_REFERENCE[opportunity_id]
    # The public masked projection omits reference/version fields.
    return (
        row.get("project_id") == "P173151"
        and row.get("notice_status") == "Published"
        and row.get("notice_type") == "Invitation for Bids"
        and row.get("noticedate") == "16-Dec-2026"
        and row.get("submission_deadline_date") == "2027-01-29T00:00:00Z"
        and str(row.get("notice_version_no") or "1") == "1"
        and (row.get("bid_reference_no") or reference) == reference
        and re.search(rf"\b{term}\b", str(row.get("title_original", "")).casefold()) is not None
        and not row.get("reviewed_scope_stale")
        and all(
            not row.get(k) or str(row[k]).strip().upper() in {"SZ", "SWZ", "ESWATINI"}
            for k in ("buyer-country", "country_code", "country_name", "project_ctry_name", "country")
        )
    )


def customer_scope(row, opportunity_id, context):
    source = row.get("source") or row.get("source_name")
    if source == "WORLD_BANK":
        if opportunity_id in _ESWATINI_REFERENCE and not _matches_eswatini_print_notice(row, opportunity_id):
            return None
        if malawi_scope_revision_changed(row, opportunity_id):
            return None
        if opportunity_id == "OP00487869" and not matches_malawi_transformer_notice(row, opportunity_id):
            return None
        dossier = reviewed_world_bank_dossier(opportunity_id)
        if dossier:
            return dossier
    if source == "WORLD_BANK" and opportunity_id in _WORLD_BANK:
        title, groups, deadline = _WORLD_BANK[opportunity_id]
        return {"title":title,"basis":"reviewed_notice","item_kind":"scope_groups","deadline":deadline,
                "items":[{"index":i,"product":label} for i,label in enumerate(groups,1)]}

    if not isinstance(context, dict) or (row.get("source") or row.get("source_name")) != "TED":
        return None
    number = row.get("publication-number")
    if not isinstance(number, str):
        number = _REPROJECTED_IDS.get(opportunity_id) if row.get("buyer_masked") is True else None
    slovenia = _slovenia_scope(row, opportunity_id, context, number)
    if slovenia is not None:
        return slovenia
    ostrov = _ostrov_scope(row, opportunity_id, context, number)
    if ostrov is not None:
        return ostrov
    checked = NOTICES.get(number)
    if not checked or checked["form_type"] != context.get("form_type") or number not in _NAMES:
        return None
    title, names = _NAMES[number]
    if len(names) != len(checked["lots"]):
        return None
    lots = []
    for i, (source, name) in enumerate(zip(checked["lots"], names), start=1):
        if source["id"] != f"LOT-{i:04d}":
            return None
        item = {"index": i}
        if name:
            item["product"] = name
        for target, value in (
            ("quantity", quantity_fact(source.get("quantity"))),
            ("estimate", _lot_budget(source.get("budget"))),
            ("deadline", _date(source.get("deadline"))),
        ):
            if value:
                item[target] = value
        lots.append(item)
    scope = {"title":title, "basis":"reviewed_notice", "items":lots}
    if number == "828220-2026":
        scope.update({"delivery_city":"Weilheim","deadline":"17.12.2026, 23.59 (Almanya saati, UTC+1)",
                      "total_estimate":"1.167.000 EUR (KDV hariç, ihale toplam tahmini)"})
    return scope
