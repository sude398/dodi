"""Dodi'nin ana penceresi (normal uygulama penceresi) ve sekmeler.

Her sekmenin kodu kendi modülünde bir "mixin" sınıfıdır (sohbet.py, takvim.py, mail.py ...). DodiApp
bunları birleştirir; hepsi aynı pencere nesnesini (self) paylaşır.
"""
import logging
import os
import threading
from datetime import datetime
import locale

import customtkinter as ctk
from PIL import Image, ImageOps, ImageDraw

from dodi import rag, guvenlik, dosya_bulucu, dil, anlam
from dodi.yollar import VARLIK_DIR
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_COLOR, ACCENT_YAZI, APP_BG_COLOR, BORDER, HOVER, SAYFA_BG,
                              TEXT_COLOR, TEXT_LIGHT, WHITE_CARD, temayi_uygula)
from dodi.arayuz.ayarlar import AyarlarMixin
from dodi.arayuz.belgeler import BelgelerMixin
from dodi.arayuz.ekran import EkranMixin
from dodi.arayuz.gorevler import GorevlerMixin
from dodi.arayuz.hatirlatma import HatirlatmaMixin
from dodi.arayuz.hafiza import HafizaMixin
from dodi.arayuz.hava import HavaMixin
from dodi.arayuz.mail import MailMixin
from dodi.arayuz.notlar import NotlarMixin
from dodi.arayuz.onay import OnayMixin
from dodi.arayuz.ses import SesMixin
from dodi.arayuz.sohbet import SohbetMixin
from dodi.arayuz.takvim import TakvimMixin
from dodi.arayuz.yakinlastirma import YakinlastirmaMixin

try:
    locale.setlocale(locale.LC_CTYPE, "")
except locale.Error:
    pass

temayi_uygula()
ctk.deactivate_automatic_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)


log = logging.getLogger(__name__)


def _modelleri_isit():
    """Modeller belleğe yüklenir, niyet örneklerinin vektörleri hazırlanır: ilk mesaj beklemesin."""
    rag.isit()
    try:
        anlam.hazirla()
    except Exception:
        log.warning("Niyet vektörleri hazırlanamadı; kurallar kullanılacak", exc_info=True)


class DodiApp(SohbetMixin, GorevlerMixin, TakvimMixin, NotlarMixin, MailMixin, BelgelerMixin, HavaMixin, OnayMixin,
              HatirlatmaMixin, EkranMixin, SesMixin, HafizaMixin, AyarlarMixin,
              YakinlastirmaMixin, ctk.CTk):
    def __init__(self):
        super().__init__(className="Dodi")   # WM_CLASS: dock ikonu .desktop ile eşleşsin (StartupWMClass=Dodi)
        self.title("Dodi AI")
        if dil.secili() in dil.DILLER:
            dil.ayarla(dil.secili())          # brifing ve ilk mesajlar ayardaki dilde
        # Normal uygulama penceresi: sistemin başlık çubuğu var.
        # ✕ Dodi'yi tamamen kapatır, – küçültür (arka planda çalışmaya devam eder).
        self.configure(fg_color=SAYFA_BG)
        self.protocol("WM_DELETE_WINDOW", self.kapat)

        # BOYUTLAR
        self.window_width = 630
        self.window_height = 620
        self.minsize(400, 500)
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(0, (screen_w - self.window_width) // 2)
        y = max(0, (screen_h - self.window_height) // 2)
        self.geometry(f"{self.window_width}x{self.window_height}+{x}+{y}")

        # TAKVİM DEĞİŞKENLERİ
        self.now = datetime.now()
        self.cal_year = self.now.year
        self.cal_month = self.now.month
        self.selected_date = self.now.date()

        # GÖRSEL YÜKLEME
        self.icon_path = os.path.join(VARLIK_DIR, "dodi.png")
        self.dodi_mini_img = self.create_circular_image(self.icon_path, 44)
        self._pencere_ikonu_kur()

        # GENİŞLETİLMİŞ PANEL
        self.main_frame = ctk.CTkFrame(self, fg_color=SAYFA_BG, corner_radius=0)
        self.setup_expanded_ui()
        self.main_frame.pack(expand=True, fill="both")
        
        self.tabs = {
            "Chat": self.chat_frame,
            "Calendar": self.calendar_frame,
            "Notes": self.notes_frame,
            "Mail": self.mail_frame,
            "Docs": self.docs_frame,
            "Tasks": self.tasks_frame,
        }
        self.tab_buttons = {}
        self.setup_tabs()
        self.show_tab("Chat")
        self.yakinlastirma_kur()              # kıstırma, Ctrl + kaydırma, Ctrl +/−/0; son ölçek geri gelir
        self.update_weather()
        self.after(500, self._load_mails)

        # Belgeler: modeli önceden yükle, klasörleri izle, kapalıyken değişenleri yakala
        threading.Thread(target=_modelleri_isit, daemon=True).start()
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

    @property
    def is_expanded(self):
        """Pencere görünür mü (küçültülmemiş)?"""
        return self.state() == "normal"

    def toggle_window(self):
        """Küçültülmüşse pencereyi geri getirir ve öne alır ("Hey Dodi" ve testler kullanır)."""
        self.deiconify()
        self.lift()
        self.focus_force()

    def kapat(self):
        """✕: arka plan işlerini durdurup Dodi'yi tamamen kapatır."""
        for durdur in (self.yakinlastirma_kapat, lambda: self.izleyici.durdur(),
                       lambda: self.dinleyici and self.dinleyici.durdur()):
            try:
                durdur()
            except Exception:
                pass
        self.destroy()

    def yeniden_baslat(self):
        """Dodi'yi aynı Python ile baştan açar (arayüz dili değişince)."""
        import sys
        from dodi.yollar import KOK
        self.kapat()
        os.chdir(KOK)
        os.execv(sys.executable, [sys.executable, "-m", "dodi"])

    def _pencere_ikonu_kur(self):
        try:
            img = Image.open(self.icon_path).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            from PIL import ImageTk
            self._ikon_foto = ImageTk.PhotoImage(img)
            self.iconphoto(True, self._ikon_foto)
        except Exception:
            pass

    def profil_buyut(self):
        """Profil resmine tıklanınca büyük hâlini ayrı bir pencerede gösterir; tıklayınca ya da Esc ile kapanır."""
        if getattr(self, "_profil_penceresi", None) and self._profil_penceresi.winfo_exists():
            self._profil_penceresi.lift()
            return
        try:
            resim = Image.open(self.icon_path).convert("RGBA")
        except OSError:
            return
        boy = max(200, min(420, self.winfo_height() - 140, self.winfo_width() - 60))
        pencere = ctk.CTkToplevel(self, fg_color=SAYFA_BG)
        self._profil_penceresi = pencere
        pencere.title("Dodi")
        pencere.resizable(False, False)
        pencere.transient(self)
        kenar = boy + round(40 * self.olcek)              # resim + çevresindeki boşluk (piksel)
        x = self.winfo_rootx() + (self.winfo_width() - kenar) // 2
        y = self.winfo_rooty() + max(0, (self.winfo_height() - kenar) // 2)
        pencere.geometry(f"{kenar}x{kenar}+{max(0, x)}+{max(0, y)}")
        # CTk resmi ayrıca ölçekle çarpar: piksel boyu pencereye uysun diye önce bölünür
        mantiksal = round(boy / self.olcek)
        self._profil_buyuk = ctk.CTkImage(light_image=resim, dark_image=resim, size=(mantiksal, mantiksal))
        etiket = ctk.CTkLabel(pencere, image=self._profil_buyuk, text="", cursor="hand2")
        etiket.pack(expand=True, padx=20, pady=20)
        kapat = lambda e=None: pencere.destroy()  # noqa: E731
        etiket.bind("<Button-1>", kapat)
        pencere.bind("<Escape>", kapat)
        pencere.after(100, lambda: pencere.winfo_exists() and (pencere.lift(), pencere.focus_force()))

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
        self.header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent", height=60)
        self.header_frame.pack(fill="x", padx=15, pady=(15, 5))
        
        self.dodi_portrait = ctk.CTkLabel(self.header_frame, image=self.dodi_mini_img, text="", cursor="hand2")
        self.dodi_portrait.pack(side="left")
        self.dodi_portrait.bind("<Button-1>", lambda e: self.profil_buyut())
        
        title_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        title_frame.pack(side="left", padx=10)
        
        ctk.CTkLabel(title_frame, text="dodi", font=("Arial", 16, "bold"), text_color=TEXT_COLOR).pack(anchor="w")
        ctk.CTkLabel(title_frame, text=_("Kişisel asistanın"), font=("Arial", 11), text_color=TEXT_LIGHT).pack(anchor="w")
        
        ctk.CTkButton(self.header_frame, text="⚙", width=30, height=30, fg_color="transparent", hover_color=HOVER,
                      text_color=TEXT_COLOR, corner_radius=15, command=self.ayarlar_ac).pack(side="right")

        # cursor="hand2" fare üzerine gelince el işareti çıkmasını sağlar
        self.weather_frame = ctk.CTkFrame(self.header_frame, fg_color=WHITE_CARD, border_color=BORDER, border_width=1,
                                          corner_radius=12, height=32, cursor="hand2")
        self.weather_frame.pack(side="right", padx=(0, 10))
        
        self.top_weather_label = ctk.CTkLabel(self.weather_frame, text=_("⛅ Yükleniyor..."), font=("Arial", 11, "bold"), text_color=TEXT_COLOR, cursor="hand2")
        self.top_weather_label.pack(padx=12, pady=4)
        
        # Hem yazıya hem de arka planındaki çerçeveye tıklama özelliğini bağlıyoruz (bind)
        self.top_weather_label.bind("<Button-1>", self.open_weather_website)
        self.weather_frame.bind("<Button-1>", self.open_weather_website)
        # --- NAVİGASYON ---
        self.nav_frame = ctk.CTkFrame(self.main_frame, fg_color=WHITE_CARD, border_color=BORDER, border_width=1,
                                      corner_radius=16, height=40)
        self.nav_frame.pack(fill="x", padx=15, pady=(5, 15))
        
        # --- İÇERİK PANELİ ---
        self.content_container = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.content_container.pack(expand=True, fill="both", padx=15, pady=(0, 15))
        
        self.init_chat_ui()
        self.init_calendar_ui()
        self.init_notes_ui()
        self.init_mail_ui()
        self.init_docs_ui()
        self.init_tasks_ui()

    def setup_tabs(self):
        tab_names = [(_("💬 Sohbet"), "Chat"), (_("🗓 Takvim"), "Calendar"), (_("📄 Notlar"), "Notes"), (_("✉ Mail"), "Mail"), (_("📚 Belgeler"), "Docs"),
                     (_("🧩 Görevler"), "Tasks")]
        for display_name, internal_name in tab_names:
            btn = ctk.CTkButton(
                self.nav_frame, text=display_name, fg_color="transparent", text_color=TEXT_COLOR,
                hover_color=HOVER, corner_radius=15, height=30, width=60, command=lambda name=internal_name: self.show_tab(name)
            )
            btn.pack(side="left", expand=True, fill="x", padx=3, pady=4)
            self.tab_buttons[internal_name] = btn

    def show_tab(self, tab_name):
        for name, btn in self.tab_buttons.items():
            secili = name == tab_name
            btn.configure(fg_color=ACCENT_COLOR if secili else "transparent",
                          hover_color=ACCENT_COLOR if secili else HOVER,
                          text_color=ACCENT_YAZI if secili else TEXT_COLOR,
                          font=("Arial", 12, "bold" if secili else "normal"))
        for name, frame in self.tabs.items():
            if name == tab_name: frame.pack(expand=True, fill="both")
            else: frame.pack_forget()
        if tab_name == "Tasks":
            self.gorevleri_yenile()
