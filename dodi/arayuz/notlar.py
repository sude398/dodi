"""Notlar sekmesi: kalıcı notlar (yerel RAG'de aranabilir) ve yaklaşan hatırlatmalar."""
import logging
import threading

import customtkinter as ctk

from dodi import hatirlatma
from dodi import rag
from dodi.arayuz.tema import TEXT_COLOR, TEXT_LIGHT, WHITE_CARD

log = logging.getLogger(__name__)


class NotlarMixin:
    def init_notes_ui(self):
        self.notes_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        ust = ctk.CTkFrame(self.notes_frame, fg_color="transparent")
        ust.pack(fill="x", pady=(0, 15))
        ctk.CTkButton(ust, text="+   Yeni Not Oluştur", fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color="#E0E0E0", border_width=1, corner_radius=10, height=40, hover_color="#F1F3F4", command=self.prompt_new_note).pack(side="left", expand=True, fill="x", padx=(0, 5))
        ctk.CTkButton(ust, text="📋  Panodan Not", fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color="#E0E0E0", border_width=1, corner_radius=10, height=40, hover_color="#F1F3F4", command=lambda: self.pano_kaydet("not")).pack(side="left", expand=True, fill="x", padx=(5, 0))
        self.notes_scroll = ctk.CTkScrollableFrame(self.notes_frame, fg_color="transparent")
        self.notes_scroll.pack(expand=True, fill="both")
        ctk.CTkLabel(self.notes_frame, text="🔒 Notlar sadece bu bilgisayarda saklanır. Sohbette \"not al: ...\" de, sonra \"notlarımda ... var mı?\" diye sor.",
                     font=("Arial", 10, "italic"), text_color=TEXT_LIGHT, anchor="w", wraplength=480, justify="left").pack(fill="x", pady=(5, 0))
        self.notes_yenile()

    def notes_yenile(self):
        for w in self.notes_scroll.winfo_children(): w.destroy()
        bekleyen = hatirlatma.listele()
        if bekleyen:
            kart = ctk.CTkFrame(self.notes_scroll, fg_color="#FDECEA", corner_radius=10)
            kart.pack(fill="x", pady=(0, 10))
            ctk.CTkLabel(kart, text=f"⏰ Yaklaşan hatırlatmalar ({len(bekleyen)})", font=("Arial", 13, "bold"),
                         text_color=TEXT_COLOR, anchor="w").pack(fill="x", padx=15, pady=(10, 4))
            for h in bekleyen[:10]:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=15, pady=(0, 3))
                ctk.CTkLabel(satir, text=f"• {hatirlatma.zaman_yazisi(h['zaman'])}:  {h['metin']}", font=("Arial", 12),
                             text_color=TEXT_COLOR, anchor="w", justify="left", wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, i=h["id"]: (hatirlatma.sil(i), self.notes_yenile()))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        notlar = rag.notlari_getir()
        if not notlar and not bekleyen:
            ctk.CTkLabel(self.notes_scroll, text="Henüz not yok.", font=("Arial", 12, "italic"),
                         text_color=TEXT_LIGHT).pack(pady=20)
            return
        renkler = ["#FCF5D3", "#E3EDFD", "#E6F4EA", "#FCE8E6"]
        for yol, metin in notlar[::-1]:
            tarih = rag.kaynak_adi(yol).removeprefix("📝 Not – ")
            self.create_note_card(self.notes_scroll, "Not", metin, tarih, renkler[sum(map(ord, yol)) % len(renkler)], yol)

    def prompt_new_note(self):
        note_text = ctk.CTkInputDialog(text="Not içeriğini buraya girin:", title="Yeni Not Ekle").get_input()
        if note_text and note_text.strip():
            def calis():
                try: rag.not_ekle(note_text)
                except Exception as e: log.warning(f"Not kaydedilemedi: {e}")
                finally: self.after(0, self.notes_yenile)
            threading.Thread(target=calis, daemon=True).start()

    def create_note_card(self, parent, title, body, date_str, bg_color, yol):
        card = ctk.CTkFrame(parent, fg_color=bg_color, corner_radius=10)
        card.pack(fill="x", pady=(0, 10))
        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=15, pady=(10, 0))
        ctk.CTkLabel(header, text=f"📄 {title}", font=("Arial", 13, "bold"), text_color=TEXT_COLOR).pack(side="left")
        delete_btn = ctk.CTkLabel(header, text="✕", font=("Arial", 13, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
        delete_btn.pack(side="right")
        def sil(e=None):
            card.destroy()
            threading.Thread(target=lambda: rag.not_sil(yol), daemon=True).start()
        delete_btn.bind("<Button-1>", sil)
        ctk.CTkLabel(card, text=body if len(body) <= 400 else body[:397] + "…", font=("Arial", 12), text_color=TEXT_COLOR, justify="left", anchor="w", wraplength=450).pack(fill="x", padx=15, pady=(5, 10))
        ctk.CTkLabel(card, text=date_str, font=("Arial", 10), text_color=TEXT_LIGHT, anchor="w").pack(fill="x", padx=15, pady=(0, 10))
