"""Ses: 🎤 konuşarak yazma ve 🔊 cevapları sesli okuma."""
import os
import threading

from dodi import ses
from dodi.arayuz.tema import TAB_BG_INACTIVE, TEXT_COLOR


class SesMixin:
    def sesli_cevap_degistir(self):
        self.sesli_cevap = not self.sesli_cevap
        self.ses_btn.configure(text="🔊" if self.sesli_cevap else "🔇")
        if self.sesli_cevap:
            threading.Thread(target=ses.isit, daemon=True).start()   # ses modelini önceden yükle
        else:
            ses.sustur()

    def mikrofon_tikla(self):
        if self.kaydedici is None:
            ses.sustur()
            try:
                self.kaydedici = ses.Kaydedici()
                self.kaydedici.baslat()
            except Exception as e:
                self.kaydedici = None
                self.add_message(f"❌ Mikrofon açılamadı: {e}")
                return
            self.mikrofon_btn.configure(text="⏹", fg_color="#E53935", text_color="white")
            self.chat_entry.delete(0, "end")
            self.chat_entry.configure(placeholder_text="🎙 Dinliyorum... bitince tekrar bas")
            threading.Thread(target=ses._whisper_al, daemon=True).start()   # konuşurken model yüklensin
            kayit = self.kaydedici
            self.after(ses.EN_UZUN_KAYIT * 1000, lambda: self.kaydedici is kayit and self.mikrofon_tikla())
            return
        kaydedici, self.kaydedici = self.kaydedici, None
        self.mikrofon_btn.configure(text="⏳", fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, state="disabled")
        self.chat_entry.configure(placeholder_text="⏳ Yazıya çevriliyor (yerel)...")
        def calis():
            metin, hata = "", None
            try:
                yol = kaydedici.bitir()
                try:
                    if ses.gurultu_mu(yol):
                        hata = ("Mikrofondan sadece gürültü geliyor. Ayarlar > Ses > Giriş'ten doğru mikrofonu "
                                "seçip seviyesini kontrol et.")
                    else:
                        metin = ses.yaziya_cevir(yol)
                finally:
                    os.remove(yol)
            except Exception as e:
                hata = f"Ses yazıya çevrilemedi: {e}"
            def bitti():
                self.mikrofon_btn.configure(text="🎤", state="normal")
                self.chat_entry.configure(placeholder_text="e.g. dentist Friday at 2pm...")
                if hata:
                    self.add_message(f"❌ {hata}")
                elif not metin:
                    self.add_message("🎤 Bir şey duyamadım, tekrar dener misin?")
                else:
                    self.chat_entry.delete(0, "end")
                    self.chat_entry.insert(0, metin)
                    self.send_message()
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()
