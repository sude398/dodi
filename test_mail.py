# test_mail.py
from mail_tools import get_emails_by_filter # Kendi dosya adınıza göre güncelleyin

print("--- MAİL TESTİ BAŞLIYOR ---")
print("Gmail'e bağlanılıyor ve son 3 mail çekiliyor...")

try:
    # Ajan olmadan, doğrudan fonksiyonu biz çağırıyoruz
    sonuc = get_emails_by_filter.invoke({
        "filter_type": "Tümü", 
        "max_results": 3, 
        "search_query": ""
    })
    
    print("\n--- GELEN CEVAP ---")
    print(sonuc)
    
except Exception as e:
    print(f"\nBeklenmeyen bir hata oluştu: {e}")