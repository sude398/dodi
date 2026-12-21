"""Renkler, yazı tipleri ve işletim sistemine göre pencere ayarları."""
import sys

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

# Renk paleti: sıcak bordo tema (soluk pembe zemin, beyaz kartlar, bordo vurgu).
# Arayüzde renk kodu elle yazılmaz; hep buradaki adlar kullanılır.
SAYFA_BG = "#F9F0F1"          # pencere zemini (soluk pembe)
WHITE_CARD = "#FFFFFF"        # kartlar, kutular
TEXT_COLOR = "#3A1F28"        # ana yazı (koyu bordo-kahve)
TEXT_LIGHT = "#836F78"        # ikincil yazı
SOLUK_YAZI = "#B9A9AE"        # pasif ikon/yazı, başka aya ait günler
ACCENT_COLOR = "#8E3B4F"      # bordo: ana butonlar, seçili sekme, bugün
ACCENT_HOVER = "#74303F"
ACCENT_YAZI = "#FFFFFF"       # bordo zemin üstündeki yazı
TAB_BG_INACTIVE = "#F1E2E6"   # gül kurusu açık: giriş kutuları, sekme çubuğu, ikincil butonlar
HOVER = "#E8D3D9"             # açık zeminlerde fare üstündeyken
SECILI = "#E8CBD3"            # seçili gün / seçili sekme (açık)
SECILI_HOVER = "#DDB7C1"
BORDER = "#EADDE0"            # kart kenarları, ayraçlar
KART_HOVER = "#FBF3F5"
TAB_BG_ACTIVE = ACCENT_COLOR
USER_BUBBLE = "#EFD9DF"       # kullanıcının mesaj balonu
BOT_BUBBLE = WHITE_CARD       # Dodi'nin mesaj balonu
APP_BG_COLOR = SAYFA_BG

BASARI = "#3F7D58"            # tamam / başarılı
BASARI_SOFT = "#DDEBDF"       # "Hey Dodi" dinliyor
UYARI = "#A4692A"
TEHLIKE = "#B42F44"           # hata, kayıt, tehlikeli onay
TEHLIKE_HOVER = "#922538"
TEHLIKE_SOFT = "#F4D3DA"
YILDIZ = "#C9973A"
SECIM_CIZGISI = "#E0567A"     # ekran görüntüsünde seçim kutusu

# Mail kategorileri: (rozet zemini, rozet yazısı / kenar çubuğu)
MAIL_KATEGORI = {
    "Promosyon": ("#E4EFE6", "#3F7D58"),
    "Finans": ("#F8ECD8", "#A4692A"),
    "Eğitim": ("#EFE1EC", "#7A3E6E"),
    "Güncelleme": ("#E3E7EF", "#4A5B7A"),
    "Diğer": ("#F1E2E6", "#8E3B4F"),
}
# Notlar sekmesi: retro "not defteri penceresi" (pembe-lila başlık, mor çerçeve, beyaz kâğıt)
NOT_PENCERE = "#FFFFFF"        # pencere gövdesi (beyaz)
NOT_CERCEVE = "#8E3B4F"        # bordo dış çizgi
NOT_BASLIK = "#8E3B4F"         # başlık çubuğu (bordo)
NOT_BASLIK_YAZI = "#FFFFFF"    # bordo çubuklardaki yazı
NOT_BASLIK_HOVER = "#74303F"
NOT_MENU = "#74303F"           # menü çubuğu (koyu bordo)
NOT_MENU_HOVER = "#5E2632"
NOT_MENU_YAZI = "#FFFFFF"
NOT_AYRAC = "#E8D3D9"
NOT_MOR_YAZI = "#8E3B4F"       # beyaz zemindeki not yazıları (durum satırı, menü)
NOT_HOVER = "#F1E2E6"          # beyaz düğmelerin üzerine gelince
NOT_RENKLERI = ["#8E3B4F", "#7A3346", "#9C4A5D", "#74303F"]   # not kartlarının başlık çubukları (bordo tonları)
NOT_KARTI = NOT_BASLIK
YAZI_MONO = "DejaVu Sans Mono" if IS_LINUX else ("Consolas" if IS_WINDOWS else "Menlo")


def temayi_uygula():
    """CustomTkinter'ın varsayılan mavi temasını bordo palete çeker (pencere açılmadan önce çağrılır)."""
    import customtkinter as ctk
    t = ctk.ThemeManager.theme
    def ayarla(bilesen, **renkler):
        for anahtar, renk in renkler.items():
            if bilesen in t and anahtar in t[bilesen]:
                t[bilesen][anahtar] = [renk, renk]
    ayarla("CTk", fg_color=SAYFA_BG)
    ayarla("CTkToplevel", fg_color=SAYFA_BG)
    ayarla("CTkFrame", fg_color=SAYFA_BG, top_fg_color=WHITE_CARD, border_color=BORDER)
    ayarla("CTkButton", fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, border_color=BORDER,
           text_color=ACCENT_YAZI, text_color_disabled=SOLUK_YAZI)
    ayarla("CTkLabel", text_color=TEXT_COLOR)
    ayarla("CTkEntry", fg_color=WHITE_CARD, border_color=BORDER, text_color=TEXT_COLOR,
           placeholder_text_color=TEXT_LIGHT)
    ayarla("CTkTextbox", fg_color=WHITE_CARD, border_color=BORDER, text_color=TEXT_COLOR,
           scrollbar_button_color=SECILI, scrollbar_button_hover_color=SECILI_HOVER)
    ayarla("CTkScrollbar", button_color=SECILI, button_hover_color=SECILI_HOVER)
    ayarla("CTkScrollableFrame", label_fg_color=TAB_BG_INACTIVE)
    ayarla("CTkSwitch", fg_color=HOVER, progress_color=ACCENT_COLOR, button_color=WHITE_CARD,
           button_hover_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR)
    ayarla("CTkCheckBox", fg_color=ACCENT_COLOR, border_color=TEXT_LIGHT, hover_color=ACCENT_HOVER,
           checkmark_color=ACCENT_YAZI, text_color=TEXT_COLOR)
    ayarla("CTkRadioButton", fg_color=ACCENT_COLOR, border_color=TEXT_LIGHT, hover_color=ACCENT_HOVER,
           text_color=TEXT_COLOR)
    ayarla("CTkOptionMenu", fg_color=ACCENT_COLOR, button_color=ACCENT_HOVER, button_hover_color="#5E2533",
           text_color=ACCENT_YAZI)
    ayarla("CTkComboBox", fg_color=WHITE_CARD, border_color=BORDER, button_color=SECILI,
           button_hover_color=SECILI_HOVER, text_color=TEXT_COLOR)
    ayarla("CTkProgressBar", fg_color=HOVER, progress_color=ACCENT_COLOR, border_color=BORDER)
    ayarla("CTkSlider", fg_color=HOVER, progress_color=ACCENT_COLOR, button_color=ACCENT_COLOR,
           button_hover_color=ACCENT_HOVER)
    ayarla("CTkSegmentedButton", fg_color=TAB_BG_INACTIVE, selected_color=SECILI,
           selected_hover_color=SECILI_HOVER, unselected_color=TAB_BG_INACTIVE,
           unselected_hover_color=HOVER, text_color=TEXT_COLOR, text_color_disabled=SOLUK_YAZI)
    ayarla("DropdownMenu", fg_color=WHITE_CARD, hover_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR)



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
