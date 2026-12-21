"""Ekran görüntüsü sorusu: 📷 / Ctrl+Shift+S."""
import io
import threading

import customtkinter as ctk

from dodi import ekran
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_YAZI, IS_WINDOWS, SECIM_CIZGISI, TEXT_COLOR, TEXT_LIGHT, USER_BUBBLE)


class EkranMixin:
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
        if ekran.WAYLAND and not IS_WINDOWS:
            def calis():
                try:
                    veri = ekran.portal_ile_al()
                    self.after(0, lambda: bitti(veri))
                except ekran.Iptal:
                    self.after(0, bitti)
                except Exception as e:
                    self.after(0, lambda m=str(e): bitti(hata=_("Ekran görüntüsü alınamadı: {e}").format(e=m)))
            threading.Thread(target=calis, daemon=True).start()
        else:
            self.withdraw()                                   # Dodi görüntüye girmesin
            self.after(350, lambda: self._secim_katmani(bitti))

    def _secim_katmani(self, bitti):
        """Windows/X11: tüm ekranı gösterip fareyle alan seçtirir."""
        try:
            goruntu = ekran.tum_ekran()
        except Exception as e:
            self.deiconify(); return bitti(hata=_("Ekran görüntüsü alınamadı: {e}").format(e=e))
        import tkinter as tk
        from PIL import ImageTk, ImageEnhance
        katman = tk.Toplevel(self)
        katman.overrideredirect(True)
        katman.geometry(f"{goruntu.width}x{goruntu.height}+0+0")
        katman.attributes("-topmost", True)
        tuval = tk.Canvas(katman, highlightthickness=0, cursor="crosshair")
        tuval.pack(fill="both", expand=True)
        koyu = ImageTk.PhotoImage(ImageEnhance.Brightness(goruntu).enhance(0.6))
        tuval.create_image(0, 0, image=koyu, anchor="nw"); tuval._koyu = koyu
        tuval.create_text(goruntu.width // 2, 30, text=_("Sormak istediğin alanı seç  ·  Esc: iptal"),
                          fill=ACCENT_YAZI, font=("Arial", 16, "bold"))
        durum = {"bas": None, "kutu": None}
        def bas(e): durum["bas"] = (e.x, e.y)
        def surukle(e):
            if durum["kutu"]: tuval.delete(durum["kutu"])
            x0, y0 = durum["bas"]
            durum["kutu"] = tuval.create_rectangle(x0, y0, e.x, e.y, outline=SECIM_CIZGISI, width=2)
        def kapat(veri=None):
            katman.destroy(); self.deiconify(); bitti(veri)
        def birak(e):
            x0, y0 = durum["bas"]; x1, y1 = e.x, e.y
            kutu = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            if kutu[2] - kutu[0] < 10 or kutu[3] - kutu[1] < 10:
                return kapat()
            kapat(ekran.png(goruntu.crop(kutu)))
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
        self.loading_msg = ctk.CTkLabel(self.chat_area, text=_("⏳ Görüntüye bakıyorum (yerel model)..."),
                                        fg_color="transparent", text_color=TEXT_LIGHT)
        self.loading_msg.pack(anchor="w", pady=5, padx=10, ipadx=10, ipady=5)
        self.cevap_baslat(soru or _("bu ne diyor?"), "📷 " + (soru or _("Ekran görüntüsü: bu ne diyor?")),
                          akis=ekran.sor_akis(png_bayt, soru))
