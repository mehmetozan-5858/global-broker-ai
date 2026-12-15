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
                         "OP00487381": "2027-01-29T00:00:00Z"}.get(opportunity_id)
    if not expected_deadline or (row.get("source") or row.get("source_name")) != "WORLD_BANK":
        return False
    status = row.get("notice_status")
    version = row.get("notice_version_no")
    deadline = row.get("submission_deadline_date")
    return (row.get("reviewed_scope_stale") is True
            or (status is not None and status != "Published")
            or (version is not None and str(version) != "1")
            or (deadline is not None and deadline != expected_deadline))


def customer_scope(row, opportunity_id, context):
    source = row.get("source") or row.get("source_name")
    if source == "WORLD_BANK":
        if malawi_scope_revision_changed(row, opportunity_id):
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
