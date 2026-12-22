"""Güvenlik onay penceresi: ajanın silme/yazma işlemleri için kullanıcıya sorar."""
import threading

import customtkinter as ctk
from dodi.arayuz.ceviri import _, onay_cevir
from dodi.arayuz.tema import (ACCENT_COLOR, TAB_BG_INACTIVE, TEHLIKE, TEHLIKE_HOVER, TEXT_COLOR, TEXT_LIGHT)


class OnayMixin:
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
        baslik, ayrinti = onay_cevir(baslik, ayrinti)
        pencere = ctk.CTkToplevel(self)
        pencere.title(_("Dodi: onay gerekiyor"))
        pencere.attributes("-topmost", True)
        pencere.resizable(False, False)
        ctk.CTkLabel(pencere, text=f"⚠ {baslik}?", font=("Arial", 15, "bold"), text_color=TEXT_COLOR).pack(padx=24, pady=(18, 6))
        ctk.CTkLabel(pencere, text=_("Dodi'nin asistanı bu işlemi yapmak istiyor:"), font=("Arial", 12),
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
        reddet = ctk.CTkButton(butonlar, text=_("Reddet"), width=120, fg_color=ACCENT_COLOR, command=lambda: kapat(False))
        reddet.pack(side="left", padx=5)
        ctk.CTkButton(butonlar, text=_("İzin ver"), width=120, fg_color=TEHLIKE, hover_color=TEHLIKE_HOVER,
                      command=lambda: kapat(True)).pack(side="left", padx=5)
        pencere.protocol("WM_DELETE_WINDOW", lambda: kapat(False))
        pencere.bind("<Escape>", lambda e: kapat(False))
        kalan = [self.ONAY_ZAMAN_ASIMI]
        def geri_say():
            if not pencere.winfo_exists(): return
            if kalan[0] <= 0: return kapat(False)
            sayac.configure(text=_("Cevap vermezsen {n} sn sonra reddedilecek").format(n=kalan[0])); kalan[0] -= 1
            pencere.after(1000, geri_say)
        geri_say()
        pencere.after(100, lambda: pencere.winfo_exists() and (pencere.lift(), reddet.focus_set()))
        try: pencere.grab_set()
        except Exception: pass
        self.wait_window(pencere)
        return karar["izin"]
