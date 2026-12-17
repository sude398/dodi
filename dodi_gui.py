import io
import os
import sys
import threading
import time
import calendar
import random
from datetime import datetime
import customtkinter as ctk
from PIL import Image, ImageOps, ImageDraw
import weather_tools
from dotenv import load_dotenv
import webbrowser
from tkinter import filedialog
import dodi_rag
import dodi_hatirlatma
import dodi_mail_ekleri
import dodi_kaynak_ac
import dodi_ses
import dodi_brifing
import dodi_ekran
import dodi_pano
import dodi_guvenlik
import subprocess
import signal
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
# send_email'i şimdilik listeden çıkardık (çünkü API'de ismi veya tanımı eksik olabilir)
from mail_tools import get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email
GMAIL_AVAILABLE = True
# dodi_brain içerisindeki Google Calendar araçlarını bağlıyoruz
from dodi_brain import dodi_cevap_al, dodi_cevap_akisi, get_events_on_date, create_event, delete_event, authenticate_google_calendar
from googleapiclient.discovery import build
"""
try:
    from dodi_brain import dodi_cevap_al, get_events_on_date, create_event, delete_event, authenticate_google_calendar
    from googleapiclient.discovery import build
except ImportError:
    def dodi_cevap_al(text): return f"Dodi: {text} mesajını aldım!"
    class DummyTool:
        def invoke(self, args): return []
    get_events_on_date = DummyTool()
    create_event = DummyTool()
    delete_event = DummyTool()
    def authenticate_google_calendar(): return None
"""
try:
    from mail_tools import get_unread_emails, send_email, authenticate_gmail
    GMAIL_AVAILABLE = True
except ImportError:
    GMAIL_AVAILABLE = False

import locale
try:
    locale.setlocale(locale.LC_CTYPE, '') 
except:
    pass

ctk.deactivate_automatic_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)

# Renk Paleti
APP_BG_COLOR = "#AA81E3" 
WHITE_CARD = "#FFFFFF"
TEXT_COLOR = "#202124"
TEXT_LIGHT = "#5F6368"
TAB_BG_ACTIVE = "#FFFFFF"
TAB_BG_INACTIVE = "#F1F3F4"
USER_BUBBLE = "#F1F3F4"
# --- İşletim sistemine göre ayarlar (Windows / Linux / macOS) ---
IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

if IS_WINDOWS:
    # Windows: bu renk tamamen şeffaf olur (yuvarlak ikon/köşeler için)
    TRANSPARENT_KEY = "#000001"
    UI_FONT = "Segoe UI"
elif IS_MAC:
    TRANSPARENT_KEY = "systemTransparent"
    UI_FONT = "Helvetica Neue"
else:
    # Linux/X11'de renk anahtarıyla şeffaflık yok; arka planı panelle aynı yapıyoruz
    TRANSPARENT_KEY = WHITE_CARD
    UI_FONT = "Ubuntu"
ACCENT_COLOR = "#1C1A27"

class DodiApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Dodi AI")
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        self.configure(fg_color=TRANSPARENT_KEY)
        if IS_WINDOWS:
            self.attributes("-transparentcolor", TRANSPARENT_KEY)
        elif IS_MAC:
            self.attributes("-transparent", True)
        else:
            # Linux: çerçevesiz pencereler klavye odağını kendiliğinden almaz,
            # tıklanan kutuya odağı zorla veriyoruz ki yazı yazılabilsin.
            self.bind_all("<Button-1>", self._linux_focus_fix, add="+")
        self.is_expanded = False
        
        # BOYUTLAR
        self.icon_size = 75
        self.window_width = 550 
        self.window_height = 620

        # KONUM
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        margin_right = 20
        margin_bottom = 60
        
        self.icon_x = int(screen_w - self.icon_size - margin_right)
        self.icon_y = int(screen_h - self.icon_size - margin_bottom)
        self.expanded_x = int(screen_w - self.window_width - margin_right)
        self.expanded_y = int(screen_h - self.window_height - margin_bottom)

        self.geometry(f"{self.icon_size}x{self.icon_size}+{self.icon_x}+{self.icon_y}")

        # TAKVİM DEĞİŞKENLERİ
        self.now = datetime.now()
        self.cal_year = self.now.year
        self.cal_month = self.now.month
        self.selected_date = self.now.date()

        # ANA YÜZEN İKON
        self.icon_button = ctk.CTkButton(
            self, text="",font=("Arial", 30), width=self.icon_size, height=self.icon_size,
            corner_radius=int(self.icon_size / 2), fg_color=APP_BG_COLOR, bg_color=TRANSPARENT_KEY,
            hover_color="#D811CF", command=self.toggle_window
        )
        self.icon_button.pack(expand=True, fill="both")
        self.icon_button.bind("<Button-3>", lambda e: self.destroy())

        # GÖRSEL YÜKLEME
        self.icon_path = os.path.join(BASE_DIR, "lamb.jpg")
        self.dodi_mini_img = self.create_circular_image(self.icon_path, 40)

        # GENİŞLETİLMİŞ PANEL
        self.main_frame = ctk.CTkFrame(self, fg_color=WHITE_CARD, bg_color=TRANSPARENT_KEY, corner_radius=15, border_width=1, border_color="#E0E0E0")
        
        self.setup_expanded_ui()
        self.setup_weather_ui() # <-- YENİ EKLEDİĞİMİZ SATIR (Hava durumu arayüzünü oluşturur)
        
        self.tabs = {
            "Chat": self.chat_frame,
            "Calendar": self.calendar_frame,
            "Notes": self.notes_frame,
            "Mail": self.mail_frame,
            "Docs": self.docs_frame,
            "Weather": self.weather_frame # <-- YENİ SEKME (Tab butonlarına otomatik eklenecektir)
        }
        self.tab_buttons = {}
        self.setup_tabs()
        self.show_tab("Calendar") 
        threading.Thread(target=self.update_weather, daemon=True).start()

        # Belgeler: modeli önceden yükle, klasörleri izle, kapalıyken değişenleri yakala
        threading.Thread(target=dodi_rag.isit, daemon=True).start()
        self.izleyici = dodi_rag.Izleyici(lambda: self.after(0, lambda: self.docs_indeksle(otomatik=True)))
        self.izleyici.baslat()
        if dodi_rag.klasorleri_getir():
            self.after(4000, lambda: self.docs_indeksle(otomatik=True))

        # Hatırlatmalar: açılışta kaçırılanları, sonra her 20 sn'de zamanı geleni göster
        self._acik_hatirlatmalar = set()
        self.after(3000, self.hatirlatma_kontrol)

        # Güvenlik: ajanın silme / (mail okunduktan sonra) yazma işlemleri bu pencereyle onaylanır
        dodi_guvenlik.onay_fonksiyonu = self.onay_sor

        # Günlük brifing: bugünün ilk açılışında sohbete düşer
        self.after(5000, self.brifing_goster)

        # Web sayfaları: haftada bir yeniden indirilir (açılıştan 1 dk sonra, sonra 6 saatte bir bakılır)
        self.after(60_000, self.web_guncelleme_dongusu)

    def _linux_focus_fix(self, event):
        try:
            if event.widget.winfo_class() in ("Entry", "Text"):
                event.widget.focus_force()
        except Exception:
            pass

    def create_circular_image(self, image_path, size):
        try:
            img = Image.open(image_path).convert("RGBA")
            min_dim = min(img.size)
            img = ImageOps.fit(img, (min_dim, min_dim), Image.Resampling.LANCZOS)
            img = img.resize((size, size), Image.Resampling.LANCZOS)
            mask = Image.new('L', (size, size), 0)
            draw = ImageDraw.Draw(mask)
            draw.ellipse((0, 0, size, size), fill=255)
            output = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            output.paste(img, (0, 0), mask=mask)
            return ctk.CTkImage(light_image=output, dark_image=output, size=(size, size))
        except FileNotFoundError:
            fallback = Image.new('RGBA', (size, size), APP_BG_COLOR)
            mask = Image.new('L', (size, size), 0)
            draw = ImageDraw.Draw(mask)
            draw.ellipse((0, 0, size, size), fill=255)
            output = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            output.paste(fallback, (0, 0), mask=mask)
            return ctk.CTkImage(light_image=output, dark_image=output, size=(size, size))

    def setup_expanded_ui(self):
        # --- HEADER ---
        self.header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent", height=60, cursor="fleur")
        self.header_frame.pack(fill="x", padx=15, pady=(15, 5))
        self.header_frame.bind("<ButtonPress-1>", self.start_move)
        self.header_frame.bind("<B1-Motion>", self.do_move)
        
        self.dodi_portrait = ctk.CTkLabel(self.header_frame, image=self.dodi_mini_img, text="")
        self.dodi_portrait.pack(side="left")
        self.dodi_portrait.bind("<ButtonPress-1>", self.start_move)
        self.dodi_portrait.bind("<B1-Motion>", self.do_move)
        
        title_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        title_frame.pack(side="left", padx=10)
        title_frame.bind("<ButtonPress-1>", self.start_move)
        title_frame.bind("<B1-Motion>", self.do_move)
        
        ctk.CTkLabel(title_frame, text="dodi", font=("Arial", 16, "bold"), text_color=TEXT_COLOR).pack(anchor="w")
        ctk.CTkLabel(title_frame, text="Your virtual assistant", font=("Arial", 11), text_color=TEXT_LIGHT).pack(anchor="w")
        
        ctk.CTkButton(self.header_frame, text="✕", width=30, height=30, fg_color="transparent", hover_color="#F1F3F4", text_color=TEXT_COLOR, corner_radius=15, command=self.toggle_window).pack(side="right")

        # cursor="hand2" fare üzerine gelince el işareti çıkmasını sağlar
        self.weather_frame = ctk.CTkFrame(self.header_frame, fg_color=TAB_BG_INACTIVE, corner_radius=12, height=32, cursor="hand2")
        self.weather_frame.pack(side="right", padx=(0, 10))
        
        self.top_weather_label = ctk.CTkLabel(self.weather_frame, text="⛅ Yükleniyor...", font=("Arial", 11, "bold"), text_color=TEXT_COLOR, cursor="hand2")
        self.top_weather_label.pack(padx=12, pady=4)
        
        # Hem yazıya hem de arka planındaki çerçeveye tıklama özelliğini bağlıyoruz (bind)
        self.top_weather_label.bind("<Button-1>", self.open_weather_website)
        self.weather_frame.bind("<Button-1>", self.open_weather_website)
        # --- NAVİGASYON ---
        self.nav_frame = ctk.CTkFrame(self.main_frame, fg_color=TAB_BG_INACTIVE, corner_radius=20, height=40)
        self.nav_frame.pack(fill="x", padx=15, pady=(5, 15))
        
        # --- İÇERİK PANELİ ---
        self.content_container = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.content_container.pack(expand=True, fill="both", padx=15, pady=(0, 15))
        
        self.init_chat_ui()
        self.init_calendar_ui()
        self.init_notes_ui()
        self.init_mail_ui()
        self.init_docs_ui()

        # --- YENİDEN BOYUTLANDIRMA TUTAMACI ---
        self.sizegrip = ctk.CTkFrame(self.main_frame, fg_color="transparent", cursor="sizing")
        self.sizegrip.place(relx=1.0, rely=1.0, anchor="se", x=-5, y=-5)
        grip_label = ctk.CTkLabel(self.sizegrip, text="↘", font=("Arial", 16), text_color="#BDBDBD")
        grip_label.pack(padx=2, pady=2)
        self.sizegrip.bind("<ButtonPress-1>", self.start_resize)
        self.sizegrip.bind("<B1-Motion>", self.do_resize)
        grip_label.bind("<ButtonPress-1>", self.start_resize)
        grip_label.bind("<B1-Motion>", self.do_resize)

    # TAŞIMA VE BOYUTLANDIRMA MOTORU
    def start_move(self, event):
        self._drag_start_x = event.x
        self._drag_start_y = event.y
    def do_move(self, event):
        x = self.winfo_x() + event.x - self._drag_start_x
        y = self.winfo_y() + event.y - self._drag_start_y
        self.geometry(f"+{x}+{y}")
        self.expanded_x, self.expanded_y = x, y
    def start_resize(self, event):
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root
        self._resize_start_width = self.winfo_width()
        self._resize_start_height = self.winfo_height()
    def do_resize(self, event):
        delta_x = event.x_root - self._resize_start_x
        delta_y = event.y_root - self._resize_start_y
        new_width = max(400, self._resize_start_width + delta_x)
        new_height = max(500, self._resize_start_height + delta_y)
        self.geometry(f"{new_width}x{new_height}")
        self.window_width, self.window_height = new_width, new_height

    def setup_tabs(self):
        tab_names = [("💬 Chat", "Chat"), ("🗓 Calendar", "Calendar"), ("📄 Notes", "Notes"), ("✉ Mail", "Mail"), ("📚 Docs", "Docs")]
        for display_name, internal_name in tab_names:
            btn = ctk.CTkButton(
                self.nav_frame, text=display_name, fg_color="transparent", text_color=TEXT_COLOR,
                hover_color="#E0E0E0", corner_radius=15, height=30, width=60, command=lambda name=internal_name: self.show_tab(name)
            )
            btn.pack(side="left", expand=True, fill="x", padx=2, pady=2)
            self.tab_buttons[internal_name] = btn

    def show_tab(self, tab_name):
        for name, btn in self.tab_buttons.items():
            btn.configure(fg_color=TAB_BG_ACTIVE if name == tab_name else "transparent", font=("Arial", 12, "bold" if name == tab_name else "normal"))
        for name, frame in self.tabs.items():
            if name == tab_name: frame.pack(expand=True, fill="both")
            else: frame.pack_forget()

    # -------------------Weather Paneli-------------------
    def setup_weather_ui(self):
        # Sekme çerçevesini (Frame) oluşturuyoruz
        self.weather_frame = ctk.CTkFrame(self.main_frame, fg_color=WHITE_CARD, bg_color=TRANSPARENT_KEY)

        # Başlık
        title = ctk.CTkLabel(self.weather_frame, text="Hava Durumu", font=("Arial", 20, "bold"), text_color=TEXT_COLOR)
        title.pack(pady=(30, 15))

        # Şehir Girişi (Dodi sana kolaylık olsun diye varsayılan olarak İstanbul'u getirecek)
        self.weather_city_entry = ctk.CTkEntry(self.weather_frame, font=("Arial", 14), placeholder_text="Şehir girin...", width=250, height=35)
        self.weather_city_entry.insert(0, "İstanbul") 
        self.weather_city_entry.pack(pady=10)

        # Sorgulama Butonu
        self.weather_btn = ctk.CTkButton(
            self.weather_frame, 
            text="Hava Durumunu Getir", 
            font=("Arial", 14, "bold"),
            fg_color=APP_BG_COLOR, 
            hover_color="#D811CF",
            height=40,
            command=self.get_weather
        )
        self.weather_btn.pack(pady=15)

        # Sonuçların Yazılacağı Etiket
        self.weather_result_label = ctk.CTkLabel(
            self.weather_frame, 
            text="Dodi bekliyor...", 
            font=("Arial", 14), 
            text_color=TEXT_LIGHT, 
            justify="left"
        )
        self.weather_result_label.pack(pady=20)

    def get_weather(self):
        # 1. Kullanıcının girdiği şehri al
        sehir = self.weather_city_entry.get()
        
        # 2. Kendi API Anahtarını buraya gir (Tırnakları silmeden)
        api_key = "KENDI_API_ANAHTARINI_BURAYA_YAZ" 
        
        # 3. Yükleniyor mesajı göster
        self.weather_result_label.configure(text="Sorgulanıyor...", text_color=TEXT_LIGHT)
        self.update() # Arayüzü donmadan anında güncellemesi için
        
        # 4. weather_tools.py dosyasındaki fonksiyonumuzu çalıştır
        sonuc = weather_tools.havayi_getir(sehir, api_key)
        
        # 5. Gelen sonuca göre arayüzü (Label) güncelle
        if sonuc["basarili"]:
            mesaj = f"📍 Şehir: {sonuc['sehir']}\n\n🌡️ Sıcaklık: {sonuc['sicaklik']}°C\n🤔 Hissedilen: {sonuc['hissedilen']}°C\n☁️ Durum: {sonuc['durum']}\n💧 Nem: %{sonuc['nem']}"
            self.weather_result_label.configure(text=mesaj, text_color=TEXT_COLOR)
        else:
            self.weather_result_label.configure(text=f"❌ Hata: {sonuc['hata']}", text_color="#cc0000")

    def update_weather(self):
        # 1. API Anahtarını .env dosyasından güvenli bir şekilde çekiyoruz
        api_key = os.getenv("WEATHER_API_KEY")
        sehir = "İstanbul"
        
        # Eğer .env dosyası okunamazsa veya anahtar eksikse uyar ve işlemi durdur
        if not api_key:
            self.top_weather_label.configure(text="API Anahtarı eksik!")
            return
        
        # 2. weather_tools.py dosyasındaki fonksiyonumuzu çalıştır
        sonuc = weather_tools.havayi_getir(sehir, api_key)
        
        # 3. Sonucu minik panele yazdır
        if sonuc["basarili"]:
            kisa_mesaj = f"İstanbul: {sonuc['sicaklik']}°C, {sonuc['durum']}"
            
            # DİKKAT: 'self.mini_weather_label' kısmını kendi değişken adınla değiştirmeyi unutma!
            self.top_weather_label.configure(text=kisa_mesaj)
            
        else:
            self.top_weather_label.configure(text="Hava verisi çekilemedi")
            
        # 4. Her 1 saatte bir (3600000 ms) hava durumunu otomatik yenile
        self.after(3600000, self.update_weather)

    def open_weather_website(self, event=None):
        # Tıklanıldığında açılmasını istediğin hava durumu sitesinin linki
        url = "https://openweathermap.org/find?q=Istanbul"
        webbrowser.open(url)

    # ==================== CHAT PANELİ ====================
    def init_chat_ui(self):
        self.chat_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.chat_area = ctk.CTkScrollableFrame(self.chat_frame, fg_color="transparent")
        self.chat_area.pack(expand=True, fill="both", pady=(0, 10))
        self.add_message("Merhaba, ben dodi 🐑 Takvimin, maillerin ya da belgelerin hakkında sorabilirsin.", is_user=False)

        self.bottom_frame = ctk.CTkFrame(self.chat_frame, fg_color="transparent", height=50)
        self.bottom_frame.pack(fill="x")
        self.chat_entry = ctk.CTkEntry(self.bottom_frame, placeholder_text="e.g. dentist Friday at 2pm...", height=40, corner_radius=10, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        self.chat_entry.pack(side="left", expand=True, fill="x", padx=(0, 10))
        self.chat_entry.bind('<Return>', lambda e: self.send_message())
        self.chat_entry.bind('<KeyRelease>', self.canli_harf_duzelt)

        self.send_btn = ctk.CTkButton(self.bottom_frame, text="➤", width=40, height=40, hover_color="#5F6368", corner_radius=10, fg_color="#80868B", text_color="white", command=self.send_message)
        self.send_btn.pack(side="right")

        # Ses: 🎤 bas-konuş-bas (yerel Whisper), 🔊 cevapları sesli oku (yerel Piper)
        self.sesli_cevap = False
        self.kaydedici = None
        self.ses_btn = ctk.CTkButton(self.bottom_frame, text="🔇", width=40, height=40, corner_radius=10,
                                     fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color="#E0E0E0",
                                     command=self.sesli_cevap_degistir)
        self.ses_btn.pack(side="right", padx=(0, 6))
        self.mikrofon_btn = ctk.CTkButton(self.bottom_frame, text="🎤", width=40, height=40, corner_radius=10,
                                          fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color="#E0E0E0",
                                          command=self.mikrofon_tikla)
        self.mikrofon_btn.pack(side="right", padx=(0, 6))
        self.ekran_btn = ctk.CTkButton(self.bottom_frame, text="📷", width=40, height=40, corner_radius=10,
                                       fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color="#E0E0E0",
                                       command=self.ekran_sor)
        self.ekran_btn.pack(side="right", padx=(0, 6))
        self.bind_all("<Control-Shift-V>", lambda e: self.pano_kaydet("not"))
        self.bind_all("<Control-Shift-v>", lambda e: self.pano_kaydet("not"))
        self.bind_all("<Control-Shift-S>", lambda e: self.ekran_sor())
        self.bind_all("<Control-Shift-s>", lambda e: self.ekran_sor())

    # ==================== INTERAKTİF CALENDAR PANELİ ====================
    def init_calendar_ui(self):
        self.calendar_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.cal_container = ctk.CTkFrame(self.calendar_frame, fg_color="transparent", corner_radius=15)
        self.cal_container.pack(fill="x", pady=(0, 15))

        self.cal_header = ctk.CTkFrame(self.cal_container, fg_color="transparent")
        self.cal_header.pack(fill="x", padx=15, pady=(5, 10))
        self.month_year_label = ctk.CTkLabel(self.cal_header, text="", font=("Arial", 16, "bold"), text_color=TEXT_COLOR)
        self.month_year_label.pack(side="left")
        
        nav_frame = ctk.CTkFrame(self.cal_header, fg_color="transparent")
        nav_frame.pack(side="right")
        ctk.CTkButton(nav_frame, text="<", font=("Arial", 16, "bold"), text_color=TEXT_COLOR, fg_color="transparent", hover_color=TAB_BG_INACTIVE, width=30, height=30, corner_radius=15, command=lambda: self.change_month(-1)).pack(side="left", padx=2)
        ctk.CTkButton(nav_frame, text=">", font=("Arial", 16, "bold"), text_color=TEXT_COLOR, fg_color="transparent", hover_color=TAB_BG_INACTIVE, width=30, height=30, corner_radius=15, command=lambda: self.change_month(1)).pack(side="left", padx=2)

        self.days_frame = ctk.CTkFrame(self.cal_container, fg_color="transparent")
        self.days_frame.pack(fill="x", padx=10)
        for col, day in enumerate(["P", "P", "S", "Ç", "P", "C", "C"]):
            lbl = ctk.CTkLabel(self.days_frame, text=day, font=("Arial", 12, "bold"), text_color=TEXT_LIGHT)
            lbl.grid(row=0, column=col, sticky="nsew", pady=(0, 5))
            self.days_frame.columnconfigure(col, weight=1)

        self.dates_frame = ctk.CTkFrame(self.cal_container, fg_color="transparent")
        self.dates_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        add_frame = ctk.CTkFrame(self.calendar_frame, fg_color=TAB_BG_INACTIVE, corner_radius=10, height=45)
        add_frame.pack(fill="x", pady=(0, 10))
        self.event_entry = ctk.CTkEntry(add_frame, placeholder_text="Seçili güne etkinlik yaz...", border_width=0, fg_color="transparent", text_color=TEXT_COLOR)
        self.event_entry.pack(side="left", expand=True, fill="x", padx=10)
        self.event_entry.bind('<Return>', lambda e: self.add_calendar_event())
        ctk.CTkButton(add_frame, text="+", width=35, height=35, fg_color=ACCENT_COLOR, text_color="white", corner_radius=8, command=self.add_calendar_event).pack(side="right", padx=5, pady=5)
        
        self.events_scroll = ctk.CTkScrollableFrame(self.calendar_frame, fg_color="transparent")
        self.events_scroll.pack(expand=True, fill="both")
        
        self.render_calendar()
        self.update_events_list()

    def change_month(self, delta):
        self.cal_month += delta
        if self.cal_month > 12: self.cal_month = 1; self.cal_year += 1
        elif self.cal_month < 1: self.cal_month = 12; self.cal_year -= 1
        self.after(10, self.render_calendar)

    def select_date(self, date_obj):
        self.selected_date = date_obj
        if date_obj.month != self.cal_month:
            self.cal_month = date_obj.month
            self.cal_year = date_obj.year
        self.after(10, self.render_calendar)
        self.after(10, self.update_events_list)

    def render_calendar(self):
        aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        self.month_year_label.configure(text=f"{aylar[self.cal_month]} {self.cal_year}")
        for widget in self.dates_frame.winfo_children(): widget.destroy()

        cal = calendar.Calendar(firstweekday=6) 
        month_dates = cal.monthdatescalendar(self.cal_year, self.cal_month)

        for row, week in enumerate(month_dates):
            for col, date_obj in enumerate(week):
                day_str = str(date_obj.day)
                is_today = (date_obj == self.now.date())
                is_selected = (date_obj == self.selected_date)
                txt_color = TEXT_COLOR if date_obj.month == self.cal_month else "#BDBDBD"
                bg_color = "transparent"
                hover_c = TAB_BG_INACTIVE 

                if is_selected: bg_color = "#E0E0E0"; txt_color = TEXT_COLOR
                if is_today: bg_color = "#A8C7FA"; txt_color = "#041E49"; hover_c = "#7C9Ccc"

                btn = ctk.CTkButton(self.dates_frame, text=day_str, font=("Arial", 11, "bold" if is_today or is_selected else "normal"), text_color=txt_color, fg_color=bg_color, hover_color=hover_c, width=32, height=32, corner_radius=16, command=lambda d=date_obj: self.select_date(d))
                btn.grid(row=row, column=col, padx=2, pady=2, sticky="nsew")
                self.dates_frame.columnconfigure(col, weight=1)

    def update_events_list(self):
        for widget in self.events_scroll.winfo_children(): widget.destroy()
        aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        d = self.selected_date
        formatted_date = f"{d.day} {aylar[d.month]} {d.year}"
        date_str = self.selected_date.strftime("%Y-%m-%d")
        
        loading_lbl = ctk.CTkLabel(self.events_scroll, text="⏳ Google Takvim güncelleniyor...", font=("Arial", 11, "italic"), text_color=TEXT_LIGHT, anchor="w")
        loading_lbl.pack(fill="x", pady=5)

        def fetch():
            try:
                events = get_events_on_date.invoke({"tarih": date_str})
                self.after(0, lambda: self._render_fetched_events(events, formatted_date))
            except Exception as e:
                self.after(0, lambda msg=str(e): loading_lbl.configure(text=f"Bağlantı hatası: {msg}", text_color="red"))

        threading.Thread(target=fetch).start()

    def _render_fetched_events(self, events, formatted_date):
        for widget in self.events_scroll.winfo_children(): widget.destroy()
        ctk.CTkLabel(self.events_scroll, text=f"📅 {formatted_date} Programı", font=("Arial", 12, "bold"), text_color=TEXT_COLOR, anchor="w").pack(fill="x", pady=(0,5))

        if not events:
            ctk.CTkLabel(self.events_scroll, text="Bu tarihte bir etkinlik bulunmuyor.", text_color=TEXT_LIGHT, font=("Arial", 11, "italic"), anchor="w").pack(fill="x", pady=10)
        else:
            for ev in events:
                tarih_str = ev.get('tarih', '')
                saat = tarih_str.split("T")[1][:5] if "T" in tarih_str else "Tüm Gün"
                self.create_event_card(self.events_scroll, ev.get('etkinlik', 'İsimsiz'), saat, ev.get('id'))

    def add_calendar_event(self):
        text = self.event_entry.get().strip()
        if text:
            date_str = self.selected_date.strftime("%Y-%m-%d")
            start_time = f"{date_str}T09:00:00"
            end_time = f"{date_str}T10:00:00"
            self.event_entry.delete(0, 'end')
            
            def run_add():
                try:
                    create_event.invoke({"summary": text, "start_time": start_time, "end_time": end_time})
                    self.after(300, self.update_events_list)
                except Exception as e: print(f"Hata: {e}")
            threading.Thread(target=run_add).start()

    def delete_calendar_event(self, event_id, card_widget):
        if not event_id: return
        def run_delete():
            try:
                delete_event.invoke({"event_id": event_id})
                self.after(0, self.update_events_list)
            except Exception as e: print(f"Silme hatası: {e}")
        threading.Thread(target=run_delete).start()

    def edit_calendar_event(self, event_id, current_title, current_time_str):
        if not event_id: return
        
        edit_win = ctk.CTkToplevel(self)
        edit_win.title("Etkinliği Düzenle")
        edit_win.geometry("320x300")
        edit_win.attributes("-topmost", True)
        edit_win.configure(fg_color=WHITE_CARD)
        edit_win.geometry(f"+{self.winfo_x() + 50}+{self.winfo_y() + 50}")
        edit_win.transient(self)
        edit_win.grab_set()
        
        ctk.CTkLabel(edit_win, text="Etkinlik Adı:", font=("Arial", 12, "bold"), text_color=TEXT_COLOR).pack(pady=(15, 0), padx=20, anchor="w")
        title_entry = ctk.CTkEntry(edit_win, width=280, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        title_entry.insert(0, current_title)
        title_entry.pack(pady=5, padx=20)
        
        ctk.CTkLabel(edit_win, text="Başlangıç Saati (Örn: 09:00):", font=("Arial", 12, "bold"), text_color=TEXT_COLOR).pack(pady=(10, 0), padx=20, anchor="w")
        start_entry = ctk.CTkEntry(edit_win, width=280, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        start_entry.insert(0, current_time_str if current_time_str != "Tüm Gün" else "09:00")
        start_entry.pack(pady=5, padx=20)
        
        ctk.CTkLabel(edit_win, text="Bitiş Saati (Örn: 10:00):", font=("Arial", 12, "bold"), text_color=TEXT_COLOR).pack(pady=(10, 0), padx=20, anchor="w")
        end_entry = ctk.CTkEntry(edit_win, width=280, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        try:
            h, m = map(int, start_entry.get().split(":"))
            end_entry.insert(0, f"{(h+1)%24:02d}:{m:02d}")
        except:
            end_entry.insert(0, "10:00")
        end_entry.pack(pady=5, padx=20)

        def save_changes():
            new_title = title_entry.get().strip()
            new_start = start_entry.get().strip()
            new_end = end_entry.get().strip()
            edit_win.destroy()
            
            def run_edit():
                try:
                    creds = authenticate_google_calendar()
                    service = build('calendar', 'v3', credentials=creds)
                    event = service.events().get(calendarId='primary', eventId=event_id).execute()
                    event['summary'] = new_title
                    date_str = self.selected_date.strftime("%Y-%m-%d")
                    if new_start and ":" in new_start:
                        event['start'] = {"dateTime": f"{date_str}T{new_start}:00", "timeZone": "Europe/Istanbul"}
                    if new_end and ":" in new_end:
                        event['end'] = {"dateTime": f"{date_str}T{new_end}:00", "timeZone": "Europe/Istanbul"}
                    service.events().update(calendarId='primary', eventId=event_id, body=event).execute()
                    self.after(300, self.update_events_list)
                except Exception as e: 
                    print(f"Düzenleme hatası: {e}")
                    
            threading.Thread(target=run_edit).start()

        ctk.CTkButton(edit_win, text="Değişiklikleri Kaydet", fg_color=ACCENT_COLOR, hover_color="#2A2838", text_color="white", command=save_changes).pack(pady=20)

    def create_event_card(self, parent, title, time_str, event_id):
        card = ctk.CTkFrame(parent, fg_color=WHITE_CARD, border_color="#E0E0E0", border_width=1, corner_radius=10)
        card.pack(fill="x", pady=(0, 6))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=10)
        
        ctk.CTkLabel(inner, text="📌", font=("Arial", 14)).pack(side="left", padx=(0, 8))
        text_frame = ctk.CTkFrame(inner, fg_color="transparent")
        text_frame.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(text_frame, text=title, font=("Arial", 13, "bold"), text_color=TEXT_COLOR, anchor="w").pack(fill="x")
        ctk.CTkLabel(text_frame, text=f"🕒 {time_str}", font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w").pack(fill="x")
        
        actions_frame = ctk.CTkFrame(inner, fg_color="transparent")
        actions_frame.pack(side="right", padx=(5, 0))
        
        edit_btn = ctk.CTkButton(
            actions_frame, text="✎", font=("Arial", 16), text_color=TEXT_LIGHT, 
            fg_color="transparent", hover_color=TAB_BG_INACTIVE, 
            width=30, height=30, corner_radius=15, cursor="hand2",
            command=lambda eid=event_id, t=title, ts=time_str: self.edit_calendar_event(eid, t, ts)
        )
        edit_btn.pack(side="left", padx=4)
        
        delete_btn = ctk.CTkButton(
            actions_frame, text="✕", font=("Arial", 16), text_color=TEXT_LIGHT, 
            fg_color="transparent", hover_color="#FF4D4D",
            width=30, height=30, corner_radius=15, cursor="hand2",
            command=lambda eid=event_id, c=card: self.delete_calendar_event(eid, c)
        )
        delete_btn.pack(side="left", padx=4)

    # ==================== NOTES (NOTLAR) PANELİ ====================
    def init_notes_ui(self):
        self.notes_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        ust = ctk.CTkFrame(self.notes_frame, fg_color="transparent")
        ust.pack(fill="x", pady=(0, 15))
        ctk.CTkButton(ust, text="+   Yeni Not Oluştur", fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color="#E0E0E0", border_width=1, corner_radius=10, height=40, hover_color="#F1F3F4", command=self.prompt_new_note).pack(side="left", expand=True, fill="x", padx=(0, 5))
        ctk.CTkButton(ust, text="📋  Panodan Not", fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color="#E0E0E0", border_width=1, corner_radius=10, height=40, hover_color="#F1F3F4", command=lambda: self.pano_kaydet("not")).pack(side="left", expand=True, fill="x", padx=(5, 0))
        self.notes_scroll = ctk.CTkScrollableFrame(self.notes_frame, fg_color="transparent")
        self.notes_scroll.pack(expand=True, fill="both")
        ctk.CTkLabel(self.notes_frame, text="🔒 Notlar sadece bu bilgisayarda saklanır. Sohbette \"not al: ...\" de, sonra \"notlarımda ... var mı?\" diye sor.",
                     font=("Arial", 10, "italic"), text_color=TEXT_LIGHT, anchor="w", wraplength=480, justify="left").pack(fill="x", pady=(5, 0))
        self.notes_yenile()

    def notes_yenile(self):
        for w in self.notes_scroll.winfo_children(): w.destroy()
        bekleyen = dodi_hatirlatma.listele()
        if bekleyen:
            kart = ctk.CTkFrame(self.notes_scroll, fg_color="#FDECEA", corner_radius=10)
            kart.pack(fill="x", pady=(0, 10))
            ctk.CTkLabel(kart, text=f"⏰ Yaklaşan hatırlatmalar ({len(bekleyen)})", font=("Arial", 13, "bold"),
                         text_color=TEXT_COLOR, anchor="w").pack(fill="x", padx=15, pady=(10, 4))
            for h in bekleyen[:10]:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=15, pady=(0, 3))
                ctk.CTkLabel(satir, text=f"• {dodi_hatirlatma.zaman_yazisi(h['zaman'])}:  {h['metin']}", font=("Arial", 12),
                             text_color=TEXT_COLOR, anchor="w", justify="left", wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, i=h["id"]: (dodi_hatirlatma.sil(i), self.notes_yenile()))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        notlar = dodi_rag.notlari_getir()
        if not notlar and not bekleyen:
            ctk.CTkLabel(self.notes_scroll, text="Henüz not yok.", font=("Arial", 12, "italic"),
                         text_color=TEXT_LIGHT).pack(pady=20)
            return
        renkler = ["#FCF5D3", "#E3EDFD", "#E6F4EA", "#FCE8E6"]
        for yol, metin in notlar[::-1]:
            tarih = dodi_rag.kaynak_adi(yol).removeprefix("📝 Not – ")
            self.create_note_card(self.notes_scroll, "Not", metin, tarih, renkler[sum(map(ord, yol)) % len(renkler)], yol)

    def prompt_new_note(self):
        note_text = ctk.CTkInputDialog(text="Not içeriğini buraya girin:", title="Yeni Not Ekle").get_input()
        if note_text and note_text.strip():
            def calis():
                try: dodi_rag.not_ekle(note_text)
                except Exception as e: print(f"[Dodi] Not kaydedilemedi: {e}")
                finally: self.after(0, self.notes_yenile)
            threading.Thread(target=calis, daemon=True).start()

    def create_note_card(self, parent, title, body, date_str, bg_color, yol):
        card = ctk.CTkFrame(parent, fg_color=bg_color, corner_radius=10)
        card.pack(fill="x", pady=(0, 10))
        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=15, pady=(10, 0))
        ctk.CTkLabel(header, text=f"📄 {title}", font=("Arial", 13, "bold"), text_color=TEXT_COLOR).pack(side="left")
        delete_btn = ctk.CTkLabel(header, text="✕", font=("Arial", 13, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
        delete_btn.pack(side="right")
        def sil(e=None):
            card.destroy()
            threading.Thread(target=lambda: dodi_rag.not_sil(yol), daemon=True).start()
        delete_btn.bind("<Button-1>", sil)
        ctk.CTkLabel(card, text=body if len(body) <= 400 else body[:397] + "…", font=("Arial", 12), text_color=TEXT_COLOR, justify="left", anchor="w", wraplength=450).pack(fill="x", padx=15, pady=(5, 10))
        ctk.CTkLabel(card, text=date_str, font=("Arial", 10), text_color=TEXT_LIGHT, anchor="w").pack(fill="x", padx=15, pady=(0, 10))

    # ==================== GÜVENLİK ONAYI ====================
    ONAY_ZAMAN_ASIMI = 120          # saniye; cevap gelmezse işlem reddedilir

    def onay_sor(self, baslik, ayrinti):
        """Ajanın iş parçacığından çağrılır; pencere ana iş parçacığında açılır, karar gelene kadar bekler."""
        if threading.current_thread() is threading.main_thread():
            return self._onay_penceresi(baslik, ayrinti)          # (normalde olmaz) kilitlenmeden doğrudan sor
        karar, bitti = {"izin": False}, threading.Event()
        def ac():
            karar["izin"] = self._onay_penceresi(baslik, ayrinti)
            bitti.set()
        self.after(0, ac)
        bitti.wait(self.ONAY_ZAMAN_ASIMI + 5)
        return karar["izin"]

    def _onay_penceresi(self, baslik, ayrinti):
        pencere = ctk.CTkToplevel(self)
        pencere.title("Dodi: onay gerekiyor")
        pencere.attributes("-topmost", True)
        pencere.resizable(False, False)
        ctk.CTkLabel(pencere, text=f"⚠ {baslik}?", font=("Arial", 15, "bold"), text_color=TEXT_COLOR).pack(padx=24, pady=(18, 6))
        ctk.CTkLabel(pencere, text="Dodi'nin asistanı bu işlemi yapmak istiyor:", font=("Arial", 12),
                     text_color=TEXT_LIGHT).pack(padx=24)
        ctk.CTkLabel(pencere, text=ayrinti, font=("Arial", 12), text_color=TEXT_COLOR, justify="left", anchor="w",
                     wraplength=380, fg_color=TAB_BG_INACTIVE, corner_radius=8).pack(padx=24, pady=10, fill="x", ipadx=10, ipady=8)
        sayac = ctk.CTkLabel(pencere, text="", font=("Arial", 10), text_color=TEXT_LIGHT)
        sayac.pack()
        karar = {"izin": False}
        def kapat(izin):
            karar["izin"] = izin
            if pencere.winfo_exists():
                pencere.grab_release(); pencere.destroy()
        butonlar = ctk.CTkFrame(pencere, fg_color="transparent")
        butonlar.pack(padx=20, pady=(6, 16))
        reddet = ctk.CTkButton(butonlar, text="Reddet", width=120, fg_color=ACCENT_COLOR, command=lambda: kapat(False))
        reddet.pack(side="left", padx=5)
        ctk.CTkButton(butonlar, text="İzin ver", width=120, fg_color="#E53935", hover_color="#C62828",
                      command=lambda: kapat(True)).pack(side="left", padx=5)
        pencere.protocol("WM_DELETE_WINDOW", lambda: kapat(False))
        pencere.bind("<Escape>", lambda e: kapat(False))
        kalan = [self.ONAY_ZAMAN_ASIMI]
        def geri_say():
            if not pencere.winfo_exists(): return
            if kalan[0] <= 0: return kapat(False)
            sayac.configure(text=f"Cevap vermezsen {kalan[0]} sn sonra reddedilecek"); kalan[0] -= 1
            pencere.after(1000, geri_say)
        geri_say()
        pencere.after(100, lambda: pencere.winfo_exists() and (pencere.lift(), reddet.focus_set()))
        try: pencere.grab_set()
        except Exception: pass
        self.wait_window(pencere)
        return karar["izin"]

    # ==================== HATIRLATMALAR ====================
    def hatirlatma_kontrol(self):
        try:
            for h in dodi_hatirlatma.bekleyenler():
                if h["id"] not in self._acik_hatirlatmalar:
                    self._hatirlatma_goster(h)
        except Exception as e:
            print(f"[Dodi] Hatırlatma kontrolü: {e}")
        self.after(20000, self.hatirlatma_kontrol)

    def _hatirlatma_goster(self, h):
        self._acik_hatirlatmalar.add(h["id"])
        gec_kaldi = (datetime.now() - datetime.fromisoformat(h["zaman"])).total_seconds() > 300
        baslik = "⏰ Kaçırılan hatırlatma" if gec_kaldi else "⏰ Hatırlatma"
        zaman = datetime.fromisoformat(h["zaman"]).strftime("%d.%m %H:%M")
        if IS_LINUX:
            try:
                subprocess.Popen(["notify-send", "-a", "Dodi", "-u", "critical", baslik, h["metin"]],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
        self.add_message(f"{baslik} ({zaman}): {h['metin']}", is_user=False)
        try: self.bell()
        except Exception: pass

        pencere = ctk.CTkToplevel(self)
        pencere.title("Dodi")
        pencere.attributes("-topmost", True)
        pencere.resizable(False, False)
        ctk.CTkLabel(pencere, text=baslik, font=("Arial", 15, "bold"), text_color=TEXT_COLOR).pack(padx=25, pady=(18, 4))
        ctk.CTkLabel(pencere, text=h["metin"], font=("Arial", 14), text_color=TEXT_COLOR, wraplength=320,
                     justify="center").pack(padx=25, pady=4)
        ctk.CTkLabel(pencere, text=zaman, font=("Arial", 11), text_color=TEXT_LIGHT).pack(pady=(0, 10))
        butonlar = ctk.CTkFrame(pencere, fg_color="transparent")
        butonlar.pack(padx=20, pady=(0, 16))
        def kapat(ertele=False):
            if ertele: dodi_hatirlatma.ertele(h["id"], 10)
            else: dodi_hatirlatma.gosterildi(h["id"])
            self._acik_hatirlatmalar.discard(h["id"])
            pencere.destroy()
            self.notes_yenile()
        ctk.CTkButton(butonlar, text="Tamam", width=110, fg_color=ACCENT_COLOR, command=kapat).pack(side="left", padx=5)
        ctk.CTkButton(butonlar, text="10 dk ertele", width=110, fg_color=WHITE_CARD, text_color=TEXT_COLOR,
                      border_width=1, border_color="#E0E0E0", hover_color=TAB_BG_INACTIVE,
                      command=lambda: kapat(ertele=True)).pack(side="left", padx=5)
        pencere.protocol("WM_DELETE_WINDOW", kapat)
        pencere.after(100, pencere.lift)

    # ==================== BELGELER (RAG) PANELİ ====================
    def init_docs_ui(self):
        self.docs_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self._indeksleniyor = False
        self._tekrar_indeksle = False

        ust = ctk.CTkFrame(self.docs_frame, fg_color="transparent")
        ust.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(ust, text="📚 Belgelerim", font=("Arial", 16, "bold"), text_color=TEXT_COLOR).pack(side="left")
        ctk.CTkLabel(ust, text=f"🔒 yerel: {dodi_rag.LLM_MODEL}", font=("Arial", 10), text_color=TEXT_LIGHT).pack(side="right")

        butonlar = ctk.CTkFrame(self.docs_frame, fg_color="transparent")
        butonlar.pack(fill="x", pady=(0, 8))
        ctk.CTkButton(butonlar, text="+  Klasör Ekle", fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color="#E0E0E0",
                      border_width=1, corner_radius=10, height=36, hover_color=TAB_BG_INACTIVE,
                      command=self.docs_klasor_ekle).pack(side="left", expand=True, fill="x", padx=(0, 5))
        ctk.CTkButton(butonlar, text="🌐  Web Sayfası", fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color="#E0E0E0",
                      border_width=1, corner_radius=10, height=36, hover_color=TAB_BG_INACTIVE,
                      command=self.docs_web_ekle).pack(side="left", expand=True, fill="x", padx=5)
        self.docs_indeks_btn = ctk.CTkButton(butonlar, text="🔄  İndeksle", fg_color=ACCENT_COLOR, text_color="white",
                                             corner_radius=10, height=36, command=self.docs_indeksle)
        self.docs_indeks_btn.pack(side="left", expand=True, fill="x", padx=(5, 0))

        self.docs_durum = ctk.CTkLabel(self.docs_frame, text="", font=("Arial", 11), text_color=TEXT_LIGHT,
                                       anchor="w", justify="left", wraplength=480)
        self.docs_durum.pack(fill="x", pady=(0, 5))

        self.docs_scroll = ctk.CTkScrollableFrame(self.docs_frame, fg_color="transparent")
        self.docs_scroll.pack(expand=True, fill="both")

        ctk.CTkLabel(self.docs_frame, text="💬 Sohbette: \"dreamer_v3 özetle\", \"belgelerimde X ne diyor?\", \"not al: ...\", bir link yapıştır  ·  🔁 klasörler izleniyor",
                     font=("Arial", 10, "italic"), text_color=TEXT_LIGHT, anchor="w").pack(fill="x", pady=(5, 0))
        self.docs_listeyi_yenile()

    def docs_listeyi_yenile(self):
        for w in self.docs_scroll.winfo_children(): w.destroy()
        klasorler = dodi_rag.klasorleri_getir()
        durum = dodi_rag.indeks_durumu()
        if not self._indeksleniyor:
            toplam_parca = sum(d.get("parca", 0) for d in durum.values())
            self.docs_durum.configure(text=f"{len(durum)} dosya, {toplam_parca} parça indekste." if durum
                                      else "Henüz indeks yok. Klasör ekleyip 'İndeksle'ye bas.")
        web = dodi_rag.web_listesi()
        kayitlar = dodi_pano.kaydedilenler()
        if kayitlar:
            kart = self._docs_kart(f"📋 Panodan kaydedilenler ({len(kayitlar)})")
            for yol, ilk in kayitlar[:10]:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                ctk.CTkLabel(satir, text=f"• {ilk if len(ilk) <= 80 else ilk[:77] + '…'}", font=("Arial", 11),
                             text_color=TEXT_LIGHT, anchor="w", justify="left", wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, y=yol: self._docs_arkada(lambda: dodi_pano.kaydedileni_sil(y)))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        mailler = dodi_mail_ekleri.eklenen_mailler()
        if mailler:
            kart = self._docs_kart(f"✉️ Maillerden eklenenler ({len(mailler)})")
            for klasor, bilgi in mailler[:10]:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                ekler = [d for d in bilgi.get("dosyalar", []) if d != "mail.md"]
                ctk.CTkLabel(satir, text=f"• {bilgi['konu']}" + (f"\n   📎 {', '.join(ekler)}" if ekler else ""),
                             font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w", justify="left",
                             wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, k=klasor: self._docs_arkada(lambda: dodi_mail_ekleri.mail_cikar(k)))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        if not (klasorler or web or mailler or kayitlar):
            ctk.CTkLabel(self.docs_scroll, text="Klasör ya da web sayfası eklenmedi.", font=("Arial", 12, "italic"),
                         text_color=TEXT_LIGHT).pack(pady=20)
            return
        if web:
            kart = self._docs_kart("🌐 Web sayfaları")
            for url, bilgi in web.items():
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                parca = durum.get(bilgi["dosya"], {}).get("parca", 0)
                tarih = bilgi.get("alinma", "")[:10]
                tarih = f"{tarih[8:10]}.{tarih[5:7]}" if tarih else "?"
                uyari = f"\n   ⚠ son güncelleme başarısız: {bilgi['hata']}" if bilgi.get("hata") else ""
                ctk.CTkLabel(satir, text=f"• {bilgi['baslik']}  ({parca} parça, {tarih})\n   {url}{uyari}", font=("Arial", 11),
                             text_color=TEXT_LIGHT, anchor="w", justify="left", wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, u=url: self._docs_arkada(lambda: dodi_rag.web_cikar(u)))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        for klasor in klasorler:
            dosyalar = sorted((os.path.relpath(y, klasor), d.get("parca", 0)) for y, d in durum.items()
                              if y.startswith(klasor + os.sep))
            kart = ctk.CTkFrame(self.docs_scroll, fg_color=TAB_BG_INACTIVE, corner_radius=10)
            kart.pack(fill="x", pady=(0, 8))
            baslik = ctk.CTkFrame(kart, fg_color="transparent")
            baslik.pack(fill="x", padx=12, pady=(8, 2))
            ctk.CTkLabel(baslik, text=f"📁 {klasor}", font=("Arial", 12, "bold"), text_color=TEXT_COLOR,
                         anchor="w", wraplength=400, justify="left").pack(side="left", fill="x", expand=True)
            sil = ctk.CTkLabel(baslik, text="✕", font=("Arial", 13, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
            sil.pack(side="right")
            sil.bind("<Button-1>", lambda e, k=klasor: self.docs_klasor_cikar(k))
            if dosyalar:
                gosterilen = "\n".join(f"• {ad}  ({p} parça)" for ad, p in dosyalar[:8])
                if len(dosyalar) > 8: gosterilen += f"\n… ve {len(dosyalar) - 8} dosya daha"
            else:
                gosterilen = "Henüz indekslenmedi." if os.path.isdir(klasor) else "⚠ Klasör bu bilgisayarda yok."
            ctk.CTkLabel(kart, text=gosterilen, font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w",
                         justify="left", wraplength=450).pack(fill="x", padx=12, pady=(0, 8))

    def _docs_kart(self, baslik):
        kart = ctk.CTkFrame(self.docs_scroll, fg_color=TAB_BG_INACTIVE, corner_radius=10)
        kart.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(kart, text=baslik, font=("Arial", 12, "bold"), text_color=TEXT_COLOR,
                     anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        return kart

    def _docs_arkada(self, is_):
        """Silme gibi işleri arka planda yapar, bitince listeyi yeniler."""
        if self._indeksleniyor: return
        def calis():
            try: is_()
            except Exception as e: self.after(0, lambda m=f"❌ {e}": self.docs_durum.configure(text=m))
            finally: self.after(0, self.docs_listeyi_yenile)
        threading.Thread(target=calis, daemon=True).start()

    def brifing_goster(self):
        if not dodi_brifing.gunun_ilki_mi():
            return
        def calis():
            try:
                metin = dodi_brifing.brifing()
                dodi_brifing.gosterildi()
            except Exception as e:
                print(f"[Dodi] Brifing: {e}")
                return
            def goster():
                self.show_tab("Chat")
                self.add_message(metin)
                if self.sesli_cevap:
                    threading.Thread(target=dodi_ses.oku, args=(metin,), daemon=True).start()
            self.after(0, goster)
        threading.Thread(target=calis, daemon=True).start()

    def web_guncelleme_dongusu(self):
        if dodi_rag.web_listesi() and not self._indeksleniyor:
            def calis():
                try:
                    s = dodi_rag.web_guncelle()
                    if s["degisen"] or s["hatali"]:
                        mesaj = "🌐 Web sayfaları güncellendi" + (f": {', '.join(s['degisen'])}" if s["degisen"] else "")
                        if s["hatali"]: mesaj += f"  ·  ⚠ {len(s['hatali'])} sayfaya ulaşılamadı"
                        self.after(0, lambda: (self.docs_listeyi_yenile(), self.docs_durum.configure(text=mesaj)))
                except Exception as e:
                    print(f"[Dodi] Web güncelleme: {e}")
            threading.Thread(target=calis, daemon=True).start()
        self.after(6 * 3600_000, self.web_guncelleme_dongusu)

    def docs_web_ekle(self):
        if self._indeksleniyor: return
        self.attributes("-topmost", False)
        try:
            url = ctk.CTkInputDialog(text="Web sayfasının adresi (https://...):", title="Dodi: web sayfası ekle").get_input()
        finally:
            self.attributes("-topmost", True)
        if not url or not url.strip(): return
        self._indeksleniyor = True
        self.docs_indeks_btn.configure(state="disabled", text="⏳ Ekleniyor...")
        def durum(m): self.after(0, lambda: self.docs_durum.configure(text=m))
        def calis():
            try:
                s = dodi_rag.web_ekle(url.strip(), durum)
                mesaj = f"✅ Eklendi: {s['baslik']} ({s['parca']} parça)"
            except Exception as e:
                mesaj = f"❌ Sayfa eklenemedi: {e}"
            def bitti():
                self._indeksleniyor = False
                self.docs_indeks_btn.configure(state="normal", text="🔄  İndeksle")
                self.docs_listeyi_yenile()
                self.docs_durum.configure(text=mesaj)
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()

    def docs_klasor_ekle(self):
        self.attributes("-topmost", False)          # seçim penceresi Dodi'nin arkasında kalmasın
        try:
            klasor = filedialog.askdirectory(parent=self, title="Dodi hangi klasörü okusun?",
                                             initialdir=os.path.expanduser("~"))
        finally:
            self.attributes("-topmost", True)
        if klasor:
            dodi_rag.klasor_ekle(klasor)
            self.izleyici.baslat()
            self.docs_listeyi_yenile()
            self.docs_indeksle()

    def docs_klasor_cikar(self, klasor):
        if self._indeksleniyor: return
        def calis():
            try: dodi_rag.klasor_cikar(klasor)
            finally:
                self.after(0, self.docs_listeyi_yenile)
                self.after(0, self.izleyici.baslat)
        threading.Thread(target=calis, daemon=True).start()

    def docs_indeksle(self, otomatik=False):
        """otomatik=True: klasör izleyicisinden ya da açılıştan geldi; değişiklik yoksa sessiz kalır."""
        if self._indeksleniyor:
            if otomatik: self._tekrar_indeksle = True     # bitince bir tur daha
            return
        self._indeksleniyor = True
        self._tekrar_indeksle = False
        self.docs_indeks_btn.configure(state="disabled", text="⏳ İndeksleniyor...")
        def ilerleme(sira, toplam, ad):
            self.after(0, lambda: self.docs_durum.configure(text=f"⏳ {sira}/{toplam}: {ad}"))
        def calis():
            try:
                sonuc = dodi_rag.indeksle(ilerleme)
                mesaj = (f"✅ {sonuc['eklenen']} dosya eklendi/güncellendi, {sonuc['silinen']} silindi, "
                         f"{sonuc['degismeyen']} değişmedi. Toplam {sonuc['parca']} parça.")
                if sonuc["hatali"]:
                    mesaj += f"\n⚠ Okunamayan: " + ", ".join(ad for ad, _ in sonuc["hatali"][:5])
                if otomatik and not (sonuc["eklenen"] or sonuc["silinen"]):
                    mesaj = None                                  # değişiklik yok: sessiz kal
                elif otomatik:
                    mesaj = "🔁 Otomatik: " + mesaj[2:]
            except Exception as e:
                mesaj = f"❌ {e}"
            def bitti():
                self._indeksleniyor = False
                self.docs_indeks_btn.configure(state="normal", text="🔄  İndeksle")
                self.docs_listeyi_yenile()
                if mesaj: self.docs_durum.configure(text=mesaj)
                if self._tekrar_indeksle:
                    self.after(1000, lambda: self.docs_indeksle(otomatik=True))
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()

    # ==================== MAIL PANELİ ====================
    def _render_mails(self, raw: str):
        for w in self.mail_scroll.winfo_children():
            w.destroy()

        # Gerçek mail blokları her zaman bu ayıraçla başlar. Ayıraç yoksa elimizde
        # "... bulunmuyor" ya da "... hata oluştu: ..." gibi bir durum/hata mesajı
        # vardır - mail içeriğinde "hata" kelimesi geçmesiyle (ör. "sistemde bir
        # hata oluştu" gibi bir e-posta metni) karışmasın diye önce buna bakıyoruz.
        if "===DODI_MAIL_AYIRICI===" not in raw:
            mesaj = "📭 Mail bulunamadı." if "bulunmuyor" in raw else f"⚠️ {raw.strip()}"
            ctk.CTkLabel(self.mail_scroll, text=mesaj, font=("Arial", 12, "italic")).pack(pady=20)
            return

        blocks = [b.strip() for b in raw.strip().split("===DODI_MAIL_AYIRICI===") if b.strip()]

        if not blocks:
            ctk.CTkLabel(self.mail_scroll, text="📭 Mail bulunamadı.", font=("Arial", 12, "italic")).pack(pady=20)
            return

        for block in blocks:
            lines = block.splitlines()
            mail_id = None
            tarih = ""
            gonderen = "Bilinmiyor"
            mail_adres = ""
            konu = "Konu Yok"
            icerik = "İçerik bulunamadı"
            okunmamis_durum = False
            yildizli_durum = False
            ek_durum = False

            for ln in lines:
                temiz = ln.strip()
                # ID satırını burada doğru yakalıyoruz
                if temiz.startswith("ID:"):
                    mail_id = temiz.replace("ID:", "").strip()
                    print(f"DEBUG: Yakalanan ID: {mail_id}")
                elif temiz.startswith("Tarih:"):
                    tarih = temiz.replace("Tarih:", "").strip()
                elif temiz.startswith("Kimden:"):
                    raw_gonderen = temiz.replace("Kimden:", "").strip()
                    if "<" in raw_gonderen and ">" in raw_gonderen:
                        gonderen = raw_gonderen[:raw_gonderen.index("<")].strip()
                        mail_adres = raw_gonderen[raw_gonderen.index("<")+1:raw_gonderen.index(">")].strip()
                    else:
                        gonderen = raw_gonderen
                        mail_adres = raw_gonderen
                elif temiz.startswith("Konu:"):
                    konu = temiz.replace("Konu:", "").strip()
                elif temiz.startswith("Icerik:"):
                    # API'den gelen <BR> kodlarını arayüzde gerçek satır atlamalarına (\n) çeviriyoruz
                    icerik = temiz.replace("Icerik:", "").strip().replace("<BR>", "\n")
                elif temiz.startswith("Okunmamis:"):
                    okunmamis_durum = "true" in temiz.replace("Okunmamis:", "").strip().lower()
                elif temiz.startswith("Yildizli:"):
                    yildizli_durum = "true" in temiz.replace("Yildizli:", "").strip().lower()
                elif temiz.startswith("Ek:"):
                    ek_durum = "true" in temiz.lower()

            # Kartı sadece bir kez ve parametre sırasına göre oluşturuyoruz
            if mail_id:
                secili_sekme = self.mail_tabs.get() if hasattr(self, 'mail_tabs') else "Okunmamış"
                # Eğer "Yıldızlı" sekmesindeysek, kartın yıldızı sarı yansın
                is_starred_tab = (secili_sekme != "Okunmamış")
                self.create_mail_card(
                    self.mail_scroll, 
                    gonderen, 
                    mail_adres, 
                    konu, 
                    icerik, 
                    tarih=tarih,
                    mail_id=mail_id,
                    yildizli=yildizli_durum,      # <-- ARTIK API'DEN GELEN GERÇEK VERİYİ KULLANIYORUZ
                    okunmamis=okunmamis_durum,
                    ek_var=ek_durum,
                )
            else:
                print(f"HATA: ID bulunamadı! Blok: {block[:50]}...")
        # Sayaç güncellemesi
        if hasattr(self, 'mail_counter'):
            self.mail_counter.configure(text=str(len(blocks)))

        # Sayaç güncelleme işlemini döngü bittikten sonra yap
        self.mail_counter.configure(text=str(len(blocks)))
    def create_mail_card(self, parent, gonderen, mail_adres, konu, icerik, tarih="", mail_id=None, okunmamis=True,
                         yildizli=False, ek_var=False):
        
        kategori, renk = self.get_mail_category(konu)
        outer = ctk.CTkFrame(parent, fg_color="transparent")
        outer.pack(fill="x", pady=5)

        bar = ctk.CTkFrame(
            outer,
            width=5,
            fg_color="#F9A8D4",   # Açık pembe
            corner_radius=3
        )
        bar.pack(side="left", fill="y")

        card = ctk.CTkFrame(
            outer,
            fg_color="#FCFCFD",
            corner_radius=20,
            border_width=1,
            border_color="#E8ECF2"
        )
        card.pack(side="left", fill="both", expand=True)

        container = ctk.CTkFrame(card, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=18, pady=16)

        # ----------------- HEADER -----------------
        header = ctk.CTkFrame(container, fg_color="transparent")
        header.pack(fill="x")

        avatar = ctk.CTkLabel(
            header,
            text=gonderen[:1].upper(),
            width=42,
            height=42,
            corner_radius=12,
            fg_color="#F3EDFF",
            text_color="#6D28D9",
            font=("Arial", 16, "bold")
        )
        avatar.pack(side="left")

        name_frame = ctk.CTkFrame(header, fg_color="transparent")
        name_frame.pack(side="left", padx=12, fill="x", expand=True)

        sender_lbl = ctk.CTkLabel(
            name_frame,
            text=gonderen,
            font=(UI_FONT, 15, "bold" if okunmamis else "normal"),
            text_color="#1F2937",
            anchor="w"
        )
        sender_lbl.pack(fill="x")

        ctk.CTkLabel(
            name_frame,
            text=mail_adres,
            font=(UI_FONT, 11),
            text_color="#4B5563",
            anchor="w"
        ).pack(fill="x")

        from datetime import datetime
        saat_lbl = ctk.CTkLabel(
            header,
            text=tarih, # Artık sistem saatini değil, mailin gerçek saatini kullanıyor
            text_color="#9CA3AF",
            font=(UI_FONT, 11)
        )
        saat_lbl.pack(side="right", padx=(10, 0)) # padx ile yanındaki ok'tan uzaklaştırdık

        

        def toggle_star(event=None, mid=mail_id):
            nonlocal yildizli
            print(f"DEBUG: Yıldız butonuna tıklandı! ID = {mid}")
            if mid is None: return
            
            yeni_durum = not yildizli
            
            try:
                # API'yi çağır ve DÖNEN CEVABI YAZDIR
                print(f"DEBUG: API çağrılıyor... İstek: star={yeni_durum}")
                sonuc = toggle_mail_star.invoke({"mail_id": mid, "star": yeni_durum})
                
                print(f"DEBUG: API'den gelen cevap: {sonuc}") # <--- EN ÖNEMLİ SATIR
                
                # Belki API "Başarılı" yerine "Success" veya "True" döndürüyordur
                # O yüzden kontrolü biraz genişletelim:
                if "Başarılı" in str(sonuc) or "success" in str(sonuc).lower() or sonuc is True:
                    yildizli = yeni_durum
                    star.configure(
                        text="★" if yildizli else "☆",
                        text_color="#F59E0B" if yildizli else "#C7CBD3"
                    )
                else:
                    print("DEBUG: API işlemi kabul etmedi. Arayüz güncellenmedi.")
            except Exception as e:
                print(f"HATA: Yıldızlama sırasında sistem hatası: {e}")


        star = ctk.CTkLabel(
            header,
            text="★" if yildizli else "☆",
            font=(UI_FONT, 16),
            text_color="#F59E0B" if yildizli else "#C7CBD3",
            cursor="hand2"
        )
        star.pack(side="right", padx=(8,8))
        star.bind("<Button-1>", toggle_star) 

        #  Çöp Kutusu, Yıldız ve Tarih ikonları
        def maili_sil():
            try:
                # 1. Arka planda Gmail'den çöpe at
                trash_email.invoke({"mail_id": mail_id})
                
                # 2. Arayüzden bu kartı anında yok et
                # NOT: Aşağıdaki "bg_frame" kısmını, kartınızın en dıştaki ana çerçevesinin adıyla değiştirin.
                # (Kodunuzda kartın çerçevesi ne olarak geçiyorsa örn: card_frame, container vb.)
                outer.destroy() 
                
            except Exception as e:
                print(f"Silme hatası: {e}")
        # Sil Butonunun Tasarımı (Saat veya yıldızın yanına yerleştirebiliriz)
        sil_btn = ctk.CTkButton(
            header, # Daha önce saat etiketini eklediğimiz üst çerçeve
            text="🗑️", 
            width=28, 
            height=28,
            fg_color="transparent",
            hover_color="#96BAE6", # Üzerine gelince hafif kırmızı
            text_color="#000000",  # Kırmızı çöp kutusu ikonu
            font=("Arial", 14),
            command=maili_sil
        )
        # Butonu sağ tarafa, yıldızın yanına hizalıyoruz
        sil_btn.pack(side="right", padx=(3, 3))

        # Eki olan maili (metni + ekleri) yerel belge hafızasına ekle
        if ek_var and mail_id:
            ek_btn = ctk.CTkButton(header, text="📎", width=28, height=28, fg_color="transparent",
                                   hover_color="#96BAE6", text_color="#000000", font=("Arial", 14))
            def belgelere_ekle(mid=mail_id, b=ek_btn):
                b.configure(state="disabled", text="⏳")
                def calis():
                    try:
                        s = dodi_mail_ekleri.maili_belgelere_ekle(mid)
                        ekler = [d for d in s["dosyalar"] if d != "mail.md"]
                        mesaj = f"📎 Belgelere eklendi: {s['konu']}" + (f" ({', '.join(ekler)})" if ekler else "")
                        self.after(0, lambda: b.configure(text="✅"))
                    except Exception as e:
                        mesaj = f"❌ Mail belgelere eklenemedi: {e}"
                        self.after(0, lambda: b.configure(state="normal", text="📎"))
                    self.after(0, lambda: (self.add_message(mesaj), self.docs_listeyi_yenile()))
                threading.Thread(target=calis, daemon=True).start()
            ek_btn.configure(command=belgelere_ekle)
            ek_btn.pack(side="right", padx=(3, 3))

       # ----------------- SUBJECT -----------------
        subject_lbl = ctk.CTkLabel(
            container,
            text=konu,
            font=(UI_FONT, 16, "bold" if okunmamis else "normal"),
            anchor="w",
            text_color="#222221",
            wraplength=max(300, self.window_width-180)
        )
        subject_lbl.pack(fill="x", pady=(15,4))

        # ----------------- PREVIEW -----------------
        preview = icerik
        if len(preview) > 120:
            preview = preview[:120] + "..."

        preview_lbl = ctk.CTkLabel(
            container,
            text=preview,
            font=("Arial", 12),
            text_color="#6B7280",
            justify="left",
            anchor="w",
            wraplength=max(300, self.window_width-180)
        )
        if not okunmamis:
            preview_lbl.pack(fill="x")

        # ----------------- SEPARATOR -----------------
        ctk.CTkFrame(container, height=1, fg_color="#ECECEC").pack(fill="x", pady=12)

        # ----------------- BADGE -----------------
        BADGE_COLORS = {
            "Promosyon":("#DCFCE7","#16A34A"),
            "Finans":("#FEF3C7","#D97706"),
            "Eğitim":("#EDE9FE","#7C3AED"),
            "Güncelleme":("#DBEAFE","#2563EB"),
            "Diğer":("#F3F4F6","#B989EF")
        }

        badge_bg, badge_text = BADGE_COLORS.get(kategori, ("#F3F4F6", "#E582F4"))
        badge = ctk.CTkLabel(
            container,
            text=kategori,
            fg_color=badge_bg,
            text_color=badge_text,
            corner_radius=12,
            padx=12,
            pady=4,
            font=(UI_FONT, 11, "bold")
        )
        badge.pack(anchor="w")

        # ----------------- FULL BODY -----------------
        body = ctk.CTkLabel(
            container,
            text=icerik,
            justify="left",
            anchor="w",
            wraplength=max(320, self.window_width-180),
            font=("Arial", 12),
            text_color="#555555"
        )
        opened = False
        arrow = ctk.CTkLabel(header, text="▾", font=("Arial", 15), text_color="#A0A0A0", cursor="hand2")
        arrow.pack(side="right", padx=(12,0))
        
        def toggle(event=None):
            nonlocal opened, okunmamis
            
            # Eğer mail açılıyorsa ve okunmamışsa, artık okundu yap
            if okunmamis:
                okunmamis = False
                
                # ÇÖZÜM: ctk.CTkFont kullanarak "weight" parametresini açıkça "normal" yapıyoruz
                sender_lbl.configure(font=ctk.CTkFont(family=UI_FONT, size=15, weight="normal"))
                subject_lbl.configure(font=ctk.CTkFont(family=UI_FONT, size=16, weight="normal"))
                bar.configure(fg_color="#E5E7EB")
                
                # Arka planda API'ye "okundu" bilgisini gönder
                try:
                    if mail_id:
                        # Eğer API'nizde maili okundu işaretleyen bir fonksiyonunuz varsa
                        sonuc = mark_as_read.invoke({"mail_id": mail_id})
                        print(f"DEBUG: Okundu işlemi sonucu: {sonuc}")
                        pass 
                except Exception as e:
                    print(f"Okundu işaretleme hatası: {e}")
                    
            if opened:
                body.pack_forget()
                preview_lbl.pack(fill="x")
                arrow.configure(text="▾")
                opened = False
            else:
                preview_lbl.pack_forget()
                body.pack(fill="x", pady=(15,0))
                arrow.configure(text="▴")
                opened = True

        def enter(event):
            card.configure(fg_color="#F6F8FC")

        def leave(event):
            card.configure(fg_color="white")

        # ----------------- BINDINGS -----------------
        widgets = [card, container, header, avatar, name_frame, arrow]
        for w in widgets:
            w.bind("<Button-1>", toggle)
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)

        for child in name_frame.winfo_children():
            child.bind("<Button-1>", toggle)
            child.bind("<Enter>", enter)
            child.bind("<Leave>", leave)

    def _load_mails(self):
        # 1. Eski mailleri ve yükleniyor yazılarını ekrandan temizle
        for w in self.mail_scroll.winfo_children():
            w.destroy()
            
        # 2. Ekrana "Yükleniyor" animasyonu/yazısı ekle
        loading = ctk.CTkLabel(
            self.mail_scroll, text="⏳ Mailler yükleniyor...",
            font=("Arial", 11, "italic"), text_color="#6B7280", anchor="w"
        )
        loading.pack(fill="x", pady=10)


        app = self 

        def fetch():
            try:
                # "Tümü" sekmesinde daha çok mail görmek isteyebilirsiniz, limiti biraz artırdık
                MAIL_LIMIT = 25 
                
                # Sekme butonunun değerini alıyoruz ("Tümü", "Okunmamış", "Yıldızlı")
                if hasattr(app, 'mail_tabs'):
                    secili_sekme = app.mail_tabs.get()
                else:
                    secili_sekme = "Tümü" # Varsayılan artık Tümü oldu
                
                print(f"DEBUG: '{secili_sekme}' sekmesi için mailler çekiliyor...")
                
                # Arama kutusundaki yazıyı alıyoruz
                arama_metni = ""
                # Değişkenimizin gerçek adını ('mail_search') kullanıyoruz:
                if hasattr(app, 'mail_search'): 
                    arama_metni = app.mail_search.get()
                
                print(f"DEBUG: '{secili_sekme}' sekmesinde, '{arama_metni}' kelimesi aranıyor...")

                # Yeni API çağrımız
                raw = get_emails_by_filter.invoke({
                    "filter_type": secili_sekme, 
                    "max_results": MAIL_LIMIT,
                    "search_query": arama_metni  
                })
                
                # Arayüze geri dönüş
                app.after(0, lambda: app._render_mails(raw))
                
            except Exception as e:
                hata_mesaji = str(e)
                app.after(0, lambda: loading.configure(text=f"Hata: {hata_mesaji}", text_color="red"))

        # Thread'i başlat
        threading.Thread(target=fetch, daemon=True).start()
        
    def init_mail_ui(self):

        self.mail_frame = ctk.CTkFrame(
            self.content_container,
            fg_color="transparent"
        )

        ####################################################
        # HEADER
        ####################################################

        top = ctk.CTkFrame(
            self.mail_frame,
            fg_color="transparent"
        )
        top.pack(fill="x", pady=(0,15))

        self.mail_title = ctk.CTkLabel(
            top,
            text="📥 Gelen Kutusu",
            font=("Arial",18,"bold"),
            text_color=TEXT_COLOR
        )
        self.mail_title.pack(side="left")

        self.mail_counter = ctk.CTkLabel(
            top,
            text="",
            width=32,
            height=28,
            corner_radius=14,
            fg_color="#EDE9FE",
            text_color="#6D28D9",
            font=("Arial",11,"bold")
        )

        self.mail_counter.pack(side="left", padx=10)

        refresh = ctk.CTkButton(
            top,
            text="↻",
            width=34,
            height=34,
            corner_radius=17,
            fg_color="#F3F4F6",
            hover_color="#E5E7EB",
            text_color=TEXT_COLOR,
            command=self._load_mails
        )

        refresh.pack(side="right")

        ####################################################
        # SEARCH
        ####################################################

        search_frame = ctk.CTkFrame(
            self.mail_frame,
            fg_color="#F8FAFC",
            corner_radius=16,
            height=44,
        
        )

        search_frame.pack(fill="x", pady=(0,12))

        self.mail_search = ctk.CTkEntry(
            search_frame,
            placeholder_text="🔍  Maillerde ara...",
            border_width=0,
            fg_color="transparent",
            text_color=TEXT_COLOR
        )

        self.mail_search.pack(fill="x", padx=12, pady=8)
        # Arama kutusuna Enter (Return) basıldığında mailleri yeniden yükle
        self.mail_search.bind("<Return>", lambda event: self._load_mails())

        ####################################################
        # FILTER
        ####################################################

        self.mail_tabs = ctk.CTkSegmentedButton(
            self.mail_frame,
            values=["Tümü", "Okunmamış", "Yıldızlı"],

            fg_color="#EEF2F7",            # arkaplan
            selected_color="#97CDF1",      # seçili
            selected_hover_color="#A374ED",
            unselected_color="#EEF2F7",
            unselected_hover_color="#E5E7EB",

            text_color="#030608",
            text_color_disabled="#9CA3AF",

            command=self._tab_degisti
        )
        self.mail_tabs.set("Tümü")
        self.mail_tabs.pack(fill="x", pady=(0,12))

        ####################################################
        # LIST
        ####################################################

        self.mail_scroll = ctk.CTkScrollableFrame(
            self.mail_frame,
            fg_color="#F8FAFC",
            corner_radius=18
        )

        self.mail_scroll.pack(
            expand=True,
            fill="both"
        )

        self._load_mails()
    def _tab_degisti(self, secilen_sekme):
        # Sekme değişince eski mailleri temizleyip yenilerini yükle
        self._load_mails()

    def get_mail_category(self, konu):
        konu = konu.lower()
        if any(x in konu for x in [
            "discount","offer","sale","kampanya","indirim",
            "coupon","promo","deal"
        ]):
            return "Promosyon", "#22C55E"

        elif any(x in konu for x in [
            "invoice","payment","bank","ödeme",
            "fatura","account","hesap"
        ]):
            return "Finans", "#F59E0B"

        elif any(x in konu for x in [
            "github","security","update","verification",
            "code","release"
        ]):
            return "Güncelleme", "#3B82F6"

        elif any(x in konu for x in [
            "course","academy","lesson",
            "masterclass","udemy","robotics"
        ]):
            return "Eğitim", "#8B5CF6"

        return "Diğer", "#CBD5E1"

    
    def show_mail_details(self, display_name, mail_addr, konu):
        detay_penceresi = ctk.CTkToplevel(self)
        detay_penceresi.title("Mail Detayı")
        detay_penceresi.geometry("400x300")
        detay_penceresi.attributes("-topmost", True)
        ctk.CTkLabel(detay_penceresi, text=f"Kimden:\n{display_name} <{mail_addr}>", font=("Arial", 14, "bold"), justify="left").pack(pady=15, padx=20, anchor="w")
        ctk.CTkLabel(detay_penceresi, text=f"Konu:\n{konu}", font=("Arial", 14), justify="left", wraplength=350).pack(pady=10, padx=20, anchor="w")

    def open_new_mail_window(self):
        yeni_mail_win = ctk.CTkToplevel(self)
        yeni_mail_win.title("Yeni Mail Gönder")
        yeni_mail_win.geometry("450x400")
        yeni_mail_win.attributes("-topmost", True)

        ctk.CTkLabel(yeni_mail_win, text="Kime (E-posta):", font=("Arial", 13, "bold")).pack(pady=(15,0), padx=20, anchor="w")
        entry_kime = ctk.CTkEntry(yeni_mail_win, width=400, font=("Arial", 13))
        entry_kime.pack(pady=5, padx=20)

        ctk.CTkLabel(yeni_mail_win, text="Konu:", font=("Arial", 13, "bold")).pack(pady=(10,0), padx=20, anchor="w")
        entry_konu = ctk.CTkEntry(yeni_mail_win, width=400, font=("Arial", 13))
        entry_konu.pack(pady=5, padx=20)

        ctk.CTkLabel(yeni_mail_win, text="İçerik:", font=("Arial", 13, "bold")).pack(pady=(10,0), padx=20, anchor="w")
        txt_icerik = ctk.CTkTextbox(yeni_mail_win, width=400, height=120, font=("Arial", 13))
        txt_icerik.pack(pady=5, padx=20)

        def gonder():
            kime = entry_kime.get()
            konu = entry_konu.get()
            icerik = txt_icerik.get("1.0", "end-1c")
            btn_gonder.configure(text="Gönderiliyor...", state="disabled")
            
            import threading
            def arka_plan_gonderimi():
                try:
                    sonuc = send_email.invoke({"kime": kime, "konu": konu, "icerik": icerik})
                    self.after(0, lambda: btn_gonder.configure(text="Başarılı!", text_color="green"))
                    self.after(1500, yeni_mail_win.destroy) 
                except Exception as e:
                    err_msg = str(e)
                    self.after(0, lambda: btn_gonder.configure(text=f"Hata: {err_msg}", text_color="red", state="normal"))
            threading.Thread(target=arka_plan_gonderimi, daemon=True).start()

        btn_gonder = ctk.CTkButton(yeni_mail_win, text="Gönder", font=("Arial", 14, "bold"), command=gonder)
        btn_gonder.pack(pady=15)

    def toggle_window(self):
        if not self.is_expanded:
            self.icon_button.pack_forget()
            self.geometry(f"{self.window_width}x{self.window_height}+{self.expanded_x}+{self.expanded_y}")
            self.main_frame.pack(expand=True, fill="both", padx=5, pady=5)
            self.is_expanded = True
            self._load_mails()
        else:
            self.main_frame.pack_forget()
            self.geometry(f"{self.icon_size}x{self.icon_size}+{self.icon_x}+{self.icon_y}")
            self.icon_button.pack(expand=True, fill="both")
            self.is_expanded = False

    def canli_harf_duzelt(self, event):
        if event.keysym in ['BackSpace', 'Left', 'Right', 'Up', 'Down']: return
        metin = self.chat_entry.get()
        duzeltmeler = {'ý': 'ı', 'Ý': 'İ', 'þ': 'ş', 'Þ': 'Ş', 'ð': 'ğ', 'Ð': 'Ğ'}
        degisiklik = False
        for hatali, dogru in duzeltmeler.items():
            if hatali in metin: metin = metin.replace(hatali, dogru); degisiklik = True
        if degisiklik:
            cursor_pos = self.chat_entry.index(ctk.INSERT)
            self.chat_entry.delete(0, 'end'); self.chat_entry.insert(0, metin); self.chat_entry.icursor(cursor_pos)

    # ==================== EKRAN GÖRÜNTÜSÜ ====================
    def ekran_sor(self):
        """📷 / Ctrl+Shift+S: ekranın bir bölümünü seç, sohbet kutusundaki soruyu (yoksa 'bu ne diyor?') sor."""
        if getattr(self, "_ekran_aliniyor", False): return
        self._ekran_aliniyor = True
        soru = self.chat_entry.get().strip()
        self.ekran_btn.configure(state="disabled", text="⏳")
        def bitti(png_bayt=None, hata=None):
            self._ekran_aliniyor = False
            self.ekran_btn.configure(state="normal", text="📷")
            if hata:
                self.add_message(f"📷 {hata}")
            elif png_bayt:
                self.chat_entry.delete(0, "end")
                self._ekran_cevapla(png_bayt, soru)
        if dodi_ekran.WAYLAND and not IS_WINDOWS:
            def calis():
                try:
                    veri = dodi_ekran.portal_ile_al()
                    self.after(0, lambda: bitti(veri))
                except dodi_ekran.Iptal:
                    self.after(0, bitti)
                except Exception as e:
                    self.after(0, lambda m=str(e): bitti(hata=f"Ekran görüntüsü alınamadı: {m}"))
            threading.Thread(target=calis, daemon=True).start()
        else:
            self.withdraw()                                   # Dodi görüntüye girmesin
            self.after(350, lambda: self._secim_katmani(bitti))

    def _secim_katmani(self, bitti):
        """Windows/X11: tüm ekranı gösterip fareyle alan seçtirir."""
        try:
            ekran = dodi_ekran.tum_ekran()
        except Exception as e:
            self.deiconify(); return bitti(hata=f"Ekran görüntüsü alınamadı: {e}")
        import tkinter as tk
        from PIL import ImageTk, ImageEnhance
        katman = tk.Toplevel(self)
        katman.overrideredirect(True)
        katman.geometry(f"{ekran.width}x{ekran.height}+0+0")
        katman.attributes("-topmost", True)
        tuval = tk.Canvas(katman, highlightthickness=0, cursor="crosshair")
        tuval.pack(fill="both", expand=True)
        koyu = ImageTk.PhotoImage(ImageEnhance.Brightness(ekran).enhance(0.6))
        tuval.create_image(0, 0, image=koyu, anchor="nw"); tuval._koyu = koyu
        tuval.create_text(ekran.width // 2, 30, text="Sormak istediğin alanı seç  ·  Esc: iptal",
                          fill="white", font=("Arial", 16, "bold"))
        durum = {"bas": None, "kutu": None}
        def bas(e): durum["bas"] = (e.x, e.y)
        def surukle(e):
            if durum["kutu"]: tuval.delete(durum["kutu"])
            x0, y0 = durum["bas"]
            durum["kutu"] = tuval.create_rectangle(x0, y0, e.x, e.y, outline="#4FC3F7", width=2)
        def kapat(veri=None):
            katman.destroy(); self.deiconify(); bitti(veri)
        def birak(e):
            x0, y0 = durum["bas"]; x1, y1 = e.x, e.y
            kutu = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            if kutu[2] - kutu[0] < 10 or kutu[3] - kutu[1] < 10:
                return kapat()
            kapat(dodi_ekran.png(ekran.crop(kutu)))
        tuval.bind("<ButtonPress-1>", bas); tuval.bind("<B1-Motion>", surukle); tuval.bind("<ButtonRelease-1>", birak)
        katman.bind("<Escape>", lambda e: kapat())
        katman.focus_force()

    def _ekran_cevapla(self, png_bayt, soru):
        from PIL import Image
        with Image.open(io.BytesIO(png_bayt)) as g:
            onizleme = g.copy(); onizleme.thumbnail((260, 160))
        resim = ctk.CTkImage(light_image=onizleme, size=onizleme.size)
        etiket = ctk.CTkLabel(self.chat_area, image=resim, text=f"\n{soru}" if soru else "", compound="top",
                              fg_color=USER_BUBBLE, corner_radius=10, text_color=TEXT_COLOR)
        etiket.pack(anchor="e", pady=5, padx=10, ipadx=8, ipady=8); etiket._resim = resim
        self.loading_msg = ctk.CTkLabel(self.chat_area, text="⏳ Görüntüye bakıyorum (yerel model)...",
                                        fg_color="transparent", text_color=TEXT_LIGHT)
        self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
        threading.Thread(target=self.process_response, args=(soru or "bu ne diyor?",),
                         kwargs={"akis": dodi_ekran.sor_akis(png_bayt, soru)}, daemon=True).start()

    # ==================== SES ====================
    def sesli_cevap_degistir(self):
        self.sesli_cevap = not self.sesli_cevap
        self.ses_btn.configure(text="🔊" if self.sesli_cevap else "🔇")
        if self.sesli_cevap:
            threading.Thread(target=dodi_ses.isit, daemon=True).start()   # ses modelini önceden yükle
        else:
            dodi_ses.sustur()

    def mikrofon_tikla(self):
        if self.kaydedici is None:
            dodi_ses.sustur()
            try:
                self.kaydedici = dodi_ses.Kaydedici()
                self.kaydedici.baslat()
            except Exception as e:
                self.kaydedici = None
                self.add_message(f"❌ Mikrofon açılamadı: {e}")
                return
            self.mikrofon_btn.configure(text="⏹", fg_color="#E53935", text_color="white")
            self.chat_entry.delete(0, "end")
            self.chat_entry.configure(placeholder_text="🎙 Dinliyorum... bitince tekrar bas")
            threading.Thread(target=dodi_ses._whisper_al, daemon=True).start()   # konuşurken model yüklensin
            kayit = self.kaydedici
            self.after(dodi_ses.EN_UZUN_KAYIT * 1000, lambda: self.kaydedici is kayit and self.mikrofon_tikla())
            return
        kaydedici, self.kaydedici = self.kaydedici, None
        self.mikrofon_btn.configure(text="⏳", fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, state="disabled")
        self.chat_entry.configure(placeholder_text="⏳ Yazıya çevriliyor (yerel)...")
        def calis():
            metin, hata = "", None
            try:
                yol = kaydedici.bitir()
                try:
                    if dodi_ses.gurultu_mu(yol):
                        hata = ("Mikrofondan sadece gürültü geliyor. Ayarlar > Ses > Giriş'ten doğru mikrofonu "
                                "seçip seviyesini kontrol et.")
                    else:
                        metin = dodi_ses.yaziya_cevir(yol)
                finally:
                    os.remove(yol)
            except Exception as e:
                hata = f"Ses yazıya çevrilemedi: {e}"
            def bitti():
                self.mikrofon_btn.configure(text="🎤", state="normal")
                self.chat_entry.configure(placeholder_text="e.g. dentist Friday at 2pm...")
                if hata:
                    self.add_message(f"❌ {hata}")
                elif not metin:
                    self.add_message("🎤 Bir şey duyamadım, tekrar dener misin?")
                else:
                    self.chat_entry.delete(0, "end")
                    self.chat_entry.insert(0, metin)
                    self.send_message()
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()

    def _pano_metni(self):
        try:
            return self.clipboard_get()
        except Exception:
            return ""

    def pano_kaydet(self, tur="not", soru=None):
        """Ctrl+Shift+V, 📋 butonu ya da "panodakini not al": panodaki metni not/belge olarak kaydeder."""
        pano = self._pano_metni()                              # pano sadece ana iş parçacığından okunur
        self.show_tab("Chat")
        self.add_message(soru or "📋 Panodakini not al", is_user=True)
        self.loading_msg = ctk.CTkLabel(self.chat_area, text="⏳ Kaydediyorum...", fg_color="transparent",
                                        text_color=TEXT_LIGHT)
        self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
        threading.Thread(target=self.process_response, args=(soru or "pano",),
                         kwargs={"akis": dodi_pano.isle_akis(tur, pano)}, daemon=True).start()

    def send_message(self):
        text = self.chat_entry.get().strip()
        pano_turu = dodi_pano.komut_mu(text) if text else None
        if pano_turu:
            self.chat_entry.delete(0, 'end')
            return self.pano_kaydet(pano_turu, soru=text)
        if text:
            self.add_message(text, is_user=True); self.chat_entry.delete(0, 'end')
            self.loading_msg = ctk.CTkLabel(self.chat_area, text="⏳ Dodi düşünüyor...", fg_color="transparent", text_color=TEXT_LIGHT)
            self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
            threading.Thread(target=self.process_response, args=(text,)).start()

    def process_response(self, text, akis=None):
        """Cevabı geldikçe aynı balonda gösterir (akış). Ekranı en fazla ~12 kez/sn günceller."""
        kutu = {"yukleniyor": self.loading_msg, "balon": None}
        metin, son = "", 0.0
        def durum(m):
            self.after(0, lambda: kutu["yukleniyor"].winfo_exists() and kutu["yukleniyor"].configure(text=m))
        try:
            dodi_rag.son_kaynaklar.clear()
            for parca in (akis if akis is not None else dodi_cevap_akisi(text, durum)):
                metin += parca
                if time.monotonic() - son > 0.08 and metin.strip():
                    son = time.monotonic()
                    self.after(0, self._akis_goster, kutu, metin)
        except Exception as e:
            metin += f"\nHata: {e}"
        self.after(0, self._akis_goster, kutu, metin.strip() or "…")
        kaynaklar = list(dodi_rag.son_kaynaklar)
        if kaynaklar:
            self.after(0, self._kaynak_butonlari, kaynaklar)
        if self.sesli_cevap and metin.strip():
            try:
                dodi_ses.oku(metin)
            except Exception as e:
                print(f"[Dodi] Sesli okuma: {e}")
        self.after(0, self.docs_listeyi_yenile)      # sohbetten not/web sayfası eklenmiş olabilir
        self.after(0, self.notes_yenile)

    def _kaynak_butonlari(self, kaynaklar):
        """Cevabın altına tıklanabilir kaynaklar: PDF ilgili sayfada, web sayfası tarayıcıda açılır."""
        satir = ctk.CTkFrame(self.chat_area, fg_color="transparent")
        satir.pack(anchor="w", padx=10, pady=(0, 6))
        for k in kaynaklar[:6]:
            etiket = k["dosya"] + (f" · {k['konum']}" if k["konum"] else "")
            if len(etiket) > 48: etiket = etiket[:45] + "…"
            ctk.CTkButton(satir, text=f"↗ {etiket}", height=24, corner_radius=12, font=("Arial", 11),
                          fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_width=1, border_color="#E0E0E0",
                          hover_color=TAB_BG_INACTIVE,
                          command=lambda k=k: self._kaynak_ac(k)).pack(side="left", padx=(0, 5))
        self.after(10, self.chat_area._parent_canvas.yview_moveto, 1.0)

    def _kaynak_ac(self, k):
        try:
            sonuc = dodi_kaynak_ac.ac(k["yol"], k["konum"])
            if sonuc == "not":
                self.show_tab("Notes")
        except Exception as e:
            self.add_message(f"❌ Kaynak açılamadı: {e}")

    def _akis_goster(self, kutu, metin):
        if kutu["balon"] is None:
            if kutu["yukleniyor"].winfo_exists(): kutu["yukleniyor"].destroy()
            kutu["balon"] = self.add_message(metin, is_user=False)
        else:
            kutu["balon"].configure(text=metin)
            self.after(10, self.chat_area._parent_canvas.yview_moveto, 1.0)

    def add_message(self, text, is_user=False):
        msg = ctk.CTkLabel(self.chat_area, text=text, fg_color=USER_BUBBLE if is_user else TAB_BG_INACTIVE, text_color=TEXT_COLOR, corner_radius=10, wraplength=450, justify="left")
        msg.pack(anchor="e" if is_user else "w", pady=5, padx=10, ipadx=12, ipady=8)
        self.after(10, self.chat_area._parent_canvas.yview_moveto, 1.0)
        return msg

if __name__ == "__main__":
    # Ctrl + C kombinasyonunun çalışmasına izin ver
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    
    app = DodiApp()
    app.mainloop()