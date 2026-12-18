"""
Dosya bulucu: "kira sözleşmem nerede?", "bütçe tablomu aç", "içinde D vitamini geçen dosyayı bul".

Nereye bakar (hepsi yerel, hiçbir şey bilgisayardan çıkmaz):
- Belgeler sekmesine eklenen klasörlerdeki dosyalar: ada göre, açıkça dosya istendiyse içeriğe göre de.
- Ev klasörü (gizli ve sistem klasörleri hariç): sadece dosya adına göre. Liste arka planda çıkarılır ve
  birkaç dakika saklanır; ilk aramada en fazla ARAMA_SURESI saniye taranır.

Ad eşleşmesi Türkçe karakterden, büyük/küçük harften ve ekten bağımsızdır: "sözleşmem" ↔ "sozlesmesi",
"bütçe tablom" ↔ "butce_2026.xlsx" ("tablo" dosya türünü anlatır: xlsx/csv bonus alır).
"""
import difflib
import os
import re
import threading
import time
from datetime import datetime

from dodi import rag
from dodi.dil import m

ARAMA_KOKLERI = None           # None: ev klasörü. Testler/değerlendirme kendi klasörünü verir.
ARAMA_SURESI = 4.0             # ev klasörü taraması için üst sınır (saniye)
EN_FAZLA_DOSYA = 300_000
LISTE_OMRU = 10 * 60           # ev klasörü listesi bu kadar saniye saklanır
ATLANAN = {"node_modules", "__pycache__", "venv", ".venv", "site-packages", "snap", "AppData", "Library",
           "miniconda3", "anaconda3", "go", "dodi_data", "build", "dist", "target", "Android", "Steam",
           "$RECYCLE.BIN", "Program Files", "Windows"}

TURLER = {  # kullanıcının dediği tür → uzantılar
    "pdf": {".pdf"},
    "tablo": {".xlsx", ".xls", ".csv", ".ods"}, "excel": {".xlsx", ".xls", ".csv"},
    "sunum": {".pptx", ".ppt", ".odp", ".key"}, "slayt": {".pptx", ".ppt", ".odp"},
    "powerpoint": {".pptx", ".ppt"},
    "word": {".docx", ".doc", ".odt"}, "doküman": {".docx", ".doc", ".odt", ".pdf"},
    "fotoğraf": {".jpg", ".jpeg", ".png", ".heic", ".webp"}, "resim": {".jpg", ".jpeg", ".png", ".webp"},
    "görsel": {".jpg", ".jpeg", ".png", ".webp"}, "foto": {".jpg", ".jpeg", ".png", ".heic"},
    "metin": {".txt", ".md"},
    # İngilizce
    "spreadsheet": {".xlsx", ".xls", ".csv", ".ods"}, "presentation": {".pptx", ".ppt", ".odp", ".key"},
    "slides": {".pptx", ".ppt", ".odp"}, "photo": {".jpg", ".jpeg", ".png", ".heic", ".webp"},
    "picture": {".jpg", ".jpeg", ".png", ".heic", ".webp"}, "image": {".jpg", ".jpeg", ".png", ".webp"},
}
DOLGU = {
    "nerede", "neredeydi", "nerde", "nereye", "nerededir", "hangi", "klasor", "klasorde", "klasorunde",
    "klasorde", "dosya", "dosyasi", "dosyam", "dosyami", "dosyasini", "dosyalarim", "dosyalarimi", "dosyalari",
    "dosyayi", "dosyalar", "bul", "bulur", "bulabilir", "musun", "misin", "misiniz", "benim", "bana", "goster",
    "yerini", "konumu", "ac", "acar", "acabilir", "belge", "belgem", "belgemi", "belgeyi", "belgesi",
    "bilgisayarimda", "bilgisayarda", "kaydettigim", "koydugum", "olan", "oldugu", "yazdigi", "gecen", "icinde",
    "the", "where", "is", "my", "file", "find", "open", "bir", "bu", "su", "ile", "ki", "acaba", "lutfen", "var",
    "mi", "mu", "ne", "kaydettim", "koydum", "soyle", "ara", "icinden", "yer", "aliyor", "geciyor", "yaziyor",
    # İngilizce
    "files", "document", "documents", "folder", "folders", "a", "an", "of", "in", "on", "at", "to", "for", "with",
    "that", "which", "where's", "wheres", "are", "was", "did", "do", "does", "can", "could", "you", "please", "show",
    "me", "i", "saved", "save", "put", "kept", "it", "its", "computer", "search", "locate", "mentions", "mention",
    "mentioning", "contains", "containing", "says", "about", "whats", "what", "has", "have", "there",
}
_HARF = str.maketrans("çğıöşüâîûÇĞİÖŞÜ", "cgiosuaiuCGIOSU")

_NEREDE = re.compile(r"\bnerede(ydi|dir)?\b|\bnerde\b|hangi\s+klas[öo]r|nereye\s+(kaydett|koyd)|"
                     r"yerini\s+(s[öo]yle|g[öo]ster)|\bkonumu\b|\bwhere(\s+is|'s|\s+are|\s+did\s+i)\b")
_BUL = re.compile(r"\b(bul|ara)(ur|abilir|ır)?\s*(mus[ıiu]n|mis[ıi]n|m[ıi]s[ıi]n)?\b|\b(find|locate)\b")
_AC = re.compile(r"\ba[çc](ar|abilir)?\s*(m[ıi]s[ıi]n|mis[ıi]n)?\s*[.!?]*\s*$|\bopen\b")
_DOSYA_KELIMESI = re.compile(r"\b(dosya|belge|klas[öo]r|pdf|excel|word|powerpoint|tablo|sunum|slayt|"
                             r"foto|fotoğraf|resim|görsel|doküman|file|document|folder|spreadsheet|presentation|"
                             r"slides|photo|picture|image)\w*")


def katla(metin):
    """Türkçe karakter ve büyük/küçük harften bağımsız biçim."""
    return metin.replace("İ", "i").replace("I", "ı").lower().translate(_HARF)


def _kelimeler(metin):
    parca = re.sub(r"([a-z])([A-Z])", r"\1 \2", metin)           # camelCase → camel Case
    parca = re.sub(r"(?<=[^\W\d])(?=\d)|(?<=\d)(?=[^\W\d])", " ", parca)   # Odev2 → Odev 2
    return [k for k in re.split(r"[^0-9a-z]+", katla(parca)) if k]


# ---------------------------------------------------------------- niyet
def niyet(metin):
    """Dosya arama isteği mi? {"tur": "bul"|"ac", "acik": dosya kelimesi geçiyor mu} ya da None."""
    k = metin.lower()
    acik = bool(_DOSYA_KELIMESI.search(k))
    if _AC.search(k) and (acik or len(_icerik_kelimeleri(metin)) >= 1):
        return {"tur": "ac", "acik": acik}
    if _NEREDE.search(k) or _BUL.search(k):
        return {"tur": "bul", "acik": acik}
    return None


_TUR_KOKLERI = tuple(katla(t) for t in TURLER)


def _icerik_kelimeleri(soru):
    """Dosyayı anlatan kelimeler: dolgu ve tür kelimeleri (ekleriyle: "tablom", "sunumum") hariç."""
    return [k for k in _kelimeler(soru)
            if len(k) >= 2 and k not in DOLGU and not k.startswith(_TUR_KOKLERI)]


def _istenen_turler(soru):
    k = katla(soru)
    return set().union(*(u for t, u in TURLER.items() if re.search(rf"\b{katla(t)}", k))) or None


# ---------------------------------------------------------------- aday dosyalar
_ev_listesi, _ev_zamani, _ev_kilidi = [], 0.0, threading.Lock()


def _kokler():
    return ARAMA_KOKLERI if ARAMA_KOKLERI is not None else [os.path.expanduser("~")]


def _tara(kokler, sure=ARAMA_SURESI):
    bitis, sonuc = time.monotonic() + sure, []
    for kok in kokler:
        for dizin, alt, dosyalar in os.walk(kok):
            alt[:] = [a for a in alt if not a.startswith(".") and a not in ATLANAN]
            sonuc += [os.path.join(dizin, d) for d in dosyalar if not d.startswith((".", "~$"))]
            if len(sonuc) > EN_FAZLA_DOSYA or time.monotonic() > bitis:
                return sonuc
    return sonuc


def ev_listesi(yenile=False, en_eski=LISTE_OMRU):
    """Ev klasöründeki dosyaların yolları (önbellekli; liste en_eski saniyeden eskiyse yeniden taranır)."""
    global _ev_listesi, _ev_zamani
    with _ev_kilidi:
        if yenile or not _ev_listesi or time.time() - _ev_zamani > en_eski:
            _ev_listesi, _ev_zamani = _tara(_kokler()), time.time()
        return _ev_listesi


def isit():
    """Uygulama açılışında arka planda çağrılır: ilk aramada beklenmesin."""
    threading.Thread(target=ev_listesi, daemon=True).start()


def _ic_dosya_mi(yol):
    return yol.startswith(rag.DATA_DIR + os.sep)


def _adaylar(en_eski=LISTE_OMRU):
    indeksli = [y for y in rag.indeks_durumu() if not _ic_dosya_mi(y)]
    return list(dict.fromkeys(indeksli + ev_listesi(en_eski=en_eski))), set(indeksli)


# ---------------------------------------------------------------- puanlama
def _kelime_eslesmesi(s, d):
    if s == d:
        return 1.0
    kisa = min(len(s), len(d))
    ortak = len(os.path.commonprefix([s, d]))
    if kisa >= 4 and ortak >= max(4, kisa - 3):                 # Türkçe ekler: sözleşmem ↔ sozlesmesi
        return 0.9
    if kisa >= 5 and difflib.SequenceMatcher(None, s, d).ratio() >= 0.85:   # yazım hatası
        return 0.8
    return 0.0


def ad_puani(soru_kelimeleri, yol, turler=None):
    if not soru_kelimeleri:
        return 0.0
    ad = _kelimeler(os.path.splitext(os.path.basename(yol))[0])
    ust = _kelimeler(os.path.basename(os.path.dirname(yol)))
    toplam = 0.0
    for s in soru_kelimeleri:
        en_iyi = max((_kelime_eslesmesi(s, d) for d in ad), default=0.0)
        en_iyi = max(en_iyi, 0.6 * max((_kelime_eslesmesi(s, d) for d in ust), default=0.0))
        toplam += en_iyi
    puan = toplam / len(soru_kelimeleri)
    if turler:
        puan = puan + 0.15 if os.path.splitext(yol)[1].lower() in turler else puan * 0.6
    return min(puan, 1.0)


def bul(soru, icerik=True, n=5):
    """[{"yol", "skor", "neden": "ad"|"içerik"}] en iyiden başlayarak."""
    kelimeler = _icerik_kelimeleri(soru)
    turler = _istenen_turler(soru)
    adaylar, indeksli = _adaylar()
    puanlar = {}
    for yol in adaylar:
        p = ad_puani(kelimeler, yol, turler)
        if p >= 0.5:
            puanlar[yol] = (p + (0.03 if yol in indeksli else 0), "ad")
    # Adı iyi eşleşen dosya varsa içerik araması yapılmaz (alakasız belgeler listeye karışmasın)
    if icerik and kelimeler and max((p for p, _ in puanlar.values()), default=0) < 0.85:
        try:
            for sira, s in enumerate(rag.ara(" ".join(kelimeler), k=8)):
                # anlamca yakın, ya da aranan kelimelerin çoğu birebir geçiyor (tek kelimede anlam puanı düşük kalır)
                kapsama = s.get("kapsama", 0)
                if _ic_dosya_mi(s["yol"]) or (s["skor"] < 0.45 and kapsama < 0.75):
                    continue
                p = max(min(0.95, s["skor"] + 0.25), 0.55 + 0.3 * kapsama if kapsama >= 0.75 else 0) * (0.97 ** sira)
                if turler and os.path.splitext(s["yol"])[1].lower() not in turler:
                    p *= 0.6
                if p > puanlar.get(s["yol"], (0,))[0]:
                    puanlar[s["yol"]] = (p, "içerik")
        except rag.OllamaYok:
            pass
    def mtime(y):
        try:
            return os.path.getmtime(y)
        except OSError:
            return 0
    if not kelimeler and turler:                       # "sunumumu aç": o türdeki en son dosyalar
        for yol in sorted((y for y in adaylar if os.path.splitext(y)[1].lower() in turler), key=mtime)[-n:]:
            puanlar[yol] = (0.5, "tür")
    sirali = sorted(puanlar.items(), key=lambda x: (-x[1][0], -mtime(x[0])))
    en_iyi = sirali[0][1][0] if sirali else 0
    return [{"yol": y, "skor": round(p, 3), "neden": neden} for y, (p, neden) in sirali[:n]
            if p >= en_iyi * 0.6 and os.path.exists(y)]


# ---------------------------------------------------------------- cevap
def _boyut(b):
    for birim in ("B", "KB", "MB", "GB"):
        if b < 1024 or birim == "GB":
            return f"{b:.0f} {birim}" if birim == "B" else f"{b:.1f} {birim}".replace(".0 ", " ")
        b /= 1024


def kisa_yol(yol):
    ev = os.path.expanduser("~")
    return "~" + yol[len(ev):] if yol.startswith(ev + os.sep) else yol


def cevap(soru, tur="bul", sonuclar=None, ac=None):
    """Kullanıcıya gösterilecek metin. rag.son_kaynaklar doldurulur: arayüz ↗ Aç ve 📂 Klasör düğmeleri koyar."""
    sonuclar = bul(soru) if sonuclar is None else sonuclar
    rag.son_kaynaklar.clear()
    if not sonuclar:
        return m("dosya_yok")
    for s in sonuclar:
        rag.son_kaynaklar.append({"dosya": os.path.basename(s["yol"]), "yol": s["yol"], "konum": "", "klasor": True})
    ilk = sonuclar[0]
    tek_aday = len(sonuclar) == 1 or ilk["skor"] - sonuclar[1]["skor"] >= 0.15
    if tur == "ac" and tek_aday:
        try:
            (ac or _ac)(ilk["yol"])
            return m("actim", ad=os.path.basename(ilk["yol"])) + f"\n📁 {kisa_yol(os.path.dirname(ilk['yol']))}"
        except Exception as e:
            return m("acamadim", e=e, yol=kisa_yol(ilk["yol"]))
    satirlar = [m("bulduklarim") if len(sonuclar) > 1 else m("buldum")]
    for i, s in enumerate(sonuclar, 1):
        try:
            st = os.stat(s["yol"])
            bilgi = f"{datetime.fromtimestamp(st.st_mtime):%d.%m.%Y} · {_boyut(st.st_size)}"
        except OSError:
            bilgi = ""
        neden = m("icerige_gore") if s["neden"] == "içerik" else ""
        satirlar.append(f"\n{i}. {os.path.basename(s['yol'])}\n   📁 {kisa_yol(os.path.dirname(s['yol']))}\n"
                        f"   {bilgi}{neden}")
    if tur == "ac":
        satirlar.append(m("hangisini_acayim"))
    return "\n".join(satirlar)


def _ac(yol):
    from dodi import kaynak_ac
    kaynak_ac.ac(yol)
