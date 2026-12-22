"""Mail sekmesi: liste, kartlar, yıldız/okundu/çöp, eki belgelere ekleme, yeni mail."""
import logging
import threading

import customtkinter as ctk

from dodi import mail_ekleri
from dodi.araclar.gmail import get_emails_by_filter, mark_as_read, send_email, toggle_mail_star, trash_email
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_COLOR, BASARI, BORDER, HOVER, KART_HOVER, MAIL_KATEGORI, SECILI,
                              SECILI_HOVER, SOLUK_YAZI, TAB_BG_INACTIVE, TEHLIKE, TEXT_COLOR, TEXT_LIGHT,
                              UI_FONT, WHITE_CARD, YILDIZ)

log = logging.getLogger(__name__)


MAIL_SEKMELERI = ("Tümü", "Okunmamış", "Yıldızlı")     # kodda Türkçe anahtarlar; ekranda arayüz dilinde


class MailMixin:
    def _render_mails(self, raw: str):
        for w in self.mail_scroll.winfo_children():
            w.destroy()

        # Gerçek mail blokları her zaman bu ayıraçla başlar. Ayıraç yoksa elimizde
        # "... bulunmuyor" ya da "... hata oluştu: ..." gibi bir durum/hata mesajı
        # vardır - mail içeriğinde "hata" kelimesi geçmesiyle (ör. "sistemde bir
        # hata oluştu" gibi bir e-posta metni) karışmasın diye önce buna bakıyoruz.
        if "===DODI_MAIL_AYIRICI===" not in raw:
            mesaj = _("📭 Mail bulunamadı.") if "bulunmuyor" in raw else f"⚠️ {raw.strip()}"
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
            gonderen = _("Bilinmiyor")
            mail_adres = ""
            konu = _("Konu Yok")
            icerik = _("İçerik bulunamadı")
            okunmamis_durum = False
            yildizli_durum = False
            ek_durum = False

            for ln in lines:
                temiz = ln.strip()
                # ID satırını burada doğru yakalıyoruz
                if temiz.startswith("ID:"):
                    mail_id = temiz.replace("ID:", "").strip()
                    log.debug(f"Yakalanan ID: {mail_id}")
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
                secili_sekme = self._mail_sekmesi() if hasattr(self, 'mail_tabs') else "Okunmamış"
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
                log.warning(f"ID bulunamadı! Blok: {block[:50]}...")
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
            fg_color=SECILI,   # Açık pembe
            corner_radius=3
        )
        bar.pack(side="left", fill="y")

        card = ctk.CTkFrame(
            outer,
            fg_color=WHITE_CARD,
            corner_radius=20,
            border_width=1,
            border_color=BORDER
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
            fg_color=TAB_BG_INACTIVE,
            text_color=ACCENT_COLOR,
            font=("Arial", 16, "bold")
        )
        avatar.pack(side="left")

        name_frame = ctk.CTkFrame(header, fg_color="transparent")
        name_frame.pack(side="left", padx=12, fill="x", expand=True)

        sender_lbl = ctk.CTkLabel(
            name_frame,
            text=gonderen,
            font=(UI_FONT, 15, "bold" if okunmamis else "normal"),
            text_color=TEXT_COLOR,
            anchor="w"
        )
        sender_lbl.pack(fill="x")

        ctk.CTkLabel(
            name_frame,
            text=mail_adres,
            font=(UI_FONT, 11),
            text_color=TEXT_LIGHT,
            anchor="w"
        ).pack(fill="x")

        saat_lbl = ctk.CTkLabel(
            header,
            text=tarih, # Artık sistem saatini değil, mailin gerçek saatini kullanıyor
            text_color=SOLUK_YAZI,
            font=(UI_FONT, 11)
        )
        saat_lbl.pack(side="right", padx=(10, 0)) # padx ile yanındaki ok'tan uzaklaştırdık

        

        def toggle_star(event=None, mid=mail_id):
            nonlocal yildizli
            log.debug(f"Yıldız butonuna tıklandı! ID = {mid}")
            if mid is None: return
            
            yeni_durum = not yildizli
            
            try:
                # API'yi çağır ve DÖNEN CEVABI YAZDIR
                log.debug(f"API çağrılıyor... İstek: star={yeni_durum}")
                sonuc = toggle_mail_star.invoke({"mail_id": mid, "star": yeni_durum})
                
                log.debug(f"API'den gelen cevap: {sonuc}")
                
                # Belki API "Başarılı" yerine "Success" veya "True" döndürüyordur
                # O yüzden kontrolü biraz genişletelim:
                if "Başarılı" in str(sonuc) or "success" in str(sonuc).lower() or sonuc is True:
                    yildizli = yeni_durum
                    star.configure(
                        text="★" if yildizli else "☆",
                        text_color=YILDIZ if yildizli else SOLUK_YAZI
                    )
                else:
                    log.debug("API işlemi kabul etmedi. Arayüz güncellenmedi.")
            except Exception as e:
                log.warning(f"Yıldızlama sırasında sistem hatası: {e}")


        star = ctk.CTkLabel(
            header,
            text="★" if yildizli else "☆",
            font=(UI_FONT, 16),
            text_color=YILDIZ if yildizli else SOLUK_YAZI,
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
                log.warning(f"Silme hatası: {e}")
        # Sil Butonunun Tasarımı (Saat veya yıldızın yanına yerleştirebiliriz)
        sil_btn = ctk.CTkButton(
            header, # Daha önce saat etiketini eklediğimiz üst çerçeve
            text="🗑️", 
            width=28, 
            height=28,
            fg_color="transparent",
            hover_color=HOVER, # Üzerine gelince hafif kırmızı
            text_color=TEXT_COLOR,  # Kırmızı çöp kutusu ikonu
            font=("Arial", 14),
            command=maili_sil
        )
        # Butonu sağ tarafa, yıldızın yanına hizalıyoruz
        sil_btn.pack(side="right", padx=(3, 3))

        # Eki olan maili (metni + ekleri) yerel belge hafızasına ekle
        if ek_var and mail_id:
            ek_btn = ctk.CTkButton(header, text="📎", width=28, height=28, fg_color="transparent",
                                   hover_color=HOVER, text_color=TEXT_COLOR, font=("Arial", 14))
            def belgelere_ekle(mid=mail_id, b=ek_btn):
                b.configure(state="disabled", text="⏳")
                def calis():
                    try:
                        s = mail_ekleri.maili_belgelere_ekle(mid)
                        ekler = [d for d in s["dosyalar"] if d != "mail.md"]
                        mesaj = _("📎 Belgelere eklendi: {konu}").format(konu=s['konu']) + (f" ({', '.join(ekler)})" if ekler else "")
                        self.after(0, lambda: b.configure(text="✅"))
                    except Exception as e:
                        mesaj = _("❌ Mail belgelere eklenemedi: {e}").format(e=e)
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
            text_color=TEXT_COLOR,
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
            text_color=TEXT_LIGHT,
            justify="left",
            anchor="w",
            wraplength=max(300, self.window_width-180)
        )
        if not okunmamis:
            preview_lbl.pack(fill="x")

        # ----------------- SEPARATOR -----------------
        ctk.CTkFrame(container, height=1, fg_color=BORDER).pack(fill="x", pady=12)

        # ----------------- BADGE -----------------
        badge_bg, badge_text = MAIL_KATEGORI.get(kategori, MAIL_KATEGORI["Diğer"])
        badge = ctk.CTkLabel(
            container,
            text=_(kategori),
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
            text_color=TEXT_LIGHT
        )
        opened = False
        arrow = ctk.CTkLabel(header, text="▾", font=("Arial", 15), text_color=SOLUK_YAZI, cursor="hand2")
        arrow.pack(side="right", padx=(12,0))
        
        def toggle(event=None):
            nonlocal opened, okunmamis
            
            # Eğer mail açılıyorsa ve okunmamışsa, artık okundu yap
            if okunmamis:
                okunmamis = False
                
                # ÇÖZÜM: ctk.CTkFont kullanarak "weight" parametresini açıkça "normal" yapıyoruz
                sender_lbl.configure(font=ctk.CTkFont(family=UI_FONT, size=15, weight="normal"))
                subject_lbl.configure(font=ctk.CTkFont(family=UI_FONT, size=16, weight="normal"))
                bar.configure(fg_color=HOVER)
                
                # Arka planda API'ye "okundu" bilgisini gönder
                try:
                    if mail_id:
                        # Eğer API'nizde maili okundu işaretleyen bir fonksiyonunuz varsa
                        sonuc = mark_as_read.invoke({"mail_id": mail_id})
                        log.debug(f"Okundu işlemi sonucu: {sonuc}")
                        pass 
                except Exception as e:
                    log.warning(f"Okundu işaretleme hatası: {e}")
                    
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
            card.configure(fg_color=KART_HOVER)

        def leave(event):
            card.configure(fg_color=WHITE_CARD)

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
            self.mail_scroll, text=_("⏳ Mailler yükleniyor..."),
            font=("Arial", 11, "italic"), text_color=TEXT_LIGHT, anchor="w"
        )
        loading.pack(fill="x", pady=10)

        app = self

        def fetch():
            try:
                # "Tümü" sekmesinde daha çok mail görmek isteyebilirsiniz, limiti biraz artırdık
                MAIL_LIMIT = 25 
                
                # Sekme butonunun değerini alıyoruz ("Tümü", "Okunmamış", "Yıldızlı")
                if hasattr(app, 'mail_tabs'):
                    secili_sekme = app._mail_sekmesi()
                else:
                    secili_sekme = "Tümü" # Varsayılan artık Tümü oldu
                
                # Arama kutusundaki yazıyı alıyoruz
                arama_metni = ""
                # Değişkenimizin gerçek adını ('mail_search') kullanıyoruz:
                if hasattr(app, 'mail_search'): 
                    arama_metni = app.mail_search.get()
                
                log.debug("Mailler: sekme=%r arama=%r", secili_sekme, arama_metni)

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
                app.after(0, lambda: loading.configure(text=_("Hata: {e}").format(e=hata_mesaji), text_color=TEHLIKE))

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
            text=_("📥 Gelen Kutusu"),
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
            fg_color=TAB_BG_INACTIVE,
            text_color=ACCENT_COLOR,
            font=("Arial",11,"bold")
        )

        self.mail_counter.pack(side="left", padx=10)

        refresh = ctk.CTkButton(
            top,
            text="↻",
            width=34,
            height=34,
            corner_radius=17,
            fg_color=TAB_BG_INACTIVE,
            hover_color=HOVER,
            text_color=TEXT_COLOR,
            command=self._load_mails
        )

        refresh.pack(side="right")

        ####################################################
        # SEARCH
        ####################################################

        search_frame = ctk.CTkFrame(
            self.mail_frame,
            fg_color=WHITE_CARD,
            corner_radius=16,
            height=44,
        
        )

        search_frame.pack(fill="x", pady=(0,12))

        self.mail_search = ctk.CTkEntry(
            search_frame,
            placeholder_text=_("🔍  Maillerde ara..."),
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
            values=[_(k) for k in MAIL_SEKMELERI],

            fg_color=TAB_BG_INACTIVE,            # arkaplan
            selected_color=SECILI,      # seçili
            selected_hover_color=SECILI_HOVER,
            unselected_color=TAB_BG_INACTIVE,
            unselected_hover_color=HOVER,

            text_color=TEXT_COLOR,
            text_color_disabled=SOLUK_YAZI,

            command=self._tab_degisti
        )
        self.mail_tabs.set(_("Tümü"))
        self.mail_tabs.pack(fill="x", pady=(0,12))

        ####################################################
        # LIST
        ####################################################

        self.mail_scroll = ctk.CTkScrollableFrame(
            self.mail_frame,
            fg_color="transparent",
            corner_radius=18
        )

        self.mail_scroll.pack(
            expand=True,
            fill="both"
        )

        self._load_mails()

    def _mail_sekmesi(self):
        """Seçili sekmenin Türkçe anahtarı ("Tümü", "Okunmamış", "Yıldızlı"), arayüz dili ne olursa olsun."""
        gorunen = self.mail_tabs.get()
        return next((k for k in MAIL_SEKMELERI if _(k) == gorunen), gorunen)

    def _tab_degisti(self, secilen_sekme):
        # Sekme değişince eski mailleri temizleyip yenilerini yükle
        self._load_mails()

    def get_mail_category(self, konu):
        konu = konu.lower()
        if any(x in konu for x in [
            "discount","offer","sale","kampanya","indirim",
            "coupon","promo","deal"
        ]):
            return "Promosyon", MAIL_KATEGORI["Promosyon"][1]

        elif any(x in konu for x in [
            "invoice","payment","bank","ödeme",
            "fatura","account","hesap"
        ]):
            return "Finans", MAIL_KATEGORI["Finans"][1]

        elif any(x in konu for x in [
            "github","security","update","verification",
            "code","release"
        ]):
            return "Güncelleme", MAIL_KATEGORI["Güncelleme"][1]

        elif any(x in konu for x in [
            "course","academy","lesson",
            "masterclass","udemy","robotics"
        ]):
            return "Eğitim", MAIL_KATEGORI["Eğitim"][1]

        return "Diğer", SECILI_HOVER

    def show_mail_details(self, display_name, mail_addr, konu):
        detay_penceresi = ctk.CTkToplevel(self)
        detay_penceresi.title(_("Mail Detayı"))
        detay_penceresi.geometry(self.pencere_boyu(400, 300))
        detay_penceresi.attributes("-topmost", True)
        ctk.CTkLabel(detay_penceresi, text=_("Kimden:\n{kimden}").format(kimden=f"{display_name} <{mail_addr}>"), font=("Arial", 14, "bold"), justify="left").pack(pady=15, padx=20, anchor="w")
        ctk.CTkLabel(detay_penceresi, text=_("Konu:\n{konu}").format(konu=konu), font=("Arial", 14), justify="left", wraplength=350).pack(pady=10, padx=20, anchor="w")

    def open_new_mail_window(self):
        yeni_mail_win = ctk.CTkToplevel(self)
        yeni_mail_win.title(_("Yeni Mail Gönder"))
        yeni_mail_win.geometry(self.pencere_boyu(450, 400))
        yeni_mail_win.attributes("-topmost", True)

        ctk.CTkLabel(yeni_mail_win, text=_("Kime (E-posta):"), font=("Arial", 13, "bold")).pack(pady=(15,0), padx=20, anchor="w")
        entry_kime = ctk.CTkEntry(yeni_mail_win, width=400, font=("Arial", 13))
        entry_kime.pack(pady=5, padx=20)

        ctk.CTkLabel(yeni_mail_win, text=_("Konu:"), font=("Arial", 13, "bold")).pack(pady=(10,0), padx=20, anchor="w")
        entry_konu = ctk.CTkEntry(yeni_mail_win, width=400, font=("Arial", 13))
        entry_konu.pack(pady=5, padx=20)

        ctk.CTkLabel(yeni_mail_win, text=_("İçerik:"), font=("Arial", 13, "bold")).pack(pady=(10,0), padx=20, anchor="w")
        txt_icerik = ctk.CTkTextbox(yeni_mail_win, width=400, height=120, font=("Arial", 13))
        txt_icerik.pack(pady=5, padx=20)

        def gonder():
            kime = entry_kime.get()
            konu = entry_konu.get()
            icerik = txt_icerik.get("1.0", "end-1c")
            btn_gonder.configure(text=_("Gönderiliyor..."), state="disabled")

            def arka_plan_gonderimi():
                try:
                    sonuc = send_email.invoke({"kime": kime, "konu": konu, "icerik": icerik})
                    self.after(0, lambda: btn_gonder.configure(text=_("Başarılı!"), text_color=BASARI))
                    self.after(1500, yeni_mail_win.destroy) 
                except Exception as e:
                    err_msg = str(e)
                    self.after(0, lambda: btn_gonder.configure(text=_("Hata: {e}").format(e=err_msg), text_color=TEHLIKE, state="normal"))
            threading.Thread(target=arka_plan_gonderimi, daemon=True).start()

        btn_gonder = ctk.CTkButton(yeni_mail_win, text=_("Gönder"), font=("Arial", 14, "bold"), command=gonder)
        btn_gonder.pack(pady=15)
