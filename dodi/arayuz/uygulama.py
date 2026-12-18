"""Dodi'nin ana penceresi: köşedeki yüzen ikon, açılan panel, sekmeler.

Her sekmenin kodu kendi modülünde bir "mixin" sınıfıdır (sohbet.py, takvim.py, mail.py ...). DodiApp
bunları birleştirir; hepsi aynı pencere nesnesini (self) paylaşır.
"""
import os
import threading
from datetime import datetime
import locale

import customtkinter as ctk
from PIL import Image, ImageOps, ImageDraw

from dodi import rag, guvenlik, dosya_bulucu, dil
from dodi.yollar import VARLIK_DIR
from dodi.arayuz.tema import (APP_BG_COLOR, WHITE_CARD, TEXT_COLOR, TEXT_LIGHT, TAB_BG_ACTIVE, TAB_BG_INACTIVE,
                              TRANSPARENT_KEY, IS_WINDOWS, IS_MAC)
from dodi.arayuz.ayarlar import AyarlarMixin
from dodi.arayuz.belgeler import BelgelerMixin
from dodi.arayuz.ekran import EkranMixin
from dodi.arayuz.hatirlatma import HatirlatmaMixin
from dodi.arayuz.hava import HavaMixin
from dodi.arayuz.mail import MailMixin
from dodi.arayuz.notlar import NotlarMixin
from dodi.arayuz.onay import OnayMixin
from dodi.arayuz.ses import SesMixin
from dodi.arayuz.sohbet import SohbetMixin
from dodi.arayuz.takvim import TakvimMixin

try:
    locale.setlocale(locale.LC_CTYPE, "")
except locale.Error:
    pass

ctk.deactivate_automatic_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)


class DodiApp(SohbetMixin, TakvimMixin, NotlarMixin, MailMixin, BelgelerMixin, HavaMixin, OnayMixin,
              HatirlatmaMixin, EkranMixin, SesMixin, AyarlarMixin, ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Dodi AI")
        if dil.secili() in dil.DILLER:
            dil.ayarla(dil.secili())          # brifing ve ilk mesajlar ayardaki dilde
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
        self.icon_path = os.path.join(VARLIK_DIR, "lamb.jpg")
        self.dodi_mini_img = self.create_circular_image(self.icon_path, 40)

        # GENİŞLETİLMİŞ PANEL
        self.main_frame = ctk.CTkFrame(self, fg_color=WHITE_CARD, bg_color=TRANSPARENT_KEY, corner_radius=15, border_width=1, border_color="#E0E0E0")
        
        self.setup_expanded_ui()
        
        self.tabs = {
            "Chat": self.chat_frame,
            "Calendar": self.calendar_frame,
            "Notes": self.notes_frame,
            "Mail": self.mail_frame,
            "Docs": self.docs_frame,
        }
        self.tab_buttons = {}
        self.setup_tabs()
        self.show_tab("Calendar") 
        self.update_weather()

        # Belgeler: modeli önceden yükle, klasörleri izle, kapalıyken değişenleri yakala
        threading.Thread(target=rag.isit, daemon=True).start()
        dosya_bulucu.isit()                       # ev klasöründeki dosya adları arka planda listelenir
        self.izleyici = rag.Izleyici(lambda: self.after(0, lambda: self.docs_indeksle(otomatik=True)))
        self.izleyici.baslat()
        if rag.klasorleri_getir():
            self.after(4000, lambda: self.docs_indeksle(otomatik=True))

        # Hatırlatmalar: açılışta kaçırılanları, sonra her 20 sn'de zamanı geleni göster
        self._acik_hatirlatmalar = set()
        self.after(3000, self.hatirlatma_kontrol)

        # Güvenlik: ajanın silme / (mail okunduktan sonra) yazma işlemleri bu pencereyle onaylanır
        guvenlik.onay_fonksiyonu = self.onay_sor

        # Günlük brifing: bugünün ilk açılışında sohbete düşer
        self.after(5000, self.brifing_goster)

        # Web sayfaları: haftada bir yeniden indirilir (açılıştan 1 dk sonra, sonra 6 saatte bir bakılır)
        self.after(60_000, self.web_guncelleme_dongusu)

        # "Hey Dodi": 👂 açıksa mikrofon yerelde dinlenir (ayar dodi_data/ayarlar.json'da saklanır)
        self.hey_dodi_kur()

        # İlk açılış: dil, anahtarlar, Google hesabı ve modeller için kurulum penceresi
        self.ilk_acilis_kontrol()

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
        ctk.CTkLabel(title_frame, text="Kişisel asistanın", font=("Arial", 11), text_color=TEXT_LIGHT).pack(anchor="w")
        
        ctk.CTkButton(self.header_frame, text="✕", width=30, height=30, fg_color="transparent", hover_color="#F1F3F4", text_color=TEXT_COLOR, corner_radius=15, command=self.toggle_window).pack(side="right")
        ctk.CTkButton(self.header_frame, text="⚙", width=30, height=30, fg_color="transparent", hover_color="#F1F3F4",
                      text_color=TEXT_COLOR, corner_radius=15, command=self.ayarlar_ac).pack(side="right")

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
        tab_names = [("💬 Sohbet", "Chat"), ("🗓 Takvim", "Calendar"), ("📄 Notlar", "Notes"), ("✉ Mail", "Mail"), ("📚 Belgeler", "Docs")]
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
