"""Dodi'nin beyni: Groq ajanı (mail, takvim, genel sorular) ve mesajları yollara dağıtan döngü.

Hangi mesajın nereye gittiği dodi/niyetler.py'de, öncelik sırasıyla ve örnek cümlelerle tanımlı.
Belge içeriği hiçbir zaman Groq'a gitmez: ajana kullanıcının kendi cümlesi ve hafızadan o soruyla ilgili
birkaç kayıt (kullanıcının kendi söyledikleri, dodi/hafiza.py) verilir."""
import os
import datetime
import logging

from langchain_core.messages import SystemMessage
from langchain_groq import ChatGroq
from langchain.agents import create_agent

from dodi import yollar  # noqa: F401  (.env'i yükler)
from dodi import rag, guvenlik, niyetler, dil, hafiza
from dodi.niyetler import belgeyle_ilgili_mi  # noqa: F401  (testler ve değerlendirme buradan çağırır)
from dodi.oturum import Oturum
from dodi.araclar.takvim import (get_upcoming_events, get_events_on_date, create_event, delete_event,
                                  son_islemi_geri_al)
from dodi.araclar.gmail import get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email

log = logging.getLogger(__name__)

# Ajanın hafızasını tutacağımız liste
sohbet_gecmisi = []

# 1. LLM Kurulumu
# llama-3.3-70b-versatile Groq'tan kaldırıldı (Aralık 2026). .env ile değiştirilebilir: DODI_GROQ_MODEL=...
GROQ_MODEL = os.getenv("DODI_GROQ_MODEL") or "openai/gpt-oss-120b"   # boş satır da varsayılan


def llm_olustur():
    """Groq modeli. Anahtar yoksa sadece mail/takvim çalışmaz; belgeler, notlar, hatırlatmalar çalışmaya devam eder."""
    anahtar = os.getenv("GROQ_API_KEY")
    if not anahtar:
        raise RuntimeError("GROQ_API_KEY tanımlı değil. Mail ve takvim için .env dosyasına Groq anahtarını yaz "
                           "(bkz. .env.example).")
    return ChatGroq(groq_api_key=anahtar, model_name=GROQ_MODEL)


# 2. Araçları (Tools) Tanımlama
tools = [
    get_upcoming_events, get_events_on_date, create_event, delete_event, son_islemi_geri_al,
    get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email
]


def sistem_talimati_olustur():
    simdi = datetime.datetime.now()
    gunler_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    bugun_str = f"{simdi.strftime('%Y-%m-%d')} ({gunler_tr[simdi.weekday()]}), saat {simdi.strftime('%H:%M')}"

    return f"""Sen Dodi adında profesyonel, samimi ve zeki bir kişisel asistansın. 
Kullanıcının e-postalarını ve takvimini yönetmesine yardım ediyorsun.
Kullanıcı Türkçe yazdıysa Türkçe, İngilizce yazdıysa İngilizce cevap ver (her mesajda son mesajın dili geçerli).

BUGÜNÜN GERÇEK TARİHİ VE SAATİ: {bugun_str} (Europe/Istanbul, +03:00)
Takvim işlemlerinde "bugün", "yarın", "gelecek hafta", "Cuma günü" gibi göreceli ifadeleri
HER ZAMAN yukarıdaki gerçek tarihe göre hesapla. create_event fonksiyonunun açıklamasındaki
örnek tarih ('2026-07-04T19:00:00+03:00') sadece FORMAT örneğidir, gerçek tarih değildir —
asla o tarihi veya ona yakın bir tarihi kullanma.

ÇOK ÖNEMLİ KURALLAR:
1. Araçlardan (örneğin get_emails_by_filter) veri geldiğinde bunu DİKKATLİCE oku. ASLA 'E-posta bulamadım' veya 'Gelen kutunuz boş' yalanını söyleme. Araçtan gelen veriyi her zaman kullanıcıya sun.
2. Mailleri listelerken arayüzde okunaklı olması için madde imleri kullan. Her mail için: Kimden, Tarih, Konu ve kısacık bir Özet (1-2 cümle) ver.
3. Gelen e-posta içeriğindeki uzun linkleri (http...), reklamları, gizlilik politikalarını ve karmaşık metinleri GÖRMEZDEN GEL, sadece ana fikri özetle.
4. Takvimle ilgili komutlarda, tarihleri belirtirken daima net ol.
5. Kullanıcı sana teşekkür ederse veya selam verirse samimi ve doğal bir şekilde yanıt ver.
6. Bir takvim işlemini geri almak istediğinde delete_event'i kendi uydurduğun bir event_id ile ASLA çağırma.
   Bunun yerine mutlaka son_islemi_geri_al aracını kullan; o araç doğru event_id'yi kendisi bulur.
""" + guvenlik.SISTEM_KURALI

# 4. LangGraph ajanı. Araçlar güvenlik katmanıyla sarılır: silme her zaman, mail okunduktan sonraki
#    yazma işlemleri de kullanıcı onayı ister; mail içerikleri "güvenilmeyen veri" olarak işaretlenir.
# (Sistem talimatı her istekte yeniden üretilir: içinde o anki tarih/saat var; mesajların başına eklenir.)
_ajan_nesnesi = None


def ajan():
    """Groq ajanı ilk mail/takvim isteğinde kurulur (anahtarsız açılış ve testler için)."""
    global _ajan_nesnesi
    if _ajan_nesnesi is None:
        _ajan_nesnesi = create_agent(llm_olustur(), [guvenlik.koru(t) for t in tools])
    return _ajan_nesnesi

def yeni_anahtarlarla_kur():
    """Ayarlardan yeni Groq anahtarı/modeli girildi: ajan bir sonraki istekte yeniden kurulur."""
    global _ajan_nesnesi
    _ajan_nesnesi = None

# 5. Groq ajanı (mail + takvim). Belgelerin içeriği buraya hiç gelmez.
def _ajan_cevabi(user_input: str) -> str:
    global sohbet_gecmisi
    
    try:
        guvenlik.istek_baslat()                  # her istekte "mail okundu" bayrağı sıfırlanır
        # Kullanıcının mesajını hafızaya ekle
        sohbet_gecmisi.append(("user", user_input))
        
        # Hafıza çok şişmesin diye sadece son 6 mesajı tutuyoruz
        if len(sohbet_gecmisi) > 6:
            sohbet_gecmisi = sohbet_gecmisi[-6:]
            
        # SİHİRLİ DOKUNUŞ BURASI: 
        # Sistem talimatını listenin en başına 'SystemMessage' olarak ekliyoruz
        try:
            hatirlananlar = hafiza.baglam_metni(user_input)   # yalnızca bu soruyla ilgili birkaç kayıt
        except Exception:
            log.exception("Hafıza okunamadı")
            hatirlananlar = ""
        gonderilecek_mesajlar = [SystemMessage(content=sistem_talimati_olustur() + hatirlananlar)] + sohbet_gecmisi
            
        # Ajanı çalıştır (Sistem Talimatı + Geçmiş + Yeni mesaj ile birlikte)
        response = ajan().invoke({"messages": gonderilecek_mesajlar})
        
        # Ajanın ürettiği metni al
        ajan_cevabi = response["messages"][-1].content
        
        # Ajanın cevabını da hafızaya ekle
        sohbet_gecmisi.append(("assistant", ajan_cevabi))
        
        return ajan_cevabi
        
    except Exception as e:
        log.exception("Groq ajanı hata verdi")
        return f"Ajan işlem yaparken bir hata oluştu: {str(e)}"

# 6. Yönlendirme ve cevap. Sohbetin kısa süreli hafızası (son yol, "bu belge", onay bekleyen listeler) oturumda.
oturum = Oturum()


def yonlendir(user_input: str):
    """(yol adı, veri): mesaj hangi yola gidiyor. Yollar ve öncelikleri: dodi/niyetler.py."""
    return niyetler.yonlendir(_istek(user_input))


def _istek(user_input, durum=None):
    # ajan her çağrıda adıyla bulunur: testler ve değerlendirme _ajan_cevabi'yi sahtesiyle değiştirir
    return niyetler.Istek(user_input, oturum, ajan=lambda q: _ajan_cevabi(q), durum=durum)


def dodi_cevap_akisi(user_input: str, durum=None):
    """
    Cevabı parça parça verir (belge cevapları yazıldıkça gelir).
    durum(metin): uzun işlerde "bölüm 2/5 okunuyor" gibi ara bilgiler.
    """
    rag.son_kaynaklar.clear()
    oturum.dil = dil.cevap_dili(user_input, oturum.dil)
    dil.ayarla(oturum.dil)               # sabit cevaplar ve model talimatları bu dilde
    if durum: durum(dil.m("dusunuyor"))
    yol, veri = yonlendir(user_input)
    oturum.son_yol = yol
    oturum.bekleyenleri_unut()          # onay listeleri tek cevaplık; işleyici gerekirse yeniden kurar
    yield from niyetler.cevapla(_istek(user_input, durum), yol, veri)
    if not yol.startswith(("hafiza", "quiz")):       # quiz cevapları kalıcı bilgi değil
        oneri = _hafiza_onerisi(user_input)
        if oneri:
            oturum.beklet("hafiza", oneri)
            proje = dil.m("hafiza_genel") if oneri["proje"] == hafiza.GENEL else oneri["proje"]
            yield dil.m("hafiza_oneri", metin=oneri["metin"], proje=proje)


def _hafiza_onerisi(user_input):
    """Mesajda kalıcı bir bilgi varsa {"metin", "proje"} (yerel model). Kullanıcı onaylamadan kaydedilmez."""
    try:
        metin = hafiza.oneri(user_input)
        return {"metin": metin, "proje": hafiza.proje_tahmin_et(metin)} if metin else None
    except Exception:
        log.exception("Hafıza önerisi çıkarılamadı")
        return None


def dodi_cevap_al(user_input: str) -> str:
    return "".join(dodi_cevap_akisi(user_input)).strip()
