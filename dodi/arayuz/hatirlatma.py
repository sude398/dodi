"""Zamanı gelen hatırlatmaları açılır pencere + sistem bildirimiyle gösterir."""
from datetime import datetime
import logging
import subprocess

import customtkinter as ctk

from dodi import hatirlatma
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_COLOR, BORDER, IS_LINUX, TAB_BG_INACTIVE, TEXT_COLOR, TEXT_LIGHT,
                              WHITE_CARD)

log = logging.getLogger(__name__)


class HatirlatmaMixin:
    def hatirlatma_kontrol(self):
        try:
            for h in hatirlatma.bekleyenler():
                if h["id"] not in self._acik_hatirlatmalar:
                    self._hatirlatma_goster(h)
        except Exception as e:
            log.warning(f"Hatırlatma kontrolü: {e}")
        self.after(20000, self.hatirlatma_kontrol)

    def _hatirlatma_goster(self, h):
        self._acik_hatirlatmalar.add(h["id"])
        gec_kaldi = (datetime.now() - datetime.fromisoformat(h["zaman"])).total_seconds() > 300
        baslik = _("⏰ Kaçırılan hatırlatma") if gec_kaldi else _("⏰ Hatırlatma")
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
            if ertele: hatirlatma.ertele(h["id"], 10)
            else: hatirlatma.gosterildi(h["id"])
            self._acik_hatirlatmalar.discard(h["id"])
            pencere.destroy()
            self.notes_yenile()
        ctk.CTkButton(butonlar, text=_("Tamam"), width=110, fg_color=ACCENT_COLOR, command=kapat).pack(side="left", padx=5)
        ctk.CTkButton(butonlar, text=_("10 dk ertele"), width=110, fg_color=WHITE_CARD, text_color=TEXT_COLOR,
                      border_width=1, border_color=BORDER, hover_color=TAB_BG_INACTIVE,
                      command=lambda: kapat(ertele=True)).pack(side="left", padx=5)
        pencere.protocol("WM_DELETE_WINDOW", kapat)
        pencere.after(100, pencere.lift)
