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
from dodi.beyin import dodi_cevap_akisi
from dodi.arayuz.tema import (BOT_BUBBLE, ACCENT_COLOR, ACCENT_HOVER, ACCENT_YAZI, BORDER, HOVER, TAB_BG_INACTIVE,
                              TEXT_COLOR, TEXT_LIGHT, USER_BUBBLE, WHITE_CARD,
                              YAZI_IPUCU)

log = logging.getLogger(__name__)


class SohbetMixin:
    def init_chat_ui(self):
        self.chat_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.chat_area = ctk.CTkScrollableFrame(self.chat_frame, fg_color="transparent")
        self.chat_area.pack(expand=True, fill="both", pady=(0, 10))
        self.add_message("Merhaba, ben dodi 🐑 Takvimin, maillerin ya da belgelerin hakkında sorabilirsin.", is_user=False)

        self.bottom_frame = ctk.CTkFrame(self.chat_frame, fg_color="transparent", height=50)
        self.bottom_frame.pack(fill="x")
        self.chat_entry = ctk.CTkEntry(self.bottom_frame, placeholder_text=YAZI_IPUCU, height=40, corner_radius=10, fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_width=1, border_color=BORDER)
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
        self.add_message(soru or "📋 Panodakini not al", is_user=True)
        self.loading_msg = ctk.CTkLabel(self.chat_area, text="⏳ Kaydediyorum...", fg_color="transparent",
                                        text_color=TEXT_LIGHT)
        self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
        threading.Thread(target=self.process_response, args=(soru or "pano",),
                         kwargs={"akis": pano.isle_akis(tur, pano_metni)}, daemon=True).start()

    def send_message(self):
        text = self.chat_entry.get().strip()
        pano_turu = pano.komut_mu(text) if text else None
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
            rag.son_kaynaklar.clear()
            for parca in (akis if akis is not None else dodi_cevap_akisi(text, durum)):
                metin += parca
                if time.monotonic() - son > 0.08 and metin.strip():
                    son = time.monotonic()
                    self.after(0, self._akis_goster, kutu, metin)
        except Exception as e:
            metin += f"\nHata: {e}"
        self.after(0, self._akis_goster, kutu, metin.strip() or "…")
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
            ctk.CTkButton(satir, text=f"↗ {etiket}", height=24, corner_radius=12, font=("Arial", 11),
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
            self.add_message(f"❌ Klasör açılamadı: {e}")

    def _kaynak_ac(self, k):
        try:
            sonuc = kaynak_ac.ac(k["yol"], k["konum"])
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
