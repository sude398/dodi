"""Renkler, yazı tipleri ve işletim sistemine göre pencere ayarları."""
import sys

# Renk paleti
APP_BG_COLOR = "#AA81E3"
WHITE_CARD = "#FFFFFF"
TEXT_COLOR = "#202124"
TEXT_LIGHT = "#5F6368"
TAB_BG_ACTIVE = "#FFFFFF"
TAB_BG_INACTIVE = "#F1F3F4"
USER_BUBBLE = "#F1F3F4"
ACCENT_COLOR = "#1C1A27"

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

if IS_WINDOWS:
    TRANSPARENT_KEY = "#000001"          # bu renk tamamen şeffaf olur (yuvarlak ikon/köşeler için)
    UI_FONT = "Segoe UI"
elif IS_MAC:
    TRANSPARENT_KEY = "systemTransparent"
    UI_FONT = "Helvetica Neue"
else:
    TRANSPARENT_KEY = WHITE_CARD         # Linux/X11'de renk anahtarıyla şeffaflık yok: arka plan panelle aynı
    UI_FONT = "Ubuntu"

YAZI_IPUCU = "ör. cuma 14'te dişçi · kira sözleşmem nerede?"   # sohbet kutusu boşken görünen örnek
