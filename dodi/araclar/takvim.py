import os
import datetime
import json
import re
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.auth.exceptions import RefreshError
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from langchain_core.tools import tool

# API Ayarları
SCOPES = ['https://www.googleapis.com/auth/calendar']
from dodi.yollar import KOK as BASE_DIR   # token'lar ve işlem kaydı proje kökünde
LOG_DOSYASI = os.path.join(BASE_DIR, "dodi_islem_gecmisi.json")
TOKEN_PATH = os.path.join(BASE_DIR, 'token.json')
CREDENTIALS_PATH = os.path.join(BASE_DIR, 'credentials.json')

# State takibi (Bu modülde kalması silme senaryoları için daha güvenli)
son_eklenen_etkinlik = {"id": None, "ad": None}

def authenticate_google_calendar():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        refreshed = False
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                refreshed = True
            except RefreshError:
                # Token süresi dolmuş/iptal edilmiş: tarayıcıda yeniden giriş yap
                refreshed = False
        if not refreshed:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return creds

# LOG FONKSİYONLARI
def islem_kaydet(tip, etkinlik, event_id=None):
    data = islem_gecmisini_oku()
    data.append({
        "tarih": datetime.datetime.now().isoformat(),
        "islem": tip,
        "etkinlik": etkinlik,
        "event_id": event_id
    })
    with open(LOG_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def islem_gecmisini_oku():
    if not os.path.exists(LOG_DOSYASI):
        return []
    try:
        with open(LOG_DOSYASI, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def gecmisi_ozetle():
    data = islem_gecmisini_oku()
    if not data:
        return "İşlem geçmişi boş."
    return "\n".join([f"{k['tarih'][:16]} → {k['islem']} ({k['etkinlik']})" for k in reversed(data[-10:])])

def son_islemi_getir():
    data = islem_gecmisini_oku()
    if not data:
        return "Henüz işlem geçmişi bulunmuyor."
    son = data[-1]
    return f"Son işlem:\n{son['islem']} → {son['etkinlik']}\n{son['tarih'][:16]}"

def bugunku_islemleri_getir():
    data = islem_gecmisini_oku()
    bugun = datetime.date.today()
    sonuc = []
    for kayit in data:
        tarih = datetime.datetime.fromisoformat(kayit["tarih"]).date()
        if tarih == bugun:
            sonuc.append(kayit)
    if not sonuc:
        return "Bugün herhangi bir değişiklik yapılmamış."
    return "\n".join(f"{k['islem']} → {k['etkinlik']}" for k in reversed(sonuc))

@tool
def son_islemi_geri_al():

    """Kullanıcının en son eklediği takvim etkinliğini geri alır (siler). Parametre almaz, otomatik olarak son işlemi log dosyasından bulur."""

    data = islem_gecmisini_oku()
    if not data:
        return "Geri alınacak işlem bulunamadı."
    for i in range(len(data) - 1, -1, -1):
        son = data[i]
        if son["islem"] == "eklendi":
            event_id = son.get("event_id")
            if event_id:
                try:
                    creds = authenticate_google_calendar()
                    service = build('calendar', 'v3', credentials=creds)
                    service.events().delete(calendarId='primary', eventId=event_id).execute()
                    data.pop(i)
                    with open(LOG_DOSYASI, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=4, ensure_ascii=False)
                    return f"{son['etkinlik']} etkinliği geri alındı."
                except Exception as e:
                    return f"Geri alma başarısız: {e}"
    return "Geri alınacak 'eklendi' işlemi bulunamadı."

# DATE PARSER
def tarih_ve_saati_coz(metin):
    metin = metin.lower()
    bugun = datetime.datetime.now()
    hedef = None
    if "bugün" in metin:
        hedef = bugun.date()
    elif "yarın" in metin:
        hedef = (bugun + datetime.timedelta(days=1)).date()

    gunler = {"pazartesi": 0, "salı": 1, "çarşamba": 2, "perşembe": 3, "cuma": 4, "cumartesi": 5, "pazar": 6}
    for g, i in gunler.items():
        if g in metin:
            diff = i - bugun.weekday()
            if diff <= 0: diff += 7
            hedef = (bugun + datetime.timedelta(days=diff)).date()
            break

    if not hedef:
        m = re.search(r"ay[ıi]n\s+(\d{1,2})", metin)
        if m:
            gun = int(m.group(1))
            try: hedef = bugun.date().replace(day=gun)
            except ValueError: pass

    if not hedef:
        m = re.search(r"\b(\d{1,2})[a-züışğöç]*\b", metin)
        if m:
            gun = int(m.group(1))
            if 1 <= gun <= 31:
                try: hedef = bugun.date().replace(day=gun)
                except ValueError: pass

    if not hedef: return None

    saat, dakika = 9, 0
    m = re.search(r"(\d{1,2})[:.](\d{2})", metin)
    if m:
        saat = int(m.group(1))
        dakika = int(m.group(2))
    else:
        m = re.search(r"saat\s+(\d{1,2})", metin)
        if m: saat = int(m.group(1))

    if "akşam" in metin or "öğleden sonra" in metin:
        if saat < 12: saat += 12

    return hedef.strftime("%Y-%m-%d"), saat, dakika

# AJANIN KULLANACAĞI ARAÇLAR (TOOLS)
@tool
def get_upcoming_events(max_results: int = 10):
    """Yaklaşan Google Takvim etkinliklerini listeler."""
    creds = authenticate_google_calendar()
    service = build('calendar', 'v3', credentials=creds)
    now = datetime.datetime.utcnow().isoformat() + "Z"
    events = service.events().list(calendarId='primary', timeMin=now, maxResults=max_results, singleEvents=True, orderBy='startTime').execute().get("items", [])
    result = []
    for e in events:
        start = e['start'].get('dateTime', e['start'].get('date'))
        result.append({"id": e["id"], "etkinlik": e.get("summary", "Başlıksız"), "tarih": start})
    return result

@tool
def get_events_on_date(tarih: str):
    """Belirtilen tarihteki etkinlikleri getirir."""
    creds = authenticate_google_calendar()
    service = build('calendar', 'v3', credentials=creds)
    if tarih in ("today", "bugün"):
        dt = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    elif re.match(r"^\d{1,2}$", tarih):
        today = datetime.datetime.now()
        dt = today.replace(day=int(tarih), hour=0, minute=0, second=0, microsecond=0)
    else:
        dt = datetime.datetime.strptime(tarih, "%Y-%m-%d")

    # Yerel gece yarısı (ör. İstanbul +03:00) - UTC değil, yoksa 00:00-03:00 arası kayar
    dt = dt.astimezone()
    start = dt.isoformat()
    end = (dt + datetime.timedelta(days=1)).isoformat()
    events = service.events().list(calendarId='primary', timeMin=start, timeMax=end, singleEvents=True, orderBy='startTime').execute().get("items", [])
    return [{"id": e["id"], "etkinlik": e.get("summary", "Başlıksız"), "tarih": e['start'].get('dateTime', e['start'].get('date'))} for e in events]

@tool
def create_event(summary: str, start_time: str, end_time: str):
    """
    Google Takvim'e yeni bir etkinlik oluşturur.
    ÖNEMLİ KURALLAR:
    1. start_time ve end_time KESİNLİKLE ISO 8601 formatında olmalıdır! Örnek: '2026-07-04T19:00:00+03:00'
    2. Saat dilimi her zaman Türkiye saati (+03:00) olmalıdır.
    3. Kullanıcı sadece başlangıç saati verirse, bitiş saatini (end_time) otomatik olarak 1 saat sonrası olarak hesapla.
    """
    global son_eklenen_etkinlik
    creds = authenticate_google_calendar()
    service = build('calendar', 'v3', credentials=creds)
    event = {
        "summary": summary,
        "start": {"dateTime": start_time, "timeZone": "Europe/Istanbul"},
        "end": {"dateTime": end_time, "timeZone": "Europe/Istanbul"}
    }
    created = service.events().insert(calendarId='primary', body=event).execute()
    son_eklenen_etkinlik = {"id": created["id"], "ad": summary}
    islem_kaydet("eklendi", summary, event_id=created["id"])
    return created["id"]

@tool
def delete_event(event_id: str):
    """Verilen etkinliği siler."""
    creds = authenticate_google_calendar()
    service = build('calendar', 'v3', credentials=creds)
    event = service.events().get(calendarId='primary', eventId=event_id).execute()
    ad = event.get("summary", "Bilinmeyen")
    service.events().delete(calendarId='primary', eventId=event_id).execute()
    islem_kaydet("silindi", ad, event_id=event_id)
    return "silindi"

# ---------------------------------------------------------------- doğrudan ekleme (ajan dışı, ör. belgeden takvime)
def _servis():
    return build('calendar', 'v3', credentials=authenticate_google_calendar(), cache_discovery=False)


def gunun_etkinlik_adlari(tarih, servis=None):
    """O günkü etkinliklerin başlıkları (küçük harf). tarih: datetime.date"""
    servis = servis or _servis()
    bas = datetime.datetime.combine(tarih, datetime.time()).astimezone()
    olaylar = servis.events().list(calendarId='primary', timeMin=bas.isoformat(),
                                   timeMax=(bas + datetime.timedelta(days=1)).isoformat(),
                                   singleEvents=True).execute().get("items", [])
    return {o.get("summary", "").strip().lower() for o in olaylar}


def etkinlik_ekle(baslik, tarih, baslangic=None, bitis=None, yer=None, aciklama=None, bitis_tarihi=None,
                  servis=None):
    """Takvime doğrudan etkinlik ekler. tarih: date; baslangic/bitis: time ya da None (tüm gün).
    Aynı gün aynı başlıklı etkinlik varsa eklemez ve None döner (aynı belge iki kez eklenirse çift olmasın)."""
    servis = servis or _servis()
    if baslik.strip().lower() in gunun_etkinlik_adlari(tarih, servis):
        return None
    govde = {"summary": baslik}
    if baslangic:
        bas = datetime.datetime.combine(tarih, baslangic)
        son = datetime.datetime.combine(tarih, bitis) if bitis and bitis > baslangic else bas + datetime.timedelta(hours=1)
        govde["start"] = {"dateTime": bas.isoformat(), "timeZone": "Europe/Istanbul"}
        govde["end"] = {"dateTime": son.isoformat(), "timeZone": "Europe/Istanbul"}
    else:
        govde["start"] = {"date": tarih.isoformat()}
        govde["end"] = {"date": ((bitis_tarihi or tarih) + datetime.timedelta(days=1)).isoformat()}
    if yer:
        govde["location"] = yer
    if aciklama:
        govde["description"] = aciklama
    olusan = servis.events().insert(calendarId='primary', body=govde).execute()
    islem_kaydet("eklendi", baslik, event_id=olusan["id"])
    return olusan["id"]


def etkinlikleri_sil(kimlikler, servis=None):
    """Dodi'nin az önce eklediği etkinlikleri siler ("bunları geri al"). Silinen sayısını döner."""
    servis = servis or _servis()
    silinen = 0
    for kimlik in kimlikler:
        try:
            servis.events().delete(calendarId='primary', eventId=kimlik).execute()
            islem_kaydet("silindi", kimlik, event_id=kimlik)
            silinen += 1
        except Exception:
            pass
    return silinen
