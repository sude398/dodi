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


