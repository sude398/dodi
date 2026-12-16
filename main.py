import datetime
import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/calendar']
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_PATH = os.path.join(BASE_DIR, 'token.json')
CREDENTIALS_PATH = os.path.join(BASE_DIR, 'credentials.json')

def authenticate_google_calendar():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, 'w') as token:
            token.write(creds.to_json())
    return creds

if __name__ == '__main__':
    print("Google Takvim ile bağlantı kuruluyor...")
    credentials = authenticate_google_calendar()
    
    try:
        # API'yi başlat
        service = build('calendar', 'v3', credentials=credentials)
        
        # Şu anki zamanı al (Z harfi UTC zaman dilimini belirtir)
        now = datetime.datetime.utcnow().isoformat() + 'Z'
        print("\nTakvimine başarıyla sızdık! Yaklaşan etkinliklerin getiriliyor...\n")
        
        # API'den yaklaşan 10 etkinliği iste
        events_result = service.events().list(
            calendarId='primary', timeMin=now,
            maxResults=10, singleEvents=True,
            orderBy='startTime').execute()
        
        events = events_result.get('items', [])

        if not events:
            print('Yaklaşan hiçbir etkinlik bulunamadı. Takvimin bomboş!')
        else:
            # Gelen etkinlikleri terminale yazdır
            for event in events:
                start = event['start'].get('dateTime', event['start'].get('date'))
                summary = event.get('summary', 'Başlıksız Etkinlik')
                print(f"📅 {start[:10]} | ⏰ {start[11:16]} -> {summary}")

    except Exception as error:
        print(f'Bir hata oluştu: {error}')