"""Sohbet sekmesi: mesaj gönderme, akışlı cevap, tıklanabilir kaynaklar, pano, brifing."""
import logging
import threading
import time

import customtkinter as ctk

from dodi import brifing
from dodi import kaynak_ac
from dodi import pano
from dodi import rag
from dodi import ses
from dodi import beyin
from dodi import sohbetler
from dodi.beyin import dodi_cevap_akisi
from dodi.oturum import Oturum
from dodi.arayuz import ceviri
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (BOT_BUBBLE, ACCENT_COLOR, ACCENT_HOVER, ACCENT_YAZI, BORDER, HOVER, SECILI,
                              SOLUK_YAZI, TAB_BG_INACTIVE, TEHLIKE, TEHLIKE_SOFT, TEXT_COLOR, TEXT_LIGHT, USER_BUBBLE,
                              WHITE_CARD, YAZI_IPUCU)

KARSILAMA = "Merhaba, ben dodi 🐑 Takvimin, maillerin ya da belgelerin hakkında sorabilirsin."
PANEL_GENISLIGI = 200

log = logging.getLogger(__name__)


class SohbetMixin:
    def init_chat_ui(self):
        self.chat_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.aktif_sohbet = None                    # dodi_data/sohbetler/<kimlik>.json; ilk mesajda açılır
        self._panel_genisletti = False
        self.gecmis_acik = False
        self.gecmis_panel = ctk.CTkFrame(self.chat_frame, fg_color=WHITE_CARD, border_color=BORDER, border_width=1,
                                         corner_radius=12, width=PANEL_GENISLIGI)
        self.gecmis_panel.pack_propagate(False)
        self._gecmis_paneli_kur()
        self.sohbet_govde = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        self.sohbet_govde.pack(side="left", expand=True, fill="both")

        ust = ctk.CTkFrame(self.sohbet_govde, fg_color="transparent")
        ust.pack(fill="x", pady=(0, 4))
        self.gecmis_btn = ctk.CTkButton(ust, text=_("☰  Geçmiş"), width=90, height=28, corner_radius=14,
                                        fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_width=1,
                                        border_color=BORDER, hover_color=HOVER, command=self.gecmis_ac_kapa)
        self.gecmis_btn.pack(side="left")
        ctk.CTkButton(ust, text=_("＋  Yeni sohbet"), width=110, height=28, corner_radius=14, fg_color=WHITE_CARD,
                      text_color=TEXT_COLOR, border_width=1, border_color=BORDER, hover_color=HOVER,
                      command=self.yeni_sohbet).pack(side="right")
        self.sohbet_basligi = ctk.CTkLabel(ust, text="", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT)
        self.sohbet_basligi.pack(side="left", expand=True, padx=8)

        self.chat_area = ctk.CTkScrollableFrame(self.sohbet_govde, fg_color="transparent")
        self.chat_area.pack(expand=True, fill="both", pady=(0, 10))
        self.add_message(_(KARSILAMA), is_user=False)

        self.bottom_frame = ctk.CTkFrame(self.sohbet_govde, fg_color="transparent", height=50)
        self.bottom_frame.pack(fill="x")
        self.chat_entry = ctk.CTkEntry(self.bottom_frame, placeholder_text=_(YAZI_IPUCU), height=40, corner_radius=10, fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_width=1, border_color=BORDER)
        self.chat_entry.pack(side="left", expand=True, fill="x", padx=(0, 10))
        self.chat_entry.bind('<Return>', lambda e: self.send_message())
        self.chat_entry.bind('<KeyRelease>', self.canli_harf_duzelt)

        self.send_btn = ctk.CTkButton(self.bottom_frame, text="➤", width=40, height=40, hover_color=ACCENT_HOVER, corner_radius=10, fg_color=ACCENT_COLOR, text_color=ACCENT_YAZI, command=self.send_message)
        self.send_btn.pack(side="right")

        # Ses: 🎤 bas-konuş-bas (yerel Whisper), 🔊 cevapları sesli oku (yerel Piper)
        self.sesli_cevap = False
        self.kaydedici = None
        self.ses_btn = ctk.CTkButton(self.bottom_frame, text="🔇", width=40, height=40, corner_radius=10,
                                     fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color=HOVER,
                                     command=self.sesli_cevap_degistir)
        self.ses_btn.pack(side="right", padx=(0, 6))
        self.mikrofon_btn = ctk.CTkButton(self.bottom_frame, text="🎤", width=40, height=40, corner_radius=10,
                                          fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color=HOVER,
                                          command=self.mikrofon_tikla)
        self.mikrofon_btn.pack(side="right", padx=(0, 6))
        self.hey_btn = ctk.CTkButton(self.bottom_frame, text="👂", width=40, height=40, corner_radius=10,
                                     fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color=HOVER,
                                     command=self.hey_dodi_degistir)
        self.hey_btn.pack(side="right", padx=(0, 6))
        self.ekran_btn = ctk.CTkButton(self.bottom_frame, text="📷", width=40, height=40, corner_radius=10,
                                       fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, hover_color=HOVER,
                                       command=self.ekran_sor)
        self.ekran_btn.pack(side="right", padx=(0, 6))
        self.bind_all("<Control-Shift-V>", lambda e: self.pano_kaydet("not"))
        self.bind_all("<Control-Shift-v>", lambda e: self.pano_kaydet("not"))
        self.bind_all("<Control-Shift-S>", lambda e: self.ekran_sor())
        self.bind_all("<Control-Shift-s>", lambda e: self.ekran_sor())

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

    def _pano_metni(self):
        try:
            return self.clipboard_get()
        except Exception:
            return ""

    def pano_kaydet(self, tur="not", soru=None):
        """Ctrl+Shift+V, 📋 butonu ya da "panodakini not al": panodaki metni not/belge olarak kaydeder."""
        pano_metni = self._pano_metni()                        # pano sadece ana iş parçacığından okunur
        self.show_tab("Chat")
        gosterilen = soru or _("📋 Panodakini not al")
        self.add_message(gosterilen, is_user=True)
        self.loading_msg = ctk.CTkLabel(self.chat_area, text=_("⏳ Kaydediyorum..."), fg_color="transparent",
                                        text_color=TEXT_LIGHT)
        self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
        self.cevap_baslat(soru or "pano", gosterilen, akis=pano.isle_akis(tur, pano_metni))

    def send_message(self):
        text = self.chat_entry.get().strip()
        pano_turu = pano.komut_mu(text) if text else None
        if pano_turu:
            self.chat_entry.delete(0, 'end')
            return self.pano_kaydet(pano_turu, soru=text)
        if text:
            self.add_message(text, is_user=True); self.chat_entry.delete(0, 'end')
            self.loading_msg = ctk.CTkLabel(self.chat_area, text=_("⏳ Dodi düşünüyor..."), fg_color="transparent", text_color=TEXT_LIGHT)
            self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
            self.cevap_baslat(text, text)

    def sohbete_sor(self, text):
        """Başka bir sekmeden sohbete hazır bir istek gönderir ("📋 Genel bakış" düğmesi gibi)."""
        self.show_tab("Chat")
        self.chat_entry.delete(0, "end")
        self.chat_entry.insert(0, text)
        self.send_message()

    def cevap_baslat(self, text, gosterilen, akis=None):
        """Kullanıcının mesajını sohbet geçmişine yazar ve cevabı arka planda başlatır (ana iş parçacığından)."""
        kimlik = self._gecmise_yaz("user", gosterilen)
        sohbetler.aktif = kimlik or self.aktif_sohbet      # "ne konuşmuştuk?" araması bu sohbeti atlasın
        threading.Thread(target=self.process_response, args=(text,), kwargs={"akis": akis, "kimlik": kimlik},
                         daemon=True).start()

    def _gecmise_yaz(self, rol, metin, kimlik=None):
        """Mesajı aktif sohbete ekler (yoksa açar). Kimliği döner; kayıt kapalıysa ya da hata olursa None."""
        if not sohbetler.acik_mi():
            return None
        try:
            if rol == "user" and kimlik is None:
                if self.aktif_sohbet is None:
                    self.aktif_sohbet = sohbetler.yeni(metin)
                    self.after(0, self._gecmis_yenile)
                kimlik = self.aktif_sohbet
            if kimlik:
                sohbetler.ekle(kimlik, rol, metin)
            return kimlik
        except Exception as e:
            log.warning("Sohbet geçmişine yazılamadı: %s", e)
            return None

    def process_response(self, text, akis=None, kimlik=None):
        """Cevabı geldikçe aynı balonda gösterir (akış). Ekranı en fazla ~12 kez/sn günceller.
        kimlik: cevabın ait olduğu sohbet; bu arada başka bir sohbete geçildiyse cevap ekrana yazılmaz, kaydedilir."""
        kutu = {"yukleniyor": self.loading_msg, "balon": None, "sohbet": self.aktif_sohbet}
        metin, son = "", 0.0
        def durum(m):
            self.after(0, lambda: kutu["yukleniyor"].winfo_exists() and kutu["yukleniyor"].configure(text=m))
        try:
            rag.son_kaynaklar.clear()
            for parca in (akis if akis is not None else dodi_cevap_akisi(text, durum)):
                metin += parca
                if time.monotonic() - son > 0.08 and metin.strip():
                    son = time.monotonic()
                    self.after(0, self._akis_goster, kutu, metin)
        except Exception as e:
            metin += _("\nHata: {e}").format(e=e)
        self.after(0, self._akis_goster, kutu, metin.strip() or "…")
        if kimlik:
            self._gecmise_yaz("dodi", metin, kimlik)
            self.after(0, self._gecmis_yenile)
        kaynaklar = list(rag.son_kaynaklar)
        if kaynaklar:
            self.after(0, self._kaynak_butonlari, kaynaklar)
        sesle_soruldu, self._sesli_tek_sefer = getattr(self, "_sesli_tek_sefer", False), False
        if (self.sesli_cevap or sesle_soruldu) and metin.strip():
            try:
                ses.oku(metin)
            except Exception as e:
                log.warning(f"Sesli okuma: {e}")
        self.after(0, self.docs_listeyi_yenile)      # sohbetten not/web sayfası eklenmiş olabilir
        self.after(0, self.notes_yenile)
        if beyin.oturum.son_yol in ("takvim_onay", "takvim_geri_al"):
            self.after(0, self.update_events_list)    # belgeden takvime eklenenler takvim sekmesinde görünsün

    def _kaynak_butonlari(self, kaynaklar):
        """Cevabın altına tıklanabilir kaynaklar: PDF ilgili sayfada, web sayfası tarayıcıda açılır."""
        satir = ctk.CTkFrame(self.chat_area, fg_color="transparent")
        satir.pack(anchor="w", padx=10, pady=(0, 6))
        for k in kaynaklar[:6]:
            etiket = k["dosya"] + (f" · {k['konum']}" if k["konum"] else "")
            if len(etiket) > 48: etiket = etiket[:45] + "…"
            ctk.CTkButton(satir, text=("💬 " if k.get("sohbet") else "↗ ") + etiket, height=24, corner_radius=12, font=("Arial", 11),
                          fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_width=1, border_color=BORDER,
                          hover_color=TAB_BG_INACTIVE,
                          command=lambda k=k: self._kaynak_ac(k)).pack(side="left", padx=(0, 5))
            if k.get("klasor"):                       # dosya bulucu sonuçları: klasörde göster
                ctk.CTkButton(satir, text="📂", width=30, height=24, corner_radius=12, font=("Arial", 11),
                              fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_width=1, border_color=BORDER,
                              hover_color=TAB_BG_INACTIVE,
                              command=lambda k=k: self._klasorde_goster(k)).pack(side="left", padx=(0, 8))
        self._en_alta()

    def _klasorde_goster(self, k):
        try:
            kaynak_ac.klasorde_goster(k["yol"])
        except Exception as e:
            self.add_message(_("❌ Klasör açılamadı: {e}").format(e=e))

    def _kaynak_ac(self, k):
        if k.get("sohbet"):                           # geçmiş sohbet araması: o sohbeti aç
            try:
                sohbetler.yukle(k["sohbet"])
            except (KeyError, ValueError):
                self.add_message(_("❌ Bu sohbet artık yok."))
                return
            self.sohbet_ac(k["sohbet"])
            return
        try:
            sonuc = kaynak_ac.ac(k["yol"], k["konum"])
            if sonuc == "not":
                self.show_tab("Notes")
        except Exception as e:
            self.add_message(_("❌ Kaynak açılamadı: {e}").format(e=e))

    def _akis_goster(self, kutu, metin):
        if kutu.get("sohbet", self.aktif_sohbet) != self.aktif_sohbet:
            return                                     # kullanıcı bu arada başka bir sohbete geçti
        if kutu["balon"] is None:
            if kutu["yukleniyor"].winfo_exists(): kutu["yukleniyor"].destroy()
            kutu["balon"] = self.add_message(metin, is_user=False)
        else:
            kutu["balon"].configure(text=metin)
            self._en_alta()

    def _en_alta(self):
        """Sohbeti en alta kaydırır. Kaydırma alanı yeni yazının boyuna göre biraz sonra güncellendiği için
        bir kez hemen, bir kez de yerleşim bittikten sonra kaydırılır (uzun cevapların sonu görünsün)."""
        def kaydir():
            if self.chat_area.winfo_exists():
                self.chat_area.update_idletasks()
                self.chat_area._parent_canvas.yview_moveto(1.0)
        self.after(10, kaydir)
        self.after(150, kaydir)

    def add_message(self, text, is_user=False):
        msg = ctk.CTkLabel(self.chat_area, text=text, fg_color=USER_BUBBLE if is_user else BOT_BUBBLE, text_color=TEXT_COLOR, corner_radius=10, wraplength=450, justify="left")
        msg.pack(anchor="e" if is_user else "w", pady=5, padx=10, ipadx=12, ipady=8)
        self._en_alta()
        return msg

    def brifing_goster(self):
        if not brifing.gunun_ilki_mi():
            return
        def calis():
            try:
                metin = brifing.brifing()
                brifing.gosterildi()
            except Exception as e:
                log.warning(f"Brifing: {e}")
                return
            def goster():
                self.show_tab("Chat")
                self.add_message(metin)
                if self.sesli_cevap:
                    threading.Thread(target=ses.oku, args=(metin,), daemon=True).start()
            self.after(0, goster)
        threading.Thread(target=calis, daemon=True).start()

    # ---------------------------------------------------------------- geçmiş paneli
    def _gecmis_paneli_kur(self):
        p = self.gecmis_panel
        ctk.CTkLabel(p, text=_("💬 Sohbetler"), font=("Arial", 13, "bold"), text_color=TEXT_COLOR,
                     anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        self.gecmis_arama = ctk.CTkEntry(p, placeholder_text=_("🔍 Ara"), height=28, corner_radius=14,
                                         fg_color=TAB_BG_INACTIVE, border_width=0, text_color=TEXT_COLOR)
        self.gecmis_arama.pack(fill="x", padx=10, pady=(0, 6))
        self.gecmis_arama.bind("<KeyRelease>", lambda e: self._gecmis_yenile())
        self.gecmis_liste = ctk.CTkScrollableFrame(p, fg_color="transparent")
        self.gecmis_liste.pack(fill="both", expand=True, padx=2)
        self._gecmis_alt = ctk.CTkLabel(p, text=_("🔒 Bu bilgisayarda saklanır"), font=("Arial", 10, "italic"),
                                        text_color=TEXT_LIGHT)
        self._gecmis_alt.pack(pady=(2, 8))

    def gecmis_ac_kapa(self):
        """☰: yan paneli açar/kapatır. Pencere dar ise panel kadar genişletilir, kapanınca eski boyuna döner."""
        if self.gecmis_acik:
            self.gecmis_acik = False
            self.gecmis_panel.pack_forget()
            self.gecmis_btn.configure(fg_color=WHITE_CARD, text_color=TEXT_COLOR)
            if self._panel_genisletti:
                self._panel_genisletti = False
                self.geometry(f"{max(self.winfo_width() - round((PANEL_GENISLIGI + 10) * self.olcek), 400)}x{self.winfo_height()}")
            return
        if self.winfo_width() < 760 * self.olcek and self.state() == "normal":
            self._panel_genisletti = True
            self.geometry(f"{self.winfo_width() + round((PANEL_GENISLIGI + 10) * self.olcek)}x{self.winfo_height()}")
        self.gecmis_acik = True
        self.gecmis_panel.pack(side="left", fill="y", padx=(0, 10), before=self.sohbet_govde)
        self.gecmis_btn.configure(fg_color=ACCENT_COLOR, text_color=ACCENT_YAZI)
        self._gecmis_yenile()

    def _gecmis_yenile(self):
        if not self.gecmis_acik:
            self._baslik_yenile()
            return
        for w in self.gecmis_liste.winfo_children():
            w.destroy()
        sorgu = self.gecmis_arama.get()
        liste = sohbetler.listele(sorgu)
        if not sohbetler.acik_mi():
            metin = _("Sohbet kaydı kapalı (⚙ Ayarlar).")
        elif not liste:
            metin = _("Eşleşen sohbet yok.") if sorgu.strip() else _("Henüz kayıtlı sohbet yok.")
        else:
            metin = None
        if metin:
            ctk.CTkLabel(self.gecmis_liste, text=metin, font=("Arial", 11, "italic"), text_color=TEXT_LIGHT,
                         wraplength=160).pack(pady=12)
        grup = None
        for s in liste:
            g = ceviri.grup_adi(sohbetler.grup_adi(s["guncelleme"]))
            if g != grup:
                grup = g
                ctk.CTkLabel(self.gecmis_liste, text=g, font=("Arial", 10, "bold"), text_color=SOLUK_YAZI,
                             anchor="w").pack(fill="x", padx=8, pady=(8, 2))
            self._gecmis_satiri(s)
        self._baslik_yenile()

    def _gecmis_satiri(self, s):
        aktif = s["id"] == self.aktif_sohbet
        satir = ctk.CTkFrame(self.gecmis_liste, fg_color=SECILI if aktif else "transparent", corner_radius=8,
                             cursor="hand2")
        satir.pack(fill="x", padx=4, pady=1)
        etiket = ctk.CTkLabel(satir, text=s["baslik"], font=("Arial", 12, "bold" if aktif else "normal"),
                              text_color=TEXT_COLOR, anchor="w", justify="left", wraplength=140, cursor="hand2")
        etiket.pack(side="left", fill="x", expand=True, padx=(8, 0), pady=5)
        sil = ctk.CTkLabel(satir, text="🗑", width=22, text_color=SOLUK_YAZI, cursor="hand2")
        sil.pack(side="right", padx=(0, 4))
        def sil_tikla(e, k=s["id"]):
            if sil.cget("text") == _("sil?"):                  # ikinci tık: gerçekten sil
                return self._sohbet_sil(k)
            sil.configure(text=_("sil?"), text_color=TEHLIKE, width=34)
            self.after(3000, lambda: sil.winfo_exists() and sil.configure(text="🗑", text_color=SOLUK_YAZI, width=22))
        sil.bind("<Button-1>", sil_tikla)
        sil.bind("<Enter>", lambda e: sil.configure(fg_color=TEHLIKE_SOFT))
        sil.bind("<Leave>", lambda e: sil.configure(fg_color="transparent"))
        for w in (satir, etiket):
            w.bind("<Button-1>", lambda e, k=s["id"]: self.sohbet_ac(k))
            if not aktif:
                w.bind("<Enter>", lambda e: satir.configure(fg_color=TAB_BG_INACTIVE))
                w.bind("<Leave>", lambda e: satir.configure(fg_color="transparent"))

    def _baslik_yenile(self):
        baslik = ""
        if self.aktif_sohbet:
            try:
                baslik = sohbetler.yukle(self.aktif_sohbet)["baslik"]
            except (KeyError, ValueError):
                baslik = ""
        self.sohbet_basligi.configure(text=baslik)

    def _sohbeti_temizle(self):
        """Ekranı ve sohbetin kısa süreli hafızasını sıfırlar (Groq geçmişi, onay bekleyenler, belge sohbeti)."""
        for w in self.chat_area.winfo_children():
            w.destroy()
        beyin.sohbet_gecmisi = []
        beyin.oturum = Oturum()
        rag.gecmisi_temizle()

    def yeni_sohbet(self):
        self._sohbeti_temizle()
        self.aktif_sohbet = None
        self.add_message(_(KARSILAMA), is_user=False)
        self._gecmis_yenile()
        self.chat_entry.focus_set()

    def sohbet_ac(self, kimlik):
        """Eski bir sohbeti yükler; yazmaya devam edilirse aynı sohbete eklenir, Groq son mesajlarını bilir."""
        try:
            veri = sohbetler.yukle(kimlik)
        except (KeyError, ValueError) as e:
            log.warning("Sohbet açılamadı: %s", e)
            return self._gecmis_yenile()
        self._sohbeti_temizle()
        self.aktif_sohbet = kimlik
        for m in veri["mesajlar"]:
            self.add_message(m["metin"], is_user=m["rol"] == "user")
        beyin.sohbet_gecmisi = sohbetler.groq_gecmisi(kimlik)
        self._gecmis_yenile()

    def _sohbet_sil(self, kimlik):
        sohbetler.sil(kimlik)
        if kimlik == self.aktif_sohbet:
            self.yeni_sohbet()
        else:
            self._gecmis_yenile()
