import os
import datetime
import traceback
from dotenv import load_dotenv
import datetime

from langchain_core.messages import SystemMessage
from langchain_groq import ChatGroq
#from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

# calendar_tools.py ve mail_tools.py dosyalarından fonksiyonları içeri aktarıyoruz
from calendar_tools import (
    authenticate_google_calendar, get_upcoming_events, get_events_on_date, create_event, delete_event,
    tarih_ve_saati_coz, son_islemi_geri_al, son_islemi_getir, 
    bugunku_islemleri_getir, gecmisi_ozetle, son_eklenen_etkinlik
)
from mail_tools import get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email

# .env dosyasındaki API Key'i yükler (hangi klasörden çalıştırılırsa çalıştırılsın)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Ajanın hafızasını tutacağımız liste
sohbet_gecmisi = []

# 1. LLM Kurulumu
llm = ChatGroq(
    groq_api_key=os.getenv("GROQ_API_KEY"),
    model_name="llama-3.3-70b-versatile"  
)
# 2. Araçları (Tools) Tanımlama
tools = [
    get_upcoming_events, get_events_on_date, create_event, delete_event, son_islemi_geri_al,
    get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email
]

import datetime

def sistem_talimati_olustur():
    simdi = datetime.datetime.now()
    gunler_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    bugun_str = f"{simdi.strftime('%Y-%m-%d')} ({gunler_tr[simdi.weekday()]}), saat {simdi.strftime('%H:%M')}"

    return f"""Sen Dodi adında profesyonel, samimi ve zeki bir kişisel asistansın. 
Kullanıcının e-postalarını ve takvimini yönetmesine yardım ediyorsun.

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
"""

# 4. LangGraph Ajanını Oluşturma (state_modifier parametresini sildik)
agent_executor = create_react_agent(llm, tools)

# 5. Groq ajanı (mail + takvim). Belgelerin içeriği buraya hiç gelmez.
def _ajan_cevabi(user_input: str) -> str:
    global sohbet_gecmisi
    
    try:
        # Kullanıcının mesajını hafızaya ekle
        sohbet_gecmisi.append(("user", user_input))
        
        # Hafıza çok şişmesin diye sadece son 6 mesajı tutuyoruz
        if len(sohbet_gecmisi) > 6:
            sohbet_gecmisi = sohbet_gecmisi[-6:]
            
        # SİHİRLİ DOKUNUŞ BURASI: 
        # Sistem talimatını listenin en başına 'SystemMessage' olarak ekliyoruz
        gonderilecek_mesajlar = [SystemMessage(content=sistem_talimati_olustur())] + sohbet_gecmisi
            
        # Ajanı çalıştır (Sistem Talimatı + Geçmiş + Yeni mesaj ile birlikte)
        response = agent_executor.invoke({"messages": gonderilecek_mesajlar})
        
        # Ajanın ürettiği metni al
        ajan_cevabi = response["messages"][-1].content
        
        # Ajanın cevabını da hafızaya ekle
        sohbet_gecmisi.append(("assistant", ajan_cevabi))
        
        return ajan_cevabi
        
    except Exception as e:
        traceback.print_exc()
        return f"Ajan işlem yaparken bir hata oluştu: {str(e)}"

# 6. YÖNLENDİRİCİ: Soru belgelerle mi ilgili (yerel model) yoksa mail/takvim mi (Groq)?
import dodi_rag

BELGE_KELIMELERI = ("belge", "doküman", "döküman", "dosya", "pdf", "makale", "slayt", "sunum",
                    "rapor", "notlarım", "notlarımda", "ders not", "document", "my docs", "my files")
MAIL_TAKVIM_KELIMELERI = ("mail", "e-posta", "eposta", "gelen kutu", "takvim", "etkinlik", "toplantı",
                          "randevu", "ajanda", "hatırlat", "geri al", "yıldız", "okundu", "çöp kutu",
                          "calendar", "email", "inbox", "meeting", "event")
OZET_KELIMELERI = ("özetle", "özet", "summarize", "summary", "anlat", "ne diyor")


def yonlendir(user_input: str):
    """('ozet', yol) | ('belge', sonuclar) | ('ajan', None)"""
    k = dodi_rag._kucuk(user_input)
    try:
        dosya = dodi_rag.dosya_bul(user_input)
        if dosya and any(w in k for w in OZET_KELIMELERI):
            return "ozet", dosya
        if dosya or any(w in k for w in BELGE_KELIMELERI):
            return "belge", None
        if any(w in k for w in MAIL_TAKVIM_KELIMELERI):
            return "ajan", None
        sonuclar = dodi_rag.ara(user_input)           # yerel arama, internete gitmez
        if sonuclar and sonuclar[0]["skor"] >= dodi_rag.BENZERLIK_ESIGI:
            return "belge", sonuclar
    except Exception:
        traceback.print_exc()                          # Ollama kapalıysa normal ajana düş
    return "ajan", None


def dodi_cevap_al(user_input: str) -> str:
    yol, veri = yonlendir(user_input)
    try:
        if yol == "ozet":
            return dodi_rag.dosyayi_ozetle(veri, user_input)
        if yol == "belge":
            return dodi_rag.belgelerden_cevapla(user_input, veri)
    except dodi_rag.OllamaYok as e:
        return str(e)
    except Exception as e:
        traceback.print_exc()
        return f"Belgeleri okurken hata oluştu: {e}"
    return _ajan_cevabi(user_input)
