"""Notlar sekmesi: retro bir "not defteri penceresi"nde not yazma, altında kayıtlı notlar ve yaklaşan hatırlatmalar.

Notlar kalıcıdır ve yerel RAG'de aranabilir ("dolap şifrem neydi?"). Pencerenin menüsü gerçek: Dosya (kaydet,
panodan, temizle), Düzenle (geri al, kes, kopyala...), Görünüm (yazı ve alan boyutu).
"""
import logging
import os
import threading
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageDraw

from dodi import hatirlatma, kaynak_ac, rag
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (NOT_AYRAC, NOT_BASLIK, NOT_BASLIK_HOVER, NOT_BASLIK_YAZI, NOT_CERCEVE, NOT_HOVER,
                              NOT_MENU, NOT_MENU_HOVER,
                              NOT_MENU_YAZI, NOT_MOR_YAZI, NOT_PENCERE,
                              NOT_RENKLERI, TEXT_COLOR, TEXT_LIGHT, WHITE_CARD, YAZI_MONO)

log = logging.getLogger(__name__)

YAZI_BOYLARI = (11, 12, 13, 15, 17)
ALAN_BOYLARI = (110, 170, 280)


def _piksel_bilgisayar(boy=22):
    """Başlık çubuğundaki küçük pikselli bilgisayar ikonu (11x10 piksel, büyütülmüş)."""
    k = Image.new("RGBA", (11, 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(k)
    d.rectangle([0, 0, 10, 7], fill=NOT_BASLIK_YAZI)      # ekran çerçevesi (bordo çubukta beyaz)
    d.rectangle([1, 1, 9, 6], fill=NOT_AYRAC)              # ekran
    d.rectangle([2, 2, 4, 3], fill=NOT_BASLIK_YAZI)        # parıltı
    d.rectangle([4, 8, 6, 8], fill=NOT_BASLIK_YAZI)       # ayak
    d.rectangle([2, 9, 8, 9], fill=NOT_BASLIK_YAZI)
    buyuk = k.resize((boy, boy * 10 // 11), Image.NEAREST)
    return ctk.CTkImage(light_image=buyuk, dark_image=buyuk, size=buyuk.size)


def _menu(parent, ogeler):
    """Beyaz, düz bir açılır menü; ogeler: [(etiket, komut, kısayol) | None (ayraç)]."""
    m = tk.Menu(parent, tearoff=0, bg=WHITE_CARD, fg=NOT_MOR_YAZI, activebackground=NOT_MENU,
                activeforeground=WHITE_CARD, relief="flat", bd=1, font=(YAZI_MONO, 11))
    for oge in ogeler:
        if oge is None:
            m.add_separator()
        else:
            etiket, komut, kisayol = oge
            m.add_command(label=etiket, command=komut, accelerator=kisayol or "")
    return m


class NotlarMixin:
    def init_notes_ui(self):
        self.notes_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self._not_yazi_boyu, self._not_alan_boyu = 2, 1
        self._not_defteri_kur(self.notes_frame)
        self.notes_scroll = ctk.CTkScrollableFrame(self.notes_frame, fg_color="transparent")
        self.notes_scroll.pack(expand=True, fill="both", pady=(10, 0))
        ctk.CTkLabel(self.notes_frame, text=_("🔒 Notlar sadece bu bilgisayarda saklanır. Sohbette \"not al: ...\" de, "
                     "sonra \"notlarımda ... var mı?\" diye sor."), font=("Arial", 10, "italic"), text_color=TEXT_LIGHT,
                     anchor="w", wraplength=480, justify="left").pack(fill="x", pady=(5, 0))
        self.notes_yenile()

    # ---------------------------------------------------------------- not defteri penceresi
    def _not_defteri_kur(self, ust):
        pencere = ctk.CTkFrame(ust, fg_color=NOT_PENCERE, border_color=NOT_CERCEVE, border_width=3, corner_radius=4)
        pencere.pack(fill="x")
        self._not_penceresi = pencere

        # başlık çubuğu: ikon, dosya adı, – □ ✕
        baslik = ctk.CTkFrame(pencere, fg_color=NOT_BASLIK, corner_radius=0, height=34)
        baslik.pack(fill="x", padx=5, pady=(5, 0))
        ctk.CTkLabel(baslik, text="", image=_piksel_bilgisayar()).pack(side="left", padx=(8, 6), pady=4)
        self._not_baslik = ctk.CTkLabel(baslik, text=_("yeni_not.txt"), font=(YAZI_MONO, 15, "bold"),
                                        text_color=NOT_BASLIK_YAZI)
        self._not_baslik.pack(side="left")
        for simge, komut in (("✕", self._not_temizle), ("□", self._not_alan_degistir), ("–", self._not_kucult)):
            b = ctk.CTkButton(baslik, text=simge, width=26, height=24, corner_radius=2, fg_color="transparent",
                              hover_color=NOT_BASLIK_HOVER, text_color=NOT_BASLIK_YAZI,
                              font=(YAZI_MONO, 15, "bold"), command=komut)
            b.pack(side="right", padx=(0, 4))
        ctk.CTkFrame(pencere, fg_color=NOT_AYRAC, corner_radius=0, height=3).pack(fill="x", padx=5)

        # menü çubuğu
        menu_cubugu = ctk.CTkFrame(pencere, fg_color=NOT_MENU, corner_radius=0, height=30)
        menu_cubugu.pack(fill="x", padx=5)
        self._not_govde = ctk.CTkFrame(pencere, fg_color="transparent", corner_radius=0)
        self._not_govde.pack(fill="x", padx=5, pady=(0, 5))
        menuler = {
            _("Dosya"): [(_("Kaydet"), self.not_kaydet, "Ctrl+S"), (_("Panodan not al"), lambda: self.pano_kaydet("not"), ""),
                      (_("Notlar klasörünü aç"), self.notlar_klasorunu_ac, ""), None,
                      (_("Temizle"), self._not_temizle, "")],
            _("Düzenle"): [(_("Geri al"), lambda: self._not_duzen("<<Undo>>"), "Ctrl+Z"),
                        (_("Yinele"), lambda: self._not_duzen("<<Redo>>"), "Ctrl+Y"), None,
                        (_("Kes"), lambda: self._not_duzen("<<Cut>>"), "Ctrl+X"),
                        (_("Kopyala"), lambda: self._not_duzen("<<Copy>>"), "Ctrl+C"),
                        (_("Yapıştır"), lambda: self._not_duzen("<<Paste>>"), "Ctrl+V"), None,
                        (_("Tümünü seç"), lambda: self._not_duzen("<<SelectAll>>"), "Ctrl+A")],
            _("Görünüm"): [(_("Yazıyı büyüt"), lambda: self._not_yazi(+1), "Ctrl++"),
                        (_("Yazıyı küçült"), lambda: self._not_yazi(-1), "Ctrl+-"), None,
                        (_("Yazı alanını büyüt/küçült"), self._not_alan_degistir, "")],
        }
        self._not_menuleri = {}
        for ad, ogeler in menuler.items():
            m = _menu(self, ogeler)
            self._not_menuleri[ad] = m
            etiket = ctk.CTkLabel(menu_cubugu, text=ad, font=(YAZI_MONO, 13, "bold"), text_color=NOT_MENU_YAZI,
                                  cursor="hand2", corner_radius=2)
            etiket.pack(side="left", padx=(10, 6), pady=3)
            etiket.bind("<Button-1>", lambda e, m=m, w=etiket: m.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height()))
            etiket.bind("<Enter>", lambda e, w=etiket: w.configure(fg_color=NOT_MENU_HOVER))
            etiket.bind("<Leave>", lambda e, w=etiket: w.configure(fg_color="transparent"))

        # beyaz kâğıt: koyu mor ince çerçeve içinde
        kagit = ctk.CTkFrame(self._not_govde, fg_color=NOT_CERCEVE, corner_radius=0)
        kagit.pack(fill="x", pady=(5, 0))
        self.not_alani = ctk.CTkTextbox(kagit, height=ALAN_BOYLARI[self._not_alan_boyu], corner_radius=0,
                                        border_width=0, fg_color=WHITE_CARD, text_color=TEXT_COLOR, wrap="word",
                                        font=("Arial", YAZI_BOYLARI[self._not_yazi_boyu]), undo=True,
                                        scrollbar_button_color=NOT_AYRAC, scrollbar_button_hover_color=NOT_BASLIK)
        self.not_alani.pack(fill="x", padx=2, pady=2)
        self._not_ipucu_goster()
        self.not_alani.bind("<FocusIn>", lambda e: self._not_ipucu_gizle())
        self.not_alani.bind("<FocusOut>", lambda e: self._not_ipucu_goster())
        self.not_alani.bind("<KeyRelease>", lambda e: self._not_durum_yenile())
        for tus in ("<Control-s>", "<Control-S>", "<Control-Return>"):
            self.not_alani.bind(tus, lambda e: (self.not_kaydet(), "break")[1])
        self.not_alani.bind("<Control-y>", lambda e: (self._not_duzen("<<Redo>>"), "break")[1])
        for tus, yon in (("<Control-plus>", 1), ("<Control-equal>", 1), ("<Control-minus>", -1)):
            self.not_alani.bind(tus, lambda e, y=yon: (self._not_yazi(y), "break")[1])

        # durum satırı ve kaydet
        alt = ctk.CTkFrame(self._not_govde, fg_color="transparent")
        alt.pack(fill="x", pady=(5, 0))
        self._not_durum = ctk.CTkLabel(alt, text="", font=(YAZI_MONO, 11), text_color=NOT_MOR_YAZI)
        self._not_durum.pack(side="left", padx=(2, 0))
        ctk.CTkButton(alt, text=_("📂 Klasör"), width=90, height=28, corner_radius=2, fg_color=WHITE_CARD,
                      hover_color=NOT_HOVER, text_color=NOT_MOR_YAZI, border_color=NOT_CERCEVE, border_width=2,
                      font=(YAZI_MONO, 12, "bold"), command=self.notlar_klasorunu_ac).pack(side="right", padx=(6, 0))
        ctk.CTkButton(alt, text=_("📋 Panodan"), width=90, height=28, corner_radius=2, fg_color=WHITE_CARD,
                      hover_color=NOT_HOVER, text_color=NOT_MOR_YAZI, border_color=NOT_CERCEVE, border_width=2,
                      font=(YAZI_MONO, 12, "bold"), command=lambda: self.pano_kaydet("not")).pack(side="right")
        self._not_kaydet_btn = ctk.CTkButton(alt, text=_("💾 Kaydet"), width=90, height=28, corner_radius=2,
                                             fg_color=NOT_CERCEVE, hover_color=NOT_BASLIK_HOVER, text_color=WHITE_CARD,
                                             border_color=NOT_CERCEVE, border_width=2, font=(YAZI_MONO, 12, "bold"),
                                             command=self.not_kaydet)
        self._not_kaydet_btn.pack(side="right", padx=6)
        self._not_durum_yenile()

    @property
    def _IPUCU(self):
        return _("Bir şey yaz… (Ctrl+S kaydeder)")

    def notlar_klasorunu_ac(self):
        """Notların .md dosyalarının durduğu klasörü (dodi_data/notlar) dosya yöneticisinde açar."""
        try:
            kaynak_ac.klasoru_ac(rag.NOT_DIR)
        except Exception as e:
            self._not_durum_yenile(_("✗ Klasör açılamadı: {e}").format(e=e))

    def _not_ipucu_goster(self):
        if not self.not_alani.get("1.0", "end").strip():
            self.not_alani.delete("1.0", "end")
            self.not_alani.insert("1.0", self._IPUCU)
            self.not_alani.configure(text_color=TEXT_LIGHT)
            self._not_ipucu_var = True

    def _not_ipucu_gizle(self):
        if getattr(self, "_not_ipucu_var", False):
            kalan = self.not_metni()
            self.not_alani.delete("1.0", "end")
            self.not_alani.insert("1.0", kalan)
            self.not_alani.configure(text_color=TEXT_COLOR)
            self.not_alani.edit_reset()
            self._not_ipucu_var = False

    def not_metni(self):
        metin = self.not_alani.get("1.0", "end").strip()
        if getattr(self, "_not_ipucu_var", False):
            metin = metin.replace(self._IPUCU, "", 1).strip()   # ipucu silinmeden yazıldıysa da metin kaybolmasın
        return metin

    def _not_durum_yenile(self, mesaj=None):
        metin = self.not_metni()
        duzenlenen = getattr(self, "_duzenlenen", None)
        if duzenlenen:
            self._not_baslik.configure(text="✎ " + rag.kaynak_adi(duzenlenen).removeprefix("📝 Not – "))
            varsayilan = _("Düzenleniyor · ✕ vazgeç")
        else:
            self._not_baslik.configure(text=("*" if metin else "") + _("yeni_not.txt"))
            varsayilan = _("{n} karakter · Ctrl+S kaydeder").format(n=len(metin))
        self._not_durum.configure(text=mesaj or varsayilan)

    def not_kaydet(self):
        metin = self.not_metni()
        if not metin:
            self._not_durum_yenile(_("Boş not kaydedilmez."))
            return
        self._not_kaydet_btn.configure(state="disabled", text="⏳")
        duzenlenen = getattr(self, "_duzenlenen", None)

        def calis():
            try:
                if duzenlenen:
                    rag.not_guncelle(duzenlenen, metin)
                else:
                    rag.not_ekle(metin)
                hata = None
            except Exception as e:
                log.warning("Not kaydedilemedi: %s", e)
                hata = str(e)

            def bitti():
                self._not_kaydet_btn.configure(state="normal", text=_("💾 Kaydet"))
                if hata:
                    self._not_durum_yenile(_("✗ Kaydedilemedi: {e}").format(e=hata))
                    return
                self.not_alani.delete("1.0", "end")
                self.not_alani.edit_reset()
                self._duzenlenen = None
                self._not_durum_yenile(_("✓ Güncellendi.") if duzenlenen else _("✓ Bilgisayara kaydedildi (📂)"))
                if self.focus_get() is not self.not_alani._textbox:
                    self._not_ipucu_goster()
                self.notes_yenile()
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()

    def _not_temizle(self):
        self._duzenlenen = None                       # düzenlemeden vazgeç: not dosyası değişmez
        self._not_ipucu_gizle()
        self.not_alani.delete("1.0", "end")          # Ctrl+Z ile geri gelir
        self._not_durum_yenile()
        self.not_alani.focus_set()

    def _not_duzen(self, olay):
        self._not_ipucu_gizle()
        self.not_alani.focus_set()
        try:
            self.not_alani._textbox.event_generate(olay)
        except tk.TclError:
            pass                                          # geri alınacak bir şey yok
        self._not_durum_yenile()

    def _not_yazi(self, yon):
        self._not_yazi_boyu = max(0, min(len(YAZI_BOYLARI) - 1, self._not_yazi_boyu + yon))
        self.not_alani.configure(font=("Arial", YAZI_BOYLARI[self._not_yazi_boyu]))

    def _not_alan_degistir(self):
        if not self._not_govde.winfo_ismapped():
            return self._not_kucult()
        self._not_alan_boyu = (self._not_alan_boyu + 1) % len(ALAN_BOYLARI)
        self.not_alani.configure(height=ALAN_BOYLARI[self._not_alan_boyu])

    def _not_kucult(self):
        """– : yazı alanını gizler/gösterir; notlar listesine yer açılır."""
        if self._not_govde.winfo_ismapped():
            self._not_govde.pack_forget()
        else:
            self._not_govde.pack(fill="x", padx=5, pady=(0, 5))
            self.not_alani.focus_set()

    def prompt_new_note(self):
        """Eski "Yeni Not" düğmesinin yerine: not defterini açar ve imleci içine koyar."""
        self.show_tab("Notes")
        if not self._not_govde.winfo_ismapped():
            self._not_kucult()
        self.not_alani.focus_set()

    # ---------------------------------------------------------------- kayıtlı notlar ve hatırlatmalar
    def notes_yenile(self):
        for w in self.notes_scroll.winfo_children():
            w.destroy()
        bekleyen = hatirlatma.listele()
        if bekleyen:
            govde = self._mini_pencere(self.notes_scroll, _("⏰ hatırlatmalar ({n})").format(n=len(bekleyen)), NOT_BASLIK)
            for h in bekleyen[:10]:
                satir = ctk.CTkFrame(govde, fg_color="transparent")
                satir.pack(fill="x", padx=10, pady=(4, 0))
                ctk.CTkLabel(satir, text=f"• {hatirlatma.zaman_yazisi(h['zaman'])}:  {h['metin']}", font=("Arial", 12),
                             text_color=TEXT_COLOR, anchor="w", justify="left", wraplength=400).pack(
                    side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=(YAZI_MONO, 12, "bold"), text_color=NOT_MOR_YAZI,
                                   cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, i=h["id"]: (hatirlatma.sil(i), self.notes_yenile()))
            ctk.CTkFrame(govde, fg_color="transparent", height=6).pack()
        notlar = rag.notlari_getir()
        if not notlar and not bekleyen:
            ctk.CTkLabel(self.notes_scroll, text=_("Henüz not yok. Yukarıya yaz, 💾 Kaydet'e bas."),
                         font=("Arial", 12, "italic"), text_color=TEXT_LIGHT).pack(pady=20)
            return
        sabitler = rag.sabit_notlar()
        sirali = sorted(notlar[::-1], key=lambda n: os.path.basename(n[0]) not in sabitler)   # 📌 önce, sonra yeni
        for yol, metin in sirali:
            tarih = rag.kaynak_adi(yol).removeprefix("📝 Not – ")
            renk = NOT_RENKLERI[sum(map(ord, yol)) % len(NOT_RENKLERI)]
            self.create_note_card(self.notes_scroll, "Not", metin, tarih, renk, yol,
                                  sabit=os.path.basename(yol) in sabitler)

    def _mini_pencere(self, parent, baslik, renk, kapat=None, dugmeler=()):
        """Not kartı: not defterinin küçük kopyası (renkli başlık çubuğu + beyaz gövde). Gövde çerçevesini döner."""
        kart = ctk.CTkFrame(parent, fg_color=NOT_PENCERE, border_color=NOT_CERCEVE, border_width=2, corner_radius=3)
        kart.pack(fill="x", pady=(0, 10))
        ust = ctk.CTkFrame(kart, fg_color=renk, corner_radius=0, height=26)
        ust.pack(fill="x", padx=4, pady=(4, 0))
        ctk.CTkLabel(ust, text=baslik, font=(YAZI_MONO, 12, "bold"), text_color=NOT_BASLIK_YAZI).pack(side="left", padx=8)
        if kapat:
            x = ctk.CTkLabel(ust, text="✕", font=(YAZI_MONO, 13, "bold"), text_color=NOT_BASLIK_YAZI, cursor="hand2")
            x.pack(side="right", padx=8)
            x.bind("<Button-1>", lambda e: kapat(kart))
        for yazi, komut in reversed(dugmeler):         # başlık çubuğunda ✕'in solunda küçük yazı düğmeleri
            d = ctk.CTkLabel(ust, text=yazi, font=(YAZI_MONO, 11, "bold"), text_color=NOT_BASLIK_YAZI, cursor="hand2",
                             corner_radius=2)
            d.pack(side="right", padx=2)
            d.bind("<Button-1>", lambda e, k=komut: k())
            d.bind("<Enter>", lambda e, w=d: w.configure(fg_color=NOT_BASLIK_HOVER))
            d.bind("<Leave>", lambda e, w=d: w.configure(fg_color="transparent"))
        govde = ctk.CTkFrame(kart, fg_color=WHITE_CARD, corner_radius=0)
        govde.pack(fill="x", padx=4, pady=(0, 4))
        return govde

    def create_note_card(self, parent, title, body, date_str, bg_color, yol, sabit=False):
        def sil(kart):
            kart.destroy()
            if getattr(self, "_duzenlenen", None) == yol:
                self._not_temizle()
            threading.Thread(target=lambda: rag.not_sil(yol), daemon=True).start()
        dugmeler = [(_("✎ düzenle"), lambda: self.not_duzenle(yol, body)),
                    (_("çöz") if sabit else _("📌 sabitle"), lambda: self.not_sabitle(yol, not sabit))]
        govde = self._mini_pencere(parent, ("📌 " if sabit else "📄 ") + date_str, bg_color, kapat=sil,
                                   dugmeler=dugmeler)
        yazi = ctk.CTkLabel(govde, text=body if len(body) <= 400 else body[:397] + "…", font=("Arial", 12),
                            text_color=TEXT_COLOR, justify="left", anchor="w", wraplength=450, cursor="hand2")
        yazi.pack(fill="x", padx=10, pady=8)
        yazi.bind("<Button-1>", lambda e: self.not_duzenle(yol, body))

    def not_duzenle(self, yol, metin):
        """Kayıtlı notu not defterinde açar; 💾 Kaydet aynı notu günceller (yeni not açmaz)."""
        if not self._not_govde.winfo_ismapped():
            self._not_kucult()
        self._not_ipucu_gizle()
        self._duzenlenen = yol
        self.not_alani.delete("1.0", "end")
        self.not_alani.insert("1.0", metin)
        self.not_alani.edit_reset()
        self.not_alani.focus_set()
        self._not_durum_yenile()

    def not_sabitle(self, yol, sabit=True):
        """📌: sabitlenen notlar listenin en üstünde durur."""
        try:
            rag.not_sabitle(yol, sabit)
        except Exception as e:
            self._not_durum_yenile(_("✗ Kaydedilemedi: {e}").format(e=e))
        self.notes_yenile()
