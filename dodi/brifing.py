"""
Günlük brifing: bugünün takvimi, okunmamış önemli mailler, hava durumu ve bugünkü hatırlatmalar tek mesajda.

- Hiçbir şey Groq'a gönderilmez; metin yerelde, sabit bir düzenle kurulur.
- Kaynaklar paralel sorgulanır; biri hata verirse diğerleri yine gösterilir.
- Arayüz her gün ilk açılışta (05:00'ten sonra) bir kez gösterir: gunun_ilki_mi() / gosterildi().
  .env: DODI_BRIFING=0 kapatır, DODI_SEHIR=Ankara hava durumunun şehri.
"""
import os
import re
import json
import datetime
import email.utils
from concurrent.futures import ThreadPoolExecutor

import logging

from dodi import rag

log = logging.getLogger(__name__)
from dodi import hatirlatma

def sehir():
    return os.getenv("DODI_SEHIR") or "İstanbul"


def acik():
    return os.getenv("DODI_BRIFING", "1") != "0"
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
         "Kasım", "Aralık"]


def _durum_dosyasi():
    return os.path.join(rag.DATA_DIR, "brifing.json")


def gunun_ilki_mi(simdi=None):
    """Bugün brifing henüz gösterilmediyse ve saat 05:00'i geçtiyse True."""
    simdi = simdi or datetime.datetime.now()
    if not acik() or simdi.hour < 5:
        return False
    try:
        with open(_durum_dosyasi(), encoding="utf-8") as f:
            return json.load(f).get("son") != simdi.date().isoformat()
    except (OSError, ValueError):
        return True


def gosterildi(simdi=None):
    simdi = simdi or datetime.datetime.now()
    os.makedirs(os.path.dirname(_durum_dosyasi()), exist_ok=True)
    with open(_durum_dosyasi(), "w", encoding="utf-8") as f:
        json.dump({"son": simdi.date().isoformat()}, f)


# ---------------------------------------------------------------- kaynaklar
def _takvim():
    from dodi.araclar.takvim import get_events_on_date
    etkinlikler = get_events_on_date.invoke({"tarih": "bugün"})
    satirlar = []
    for e in etkinlikler:
        t = e.get("tarih", "")
        saat = t[11:16] if "T" in t else "tüm gün"
        satirlar.append(f"• {saat}  {e.get('etkinlik', 'Başlıksız')}")
    return satirlar


def _mailler():
    """(okunmamış sayısı, [önemli okunmamışların 'kimden: konu' satırları])"""
    from googleapiclient.discovery import build
    from dodi.araclar.gmail import authenticate_gmail
    servis = build("gmail", "v1", credentials=authenticate_gmail(), cache_discovery=False)
    okunmamis = servis.users().messages().list(userId="me", q="is:unread in:inbox", maxResults=100).execute()
    sayi = len(okunmamis.get("messages", []))
    if okunmamis.get("nextPageToken"):
        sayi = f"{sayi}+"
    onemli = servis.users().messages().list(userId="me", q="is:unread is:important in:inbox newer_than:3d",
                                            maxResults=5).execute().get("messages", [])
    satirlar = []
    for m in onemli:
        meta = servis.users().messages().get(userId="me", id=m["id"], format="metadata",
                                             metadataHeaders=["From", "Subject"]).execute()
        b = {h["name"]: h["value"] for h in meta.get("payload", {}).get("headers", [])}
        ad, adres = email.utils.parseaddr(b.get("From", ""))
        konu = b.get("Subject", "(konusuz)")
        satirlar.append(f"• {ad or adres}: {konu if len(konu) <= 70 else konu[:67] + '…'}")
    return sayi, satirlar


def _hava():
    from dodi.araclar import hava
    anahtar = os.getenv("WEATHER_API_KEY")
    if not anahtar:
        raise RuntimeError("WEATHER_API_KEY yok")
    s = hava.havayi_getir(sehir(), anahtar)
    if not s.get("basarili"):
        raise RuntimeError(s.get("hata", "hava alınamadı"))
    return f"{s['sehir']}: {round(s['sicaklik'])}°C (hissedilen {round(s['hissedilen'])}°C), {s['durum']}"


def _hatirlatmalar(simdi):
    bugun = simdi.date().isoformat()
    return [f"• {h['zaman'][11:16]}  {h['metin']}" for h in hatirlatma.listele() if h["zaman"][:10] == bugun]


# ---------------------------------------------------------------- brifing
def brifing(simdi=None, kaynaklar=None):
    """
    Brifing metni. kaynaklar: testler için {"takvim", "mail", "hava"} yerine konacak fonksiyonlar.
    """
    simdi = simdi or datetime.datetime.now()
    k = {"takvim": _takvim, "mail": _mailler, "hava": _hava, **(kaynaklar or {})}
    with ThreadPoolExecutor(3) as havuz:
        isler = {ad: havuz.submit(f) for ad, f in k.items()}
    sonuc, hatalar = {}, []
    for ad, is_ in isler.items():
        try:
            sonuc[ad] = is_.result(timeout=30)
        except Exception as e:
            hatalar.append(ad)
            log.warning("Brifing – %s: %s", ad, e)

    selam = "Günaydın" if simdi.hour < 12 else "İyi günler" if simdi.hour < 18 else "İyi akşamlar"
    parcalar = [f"☀️ {selam}! {simdi.day} {AYLAR[simdi.month - 1]} {GUNLER[simdi.weekday()]}"]
    if "hava" in sonuc:
        parcalar.append(f"🌤 {sonuc['hava']}")

    if "takvim" in sonuc:
        etk = sonuc["takvim"]
        parcalar.append("🗓 Bugün takviminde:\n" + "\n".join(etk) if etk else "🗓 Bugün takviminde etkinlik yok.")

    hat = _hatirlatmalar(simdi)
    if hat:
        parcalar.append("⏰ Bugünkü hatırlatmalar:\n" + "\n".join(hat))

    if "mail" in sonuc:
        sayi, onemli = sonuc["mail"]
        if onemli:
            parcalar.append(f"✉️ {sayi} okunmamış mail; önemli olanlar:\n" + "\n".join(onemli))
        else:
            parcalar.append(f"✉️ {sayi} okunmamış mail." if sayi else "✉️ Okunmamış mail yok.")

    if hatalar:
        adlar = {"takvim": "takvim", "mail": "mail", "hava": "hava durumu"}
        parcalar.append("⚠ Alınamayan: " + ", ".join(adlar[h] for h in hatalar))
    return "\n\n".join(parcalar)


_KOMUT = re.compile(r"\b(brifing|briefing|günün\s+özeti|günü\s+özetle|güne\s+başla|sabah\s+özeti|"
                    r"bugün\s+beni\s+neler?\s+bekliyor|bugünün\s+özeti)\b")


def komut_mu(metin):
    return bool(_KOMUT.search(rag._kucuk(metin)))
