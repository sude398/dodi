"""Ortak yollar ve ayarlar. Gizli dosyalar (.env, Google token'ları) ile dodi_data proje kökünde durur:
paket kodu taşınsa da kullanıcı verisi yerinden oynamaz."""
import os

from dotenv import load_dotenv

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje kökü
VARLIK_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "varliklar")

load_dotenv(os.path.join(KOK, ".env"))
