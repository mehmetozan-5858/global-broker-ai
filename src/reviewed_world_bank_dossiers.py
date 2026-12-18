"""Reviewed facts only; never source URLs, raw text, or contracting-party contacts."""
from copy import deepcopy

# OP00485428 v1, RFB MZ-EDM-573039-GO-RFB. Bidding document section VII,
# printed pp. 96–106. Quantities are order lines, not supplier qualification minima.
_LOCATIONS = (
    "Maputo şehri", "Maputo ili", "Sofala", "Manica", "Tete",
    "Zambezia", "Nampula", "Niassa", "Cabo Delgado",
)
_LINE_GROUPS = (
    (1, "6,6 m ahşap direk · üst çap en az 100 mm", "adet", 3,
     ((2, 10000), (3, 10000), (4, 10000), (5, 10000), (6, 10000), (7, 10000))),
    (1, "12 m ahşap direk · üst çap en az 220 mm", "adet", 3,
     ((0, 55), (1, 40), (2, 27), (3, 67), (4, 40), (6, 40), (7, 40))),
    (2, "2×10 mm² havai demet kablo", "km", 3,
     ((0, 400), (2, 400), (3, 400), (4, 400), (5, 400), (6, 400), (7, 400), (8, 1451))),
    (2, "4×50+25 mm² havai demet kablo", "km", 3,
     ((0, 71), (1, 41), (2, 71), (3, 55), (4, 56), (6, 61), (7, 61), (8, 118))),
    (3, "Tek fazlı ön ödemeli PLC split sayaç", "adet", 3,
     ((0, 10000), (2, 10000), (3, 10000), (4, 10000), (5, 10000), (6, 10000), (7, 10000), (8, 31804))),
    (3, "Hazır bağlantı panosu", "adet", 3,
     ((2, 10000), (3, 10000), (4, 10000), (5, 10000), (6, 10000), (7, 10000), (8, 32015))),
    (3, "İki çıkışlı direk üstü bağlantı kutusu", "adet", 3,
     ((0, 5000), (2, 5000), (3, 5000), (4, 5000), (5, 5000), (6, 5000), (7, 5000), (8, 5393))),
    (3, "Alçak gerilim dağıtım panosu", "adet", 3,
     ((0, 55), (1, 40), (2, 27), (3, 61), (4, 40), (6, 10), (7, 25))),
    (4, "PC2 izolasyon delici konnektör · 25–95 / 10–50 mm²", "adet", 3,
     ((0, 16483), (2, 6483), (3, 16483), (4, 16483), (5, 6483), (6, 16483), (7, 16483))),
    (4, "ABC gergi kelepçesi · 2×(10–25 mm²)", "adet", 3,
     ((0, 20000), (2, 20000), (3, 20000), (4, 20000), (5, 20000), (6, 20000), (7, 20000), (8, 53782))),
    (5, "Üç fazlı 75 kVA dağıtım transformatörü · 33/0,4 kV", "adet", 4,
     ((0, 51), (1, 34), (3, 18), (4, 35), (6, 30), (7, 33))),
    (5, "Üç fazlı 75 kVA dağıtım transformatörü · 22/0,4 kV", "adet", 4,
     ((2, 26),)),
)
_SCHEDULE_CONFLICTS = {5: 63215, 8: 95376, 11: 21}


def _format(amount):
    return f"{amount:,}".replace(",", ".")


def _mozambique():
    groups = []
    for pos, (lot, product, unit, first_month, lines) in enumerate(_LINE_GROUPS):
        total = _format(sum(qty for _, qty in lines))
        schedule = _SCHEDULE_CONFLICTS.get(pos)
        item = {
            "index": pos + 1, "lot": lot, "product": product,
            "delivery_window": f"{first_month}–5 ay",
            "source_page": {
                0: "96", 1: "96–97", 2: "98", 3: "98–99", 4: "100", 5: "100–101",
                6: "101", 7: "102", 8: "104", 9: "104–105", 10: "106", 11: "106",
            }[pos],
            "delivery_lines": [
                {"place": _LOCATIONS[place], "quantity": f"{_format(qty)} {unit}"}
                for place, qty in lines
            ],
        }
        if schedule is None:
            item["quantity"] = f"{total} {unit}"
        else:
            item["conflict"] = (
                f"Ürün tablosu {total} {unit}; teslim programı {_format(schedule)} {unit}. "
                "Teklif vermeden önce güncel şartnameden teyit edilmeli."
            )
        groups.append(item)
    return {
        "title": "Elektrik dağıtım şebekesi malzemeleri",
        "basis": "reviewed_bidding_schedule",
        "item_kind": "scope_groups",
        "deadline": "27 Ocak 2027, 14.00 (Maputo, UTC+2)",
        "delivery_summary": "Kaleme göre Maputo ve diğer iller; 3–5 ay. Yer ve miktar dağılımı ayrıntıda.",
        "total_estimate": "14.260.000 USD (ihalenin toplam tahmini; lot fiyatı değil)",
        "scope_summary": "5 lot · 81 ürün/teslim yeri satırı · 3 miktar farkı",
        "submission": "Teklif Maputo’da fiziken teslim edilir; elektronik teklif kabul edilmiyor.",
        "review_note": "Miktarlar şartnamedeki ürün tablosundan. Fark olan üç kalemde her iki rakam ayrı gösterilir. Fabrika kabul testi her lotta ayrıca listelenmiş. Güncel ekler teklif öncesi yeniden kontrol edilmeli.",
        "items": groups,
    }


# Official award OP00453696 matches the original call OP00452338 on project
# P180742, procurement reference TZ-PO-RALG-524278-GO-RFQ and contract 56/2025/2026/G/110.
_TANZANIA = {
    "title": "Proje ofisi için bilişim ve çevrim içi toplantı ekipmanı",
    "basis": "reviewed_award",
    "item_kind": "scope_groups",
    "scope_summary": "Sonuç yayımlandı; yeni teklif alınmıyor.",
    "review_note": "Resmî çağrı metni 30 Nisan 2026’yı veriyor; aynı alımın sonucunun yayımlanmış olması nedeniyle özet kayıttaki 2027 tarihi aktif son tarih olarak kullanılmaz.",
    "signed_value": "199.061.280 TZS (imzalanan sözleşme bedeli)",
    "items": [{"index": 1, "product": "Bilişim ekipmanı"}, {"index": 2, "product": "Çevrim içi toplantı ekipmanı"}],
}
REVIEWED_CLOSED_CALLS = frozenset({"OP00452338", "OP00453696"})


# Public World Bank notice OP00484178, version 1, table in section 2.
# The row-spanned delivery period does not include line 1.1.
_MALAWI_LINES = (
    (1, "Otomatik meteoroloji istasyonu ekipmanı", 10),
    (1, "Yıldırım algılama sistemi", 2),
    (1, "Hava kalitesi izleme sistemi", 4),
    (1, "Dijital higrometre sistemi", 10),
    (2, "Dijital barometre", 5),
    (2, "Otomatik istasyon basınç sensörü", 10),
    (2, "Toprak sıcaklığı sensörü", 12),
    (2, "Buharlaşma sensörü", 22),
    (2, "Bağıl nem sensörü", 10),
    (2, "Ultrasonik rüzgâr sensörü", 10),
    (2, "Devrilir kovalı yağış ölçer", 10),
    (2, "Kalibrasyon barometresi", 1),
    (2, "Kalibrasyon yağış ölçeri", 1),
    (2, "Su damıtma cihazı", 2),
    (2, "Yağış ölçüm silindiri", 100),
    (2, "Güneşlenme kayıt kartı", 27500),
    (2, "Otomatik istasyon güç regülatörü", 20),
)


def _malawi():
    return {
        "title": "Meteoroloji ekipmanı tedariki",
        "basis": "reviewed_notice_table",
        "item_kind": "scope_groups",
        "scope_summary": "2 lot · 17 ürün kalemi",
        "deadline": "18 Ocak 2027, 14.00 (Lilongwe, UTC+2)",
        "delivery_summary": "İlan tablosunda çoğu kalem için 10–12 hafta; ilk satır ve ürünlerin teslim adresi belirtilmemiş.",
        "total_estimate": "1.000.000 USD (ilan kaydındaki toplam tahmin; kalem fiyatı değil)",
        "submission": "Teklif Lilongwe’de fiziken teslim edilir; elektronik teklif kabul edilmiyor.",
        "review_note": "Ayrıntılı teknik şartname bu ilan tablosunda yok. Resmî ilanda teklif dosyası ücretli (10.000 MWK); dosya alınmadı ve donanım uygunluğu doğrulanmadı.",
        "items": [
            {"index": pos, "lot": lot, "product": name, "quantity": f"{_format(qty)} adet",
             **({"delivery_window": "10–12 hafta"} if pos > 1 else {})}
            for pos, (lot, name, qty) in enumerate(_MALAWI_LINES, 1)
        ],
    }


# Eswatini P173151, WB notice v1, checked against the two ESPPRA notice PDFs
# separately. Fees and guarantees are not product prices or budget.
_ESWATINI_PRINT = {
    "OP00487922": ("1. sınıf için basılı matematik destek setleri", "1.500", "200.000", "637.331"),
    "OP00487927": ("1. sınıf için basılı siSwati ilk okuma destek setleri", "1.000", "150.000", "444.929"),
}


def _eswatini_print(opportunity_id):
    product, fee, guarantee, estimate = _ESWATINI_PRINT[opportunity_id]
    return {
        "title": product,
        "basis": "reviewed_notice",
        "item_kind": "scope_groups",
        "scope_summary": "1. sınıf basılı eğitim setleri; adet ve lot planı açıklanmamış.",
        "deadline": "29 Ocak 2027, 09.00 (Mbabane, UTC+2)",
        "delivery_summary": "Mbabane teklif teslim şehri; ürün teslim noktası ve teslim süresi açık duyuruda belirtilmemiş.",
        "total_estimate": f"{estimate} USD (Dünya Bankası toplam ihale tahmini; set fiyatı değil)",
        "submission": f"Ulusal açık ihale, tek aşama ve tek zarf; kapalı teklif Mbabane’de fiziken teslim edilir. {guarantee} SZL banka teminatı, teklif geçerliliğini 30 gün aşmalı. Açılış 09.10.",
        "review_note": f"İngilizce ihale dosyası {fee} SZL ve iade edilmiyor; satın alınmadı. Set adedi, set içeriği ve baskı özellikleri açık duyurudan doğrulanamadı. Açıklama talebi kapanıştan 7 gün önce.",
        "items": [{"index": 1, "product": product}],
    }


def reviewed_world_bank_dossier(opportunity_id):
    if opportunity_id in _ESWATINI_PRINT:
        return _eswatini_print(opportunity_id)
    if opportunity_id == "OP00485428":
        return _mozambique()
    if opportunity_id == "OP00484178":
        return _malawi()
    if opportunity_id == "OP00487375":
        return {
            "title": "Okullar için masaüstü bilgisayar tedariki",
            "basis": "reviewed_notice_table",
            "item_kind": "scope_groups",
            "scope_summary": "160 masaüstü bilgisayar",
            "deadline": "29 Ocak 2027, 09.00 (Mbabane, UTC+2)",
            "delivery_summary": "Ürünlerin teslim adresi ve teslim süresi açık ilanda belirtilmemiş.",
            "total_estimate": "275.000 USD (Dünya Bankası ilan kaydındaki toplam tahmin; birim fiyat değil)",
            "submission": "Ulusal açık ihale; kapalı teklif Mbabane’deki teklif kutusuna teslim edilir. 100.000 SZL banka teminatı isteniyor.",
            "review_note": "Ayrıntılı teknik şartname açık ilan metninde yok. Teklif belgesinin ilan ücreti 1.000 SZL; belge satın alınmadı. Tedarikçi uygunluğu doğrulanmadı.",
            "items": [{"index": 1, "product": "Masaüstü bilgisayar", "quantity": "160 adet"}],
        }
    if opportunity_id == "OP00487381":
        return {
            "title": "1. sınıf İngilizce ilk okuma materyalleri",
            "basis": "reviewed_notice",
            "item_kind": "scope_groups",
            "scope_summary": "Basılı İngilizce destek setleri; set adedi ve lot planı açıklanmamış.",
            "deadline": "29 Ocak 2027, 09.00 (Mbabane, UTC+2)",
            "delivery_summary": "Ürün teslim yeri ve süresi açık ilanda belirtilmemiş.",
            "total_estimate": "553.155 USD (Dünya Bankası ilan kaydındaki toplam tahmin; set fiyatı değil)",
            "submission": "Ulusal açık ihale; kapalı teklif Mbabane’deki teklif kutusuna teslim edilir. 200.000 SZL banka teminatı isteniyor.",
            "review_note": "Açık ilanda baskı özellikleri ve set adedi belirtilmemiş. Teklif dosyası 1.500 SZL; satın alınmadı. Tedarikçi uygunluğu doğrulanmadı.",
            "items": [{"index": 1, "product": "1. sınıf için basılı İngilizce destek setleri"}],
        }
    if opportunity_id == "OP00487571":
        # World Bank v1, IN-CWDA-555845-GO-RFB. The 36 centers are
        # destinations/program coverage, not the number of computers.
        return {
            "title": "Tamil Nadu hizmet merkezleri için bilgisayar tedariki",
            "basis": "reviewed_notice",
            "item_kind": "scope_groups",
            "scope_summary": "15 ilçedeki 36 hizmet merkezi; bilgisayar adedi açık ilanda belirtilmemiş.",
            "deadline": "18 Ocak 2027, 16.00 (Hindistan, UTC+5.30)",
            "delivery_summary": "Tamil Nadu’daki 36 merkez. Kesin teslim adresi, dağılım ve süre açık ilanda doğrulanmadı.",
            "total_estimate": "270.000 USD (Dünya Bankası toplam ihale tahmini; birim fiyat değil)",
            "submission": "Ulusal açık ihale; teklifler çevrim içi ve Sınıf 3 dijital imzayla sunulur. İhale teminatı tutarı teklif dosyasında.",
            "review_note": "Merkez sayısı bilgisayar adedi değildir. Teknik şartname ve tedarikçi uygunluğu ayrıca doğrulanmalı.",
            "items": [{"index": 1, "product": "Bilgisayar"}],
        }
    if opportunity_id == "OP00487869":
        # World Bank OP00487869, ASCENT Malawi / P502464. The six
        # rows are item numbers, not lots; item 4 is not in the table.
        lines = (
            (1, 11, 59, "Mzuzu"), (2, 11, 140, "Lilongwe"), (3, 11, 151, "Blantyre"),
            (5, 33, 15, "Mzuzu"), (6, 33, 43, "Lilongwe"), (7, 33, 42, "Blantyre"),
        )
        return {
            "title": "Malavi için 11 kV ve 33 kV kombine transformatör üniteleri",
            "basis": "reviewed_notice_table",
            "item_kind": "line_items",
            "scope_summary": "6 kalem · toplam 450 ünite (350 adet 11 kV, 100 adet 33 kV)",
            "deadline": "18 Ocak 2027, 10.00 (Malavi, UTC+2)",
            "delivery_summary": "Mzuzu, Lilongwe ve Blantyre; ilan tablosunda tüm kalemler için 180 gün.",
            "submission": "Kapalı basılı teklif; elektronik teklif kabul edilmiyor. Teklif güvence beyanı zorunlu.",
            "review_note": "İlan tablosunda 4 numaralı satır yok. Bütçe ve ayrıntılı teknik şartname açık ilanda doğrulanmadı; 20.000 MWK ücretli teklif dosyası alınmadı.",
            "items": [
                {"index": number, "product": f"Kalem {number}: {rating} kV kombine transformatör ünitesi · {city}",
                 "quantity": f"{quantity} adet", "delivery_window": "180 gün"}
                for number, rating, quantity, city in lines
            ],
        }
    if opportunity_id in REVIEWED_CLOSED_CALLS:
        return deepcopy(_TANZANIA)
    return None
