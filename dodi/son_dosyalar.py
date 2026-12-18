"""
Son dosyalar: "dün üzerinde çalıştığım dosya neydi?", "bu hafta düzenlediğim excel'ler",
"en son indirdiğim pdf'i aç", "geçen cuma açtığım sunum".

Nereye bakar (hepsi yerel, hiçbir şey bilgisayardan çıkmaz):
- Dosyaların değiştirilme zamanı: ev klasörü ve Belgeler sekmesindeki klasörler (dosya_bulucu'nun listesi).
- Linux'ta GNOME'un "son kullanılanlar" listesi (~/.local/share/recently-used.xbel). Böylece açılıp
  değiştirilmeden kapatılan dosyalar da görünür. Windows'ta yalnızca değiştirilme zamanına bakılır.

Hiç tür söylenmezse belge türleri (pdf, office, metin, tablo) listelenir: ekran görüntüleri ve kod dosyaları
listeyi doldurmasın. "fotoğraf", "kod" gibi bir tür söylenirse o tür listelenir; "indirdiğim" denirse her tür.
"""
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from urllib.parse import unquote, urlparse

from dodi import rag, dosya_bulucu as DB
from dodi.dosya_bulucu import katla

EN_FAZLA = 8
VARSAYILAN_GUN = 30          # zaman söylenmezse ("en son çalıştığım dosya") bu kadar gün geriye bakılır
LISTE_TAZELIK = 60           # ev klasörü listesi bundan eskiyse yeniden taranır (az önce kaydedilen görünsün)
SON_KULLANILANLAR = os.path.expanduser("~/.local/share/recently-used.xbel")

BELGE_UZANTILARI = {".pdf", ".docx", ".doc", ".odt", ".rtf", ".xlsx", ".xls", ".csv", ".ods", ".pptx", ".ppt",
                    ".odp", ".key", ".txt", ".md", ".tex", ".ipynb", ".epub", ".pages", ".numbers"}
KOD_UZANTILARI = {".py", ".ipynb", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h", ".cs", ".go",
                  ".rs", ".r", ".sql", ".sh", ".html", ".css", ".kt", ".swift", ".m"}

GUNLER = ["pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar"]
GUN_ADLARI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
SAYILAR = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}

# Katlanmış (Türkçe harfsiz) metinde aranır: "çalıştığım" → "calistigim"
_FIIL = re.compile(r"\b(calis|duzenle|degistir|kaydet|indir|olustur|ac|bak|yaz|hazirla|ugras|guncelle|cek|ekle)"
                   r"[td][iu](gim|gimiz|m|k)\b")
_SON = re.compile(r"\b(en\s+)?son\s+(\d+\s+)?(degistiril\w*|duzenlen\w*|kullan\w*|acil\w*|kaydedil\w*|indiril\w*)?"
                  r"\s*(dosya|belge|pdf|excel|tablo|sunum|slayt|word|foto|resim)\w*|\byakin\s+zamanda\b|"
                  r"\brecent(ly)?\b")
_SAYI = r"(\d+|" + "|".join(SAYILAR) + r")"
# Zaman ve fiil kelimeleri ad araması için kullanılmaz ("dün", "çalıştığım" dosya adında aranmaz)
_SON_DOLGU = re.compile(r"^(dun\w*|bugun\w*|evvel\w*|onceki|gecen|hafta\w*|ay|ayin|bu|son|sonu|en|gun\w*|saat\w*|once|"
                        r"sabah\w*|aksam\w*|uzerinde|ustunde|neydi|nelerdi|hangileri|hangisi|neler|yakin|zamanda|"
                        r"recent\w*|kod\w*|script\w*|betik\w*|notebook\w*|ettigim|yaptigim|sey|seyler|seyi|nedir|kullandigim|" + "|".join(GUNLER)
                        + "|" + "|".join(SAYILAR) + r")$")


# ---------------------------------------------------------------- niyet
def niyet(metin, mail_takvim=False):
    """Son dosyalar isteği mi? {"tur": "liste"|"ac"} ya da None."""
    k = katla(metin)
    dosya = bool(DB._DOSYA_KELIMESI.search(metin.lower()))
    if mail_takvim and not dosya:          # "dün yazdığım mail", "geçen hafta oluşturduğum etkinlik"
        return None
    fiil = _FIIL.search(k)
    if not (_SON.search(k) or (fiil and (dosya or aralik(metin) or re.search(r"\b(en\s+)?son\b", k)))):
        return None
    return {"tur": "ac" if DB._AC.search(metin.lower()) else "liste"}


# ---------------------------------------------------------------- zaman aralığı
def _gun_basi(t):
    return t.replace(hour=0, minute=0, second=0, microsecond=0)


def aralik(metin, simdi=None):
    """İstenen zaman aralığı: (başlangıç, bitiş, etiket) ya da None (söylenmemiş)."""
    simdi = simdi or datetime.now()
    k = katla(metin)
    bugun = _gun_basi(simdi)
    m = re.search(rf"\bson\s+{_SAYI}\s+(saat|gun|hafta|ay)", k)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else SAYILAR[m.group(1)]
        birim = {"saat": timedelta(hours=1), "gun": timedelta(days=1), "hafta": timedelta(weeks=1),
                 "ay": timedelta(days=30)}[m.group(2)]
        etiket = {"saat": "saatte", "gun": "günde", "hafta": "haftada", "ay": "ayda"}[m.group(2)]
        return simdi - n * birim, simdi, f"son {n} {etiket}"
    m = re.search(rf"\b{_SAYI}\s+gun\s+once", k)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else SAYILAR[m.group(1)]
        return bugun - timedelta(days=n), bugun - timedelta(days=n - 1), f"{n} gün önce"
    if re.search(r"\bbu\s+sabah", k):
        return bugun, min(simdi, bugun + timedelta(hours=12)), "bu sabah"
    if re.search(r"\bbugun", k):
        return bugun, simdi, "bugün"
    if re.search(r"\b(evvelsi|onceki)\s+gun", k):
        return bugun - timedelta(days=2), bugun - timedelta(days=1), "evvelsi gün"
    if re.search(r"\bdun(ku|ki|den)?\b", k):
        return bugun - timedelta(days=1), bugun, "dün"
    pazartesi = bugun - timedelta(days=simdi.weekday())
    if re.search(r"\bbu\s+hafta\b(?!\s*sonu)", k):
        return pazartesi, simdi, "bu hafta"
    if re.search(r"\bgecen\s+hafta\b(?!\s*sonu)", k):
        return pazartesi - timedelta(weeks=1), pazartesi, "geçen hafta"
    if re.search(r"\bhafta\s*sonu", k):
        cumartesi = pazartesi + timedelta(days=5)
        if cumartesi > simdi:                          # hafta içindeyiz: geçen hafta sonu
            cumartesi -= timedelta(weeks=1)
        return cumartesi, min(simdi, cumartesi + timedelta(days=2)), "hafta sonu"
    ay_basi = bugun.replace(day=1)
    if re.search(r"\bbu\s+ay\b", k):
        return ay_basi, simdi, "bu ay"
    if re.search(r"\bgecen\s+ay\b", k):
        return (ay_basi - timedelta(days=1)).replace(day=1), ay_basi, "geçen ay"
    m = re.search(r"\b(gecen\s+)?(pazartesi|sali|carsamba|persembe|cumartesi|cuma|pazar)(\s+gunu?|ki|\b)", k)
    if m:
        hedef = GUNLER.index(m.group(2))
        geri = (simdi.weekday() - hedef) % 7
        if geri == 0 and m.group(1):                   # "geçen salı" ve bugün salı: bir hafta önce
            geri = 7
        gun = bugun - timedelta(days=geri)
        return gun, min(simdi, gun + timedelta(days=1)), ("geçen " if m.group(1) else "") + GUN_ADLARI[hedef]
    return None


# ---------------------------------------------------------------- aday dosyalar
def gnome_son_kullanilanlar(yol=None):
    """{dosya yolu: son açılma/değiştirilme zamanı (epoch)} GNOME'un son kullanılanlar listesinden."""
    yol = yol or SON_KULLANILANLAR
    if not yol or not os.path.exists(yol):
        return {}
    try:
        kok = ET.parse(yol).getroot()
    except (ET.ParseError, OSError):
        return {}
    sonuc = {}
    for b in kok.iter("bookmark"):
        href = b.get("href", "")
        if not href.startswith("file://"):
            continue
        dosya = unquote(urlparse(href).path)
        zamanlar = []
        for alan in ("modified", "visited"):
            try:
                zamanlar.append(datetime.fromisoformat(b.get(alan, "").replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
        if zamanlar:
            sonuc[dosya] = max(zamanlar)
    return sonuc


def _uzantilar(metin, fiil):
    turler = DB._istenen_turler(metin)
    if turler:
        return turler
    k = katla(metin)
    if re.search(r"\b(kod|script|betik|notebook)", k):
        return KOD_UZANTILARI
    if fiil and fiil.group(1) == "indir":       # "dün indirdiğim dosyalar": zip, exe... ne indirildiyse
        return None
    return BELGE_UZANTILARI


def ad_kelimeleri(metin):
    """Dosyanın adını anlatan kelimeler ("dün çalıştığım bütçe dosyası" → ["butce"])."""
    return [w for w in DB._icerik_kelimeleri(metin) if len(w) >= 3 and not _SON_DOLGU.match(w)
            and not _FIIL.match(w) and not w.startswith(("dosya", "belge"))]


def listele(metin, simdi=None, n=EN_FAZLA):
    """{"dosyalar": [{"yol", "zaman", "nasil": "değiştirildi"|"açıldı"}], "etiket", "ad_tutmadi": bool}"""
    simdi = simdi or datetime.now()
    zaman = aralik(metin, simdi)
    bas, bit, etiket = zaman or (simdi - timedelta(days=VARSAYILAN_GUN), simdi, "")
    bas_t, bit_t = bas.timestamp(), bit.timestamp()
    uzantilar = _uzantilar(metin, _FIIL.search(katla(metin)))

    adaylar, _ = DB._adaylar(en_eski=LISTE_TAZELIK)
    acilan = {} if DB.ARAMA_KOKLERI is not None else gnome_son_kullanilanlar()   # testler gerçek listeye bakmaz
    bulunan = {}
    for yol in dict.fromkeys(adaylar + list(acilan)):
        if uzantilar is not None and os.path.splitext(yol)[1].lower() not in uzantilar:
            continue
        if DB._ic_dosya_mi(yol):
            continue
        try:
            mtime = os.path.getmtime(yol)
        except OSError:
            continue                                     # silinmiş ya da taşınmış
        acilma = acilan.get(yol, 0)
        t, nasil = (mtime, "değiştirildi") if mtime >= acilma - 60 else (acilma, "açıldı")
        if bas_t <= t <= bit_t + 60:
            bulunan[yol] = (t, nasil)

    kelimeler = ad_kelimeleri(metin)
    ad_tutmadi = False
    if kelimeler:
        eslesen = {y: v for y, v in bulunan.items() if DB.ad_puani(kelimeler, y) >= 0.5}
        ad_tutmadi = not eslesen and bool(bulunan)
        bulunan = eslesen or bulunan
    sirali = sorted(bulunan.items(), key=lambda x: -x[1][0])[:n]
    return {"dosyalar": [{"yol": y, "zaman": datetime.fromtimestamp(t), "nasil": nasil} for y, (t, nasil) in sirali],
            "etiket": etiket, "ad_tutmadi": ad_tutmadi, "kelimeler": kelimeler}


# ---------------------------------------------------------------- cevap
def zaman_yazisi(t, simdi=None):
    simdi = simdi or datetime.now()
    fark = (_gun_basi(simdi) - _gun_basi(t)).days
    if fark == 0:
        return f"bugün {t:%H:%M}"
    if fark == 1:
        return f"dün {t:%H:%M}"
    if 1 < fark < 7:
        return f"{GUN_ADLARI[t.weekday()]} {t:%H:%M}"
    return f"{t:%d.%m.%Y %H:%M}"


def cevap(metin, tur="liste", sonuc=None, ac=None, simdi=None):
    """Kullanıcıya gösterilecek metin. rag.son_kaynaklar doldurulur: arayüz ↗ Aç ve 📂 Klasör düğmeleri koyar."""
    sonuc = sonuc or listele(metin, simdi)
    dosyalar, etiket = sonuc["dosyalar"], sonuc["etiket"]
    rag.son_kaynaklar.clear()
    ne_zaman = f"{etiket[0].upper()}{etiket[1:]}" if etiket else f"Son {VARSAYILAN_GUN} günde"
    if not dosyalar:
        return (f"🕘 {ne_zaman} değiştirilen ya da açılan bir belge bulamadım. Ev klasörüne ve Belgeler "
                "sekmesindeki klasörlere baktım. Başka bir zaman aralığı deneyebilirsin: \"geçen hafta\", "
                "\"son 3 gün\" ya da \"bu ay\".")
    for d in dosyalar:
        rag.son_kaynaklar.append({"dosya": os.path.basename(d["yol"]), "yol": d["yol"], "konum": "", "klasor": True})
    if tur == "ac":
        ilk = dosyalar[0]["yol"]
        try:
            (ac or DB._ac)(ilk)
            return f"↗ Açtım: {os.path.basename(ilk)} ({zaman_yazisi(dosyalar[0]['zaman'], simdi)})\n" \
                   f"📁 {DB.kisa_yol(os.path.dirname(ilk))}"
        except Exception as e:
            return f"❌ Açamadım ({e}). Dosya: {DB.kisa_yol(ilk)}"
    satirlar = []
    if sonuc["ad_tutmadi"]:
        satirlar.append(f"Adında \"{' '.join(sonuc['kelimeler'])}\" geçen bir dosya yok; o aralıktaki tüm belgeler:")
    satirlar.append(f"🕘 {ne_zaman} üzerinde çalıştığın dosyalar (en yeniden eskiye):")
    for i, d in enumerate(dosyalar, 1):
        satirlar.append(f"\n{i}. {os.path.basename(d['yol'])}\n   📁 {DB.kisa_yol(os.path.dirname(d['yol']))}\n"
                        f"   {zaman_yazisi(d['zaman'], simdi)} · {d['nasil']}")
    return "\n".join(satirlar)
