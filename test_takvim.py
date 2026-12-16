from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/calendar']

print("Google'a bağlanmaya çalışıyorum...")
try:
    flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
    creds = flow.run_local_server(port=0)
    print("Bağlantı Başarılı!")
except Exception as e:
    print(f"HATA ÇIKTI: {e}")