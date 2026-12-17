"""OpenWeatherMap hava durumu."""
import requests

def havayi_getir(sehir_adi, api_key, dil="tr", birim="metric"):
    """
    OpenWeatherMap API'sinden belirtilen şehrin hava durumu bilgisini çeker.
    Dönen veri her zaman bir sözlük (dictionary) formatındadır.
    """
    
    # Boş girişleri engellemek için
    if not sehir_adi.strip():
        return {"basarili": False, "hata": "Lütfen bir şehir adı girin."}
        
    url = "https://api.openweathermap.org/data/2.5/weather"
    parametreler = {
        "q": sehir_adi,
        "appid": api_key,
        "units": birim,
        "lang": dil
    }
    
    try:
        response = requests.get(url, params=parametreler, timeout=10)
        veri = response.json()
        
        # API'den olumlu (200 OK) cevap geldiyse
        if response.status_code == 200:
            return {
                "basarili": True,
                "sehir": veri["name"],
                "sicaklik": veri["main"]["temp"],
                "hissedilen": veri["main"]["feels_like"],
                "nem": veri["main"]["humidity"],
                "durum": veri["weather"][0]["description"].capitalize()
            }
        # Şehir bulunamadıysa
        elif response.status_code == 404:
            return {"basarili": False, "hata": "Şehir bulunamadı. Lütfen yazımı kontrol edin."}
        # API Anahtarı yanlışsa
        elif response.status_code == 401:
            return {"basarili": False, "hata": "Geçersiz API Anahtarı!"}
        else:
            return {"basarili": False, "hata": f"Bir hata oluştu: {veri.get('message', 'Bilinmiyor')}"}
            
    # İnternet yoksa veya siteye ulaşılamazsa
    except requests.exceptions.RequestException:
        return {"basarili": False, "hata": "İnternet bağlantısı kurulamadı!"}
    