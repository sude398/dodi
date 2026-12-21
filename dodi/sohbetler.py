"""Sohbet geçmişi: her sohbet dodi_data/sohbetler/<kimlik>.json içinde (bu bilgisayara özel, git'e girmez).

Sohbet sekmesinin yan paneli buradan listeler; eski bir sohbet açılınca mesajları geri yüklenir ve Groq ajanının
kısa hafızası (son 6 mesaj) o sohbetten kurulur, böylece kaldığın yerden devam edilir.
"""
import os
import re
import threading
import uuid
from datetime import date, datetime, timedelta

from dodi import rag

_kilit = threading.RLock()
BASLIK_UZUNLUGU = 42


def klasor():
    return os.path.join(rag.DATA_DIR, "sohbetler")          # testler rag.veri_dizinini_ayarla ile taşır


def acik_mi():
    """Ayarlardan kapatılabilir; DODI_SOHBET_KAYDET=0 testler ve demo için."""
    from dodi import ayarlar
    return os.getenv("DODI_SOHBET_KAYDET") != "0" and ayarlar.al("sohbet_kaydet", True) is not False


def _yol(kimlik):
    if not re.fullmatch(r"[\w-]+", kimlik or ""):
        raise ValueError(f"Geçersiz sohbet kimliği: {kimlik!r}")
    return os.path.join(klasor(), f"{kimlik}.json")


_son_zaman = [datetime.min]
_zaman_kilidi = threading.Lock()


def _simdi():
    """Mikro saniyeli zaman; hep artar. Windows'ta saat ~15 ms adımla ilerler, art arda iki kayıt aynı zamanı
    alıp sıralama karışmasın diye bir öncekinin en az 1 µs sonrası verilir."""
    with _zaman_kilidi:
        z = max(datetime.now(), _son_zaman[0] + timedelta(microseconds=1))
        _son_zaman[0] = z
    return z.strftime("%Y-%m-%d %H:%M:%S.%f")


def baslik_yap(ilk_mesaj):
    t = re.sub(r"\s+", " ", ilk_mesaj).strip()
    return t if len(t) <= BASLIK_UZUNLUGU else t[:BASLIK_UZUNLUGU - 1].rstrip() + "…"


def yeni(ilk_mesaj):
    """Yeni sohbet açar (ilk kullanıcı mesajıyla başlığı belirlenir); kimliğini döner."""
    kimlik = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    veri = {"id": kimlik, "baslik": baslik_yap(ilk_mesaj), "baslangic": _simdi(), "guncelleme": _simdi(),
            "mesajlar": []}
    with _kilit:
        os.makedirs(klasor(), exist_ok=True)
        rag._json_yaz(_yol(kimlik), veri)
    return kimlik


def yukle(kimlik):
    veri = rag._json_oku(_yol(kimlik), None)
    if not veri:
        raise KeyError(kimlik)
    return veri


def ekle(kimlik, rol, metin):
    """rol: "user" ya da "dodi"."""
    if not metin or not metin.strip():
        return
    with _kilit:
        veri = yukle(kimlik)
        veri["mesajlar"].append({"rol": rol, "metin": metin.strip(), "zaman": _simdi()})
        veri["guncelleme"] = _simdi()
        rag._json_yaz(_yol(kimlik), veri)


def yeniden_adlandir(kimlik, baslik):
    baslik = re.sub(r"\s+", " ", baslik).strip()
    if not baslik:
        raise ValueError("Başlık boş olamaz.")
    with _kilit:
        veri = yukle(kimlik)
        veri["baslik"] = baslik[:80]
        rag._json_yaz(_yol(kimlik), veri)


def sil(kimlik):
    with _kilit:
        try:
            os.remove(_yol(kimlik))
            return True
        except FileNotFoundError:
            return False


def listele(sorgu=""):
    """[{id, baslik, guncelleme, mesaj_sayisi}], en son konuşulan önce. sorgu: başlıkta ya da mesajlarda geçen."""
    from dodi.dosya_bulucu import katla
    k = katla(sorgu.strip())
    sonuc = []
    try:
        adlar = os.listdir(klasor())
    except FileNotFoundError:
        return []
    for ad in adlar:
        if not ad.endswith(".json"):
            continue
        veri = rag._json_oku(os.path.join(klasor(), ad), None)
        if not veri or not veri.get("mesajlar"):
            continue
        if k and k not in katla(veri["baslik"]) and not any(k in katla(m["metin"]) for m in veri["mesajlar"]):
            continue
        sonuc.append({"id": veri["id"], "baslik": veri["baslik"], "guncelleme": veri["guncelleme"],
                      "mesaj_sayisi": len(veri["mesajlar"])})
    return sorted(sonuc, key=lambda s: s["guncelleme"], reverse=True)


def grup_adi(guncelleme, bugun=None):
    """Yan paneldeki tarih başlığı: Bugün, Dün, Bu hafta, Bu ay, ya da "Kasım 2026"."""
    bugun = bugun or date.today()
    g = datetime.strptime(guncelleme[:10], "%Y-%m-%d").date()
    if g == bugun:
        return "Bugün"
    if g == bugun - timedelta(days=1):
        return "Dün"
    if g > bugun - timedelta(days=7):
        return "Son 7 gün"
    if g > bugun - timedelta(days=30):
        return "Son 30 gün"
    aylar = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
             "Kasım", "Aralık"]
    return f"{aylar[g.month - 1]} {g.year}"


def groq_gecmisi(kimlik, n=6):
    """Groq ajanının kısa hafızası için son n mesaj: [("user"|"assistant", metin)]."""
    veri = yukle(kimlik)
    return [("user" if m["rol"] == "user" else "assistant", m["metin"][:2000]) for m in veri["mesajlar"][-n:]]




# ---------------------------------------------------------------- geçmiş sohbetlerde arama
aktif = None      # ekrandaki sohbetin kimliği (arayüz yazar); "ne konuşmuştuk?" araması bu sohbeti atlar


def _kokler(kelimeler):
    """Türkçe ekler için kaba kök: "dişçiye" → "disci" (katlanmış, en çok 5 harf; kısa kelimeler olduğu gibi)."""
    return [k[:5] if len(k) > 5 else k for k in kelimeler]


def _eslesen(metin, kokler):
    from dodi.dosya_bulucu import katla
    kelimeler = re.findall(r"[0-9a-z]+", katla(metin))
    return sum(1 for kok in kokler if any(w.startswith(kok) for w in kelimeler))


def ara(kelimeler, baslangic=None, bitis=None, haric=None, n=5):
    """Geçmiş sohbetlerde arar (yerel; hiçbir şey dışarı gitmez).
    kelimeler: konuyu anlatan katlanmış kelimeler (boşsa zaman aralığındaki sohbetler listelenir).
    baslangic/bitis: datetime; mesajın zamanı bu aralıkta olmalı. haric: atlanacak sohbet kimliği.
    [{id, baslik, zaman (datetime), soru, cevap, skor}] en iyi eşleşen, sonra en yeni önce."""
    kokler = _kokler(kelimeler)
    try:
        adlar = os.listdir(klasor())
    except FileNotFoundError:
        return []
    sonuc = []
    for ad in adlar:
        if not ad.endswith(".json") or ad[:-5] == haric:
            continue
        veri = rag._json_oku(os.path.join(klasor(), ad), None)
        if not veri or not veri.get("mesajlar"):
            continue
        en_iyi = None
        mesajlar = veri["mesajlar"]
        for i, msj in enumerate(mesajlar):
            zaman = datetime.fromisoformat(msj.get("zaman") or veri["guncelleme"])
            if (baslangic and zaman < baslangic) or (bitis and zaman >= bitis):
                continue
            skor = _eslesen(msj["metin"], kokler) if kokler else 1
            if kokler and skor == 0:
                continue
            # kullanıcının sorusu ve Dodi'nin cevabı birlikte gösterilir
            soru_i = i if msj["rol"] == "user" else max((j for j in range(i, -1, -1) if mesajlar[j]["rol"] == "user"),
                                                         default=i)
            cevap = next((mesajlar[j]["metin"] for j in range(soru_i + 1, len(mesajlar))
                          if mesajlar[j]["rol"] == "dodi"), "")
            aday = {"id": veri["id"], "baslik": veri["baslik"], "zaman": zaman, "soru": mesajlar[soru_i]["metin"],
                    "cevap": cevap, "skor": skor}
            if en_iyi is None or skor > en_iyi["skor"]:
                en_iyi = aday
        if en_iyi:
            sonuc.append(en_iyi)
    sonuc.sort(key=lambda s: (-s["skor"], -s["zaman"].timestamp()))
    return sonuc[:n]
