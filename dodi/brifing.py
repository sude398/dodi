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

from dodi import rag, dil

log = logging.getLogger(__name__)
from dodi import hatirlatma

def sehir():
    return os.getenv("DODI_SEHIR") or "İstanbul"


def acik():
    return os.getenv("DODI_BRIFING", "1") != "0"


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
        saat = t[11:16] if "T" in t else dil.m("tum_gun")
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
    s = hava.havayi_getir(sehir(), anahtar, dil=dil.su_an())
    if not s.get("basarili"):
        raise RuntimeError(s.get("hata", "hava alınamadı"))
    return f"{s['sehir']}: {round(s['sicaklik'])}°C ({dil.m('hissedilen')} {round(s['hissedilen'])}°C), {s['durum']}"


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

    selam = dil.m("gunaydin") if simdi.hour < 12 else dil.m("iyi_gunler") if simdi.hour < 18 else dil.m("iyi_aksamlar")
    tarih = (f"{dil.gun_adi(simdi.weekday())}, {dil.ay_adi(simdi.month)} {simdi.day}" if dil.su_an() == "en"
             else f"{simdi.day} {dil.ay_adi(simdi.month)} {dil.gun_adi(simdi.weekday())}")
    parcalar = [f"☀️ {selam}! {tarih}"]
    if "hava" in sonuc:
        parcalar.append(f"🌤 {sonuc['hava']}")

    if "takvim" in sonuc:
        etk = sonuc["takvim"]
        parcalar.append(dil.m("br_takvim") + "\n" + "\n".join(etk) if etk else dil.m("br_takvim_yok"))

    hat = _hatirlatmalar(simdi)
    if hat:
        parcalar.append(dil.m("br_hatirlatma") + "\n" + "\n".join(hat))

    if "mail" in sonuc:
        sayi, onemli = sonuc["mail"]
        if onemli:
            parcalar.append(dil.m("br_mail_onemli", n=sayi) + "\n" + "\n".join(onemli))
        else:
            parcalar.append(dil.m("br_mail", n=sayi) if sayi else dil.m("br_mail_yok"))

    if hatalar:
        adlar = {"takvim": dil.m("br_takvim_ad"), "mail": dil.m("br_mail_ad"), "hava": dil.m("br_hava_ad")}
        parcalar.append(dil.m("br_alinamayan", liste=", ".join(adlar[h] for h in hatalar)))
    return "\n\n".join(parcalar)


_KOMUT = re.compile(r"\b(brifing|briefing|günün\s+özeti|günü\s+özetle|güne\s+başla|sabah\s+özeti|"
                    r"bugün\s+beni\s+neler?\s+bekliyor|bugünün\s+özeti|daily\s+brief|morning\s+brief|"
                    r"what'?s\s+(on\s+)?(for\s+)?today|my\s+day\s+(today|ahead))\b")


def komut_mu(metin):
    return bool(_KOMUT.search(rag._kucuk(metin)))
