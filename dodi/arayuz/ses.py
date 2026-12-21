"""Ses: 🎤 konuşarak yazma ve 🔊 cevapları sesli okuma."""
import os
import threading

from dodi import ses, uyandirma
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_YAZI, BASARI_SOFT, TAB_BG_INACTIVE, TEHLIKE, TEXT_COLOR, YAZI_IPUCU)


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
            if getattr(self, "dinleyici", None):
                self.dinleyici.duraklat()               # elle kayıt sürerken "Hey Dodi" dinlemesin
            try:
                self.kaydedici = ses.Kaydedici()
                self.kaydedici.baslat()
            except Exception as e:
                self.kaydedici = None
                self.add_message(_("❌ Mikrofon açılamadı: {e}").format(e=e))
                return
            self.mikrofon_btn.configure(text="⏹", fg_color=TEHLIKE, text_color=ACCENT_YAZI)
            self.chat_entry.delete(0, "end")
            self.chat_entry.configure(placeholder_text=_("🎙 Dinliyorum... bitince tekrar bas"))
            threading.Thread(target=ses._whisper_al, daemon=True).start()   # konuşurken model yüklensin
            kayit = self.kaydedici
            self.after(ses.EN_UZUN_KAYIT * 1000, lambda: self.kaydedici is kayit and self.mikrofon_tikla())
            return
        kaydedici, self.kaydedici = self.kaydedici, None
        if getattr(self, "dinleyici", None):
            self.dinleyici.duraklat(False)
        self.mikrofon_btn.configure(text="⏳", fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, state="disabled")
        self.chat_entry.configure(placeholder_text=_("⏳ Yazıya çevriliyor (yerel)..."))
        def calis():
            metin, hata = "", None
            try:
                yol = kaydedici.bitir()
                try:
                    if ses.gurultu_mu(yol):
                        hata = (_("Mikrofondan sadece gürültü geliyor. Ayarlar > Ses > Giriş'ten doğru mikrofonu "
                                "seçip seviyesini kontrol et."))
                    else:
                        metin = ses.yaziya_cevir(yol)
                finally:
                    os.remove(yol)
            except Exception as e:
                hata = _("Ses yazıya çevrilemedi: {e}").format(e=e)
            def bitti():
                self.mikrofon_btn.configure(text="🎤", state="normal")
                self.chat_entry.configure(placeholder_text=_(YAZI_IPUCU))
                if hata:
                    self.add_message(f"❌ {hata}")
                elif not metin:
                    self.add_message(_("🎤 Bir şey duyamadım, tekrar dener misin?"))
                else:
                    self.chat_entry.delete(0, "end")
                    self.chat_entry.insert(0, metin)
                    self.send_message()
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()

    # ---------------------------------------------------------------- "Hey Dodi"
    def hey_dodi_kur(self):
        """Açılışta: ayar açıksa dinlemeye başla."""
        self.dinleyici = None
        self._sesli_tek_sefer = False
        if uyandirma.ayar_acik():
            self.after(2000, lambda: self.hey_dodi_degistir(kaydet=False))

    def hey_dodi_degistir(self, kaydet=True):
        if self.dinleyici is None:
            try:
                self.dinleyici = uyandirma.Dinleyici(
                    uyandi=lambda: self.after(0, self._hey_dodi_uyandi),
                    komut=lambda m: self.after(0, self._hey_dodi_komut, m),
                    hata=lambda m: self.after(0, self._hey_dodi_hata, m)).baslat()
            except Exception as e:
                self.dinleyici = None
                self.add_message(_("❌ \"Hey Dodi\" başlatılamadı: {e}").format(e=e))
                return
            threading.Thread(target=ses._whisper_al, daemon=True).start()
            self.hey_btn.configure(fg_color=BASARI_SOFT)
            if kaydet:
                self.add_message(_('👂 "Hey Dodi" açık. Mikrofon bu bilgisayarda dinleniyor; ses hiçbir yere '
                                 'gönderilmiyor, kaydedilmiyor. Kapatmak için 👂 düğmesine tekrar bas.'))
        else:
            self.dinleyici.durdur()
            self.dinleyici = None
            self.hey_btn.configure(fg_color=TAB_BG_INACTIVE)
            if kaydet:
                self.add_message(_('👂 "Hey Dodi" kapalı.'))
        if kaydet:
            uyandirma.ayar_kaydet(self.dinleyici is not None)

    def _hey_dodi_uyandi(self):
        ses.sustur()
        self.toggle_window()                  # küçültülmüşse geri getir, öne al
        self.show_tab("Chat")
        self.update_idletasks()               # sohbet sekmesi hemen çizilsin
        self.hey_btn.configure(fg_color=TEHLIKE)
        self.chat_entry.delete(0, "end")
        self.chat_entry.configure(placeholder_text=_("🎙 Dinliyorum..."))

    def _hey_dodi_komut(self, metin):
        self.hey_btn.configure(fg_color=BASARI_SOFT if self.dinleyici else TAB_BG_INACTIVE)
        self.chat_entry.configure(placeholder_text=_(YAZI_IPUCU))
        if not metin:
            self.add_message(_("👂 Seni duydum ama komutu anlayamadım. Tekrar \"Hey Dodi\" diyebilirsin."))
            return
        self._sesli_tek_sefer = True              # sesle sorulana sesle cevap ver
        self.chat_entry.delete(0, "end")
        self.chat_entry.insert(0, metin)
        self.send_message()

    def _hey_dodi_hata(self, mesaj):
        if self.dinleyici:
            self.dinleyici.durdur()
        self.dinleyici = None
        self.hey_btn.configure(fg_color=TAB_BG_INACTIVE)
        self.add_message(f"❌ {mesaj}")

    def destroy(self):
        if getattr(self, "dinleyici", None):
            self.dinleyici.durdur()                  # pw-record süreci açık kalmasın
        super().destroy()
