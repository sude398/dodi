"""Ayarlar penceresindeki "Hafıza" bölümü: kayıtlar projelere göre gruplu; ekle, taşı, sil, proje aç/adlandır/sil."""
import threading

import customtkinter as ctk

from dodi import ayarlar, hafiza
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_COLOR, BORDER, HOVER, SECILI, SOLUK_YAZI, TAB_BG_INACTIVE, TEHLIKE, TEHLIKE_SOFT,
                              TEXT_COLOR, TEXT_LIGHT, WHITE_CARD)

OTOMATIK = "Otomatik"


def _goster(proje):
    """Menüde görünen proje adı: yalnızca "Genel" ve "Otomatik" çevrilir, kullanıcının proje adları olduğu gibi."""
    return _(proje) if proje in (hafiza.GENEL, OTOMATIK) else proje


def _gercek(gorunen, secenekler):
    """Menüden seçilen görünen addan gerçek proje adı."""
    return next((p for p in secenekler if _goster(p) == gorunen), gorunen)


class HafizaMixin:
    def hafiza_bolumu(self, kutu):
        """Ayarlar penceresine hafıza bölümünü ekler (kutu: ayarların kaydırılabilir çerçevesi)."""
        self._hafiza_acik = getattr(self, "_hafiza_acik", set())     # açık (genişletilmiş) projeler
        oneri = ctk.CTkSwitch(kutu, text=_("Sohbette kalıcı bir bilgi geçince eklemeyi öner"),
                              command=lambda: ayarlar.kaydet(hafiza_oneri=bool(oneri.get())))
        if ayarlar.al("hafiza_oneri", True):
            oneri.select()
        oneri.pack(padx=12, pady=(4, 6), anchor="w")

        ekle = ctk.CTkFrame(kutu, fg_color="transparent")
        ekle.pack(fill="x", padx=12, pady=(0, 4))
        self._hafiza_girdi = ctk.CTkEntry(ekle, placeholder_text=_("Yeni bilgi, ör. kahvemi sütsüz içerim"))
        self._hafiza_girdi.pack(side="left", fill="x", expand=True)
        self._hafiza_girdi.bind("<Return>", lambda e: self._hafiza_ekle())
        self._hafiza_proje_secim = ctk.CTkOptionMenu(ekle, width=110, values=[_goster(OTOMATIK)])
        self._hafiza_proje_secim.pack(side="left", padx=4)
        ctk.CTkButton(ekle, text=_("Ekle"), width=50, command=self._hafiza_ekle).pack(side="left")

        alt = ctk.CTkFrame(kutu, fg_color="transparent")
        alt.pack(fill="x", padx=12)
        self._hafiza_durum = ctk.CTkLabel(alt, text="", font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w")
        self._hafiza_durum.pack(side="left")
        ctk.CTkButton(alt, text=_("+ Proje"), width=70, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR,
                      hover_color=HOVER, command=self._hafiza_proje_ac).pack(side="right")

        self._hafiza_liste = ctk.CTkFrame(kutu, fg_color="transparent")
        self._hafiza_liste.pack(fill="x", padx=12, pady=(4, 0))
        self._hafiza_yenile()

    # ---------------------------------------------------------------- liste
    def _hafiza_yenile(self):
        if not getattr(self, "_hafiza_liste", None) or not self._hafiza_liste.winfo_exists():
            return
        for w in self._hafiza_liste.winfo_children():
            w.destroy()
        gruplar = hafiza.gruplu()
        projeler = list(gruplar)
        self._hafiza_secenekler = [OTOMATIK] + projeler
        gorunenler = [_goster(p) for p in self._hafiza_secenekler]
        self._hafiza_proje_secim.configure(values=gorunenler)
        if self._hafiza_proje_secim.get() not in gorunenler:
            self._hafiza_proje_secim.set(_goster(OTOMATIK))
        toplam = sum(len(k) for k in gruplar.values())
        if not toplam and len(projeler) == 1:
            ctk.CTkLabel(self._hafiza_liste, text=_("Henüz bir şey hatırlamıyorum. Sohbette \"hatırla: ...\" de ya da "
                         "yukarıdan ekle."), font=("Arial", 11, "italic"), text_color=TEXT_LIGHT, wraplength=440,
                         justify="left").pack(anchor="w", pady=6)
            return
        for proje, ks in gruplar.items():
            self._hafiza_proje_karti(proje, ks, projeler)

    def _hafiza_proje_karti(self, proje, ks, projeler):
        kart = ctk.CTkFrame(self._hafiza_liste, fg_color=WHITE_CARD, border_color=BORDER, border_width=1,
                            corner_radius=10)
        kart.pack(fill="x", pady=3)
        ust = ctk.CTkFrame(kart, fg_color="transparent", cursor="hand2")
        ust.pack(fill="x", padx=10, pady=(6, 6))
        acik = proje in self._hafiza_acik
        baslik = ctk.CTkLabel(ust, text=f"{'▾' if acik else '▸'}  📁 {_(proje) if proje == hafiza.GENEL else proje}", font=("Arial", 12, "bold"),
                              text_color=TEXT_COLOR, cursor="hand2")
        baslik.pack(side="left")
        ctk.CTkLabel(ust, text=f"{len(ks)}", font=("Arial", 11, "bold"), text_color=ACCENT_COLOR,
                     fg_color=TAB_BG_INACTIVE, corner_radius=8, width=26).pack(side="left", padx=8)
        for w in (ust, baslik):
            w.bind("<Button-1>", lambda e, p=proje: self._hafiza_ac_kapa(p))
        if proje != hafiza.GENEL:
            ctk.CTkButton(ust, text="🗑", width=26, height=24, fg_color="transparent", text_color=TEXT_LIGHT,
                          hover_color=TEHLIKE_SOFT, command=lambda p=proje: self._hafiza_proje_sil(p)).pack(side="right")
            ctk.CTkButton(ust, text="✏", width=26, height=24, fg_color="transparent", text_color=TEXT_LIGHT,
                          hover_color=HOVER, command=lambda p=proje: self._hafiza_proje_adlandir(p)).pack(side="right")
        if not acik:
            return
        if not ks:
            ctk.CTkLabel(kart, text=_("Bu projede kayıt yok."), font=("Arial", 11, "italic"),
                         text_color=SOLUK_YAZI).pack(anchor="w", padx=14, pady=(0, 8))
            return
        for k in ks:
            satir = ctk.CTkFrame(kart, fg_color=TAB_BG_INACTIVE, corner_radius=8)
            satir.pack(fill="x", padx=8, pady=(0, 6))
            ctk.CTkLabel(satir, text=k["metin"], font=("Arial", 12), text_color=TEXT_COLOR, wraplength=250,
                         justify="left", anchor="w").pack(side="left", fill="x", expand=True, padx=8, pady=6)
            ctk.CTkButton(satir, text="🗑", width=26, height=24, fg_color="transparent", text_color=TEXT_LIGHT,
                          hover_color=TEHLIKE_SOFT, command=lambda i=k["id"]: self._hafiza_sil(i)).pack(side="right",
                                                                                                    padx=(0, 4))
            tasi = ctk.CTkOptionMenu(satir, width=96, height=24, values=[_goster(p) for p in projeler], font=("Arial", 11),
                                     fg_color=WHITE_CARD, button_color=HOVER, button_hover_color=SECILI,
                                     text_color=TEXT_COLOR, dynamic_resizing=False,
                                     command=lambda g, i=k["id"]: self._hafiza_tasi(i, _gercek(g, projeler)))
            tasi.set(_goster(proje))
            tasi.pack(side="right", padx=4)

    def _hafiza_ac_kapa(self, proje):
        self._hafiza_acik ^= {proje}
        self._hafiza_yenile()

    # ---------------------------------------------------------------- işlemler
    def _hafiza_mesaj(self, metin, hata=False):
        if getattr(self, "_hafiza_durum", None) and self._hafiza_durum.winfo_exists():
            self._hafiza_durum.configure(text=metin, text_color=TEHLIKE if hata else TEXT_LIGHT)

    def _hafiza_ekle(self):
        metin = self._hafiza_girdi.get().strip()
        if len(metin) < 2:
            return
        secim = _gercek(self._hafiza_proje_secim.get(), getattr(self, "_hafiza_secenekler", [OTOMATIK]))
        self._hafiza_girdi.delete(0, "end")
        self._hafiza_mesaj(_("⏳ Ekleniyor…") if secim != OTOMATIK else _("⏳ Projesi seçiliyor…"))

        def calis():
            try:
                k = hafiza.ekle(metin, None if secim == OTOMATIK else secim)
                self._hafiza_acik.add(k["proje"])
                mesaj, hata = _("✓ {proje} projesine eklendi.").format(proje=_(k['proje']) if k['proje'] == hafiza.GENEL else k['proje']), False
            except Exception as e:
                mesaj, hata = f"✗ {e}", True
            self.after(0, lambda: (self._hafiza_mesaj(mesaj, hata), self._hafiza_yenile()))
        threading.Thread(target=calis, daemon=True).start()

    def _hafiza_islem(self, f, *a):
        try:
            f(*a)
            self._hafiza_mesaj("")
        except Exception as e:
            self._hafiza_mesaj(f"✗ {e}", hata=True)
        self._hafiza_yenile()

    def _hafiza_sil(self, kimlik):
        self._hafiza_islem(hafiza.sil, kimlik)

    def _hafiza_tasi(self, kimlik, proje):
        self._hafiza_acik.add(proje)
        self._hafiza_islem(hafiza.tasi, kimlik, proje)

    def _hafiza_sor(self, baslik, metin):
        d = ctk.CTkInputDialog(title=baslik, text=metin)
        try:
            d.attributes("-topmost", True)
        except Exception:
            pass
        return (d.get_input() or "").strip()

    def _hafiza_proje_ac(self):
        ad = self._hafiza_sor(_("Yeni proje"), _("Proje adı:"))
        if ad:
            self._hafiza_islem(lambda: self._hafiza_acik.add(hafiza.proje_ekle(ad)))

    def _hafiza_proje_adlandir(self, proje):
        ad = self._hafiza_sor(_("Projeyi adlandır"), _("\"{proje}\" için yeni ad:").format(proje=proje))
        if ad and ad != proje:
            def yap():
                yeni = hafiza.proje_yeniden_adlandir(proje, ad)
                if proje in self._hafiza_acik:
                    self._hafiza_acik ^= {proje, yeni}
            self._hafiza_islem(yap)

    def _hafiza_proje_sil(self, proje):
        self._hafiza_islem(hafiza.proje_sil, proje)
        self._hafiza_mesaj(_("\"{proje}\" kaldırıldı; kayıtları Genel'e taşındı.").format(proje=proje))
