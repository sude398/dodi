"""
Dodi hatırlatmaları: "yarın 10'da dişçiyi hatırlat", "20 dakika sonra çayı hatırlat".

- Zaman ifadesi yerelde, kurallarla çözülür (Groq'a gitmez).
- Hatırlatmalar dodi_data/hatirlatmalar.json içinde saklanır; ayrıca not olarak da kaydedilir,
  böylece "notlarımda dişçi var mı?" diye aranabilir.
- Arayüz zamanı gelenleri bekleyenler() ile sorar, gösterince gosterildi() ile işaretler.
"""
import os
import re
import json
import uuid
import threading
from datetime import datetime, timedelta

from dodi import rag, dil

_kilit = threading.Lock()

AYLAR = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7,
         "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12}
GUNLER = {"pazartesi": 0, "salı": 1, "çarşamba": 2, "perşembe": 3, "cuma": 4, "cumartesi": 5, "pazar": 6}
SAYILAR = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
           "on": 10, "on bir": 11, "on iki": 12, "yirmi": 20, "otuz": 30, "kırk": 40, "kırk beş": 45, "elli": 50}
VARSAYILAN_SAAT = 9          # sadece gün söylenirse ("yarın dişçiyi hatırlat")

_SAYI = r"(\d+|" + "|".join(sorted(SAYILAR, key=len, reverse=True)) + r")"
# Türkçe ekler: 10'da, 10’da, 10da, 14:30'da, 15'te ...
_EK = r"(?:['’]?\s?(?:d[ae]|t[ae]|y[ae]|e|a|ten|tan|den|dan))?"


def _dosya():
    return os.path.join(rag.DATA_DIR, "hatirlatmalar.json")


def _sayi(s):
    return int(s) if s.isdigit() else SAYILAR[s]


# ---------------------------------------------------------------- zaman çözümleme
def zamani_coz(metin, simdi=None):
    """
    Metindeki zaman ifadesini bulur (Türkçe ya da İngilizce).
    Sonuç: (zaman: datetime, kalan_metin: str) ya da zaman bulunamazsa None.
    kalan_metin: zaman ifadeleri çıkarılmış metin (hatırlatmanın kendisi).
    """
    simdi = simdi or datetime.now()
    if dil.algila(metin) == "en":
        return _zamani_coz_en(metin, simdi) or _zamani_coz_tr(metin, simdi)
    return _zamani_coz_tr(metin, simdi) or _zamani_coz_en(metin, simdi)


def _zamani_coz_tr(metin, simdi):
    kutu = [rag._kucuk(metin)]                 # bulunan ifadeler boşlukla silinir: "28.12" saat sanılmasın
    silinecek = []                                   # (başlangıç, bitiş) aralıkları

    def bul(desen):
        m = re.search(desen, kutu[0])
        if m:
            b, e = m.span()
            silinecek.append((b, e))
            kutu[0] = kutu[0][:b] + " " * (e - b) + kutu[0][e:]
        return m

    # 1) Göreli: "20 dakika sonra", "yarım saat sonra", "1 saat 30 dakika sonra", "2 gün sonra"
    m = bul(r"\b(?:(" + _SAYI[1:-1] + r")\s*saat\s*)?(?:(" + _SAYI[1:-1] + r")\s*(?:dakika|dk)\s*)?"
            r"(?:(yarım)\s*saat\s*)?(?:(" + _SAYI[1:-1] + r")\s*gün\s*)?(sonra|içinde)\b")
    if m and any(m.group(i) for i in (1, 2, 3, 4)):
        fark = timedelta(hours=_sayi(m.group(1)) if m.group(1) else 0,
                         minutes=(_sayi(m.group(2)) if m.group(2) else 0) + (30 if m.group(3) else 0),
                         days=_sayi(m.group(4)) if m.group(4) else 0)
        return simdi.replace(second=0, microsecond=0) + fark, _temizle(metin, silinecek)
    silinecek.clear()
    kutu[0] = rag._kucuk(metin)

    # 2) Gün
    gun = None
    if bul(r"\b(öbür\s*gün|yarından\s+sonra)\b"):
        gun = simdi.date() + timedelta(days=2)
    elif bul(r"\byarın(?:ki)?\b"):
        gun = simdi.date() + timedelta(days=1)
    elif bul(r"\bbugün(?:kü)?\b|\bbu(?=\s+(?:akşam|sabah|öğle|gece)\b)"):
        gun = simdi.date()                             # "bu akşam": sadece "bu" silinir, "akşam" aşağıda lazım
    else:
        m = bul(r"\b(haftaya\s+)?(" + "|".join(GUNLER) + r")(?:\s*günü)?(?:[ye]?[ae]?)?\b")
        if m:
            fark = (GUNLER[m.group(2)] - simdi.weekday()) % 7
            if fark == 0 or m.group(1):
                fark += 7 if fark == 0 else (7 if m.group(1) else 0)
            gun = simdi.date() + timedelta(days=fark)
        else:
            m = bul(r"\b(\d{1,2})\s+(" + "|".join(AYLAR) + r")[a-zçğıöşü]*(?:\s+(\d{4}))?\b")
            if m:
                gun = _tarih(int(m.group(3) or simdi.year), AYLAR[m.group(2)], int(m.group(1)), simdi, m.group(3))
            else:
                m = bul(r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\b(?![:.]\d)")
                if m:
                    gun = _tarih(int(m.group(3) or simdi.year), int(m.group(2)), int(m.group(1)), simdi, m.group(3))
                elif bul(r"\bhaftaya\b"):
                    gun = simdi.date() + timedelta(days=7)

    # 3) Saat
    saat = dakika = None
    donem = None
    m = bul(r"\b(sabah|öğle(?:n|den\s+sonra)?|ikindi|akşam|gece)\b")
    if m:
        donem = m.group(1)
    m = bul(r"\b(?:saat\s*)?(\d{1,2})[:.](\d{2})" + _EK + r"\b")
    if m:
        saat, dakika = int(m.group(1)), int(m.group(2))
    else:
        m = bul(r"\bsaat\s*(\d{1,2})" + _EK + r"\b") or bul(r"\b(\d{1,2})['’]?(?:d[ae]|t[ae])\b") \
            or (donem and bul(r"\b(\d{1,2})(?:['’]?\s?(?:d[ae]|t[ae]))?\b"))
        if m:
            saat, dakika = int(m.group(1)), 0
        m2 = bul(r"\b(\d{1,2})\s*buçuk" + _EK + r"\b") if saat is None else None
        if m2:
            saat, dakika = int(m2.group(1)), 30
        elif saat is not None and bul(r"\bbuçuk\w*"):
            dakika = 30
    if saat is None and donem:
        saat = {"sabah": 9, "öğle": 12, "öğlen": 12, "ikindi": 16, "akşam": 19, "gece": 22}.get(
            donem.split()[0] if donem != "öğleden sonra" else donem, 15)
        dakika = 0
    if saat is not None and donem == "gece" and saat <= 5:
        pass                                           # "gece 2'de" = 02:00
    elif saat is not None and donem in ("akşam", "gece", "ikindi", "öğleden sonra") and saat < 12:
        saat += 12
    elif saat is not None and donem is None and 1 <= saat <= 7 and dakika is not None:
        saat += 12                                     # "3'te" günlük dilde 15:00 demek; sabahsa "sabah 3" denir
    if saat is not None and not (0 <= saat <= 23 and 0 <= (dakika or 0) <= 59):
        return None

    if gun is None and saat is None:
        return None
    if gun is None:                                    # sadece saat: bugün, geçtiyse yarın
        aday = simdi.replace(hour=saat, minute=dakika, second=0, microsecond=0)
        if aday <= simdi:                              # saat geçtiyse yarın
            aday += timedelta(days=1)
        return aday, _temizle(metin, silinecek)
    if saat is None:
        saat, dakika = VARSAYILAN_SAAT, 0
    return datetime(gun.year, gun.month, gun.day, saat, dakika), _temizle(metin, silinecek)


def _tarih(yil, ay, gun, simdi, yil_verildi):
    try:
        t = datetime(yil, ay, gun).date()
    except ValueError:
        return None
    if not yil_verildi and t < simdi.date():          # "5 ocak" geçtiyse gelecek yıl
        t = t.replace(year=t.year + 1)
    return t


_DOLGU = re.compile(r"\b(bana|beni|lütfen|bunu|şunu|diye|için|saat|de|da|ve)\b", re.I)
_KOMUT = re.compile(r"\b(hatırlat(?:ır\s+mısın|abilir\s+misin|ma\s+kur|ma\s+ekle)?|hatırlat(?:ı|)|"
                    r"hatırla|uyar(?:ır\s+mısın)?|remind\s+me(?:\s+to)?)\b", re.I)


def _temizle(metin, araliklar):
    """Zaman ifadelerini ve 'hatırlat' gibi komut kelimelerini atıp hatırlatma metnini bırakır."""
    # _kucuk uzunluğu korur ("İ"->"i"), aralıklar asıl metinde de geçerli
    parcalar, son = [], 0
    for b, e in sorted(araliklar):
        if b >= son:
            parcalar.append(metin[son:b]); son = e
    parcalar.append(metin[son:])
    kalan = " ".join(parcalar)
    kalan = _KOMUT.sub(" ", kalan)
    kalan = _DOLGU.sub(" ", kalan)
    kalan = re.sub(r"\s+", " ", kalan).strip(" ,.:;-–!?")
    return kalan


# ---------------------------------------------------------------- saklama
def _oku():
    try:
        with open(_dosya(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _yaz(liste):
    os.makedirs(os.path.dirname(_dosya()), exist_ok=True)
    gecici = _dosya() + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)
    os.replace(gecici, _dosya())


def ekle(metin, zaman, not_olarak_kaydet=True):
    """Hatırlatma ekler. Sonuç: kayıt sözlüğü."""
    kayit = {"id": uuid.uuid4().hex[:10], "metin": metin.strip() or "Hatırlatma",
             "zaman": zaman.isoformat(timespec="minutes"), "olusturma": datetime.now().isoformat(timespec="seconds"),
             "gosterildi": False}
    with _kilit:
        liste = _oku()
        liste.append(kayit)
        _yaz(liste)
    if not_olarak_kaydet:
        try:
            rag.not_ekle(f"⏰ Hatırlatma ({zaman:%d.%m.%Y %H:%M}): {kayit['metin']}")
        except Exception:
            pass                                      # not kaydedilemese de hatırlatma çalışır
    return kayit


def listele(hepsi=False):
    """Bekleyen hatırlatmalar, zamana göre sıralı (hepsi=True: gösterilenler de)."""
    liste = [h for h in _oku() if hepsi or not h["gosterildi"]]
    return sorted(liste, key=lambda h: h["zaman"])


def bekleyenler(simdi=None):
    """Zamanı gelmiş ama henüz gösterilmemiş hatırlatmalar."""
    simdi = (simdi or datetime.now()).isoformat(timespec="minutes")
    return [h for h in listele() if h["zaman"] <= simdi]


def gosterildi(kimlik):
    with _kilit:
        liste = _oku()
        for h in liste:
            if h["id"] == kimlik:
                h["gosterildi"] = True
        # Gösterileli 30 günü geçenleri temizle
        sinir = (datetime.now() - timedelta(days=30)).isoformat(timespec="minutes")
        liste = [h for h in liste if not (h["gosterildi"] and h["zaman"] < sinir)]
        _yaz(liste)


def ertele(kimlik, dakika=10):
    with _kilit:
        liste = _oku()
        for h in liste:
            if h["id"] == kimlik:
                h["zaman"] = (datetime.now() + timedelta(minutes=dakika)).isoformat(timespec="minutes")
                h["gosterildi"] = False
        _yaz(liste)


def sil(kimlik):
    with _kilit:
        liste = [h for h in _oku() if h["id"] != kimlik]
        _yaz(liste)


def zaman_yazisi(iso, simdi=None):
    """'bugün 14:30', 'yarın 09:00', 'Cuma 18.12 10:00' (İngilizcede 'tomorrow at 09:00')"""
    simdi = simdi or datetime.now()
    z = datetime.fromisoformat(iso)
    fark = (z.date() - simdi.date()).days
    saat = f"at {z:%H:%M}" if dil.su_an() == "en" else f"{z:%H:%M}"
    if fark == 0:
        return f"{dil.m('bugun')} {saat}"
    if fark == 1:
        return f"{dil.m('yarin')} {saat}"
    return f"{dil.gun_adi(z.weekday())} {z:%d.%m} {saat}" if 0 < fark < 7 else f"{z:%d.%m.%Y} {saat}"


# ---------------------------------------------------------------- sohbet komutları
_HATIRLAT = re.compile(r"hatırlat|hatırla\b|remind me|set a reminder|uyar(ır)?\s*m[ıi]s[ıi]n")
_LISTE = re.compile(r"hatırlatmalar[ıi]m[ıi]?|hangi\s+hatırlatma|yaklaşan\s+hatırlatma|"
                    r"\b(my|show|list|upcoming)\s+(me\s+)?(my\s+|all\s+)?reminders\b|\bwhat\s+reminders")
_IPTAL = re.compile(r"hatırlatma\w*\s+(iptal|sil|kaldır)|(iptal|sil)\w*\s+.*hatırlatma|"
                    r"\b(cancel|delete|remove)\b.*\breminders?\b|\breminders?\s+(cancel|delete)")


def komut_mu(metin):
    """'ekle' | 'liste' | 'iptal' | None"""
    k = rag._kucuk(metin)
    if _IPTAL.search(k):
        return "iptal"
    if _LISTE.search(k) and not re.search(r"\bhatırlat(?!ma)", k):
        return "liste"
    if _HATIRLAT.search(k) and "takvim" not in k and "calendar" not in k:
        return "ekle"
    return None


# ---------------------------------------------------------------- İngilizce zaman
EN_SAYILAR = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty five": 45}
EN_GUNLER = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
EN_AYLAR = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
            "nov": 11, "dec": 12}
_EN_SAYI = r"(\d+|" + "|".join(sorted(EN_SAYILAR, key=len, reverse=True)) + r")"
_EN_AY = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_EN_KOMUT = re.compile(r"\b(remind\s+me|set\s+a\s+reminder)(\s+(to|about|that|of))?\b|\bplease\b", re.I)
_EN_DONEM = {"morning": 9, "afternoon": 15, "evening": 19, "tonight": 21, "night": 22, "noon": 12,
             "midday": 12, "midnight": 0}


def _en_sayi(s):
    return int(s) if s.isdigit() else EN_SAYILAR[s]


def _zamani_coz_en(metin, simdi):
    """"remind me tomorrow at 10 to call mom", "in 20 minutes", "on friday at 7pm", "next monday", "Jan 5"."""
    kutu, silinecek = [metin.lower()], []

    def bul(desen):
        m = re.search(desen, kutu[0])
        if m:
            b, e = m.span()
            silinecek.append((b, e))
            kutu[0] = kutu[0][:b] + " " * (e - b) + kutu[0][e:]
        return m

    simdi0 = simdi.replace(second=0, microsecond=0)
    # 1) Göreli: "in half an hour", "in 20 minutes", "in an hour", "in 2 hours and 15 minutes", "in 3 days"
    if bul(r"\bin\s+half\s+an\s+hour\b"):
        return simdi0 + timedelta(minutes=30), _temizle_en(metin, silinecek)
    m = bul(rf"\bin\s+{_EN_SAYI}\s*(hours?|hrs?|minutes?|mins?|days?)\b(?:\s+and\s+{_EN_SAYI}\s*(?:minutes?|mins?))?")
    if m:
        n, birim = _en_sayi(m.group(1)), m.group(2)
        fark = (timedelta(hours=n) if birim.startswith("h") else timedelta(days=n) if birim.startswith("d")
                else timedelta(minutes=n))
        if m.group(3):
            fark += timedelta(minutes=_en_sayi(m.group(3)))
        return simdi0 + fark, _temizle_en(metin, silinecek)

    # 2) Gün
    gun = None
    if bul(r"\b(?:the\s+)?day\s+after\s+tomorrow\b"):
        gun = simdi.date() + timedelta(days=2)
    elif bul(r"\btomorrow\b"):
        gun = simdi.date() + timedelta(days=1)
    elif bul(r"\btoday\b|\bthis(?=\s+(?:morning|afternoon|evening)\b)") or re.search(r"\btonight\b", kutu[0]):
        gun = simdi.date()
    else:
        m = bul(r"\b(?:on\s+)?(?:next\s+|this\s+)?(" + "|".join(EN_GUNLER) + r")\b")
        if m:
            fark = (EN_GUNLER[m.group(1)] - simdi.weekday()) % 7 or 7     # bugünün adı: gelecek hafta
            gun = simdi.date() + timedelta(days=fark)
        else:
            m = bul(rf"\b(?:on\s+)?{_EN_AY}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?\b")
            if m:
                gun = _tarih(int(m.group(3) or simdi.year), EN_AYLAR[m.group(1)], int(m.group(2)), simdi, m.group(3))
            else:
                m = bul(rf"\b(?:on\s+)?(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_EN_AY}(?:\s+(\d{{4}}))?\b")
                if m:
                    gun = _tarih(int(m.group(3) or simdi.year), EN_AYLAR[m.group(2)], int(m.group(1)), simdi,
                                 m.group(3))
                elif bul(r"\bnext\s+week\b"):
                    gun = simdi.date() + timedelta(days=7)

    # 3) Saat
    saat = dakika = None
    m = bul(r"\b(?:in\s+the\s+)?(morning|afternoon|evening|tonight|night|noon|midday|midnight)\b")
    donem = m.group(1) if m else None
    m = (bul(r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\b\.?") or bul(r"\b(?:at\s+)?(\d{1,2}):(\d{2})()")
         or bul(r"\bat\s+(\d{1,2})()()\b"))
    if m:
        saat, dakika, ampm = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if ampm == "p" and saat < 12:
            saat += 12
        elif ampm == "a" and saat == 12:
            saat = 0
        elif not ampm and donem in ("afternoon", "evening", "tonight", "night") and saat < 12:
            saat += 12
        elif not ampm and donem is None and not m.group(2) and 1 <= saat <= 7:
            saat += 12                                 # "at 3" günlük dilde 15:00; sabahsa "3am" denir
    elif donem:
        saat, dakika = _EN_DONEM[donem], 0
    if saat is not None and not (0 <= saat <= 23 and 0 <= dakika <= 59):
        return None
    if gun is None and saat is None:
        return None
    if gun is None:                                    # sadece saat: bugün, geçtiyse yarın
        aday = simdi0.replace(hour=saat, minute=dakika)
        if aday <= simdi:
            aday += timedelta(days=1)
        return aday, _temizle_en(metin, silinecek)
    if saat is None:
        saat, dakika = VARSAYILAN_SAAT, 0
    return datetime(gun.year, gun.month, gun.day, saat, dakika), _temizle_en(metin, silinecek)


def _temizle_en(metin, araliklar):
    parcalar, son = [], 0
    for b, e in sorted(araliklar):
        if b >= son:
            parcalar.append(metin[son:b]); son = e
    parcalar.append(metin[son:])
    kalan = _EN_KOMUT.sub(" ", " ".join(parcalar))
    kalan = re.sub(r"\s+", " ", kalan).strip(" ,.:;-–!?")
    kalan = re.sub(r"^(to|about|that|of|at|on)\s+", "", kalan, flags=re.I)
    return re.sub(r"\s+(at|on|to)$", "", kalan, flags=re.I).strip(" ,.:;-–!?")
