"""Dodi'nin uzun süreli hafızası: kullanıcı hakkında hatırlanan kısa bilgiler, projelere ayrılmış.

Notlardan farkı: notları kullanıcı kendisi sorar; hafızayı Dodi cevap verirken kendisi kullanır.

- Kayıt: "hatırla: ..." denince hemen; ya da sohbette kalıcı bir bilgi geçince yerel model "hafızama ekleyeyim
  mi?" diye önerir, kullanıcı "evet" demeden kaydetmez (oneri()).
- Proje: "Dodi projesi için hatırla: ..." denirse o proje (yoksa açılır). Denmezse yerel model mevcut
  projelerden uygun olanı seçer; uymuyorsa ya da Ollama kapalıysa "Genel".
- Kullanım: ilgili() soruya anlamca yakın birkaç kaydı verir. Bunlar Groq'a giden soruya da eklenir (kullanıcı
  bunu seçti, 2026-12-21). Belge içerikleri hafızaya girmez, Groq'a da gitmez.

Veri: dodi_data/hafiza.json (bu bilgisayara özel, git'e girmez).
"""
import json
import logging
import math
import os
import re
import threading
import time
import uuid

from dodi import rag

log = logging.getLogger(__name__)

GENEL = "Genel"
ESIK = 0.52                    # bge-m3 kosinüs: ilgisiz sorular ~0.40-0.48, ilgililer 0.58+ (2026-12-21 denemesi)
EN_FAZLA_ILGILI = 4
_kilit = threading.RLock()


# ---------------------------------------------------------------- depolama
def dosya():
    return os.path.join(rag.DATA_DIR, "hafiza.json")       # testler rag.veri_dizinini_ayarla ile taşır


def _oku():
    veri = rag._json_oku(dosya(), {})
    veri.setdefault("projeler", [GENEL])
    veri.setdefault("kayitlar", [])
    if GENEL not in veri["projeler"]:
        veri["projeler"].insert(0, GENEL)
    return veri


def _yaz(veri):
    rag._json_yaz(dosya(), veri)


def projeler():
    with _kilit:
        return list(_oku()["projeler"])


def kayitlar(proje=None):
    with _kilit:
        k = _oku()["kayitlar"]
    return [x for x in k if proje is None or x["proje"] == proje]


def gruplu():
    """{proje: [kayıt, ...]}: ayarlar penceresi için; boş projeler de listelenir."""
    with _kilit:
        veri = _oku()
    sonuc = {p: [] for p in veri["projeler"]}
    for k in veri["kayitlar"]:
        sonuc.setdefault(k["proje"], []).append(k)
    return sonuc


def _proje_adi(ad):
    ad = re.sub(r"\s+", " ", (ad or "").strip(" .,:;\"'“”"))
    return ad[:1].upper() + ad[1:] if ad else ""


def _var_olan(projeler_, ad):
    """Büyük/küçük harf ve Türkçe karakter farkını yok sayarak mevcut proje adı."""
    from dodi.dosya_bulucu import katla
    return next((p for p in projeler_ if katla(p) == katla(ad)), None)


def proje_ekle(ad):
    ad = _proje_adi(ad)
    if not ad:
        raise ValueError("Proje adı boş olamaz.")
    with _kilit:
        veri = _oku()
        mevcut = _var_olan(veri["projeler"], ad)
        if mevcut:
            return mevcut
        veri["projeler"].append(ad)
        _yaz(veri)
        return ad


def proje_yeniden_adlandir(eski, yeni):
    yeni = _proje_adi(yeni)
    if eski == GENEL or not yeni:
        raise ValueError("Genel projesinin adı değiştirilemez." if eski == GENEL else "Proje adı boş olamaz.")
    with _kilit:
        veri = _oku()
        hedef = _var_olan(veri["projeler"], yeni)
        if hedef and hedef != eski:                    # var olan bir projeyle birleştir
            veri["projeler"].remove(eski)
            yeni = hedef
        else:
            veri["projeler"][veri["projeler"].index(eski)] = yeni
        for k in veri["kayitlar"]:
            if k["proje"] == eski:
                k["proje"] = yeni
        _yaz(veri)
        return yeni


def proje_sil(ad):
    """Projeyi kaldırır; kayıtları silinmez, Genel'e taşınır."""
    if ad == GENEL:
        raise ValueError("Genel projesi silinemez.")
    with _kilit:
        veri = _oku()
        if ad in veri["projeler"]:
            veri["projeler"].remove(ad)
        for k in veri["kayitlar"]:
            if k["proje"] == ad:
                k["proje"] = GENEL
        _yaz(veri)


def ekle(metin, proje=None, tahmin=True):
    """Yeni kayıt. proje verilmezse tahmin edilir (tahmin=False ise Genel). Kaydı döner."""
    metin = re.sub(r"\s+", " ", (metin or "").strip())
    if len(metin) < 2:
        raise ValueError("Hatırlanacak bir şey yok.")
    if proje:
        proje = proje_ekle(proje)
    else:
        proje = proje_tahmin_et(metin) if tahmin else GENEL
    kayit = {"id": uuid.uuid4().hex[:10], "metin": metin, "proje": proje,
             "zaman": time.strftime("%Y-%m-%d %H:%M"), "vektor": _vektor(metin)}
    with _kilit:
        veri = _oku()
        if proje not in veri["projeler"]:
            veri["projeler"].append(proje)
        veri["kayitlar"].append(kayit)
        _yaz(veri)
    return kayit


def _guncelle(kimlik, **alanlar):
    with _kilit:
        veri = _oku()
        for k in veri["kayitlar"]:
            if k["id"] == kimlik:
                k.update(alanlar)
                if "proje" in alanlar and alanlar["proje"] not in veri["projeler"]:
                    veri["projeler"].append(alanlar["proje"])
                _yaz(veri)
                return k
    raise KeyError(kimlik)


def tasi(kimlik, proje):
    return _guncelle(kimlik, proje=proje_ekle(proje))


def duzenle(kimlik, metin):
    metin = re.sub(r"\s+", " ", metin.strip())
    if len(metin) < 2:
        raise ValueError("Kayıt boş olamaz.")
    return _guncelle(kimlik, metin=metin, vektor=_vektor(metin))


def sil(kimlik):
    with _kilit:
        veri = _oku()
        once = len(veri["kayitlar"])
        veri["kayitlar"] = [k for k in veri["kayitlar"] if k["id"] != kimlik]
        _yaz(veri)
        return len(veri["kayitlar"]) < once


def son_kayit():
    k = kayitlar()
    return max(k, key=lambda x: x["zaman"]) if k else None


# ---------------------------------------------------------------- arama
def _vektor(metin):
    try:
        return rag._gom([metin])[0]
    except Exception:                                    # Ollama kapalı: kelime eşleşmesine düşülür
        return None


def _eksik_vektorleri_tamamla():
    with _kilit:
        veri = _oku()
        for k in veri["kayitlar"]:
            if not k.get("vektor"):
                k["vektor"] = _vektor(k["metin"])
        _yaz(veri)
        return veri["kayitlar"]


def _kosinus(a, b):
    ab = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return ab / (na * nb) if na and nb else 0.0


def _kelimeler(metin):
    from dodi.dosya_bulucu import katla
    return {w for w in re.findall(r"\w+", katla(metin)) if len(w) >= 4}


def ilgili(soru, n=EN_FAZLA_ILGILI, esik=ESIK):
    """Soruya anlamca yakın en fazla n kayıt, en yakını önce."""
    hepsi = kayitlar()
    if not hepsi or not soru.strip():
        return []
    sv = _vektor(soru)
    if sv is not None and any(not k.get("vektor") for k in hepsi):
        hepsi = _eksik_vektorleri_tamamla()             # Ollama kapalıyken eklenenler
    puanli = []
    for k in hepsi:
        if sv is not None and k.get("vektor"):
            puan, sinir = _kosinus(sv, k["vektor"]), esik
        else:                                            # yedek: ortak kelime oranı (kök eşleşmesi kabaca)
            a, b = _kelimeler(soru), _kelimeler(k["metin"])
            ortak = sum(1 for x in a if any(x[:5] == y[:5] for y in b))
            puan = ortak / min(len(a), 2) if a else 0.0       # 1 anlamlı ortak kelime = 0.5
            sinir = min(esik, 0.5)
        if puan >= sinir:
            puanli.append((puan, k))
    puanli.sort(key=lambda x: -x[0])
    return [k for _, k in puanli[:n]]


def baglam_metni(soru):
    """Groq'a giden sistem talimatına eklenecek blok; ilgili kayıt yoksa boş."""
    secilen = ilgili(soru)
    if not secilen:
        return ""
    satirlar = "\n".join(f"- {k['metin']}" + (f" (proje: {k['proje']})" if k["proje"] != GENEL else "")
                         for k in secilen)
    return ("\n\nKULLANICI HAKKINDA HATIRLADIKLARIN (kullanıcının kendi söyledikleri; soruyla ilgiliyse kullan, "
            "ilgisizse hiç bahsetme):\n" + satirlar)


# ---------------------------------------------------------------- yerel model: proje tahmini ve öneri
def proje_tahmin_et(metin):
    """Mevcut projelerden biri; uymuyorsa ya da model yoksa Genel. Yeni proje açmaz."""
    secenekler = [p for p in projeler() if p != GENEL]
    if not secenekler:
        return GENEL
    from dodi.dosya_bulucu import katla
    km = katla(metin)
    adda_gecen = [p for p in secenekler if katla(p) in km]
    if len(adda_gecen) == 1:                              # proje adı cümlede geçiyor: modele gerek yok
        return adda_gecen[0]
    # adın bir kelimesi cümledeki bir kelimenin başında geçiyor ("Bitirme tezi" ← "tez jürisinde")
    kelimeler = re.findall(r"\w+", km)
    kismi = [p for p in secenekler
             if any(len(w) >= 3 and any(k.startswith(w) for k in kelimeler) for w in re.findall(r"\w+", katla(p)))]
    if len(kismi) == 1:
        return kismi[0]
    try:
        cevap = rag._sohbet([
            {"role": "system", "content":
                "Bir bilgiyi hangi projeye ait olduğuna göre sınıflandırıyorsun. Yalnızca listedeki proje "
                "adlarından birini ya da 'Genel' yaz. Bilgi bir projenin konusuyla, işiyle, kişileriyle ya da "
                "bilinenleriyle ilgiliyse o projeyi seç (ör. danışman, jüri, kaynak biçimi → tez projesi). "
                "Kişisel bilgiler (yemek, sağlık, aile, zevkler) ve hiçbir projeye uymayanlar 'Genel'. "
                "Açıklama ekleme."},
            {"role": "user", "content": "PROJELER:\n" + "\n".join(_proje_satiri(p) for p in secenekler)
                + f"\n\nBİLGİ: {metin}\n\nPROJE:"}], en_fazla=20)
    except Exception:
        return GENEL
    cevap = cevap.strip().strip("-*•\"'“” .").split("\n")[0]
    return _var_olan(secenekler, cevap) or GENEL


def _proje_satiri(proje):
    """Modelin projeyi tanıması için adı ve birkaç kaydı."""
    ornek = "; ".join(k["metin"][:80] for k in kayitlar(proje)[-3:])
    return f"- {proje}" + (f" (bu projede bilinenler: {ornek})" if ornek else "")


# Önerilecek mesajlar önce ucuz bir süzgeçten geçer: soru değil, birinci şahıs ve kalıcı bilgi kokuyor.
_SORU = re.compile(r"\?\s*$|^\s*(ne|neden|nasıl|kim|hangi|kaç|nerede|niye|what|why|how|who|which|when|where|"
                   r"can|could|would|is|are|do|does)\b", re.I)
_KALICI = re.compile(
    r"\b(ben\w*|benim|adım|ismim|doğum\s*gün|yaşındayım|alerji\w*|sev(er|iyor|mem|mi)\w*|"
    r"tercih\w*|kullanıyorum|çalışıyorum|okuyorum|yaşıyorum|oturuyorum|hep\s|genelde|her\s+zaman|asla|"
    r"projem\w*|proje\w*\s+(için|de|da)|deadline|teslim\w*|hocam\w*|danışman\w*|"
    r"i\s+am|i'?m\s|my\s|i\s+(prefer|like|love|hate|use|work|live|study|always|never|usually))\b", re.I)
_ONERI_SISTEM = (
    "Görevin: kullanıcının mesajında, kişisel asistanının İLERİDE de işine yarayacak KALICI bir bilgi var mı bulmak. "
    "Kalıcı bilgi: nerede yaşadığı, ne iş yaptığı/okuduğu, beslenmesi, sağlığı (alerji vb.), sevdikleri ve "
    "tercihleri, alışkanlıkları, yakınlarının bilgileri, süren projelerinin bilgileri (amaç, teknoloji, teslim "
    "tarihi, ekip). Mesajın geri kalanı bir soru ya da istek olsa bile içindeki kalıcı bilgiyi yakala. "
    "Kalıcı DEĞİL: tek seferlik planlar ve randevular, o günkü ruh hâli, selam ve teşekkür, sorunun kendisi.\n"
    "Varsa bilgiyi kullanıcıdan 'Kullanıcı' diye söz ederek tek kısa cümleyle yaz. Yoksa yalnızca YOK yaz.\n\n"
    "Örnekler:\n"
    "MESAJ: ben kahvemi hep sütsüz içerim → Kullanıcı kahvesini sütsüz içer.\n"
    "MESAJ: bu arada ben vejetaryenim, akşam için tarif önerir misin → Kullanıcı vejetaryendir.\n"
    "MESAJ: Ankara'da oturuyorum, hafta sonu ne yapsam → Kullanıcı Ankara'da yaşar.\n"
    "MESAJ: bitirme projemde Flutter kullanıyorum → Kullanıcı bitirme projesinde Flutter kullanıyor.\n"
    "MESAJ: yarın 10'da toplantım var → YOK\n"
    "MESAJ: çok yorgunum bugün → YOK\n"
    "MESAJ: ben de onu soracaktım, kaç derece olacak → YOK")


def oneri(mesaj):
    """Mesajda hafızaya değer kalıcı bir bilgi varsa kısa cümlesi, yoksa None (yerel model; Groq'a gitmez)."""
    from dodi import ayarlar
    if os.getenv("DODI_HAFIZA_ONERI") == "0" or ayarlar.al("hafiza_oneri") is False:
        return None
    if len(mesaj) < 12 or len(mesaj) > 600 or _SORU.search(mesaj.strip()) or not _KALICI.search(mesaj):
        return None
    try:
        cevap = rag._sohbet([{"role": "system", "content": _ONERI_SISTEM},
                             {"role": "user", "content": f"MESAJ: {mesaj}\n\nCEVAP:"}], en_fazla=60)
    except Exception:
        return None
    cevap = cevap.strip().strip("\"'“” ").split("\n")[0].strip().removeprefix("→").strip()
    if not cevap or re.match(r"^(yok|none|no)\b", cevap, re.I) or len(cevap) > 200:
        return None
    if any(_benzer(cevap, k["metin"]) for k in kayitlar()):       # zaten biliyor
        return None
    return cevap


def _benzer(a, b):
    ka, kb = _kelimeler(a), _kelimeler(b)
    return bool(ka) and len(ka & kb) / len(ka | kb) >= 0.7


# ---------------------------------------------------------------- sohbetten gelen cümleler
# "Dodi projesi için hatırla: ...", "hatırla: X", "bunu hafızana ekle: X", "remember for project X: ..."
_PROJE_ON = re.compile(r"^\s*(?P<p>[\wçğıöşüÇĞİÖŞÜ .\-]{2,40}?)\s+proje(si|sinde|sine|siyle)?\s+(için|ile\s+ilgili)"
                       r"\s*[:,\-–]?\s*", re.I)
_PROJE_EN = re.compile(r"^\s*(for|in)\s+(the\s+)?(?P<p>[\w .\-]{2,40}?)\s+project\s*[:,\-–]?\s*", re.I)
_PROJE_EN2 = re.compile(r"^\s*(for|in)\s+project\s+(?P<p>[\w.\-]{2,40})\s*[:,\-–]?\s*", re.I)
_KOMUT = re.compile(
    r"^\s*(lütfen\s+)?((şunu|bunu)\s+)?(hatırla|hafızana\s+(ekle|kaydet|al|yaz)|belleğine\s+(ekle|kaydet)|"
    r"remember(?!\s+that\b)(\s+this)?|add\s+(this\s+)?to\s+(your\s+)?memory|save\s+(this\s+)?to\s+(your\s+)?memory)\b"
    r"(\s+ki)?\s*[:,\-–]?\s*(?P<m>.*)$", re.I | re.S)
_KOMUT_SON = re.compile(r"^(?P<m>.+?)[\s,.]*(diye\s+)?(bunu\s+|şunu\s+)?(hatırla|hafızana\s+(ekle|kaydet|al))\s*[.!]?\s*$",
                        re.I | re.S)


def komut_coz(metin):
    """("bilgi", "proje" ya da None) — hafızaya kaydetme komutu değilse None."""
    t = metin.strip()
    proje = None
    for desen in (_PROJE_ON, _PROJE_EN2, _PROJE_EN):
        es = desen.match(t)
        if es:
            kalan = t[es.end():]
            if _KOMUT.match(kalan) or _KOMUT_SON.match(kalan):
                proje, t = _proje_adi(es.group("p")), kalan
            break
    es = _KOMUT.match(t)
    if es:
        bilgi = es.group("m").strip()
        # "hatırla: Dodi projesi için ..." sırası da olur
        for desen in (_PROJE_ON, _PROJE_EN2, _PROJE_EN):
            ep = desen.match(bilgi)
            if ep and not proje:
                proje, bilgi = _proje_adi(ep.group("p")), bilgi[ep.end():]
        return (bilgi.strip(), proje) if len(bilgi.strip()) >= 2 else None
    es = _KOMUT_SON.match(t)
    if es and not re.search(r"hatırlat", rag._kucuk(t)):
        bilgi = es.group("m").strip()
        return (bilgi, proje) if len(bilgi) >= 2 else None
    return None


def disari_aktar():
    """Hafızanın okunur özeti (proje başlıklarıyla), vektörsüz."""
    return json.dumps({p: [k["metin"] for k in ks] for p, ks in gruplu().items()}, ensure_ascii=False, indent=2)
