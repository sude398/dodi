"""Başlıktaki küçük hava durumu kutusu (OpenWeatherMap; .env: WEATHER_API_KEY, DODI_SEHIR)."""
import os
import threading
import webbrowser
from urllib.parse import quote

from dodi.araclar import hava
from dodi.brifing import sehir

YENILEME_MS = 60 * 60 * 1000             # saatte bir


class HavaMixin:
    def update_weather(self):
        """Veriyi arka planda çeker, etiketi ana iş parçacığında günceller (Tk iş parçacığı güvenli değildir)."""
        def cek():
            api_key = os.getenv("WEATHER_API_KEY")
            if not api_key:
                metin = "API anahtarı eksik"
            else:
                sonuc = hava.havayi_getir(sehir(), api_key)
                metin = (f"{sonuc['sehir']}: {round(sonuc['sicaklik'])}°C, {sonuc['durum']}" if sonuc["basarili"]
                         else "Hava verisi çekilemedi")
            self.after(0, lambda: self.top_weather_label.configure(text=metin))
        threading.Thread(target=cek, daemon=True).start()
        self.after(YENILEME_MS, self.update_weather)

    def open_weather_website(self, event=None):
        webbrowser.open(f"https://openweathermap.org/find?q={quote(sehir())}")
