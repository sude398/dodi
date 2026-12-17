import os
import base64
import email.utils
from email.message import EmailMessage

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.auth.exceptions import RefreshError
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from langchain_core.tools import tool

# API Ayarları (Sadece Gmail okuma ve gönderme yetkisi)
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Takvim token'ı ile karışmaması için maile özel token dosyası:
MAIL_TOKEN_PATH = os.path.join(BASE_DIR, 'mail_token.json')
CREDENTIALS_PATH = os.path.join(BASE_DIR, 'credentials.json')

def authenticate_gmail():
    """Gmail API için yetkilendirme yapar ve credentials döndürür."""
    creds = None
    if os.path.exists(MAIL_TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(MAIL_TOKEN_PATH, SCOPES)
    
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
        
        with open(MAIL_TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
            
    return creds

def _ek_var_mi(payload):
    """Mailde dosya eki var mı (satır içi imza görselleri dahil her dosya adı sayılır)."""
    if payload.get("filename"):
        return True
    return any(_ek_var_mi(p) for p in payload.get("parts", []) or [])


# ---------------- AJANIN KULLANACAĞI ARAÇLAR (TOOLS) ----------------

@tool
def get_emails_by_filter(filter_type: str = "Tümü", max_results: int = 25, search_query: str = ""):
    """
    Gmail e-postalarını filtre tipine ve arama kelimesine göre listeler.
    """
    import base64
    import re
    from googleapiclient.discovery import build
    from mail_tools import authenticate_gmail # Kendi yetkilendirme fonksiyonunuz

    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)

    try:
        # 1. Filtre Ayarları
        if filter_type == "Okunmamış":
            label_ids = ['INBOX', 'UNREAD']
        elif filter_type == "Yıldızlı":
            label_ids = ['INBOX', 'STARRED']
        else: # "Tümü"
            label_ids = ['INBOX']

        istek_ayarlari = {
            'userId': 'me',
            'labelIds': label_ids,
            'maxResults': max_results
        }

        if search_query and search_query.strip():
            istek_ayarlari['q'] = search_query.strip()

        results = service.users().messages().list(**istek_ayarlari).execute()
        messages = results.get('messages', [])

        if not messages:
            return f"{filter_type} kategorisinde e-posta bulunmuyor."

        # İçerik Çözümleyici Yardımcı Fonksiyon
        # İçerik Çözümleyici Yardımcı Fonksiyon
        def extract_text(payload):
            text = ""
            mime_type = payload.get('mimeType')
            
            if mime_type == 'text/plain':
                data = payload.get('body', {}).get('data', '')
                if data: 
                    text += base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
                    
            elif mime_type == 'text/html':
                data = payload.get('body', {}).get('data', '')
                if data: 
                    html = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
                    
                    # 1. CSS (style) ve Javascript (script) kodlarını İÇERİKLERİYLE BİRLİKTE tamamen sil
                    html = re.sub(r'<style.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
                    html = re.sub(r'<script.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
                    
                    # 2. Geriye kalan gereksiz HTML etiketlerini temizle
                    temiz_metin = re.sub(r'<[^>]+>', ' ', html)
                    
                    # 3. Yüzlerce boşluğu ve saçma satır atlamalarını tek boşluğa indir
                    temiz_metin = re.sub(r'\s+', ' ', temiz_metin)
                    
                    text += temiz_metin.strip()
                    
            if 'parts' in payload:
                for part in payload['parts']:
                    text += extract_text(part)
                    
            return text

        gecici_liste = []
        for msg in messages:
            # FORMAT ARTIK 'metadata' DEĞİL, 'full' OLARAK ÇEKİLİYOR
            full_msg = service.users().messages().get(userId='me', id=msg['id'], format='full').execute()
            
            payload = full_msg.get('payload', {})
            headers = payload.get('headers', [])
            snippet = full_msg.get('snippet', 'İçerik bulunamadı.')
            
            labels = full_msg.get('labelIds', [])
            is_unread = "UNREAD" in labels
            is_starred = "STARRED" in labels

            # Tam İçeriği Çek ve Satır Atlamalarını (Enter) Güvenli Hale Getir
            tam_icerik = extract_text(payload).strip()
            if not tam_icerik:
                tam_icerik = snippet
            # Arayüzdeki okuyucunun bozulmaması için alt satırları <BR> etiketiyle değiştiriyoruz
            tam_icerik = tam_icerik.replace('\n', '<BR>').replace('\r', '')

            gonderen = next((h['value'] for h in headers if h['name'] == 'From'), "Bilinmeyen Gönderici")
            konu = next((h['value'] for h in headers if h['name'] == 'Subject'), "Konu Yok")
            
            tarih_ham = next((h['value'] for h in headers if h['name'] == 'Date'), None)
            tarih_str = ""
            zaman_damgasi = 0
            if tarih_ham:
                try:
                    import email.utils
                    dt = email.utils.parsedate_to_datetime(tarih_ham)
                    tarih_str = dt.strftime("%d/%m %H:%M")
                    zaman_damgasi = dt.timestamp()
                except:
                    pass

            kart_metni = (
                f"===DODI_MAIL_AYIRICI===\nID: {msg['id']}\n"
                f"Tarih: {tarih_str}\n"
                f"Kimden: {gonderen}\n"
                f"Konu: {konu}\n"
                f"Icerik: {tam_icerik}\n"
                f"Okunmamis: {is_unread}\n"
                f"Yildizli: {is_starred}\n"
                f"Ek: {_ek_var_mi(payload)}"
            )
            gecici_liste.append({"zaman": zaman_damgasi, "metin": kart_metni})

        gecici_liste.sort(key=lambda x: x["zaman"], reverse=True)
        ozetler = [item["metin"] for item in gecici_liste]
        return "\n".join(ozetler)
        
    except Exception as e:
        return f"E-postalar alınırken hata oluştu: {str(e)}"
    
"""
@tool
def get_starred_emails(max_results: int = 5):
    """"""Yıldızlanan e-postaları kimden geldiği ve konusuyla birlikte listeler.""""""
    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)

    try:
        # Sadece INBOX ve STARRED etiketine sahip olanları çek
        results = service.users().messages().list(userId='me', labelIds=['INBOX', 'STARRED'], maxResults=max_results).execute()
        messages = results.get('messages', [])

        if not messages:
            return "Yıldızlanan e-posta bulunmuyor."

        ozetler = []
        for msg in messages:
            # Mesajın metadata bilgilerini (konu, kimden vb.) al
            txt = service.users().messages().get(userId='me', id=msg['id'], format='metadata', metadataHeaders=['Subject', 'From']).execute()
            
            snippet = txt.get('snippet', 'İçerik bulunamadı.')
            
            # 1. ÖNCE verileri güvenli bir şekilde çekiyoruz
            headers = txt.get('payload', {}).get('headers', [])

            gonderen = next((h['value'] for h in headers if h['name'] == 'From'), "Bilinmeyen Gönderici")
            konu = next((h['value'] for h in headers if h['name'] == 'Subject'), "Konu Yok")

            tarih_ham = next((h['value'] for h in headers if h['name'] == 'Date'), None)
            tarih_str = ""
            if tarih_ham:
                try:
                    # Tarihi bilgisayarın anlayacağı formata çevirip, sadece Saat:Dakika veya Gün/Ay Saat formatını alıyoruz
                    dt = email.utils.parsedate_to_datetime(tarih_ham)
                    tarih_str = dt.strftime("%d/%m %H:%M") # Örnek: 25/06 14:30
                except:
                    tarih_str = ""

            # 2. SONRA bu değişkenleri kullanarak listeye ekliyoruz
            ozetler.append(f"---\nID: {msg['id']}\nTarih: {tarih_str}\nKimden: {gonderen}\nKonu: {konu}\nIcerik: {snippet}")

        return "\n".join(ozetler)
    except Exception as e:
        return f"Yıldızlanan e-postalar alınırken hata oluştu: {e}"
"""   
@tool
def toggle_mail_star(mail_id: str, star: bool):
    """Bir maili yıldızlar (star=True) veya yıldızdan kaldırır (star=False)."""
    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)
    try:
        if star:
            service.users().messages().modify(userId='me', id=mail_id, body={'addLabelIds': ['STARRED']}).execute()
        else:
            service.users().messages().modify(userId='me', id=mail_id, body={'removeLabelIds': ['STARRED']}).execute()
        return "Başarılı"
    except Exception as e:
        return f"Hata: {str(e)}"

@tool
def send_email(kime: str, konu: str, icerik: str):
    """Belirtilen e-posta adresine yeni bir e-posta gönderir."""
    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)

    message = EmailMessage()
    message.set_content(icerik)
    message['To'] = kime
    message['Subject'] = konu

    # Gmail API, mesajları url-safe base64 formatında bekler
    encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
    create_message = {'raw': encoded_message}

    try:
        send_message = (service.users().messages().send(userId="me", body=create_message).execute())
        return f"E-posta başarıyla gönderildi! (Mesaj ID: {send_message['id']})"
    except Exception as e:
        return f"E-posta gönderilirken bir hata oluştu: {e}"
    
@tool
def mark_as_read(mail_id: str):
    """Bir e-postadan UNREAD etiketini kaldırarak onu 'okundu' olarak işaretler."""
    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)
    
    try:
        # Gmail API ile UNREAD etiketini kaldırıyoruz
        service.users().messages().modify(
            userId='me', 
            id=mail_id, 
            body={'removeLabelIds': ['UNREAD']}
        ).execute()
        return "Başarılı"
    except Exception as e:
        return f"Hata: {e}"

@tool
def trash_email(mail_id: str):
    """Bir e-postayı doğrudan çöp kutusuna (TRASH) taşır."""
    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)
    
    try:
        # Gmail API'sinin 'trash' fonksiyonunu çağırıyoruz
        service.users().messages().trash(userId='me', id=mail_id).execute()
        return "Başarılı"
    except Exception as e:
        return f"Hata: {e}"