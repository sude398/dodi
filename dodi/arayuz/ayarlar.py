"""Ayarlar penceresi. İlk açılışta "hoş geldin" kurulumu olarak kendiliğinden açılır, sonra başlıktaki ⚙ ile.

Dil, Groq ve hava durumu anahtarları, Google hesabı, yerel modeller, "Hey Dodi" ve sistem kontrolü tek yerde.
Anahtarlar .env'e (dodi/ayarlar.env_yaz), diğer ayarlar dodi_data/ayarlar.json'a yazılır.
"""
import os
import shutil
import threading
import webbrowser

import customtkinter as ctk

from dodi import ayarlar, dil, saglik, dosya_secici, siralayici
from dodi.yollar import KOK
from dodi.arayuz import ceviri
from dodi.arayuz.ceviri import _, saglik_cevir
from dodi.arayuz.tema import (ACCENT_COLOR, BASARI, HOVER, TAB_BG_INACTIVE, TEHLIKE_HOVER, TEXT_COLOR,
                              TEXT_LIGHT, UYARI)

DILLER = [("Otomatik", "otomatik"), ("Türkçe", "tr"), ("English", "en")]       # konuşma dili ("Otomatik" çevrilir)
ARAYUZ_DILLERI = [("Türkçe", "tr"), ("English", "en")]                           # dil adları kendi dillerinde
RENK = {"tamam": BASARI, "uyari": UYARI, "eksik": TEHLIKE_HOVER}


class AyarlarMixin:
    def ilk_acilis_kontrol(self):
        """Kurulum penceresi daha önce kapatılmadıysa açar."""
        if not ayarlar.al("kurulum_tamam"):
            self.after(1200, lambda: self.ayarlar_ac(ilk=True))

    def ayarlar_ac(self, ilk=False):
        if getattr(self, "_ayar_penceresi", None) is not None and self._ayar_penceresi.winfo_exists():
            self._ayar_penceresi.lift()
            return
        p = ctk.CTkToplevel(self)
        self._ayar_penceresi = p
        p.title(_("Dodi: hoş geldin") if ilk else _("Dodi: ayarlar"))
        p.geometry(self.pencere_boyu(520, 640))
        p.attributes("-topmost", True)
        kutu = ctk.CTkScrollableFrame(p, fg_color="transparent")
        kutu.pack(fill="both", expand=True, padx=8, pady=8)

        def baslik(metin, alt=""):
            ctk.CTkLabel(kutu, text=metin, font=("Arial", 14, "bold"), text_color=TEXT_COLOR, anchor="w").pack(
                fill="x", padx=12, pady=(14, 2))
            if alt:
                ctk.CTkLabel(kutu, text=alt, font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w", justify="left",
                             wraplength=460).pack(fill="x", padx=12)

        if ilk:
            ctk.CTkLabel(kutu, text=_("Dodi'ye hoş geldin 👋"), font=("Arial", 18, "bold"), text_color=TEXT_COLOR).pack(
                padx=12, pady=(8, 2), anchor="w")
            ctk.CTkLabel(kutu, text=_("Birkaç ayar yeter. Hepsi isteğe bağlı: belgeler, notlar ve hatırlatmalar "
                                    "anahtarsız da çalışır. Sonra başlıktaki ⚙ ile değiştirebilirsin."),
                         font=("Arial", 12), text_color=TEXT_LIGHT, wraplength=460, justify="left").pack(
                padx=12, anchor="w")

        # ---- arayüz dili
        baslik(_("Arayüz dili") + (" / Interface language" if ceviri.dil() == "tr" else ""), _("Sekmeler, butonlar ve pencereler. Değişince Dodi yeniden başlar."))
        arayuz = ctk.CTkSegmentedButton(kutu, values=[a for a, _k in ARAYUZ_DILLERI],
                                        command=lambda a: self._arayuz_dili_sec(dict(ARAYUZ_DILLERI)[a]))
        arayuz.set(next(a for a, k in ARAYUZ_DILLERI if k == ceviri.dil()))
        arayuz.pack(padx=12, pady=6, anchor="w")
        self._ayar_arayuz = arayuz
        self._yeniden_satir = ctk.CTkFrame(kutu, fg_color="transparent", height=1)
        self._yeniden_satir.pack(fill="x", padx=12)

        # ---- konuşma dili
        baslik(_("Konuşma dili"), _("Otomatik: Dodi her mesaja o mesajın dilinde (Türkçe ya da İngilizce) cevap verir; "
                               "sesli konuşmada da dili kendisi algılar."))
        ad_kod = {_(a): k for a, k in DILLER}
        secim = ctk.CTkSegmentedButton(kutu, values=list(ad_kod), command=lambda a: self._dil_kaydet(ad_kod[a]))
        secim.set(next(_(a) for a, k in DILLER if k == dil.secili()))
        secim.pack(padx=12, pady=6, anchor="w")
        self._ayar_dil = secim

        # ---- anahtarlar
        env = saglik.env_oku()
        girdiler = {}

        def anahtar_satiri(etiket, anahtar, link=None, gizli=True, ipucu=""):
            satir = ctk.CTkFrame(kutu, fg_color="transparent")
            satir.pack(fill="x", padx=12, pady=3)
            ctk.CTkLabel(satir, text=etiket, width=130, anchor="w", text_color=TEXT_COLOR).pack(side="left")
            g = ctk.CTkEntry(satir, width=240, show="•" if gizli else "",
                             placeholder_text=_("kayıtlı ✓ (değiştirmek için yaz)") if env.get(anahtar) else ipucu)
            if not gizli and env.get(anahtar):
                g.insert(0, env[anahtar])
            g.pack(side="left", padx=4)
            if link:
                ctk.CTkButton(satir, text=_("al ↗"), width=44, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR,
                              hover_color=HOVER, command=lambda: webbrowser.open(link)).pack(side="left")
            girdiler[anahtar] = g

        baslik(_("Groq (mail, takvim, genel sorular)"),
               _("Ücretsiz anahtar: console.groq.com → API Keys. Belgelerinin içeriği Groq'a hiç gitmez."))
        anahtar_satiri(_("API anahtarı"), "GROQ_API_KEY", "https://console.groq.com/keys", ipucu="gsk_...")
        baslik(_("Hava durumu (isteğe bağlı)"))
        anahtar_satiri(_("API anahtarı"), "WEATHER_API_KEY", "https://home.openweathermap.org/api_keys")
        anahtar_satiri(_("Şehir"), "DODI_SEHIR", gizli=False, ipucu=_("İstanbul"))

        # ---- Google
        baslik(_("Google hesabı (Gmail, Takvim)"))
        self._google_durum = ctk.CTkLabel(kutu, text="", font=("Arial", 11), anchor="w", justify="left",
                                          wraplength=460)
        self._google_durum.pack(fill="x", padx=12)
        gsatir = ctk.CTkFrame(kutu, fg_color="transparent")
        gsatir.pack(fill="x", padx=12, pady=4)
        ctk.CTkButton(gsatir, text=_("credentials.json seç…"), width=150, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR,
                      hover_color=HOVER, command=self._google_dosya_sec).pack(side="left")
        ctk.CTkButton(gsatir, text=_("Google'a bağlan"), width=130, fg_color=ACCENT_COLOR,
                      command=self._google_baglan).pack(side="left", padx=6)
        ctk.CTkButton(gsatir, text=_("nasıl? ↗"), width=70, fg_color="transparent", text_color=TEXT_LIGHT,
                      hover_color=HOVER, command=lambda: webbrowser.open(
                          "file://" + os.path.join(KOK, "docs", "INSTALL.md" if ceviri.dil() == "en" else "KURULUM.md"))).pack(side="left")
        self._google_durum_yenile()

        # ---- yerel modeller
        baslik(_("Yerel model (Ollama)"), _("Belgeler, özet, karşılaştırma ve ekran soruları bu bilgisayarda çalışır."))
        self._model_durum = ctk.CTkLabel(kutu, text=_("denetleniyor…"), font=("Arial", 11), anchor="w", wraplength=460)
        self._model_durum.pack(fill="x", padx=12)
        self._model_btn = ctk.CTkButton(kutu, text=_("Eksik modelleri indir"), width=170, fg_color=ACCENT_COLOR,
                                        command=self._modelleri_indir)
        self._model_btn.pack(padx=12, pady=4, anchor="w")

        # ---- yeniden sıralayıcı
        baslik(_("Yeniden sıralayıcı"), _("Belge aramasında bulunan parçaları soruyla birlikte okuyup en ilgilileri öne alan "
                                       "küçük model. İşlemcide çalışır, belge sorusu başına yaklaşık 0,3 sn sürer."))
        self._sirala_kutu = ctk.CTkFrame(kutu, fg_color="transparent")
        self._sirala_kutu.pack(fill="x", padx=12, pady=4)
        self._siralayici_goster()

        # ---- Hey Dodi
        baslik('"Hey Dodi"', _("Açıkken mikrofon bu bilgisayarda dinlenir; ses hiçbir yere gönderilmez."))
        hey = ctk.CTkSwitch(kutu, text=_("Açılışta dinlemeye başla"), command=lambda: self.hey_dodi_degistir())
        if getattr(self, "dinleyici", None) is not None:
            hey.select()
        hey.pack(padx=12, pady=4, anchor="w")

        # ---- hafıza
        baslik(_("🧠 Hafıza"), _("Dodi'nin senin hakkında hatırladıkları, projelere göre. Bu bilgisayarda saklanır; "
                           "Groq'a giden sorulara yalnızca o soruyla ilgili birkaç kayıt eklenir."))
        self.hafiza_bolumu(kutu)

        # ---- sohbet geçmişi
        baslik(_("💬 Sohbet geçmişi"), _("Sohbetler dodi_data/sohbetler/ içinde saklanır; Sohbet sekmesindeki ☰ Geçmiş "
                                   "panelinden açılır, aranır, silinir."))
        kayit = ctk.CTkSwitch(kutu, text=_("Sohbetleri bu bilgisayara kaydet"),
                              command=lambda: (ayarlar.kaydet(sohbet_kaydet=bool(kayit.get())), self._gecmis_yenile()))
        if ayarlar.al("sohbet_kaydet", True):
            kayit.select()
        kayit.pack(padx=12, pady=4, anchor="w")

        # ---- sistem kontrolü
        baslik(_("Sistem kontrolü"))
        self._kontrol_kutusu = ctk.CTkFrame(kutu, fg_color=TAB_BG_INACTIVE, corner_radius=8)
        self._kontrol_kutusu.pack(fill="x", padx=12, pady=4)
        ctk.CTkButton(kutu, text=_("Yeniden denetle"), width=120, fg_color="transparent", text_color=TEXT_LIGHT,
                      hover_color=HOVER, command=self._kontrol_yenile).pack(padx=12, anchor="w")
        self._kontrol_yenile()

        # ---- kaydet
        def kaydet_kapat():
            self._anahtarlari_kaydet(girdiler)
            ayarlar.kaydet(kurulum_tamam=True)
            p.destroy()
        ctk.CTkButton(p, text=_("Başla") if ilk else _("Kaydet ve kapat"), height=36, fg_color=ACCENT_COLOR,
                      command=kaydet_kapat).pack(fill="x", padx=16, pady=(0, 12))
        p.protocol("WM_DELETE_WINDOW", kaydet_kapat)
        self._ayar_girdileri, self._ayar_kaydet_kapat = girdiler, kaydet_kapat

    # ---------------------------------------------------------------- işlemler
    def _arayuz_dili_sec(self, kod):
        """Arayüz dili kaydedilir; açık pencereler eski dilde kurulduğu için yeniden başlatma önerilir."""
        ayarlar.kaydet(arayuz_dili=kod)
        for w in self._yeniden_satir.winfo_children():
            w.destroy()
        if kod == ceviri.dil():
            return
        # Bu satır henüz eski dilde: iki dilde birden yaz ki seçilen dili konuşan da anlasın
        ctk.CTkLabel(self._yeniden_satir, text=ceviri.EN["Dil değişti. Dodi yeniden başlatılsın mı?"] if kod == "en"
                     else "Dil değişti. Dodi yeniden başlatılsın mı?", font=("Arial", 11), text_color=TEXT_LIGHT
                     ).pack(side="left")
        ctk.CTkButton(self._yeniden_satir, text="Restart" if kod == "en" else "Yeniden başlat", width=110,
                      fg_color=ACCENT_COLOR, command=self._yeniden_baslat_kaydederek).pack(side="left", padx=8)

    def _yeniden_baslat_kaydederek(self):
        self._ayar_kaydet_kapat()
        self.yeniden_baslat()

    def _dil_kaydet(self, kod):
        ayarlar.kaydet(dil=kod)
        if kod in dil.DILLER:
            dil.ayarla(kod)

    def _anahtarlari_kaydet(self, girdiler):
        degisti = False
        for anahtar, g in girdiler.items():
            deger = g.get().strip()
            if deger and deger != saglik.env_oku().get(anahtar):
                ayarlar.env_yaz(anahtar, deger)
                degisti = True
        if degisti:
            from dodi import beyin
            beyin.yeni_anahtarlarla_kur()        # Groq ajanı yeni anahtarla yeniden kurulsun
            self.update_weather()
        return degisti

    def _google_durum_yenile(self):
        kimlik = os.path.exists(os.path.join(KOK, "credentials.json"))
        token = os.path.exists(os.path.join(KOK, "token.json")) and os.path.exists(os.path.join(KOK, "mail_token.json"))
        if not kimlik:
            metin, renk = _("✗ credentials.json yok. Google Cloud'dan indirip seç (adımlar: \"nasıl?\")."), RENK["eksik"]
        elif not token:
            metin, renk = _("! credentials.json hazır. \"Google'a bağlan\" ile tarayıcıda izin ver."), RENK["uyari"]
        else:
            metin, renk = _("✓ Bağlı (Gmail ve Takvim)."), RENK["tamam"]
        self._google_durum.configure(text=metin, text_color=renk)

    def _google_dosya_sec(self):
        def secildi(yol):
            if yol:
                shutil.copyfile(yol, os.path.join(KOK, "credentials.json"))
                self._google_durum_yenile()
        dosya_secici.dosya_sec(self, "credentials.json", secildi, desenler=[("JSON", ["*.json"])])

    def _google_baglan(self):
        if not os.path.exists(os.path.join(KOK, "credentials.json")):
            return self._google_dosya_sec()
        self._google_durum.configure(text=_("⏳ Tarayıcıda Google izin sayfası açılıyor…"), text_color=TEXT_LIGHT)

        def calis():
            try:
                from dodi.araclar import takvim, gmail
                takvim.authenticate_google_calendar()
                gmail.authenticate_gmail()
                self.after(0, self._google_durum_yenile)
            except Exception as e:
                hata = str(e)
                self.after(0, lambda: self._google_durum.configure(text=_("✗ Bağlanamadı: {e}").format(e=hata),
                                                                   text_color=RENK["eksik"]))
        threading.Thread(target=calis, daemon=True).start()

    def _kontrol_yenile(self):
        def calis():
            k = saglik.kontroller(paketler=saglik.eksik_paketler())
            self.after(0, lambda: self._kontrol_goster(k))
        threading.Thread(target=calis, daemon=True).start()

    def _kontrol_goster(self, k):
        if not self._kontrol_kutusu.winfo_exists():
            return
        for c in self._kontrol_kutusu.winfo_children():
            c.destroy()
        for s in k:
            metin = saglik_cevir(f"{saglik.ISARET[s['durum']]} {s['ad']}: {s['aciklama']}" + (f"\n   → {s['cozum']}" if s["cozum"] else ""))
            ctk.CTkLabel(self._kontrol_kutusu, text=metin, font=("Arial", 11), text_color=RENK[s["durum"]],
                         anchor="w", justify="left", wraplength=440).pack(fill="x", padx=8, pady=1)
        model = next((s for s in k if s["ad"] == _("Yerel modeller")), None)
        ollama = next(s for s in k if s["ad"] == "Ollama")
        if ollama["durum"] != "tamam":
            self._model_durum.configure(text=saglik_cevir(f"✗ Ollama {ollama['aciklama']}. {ollama['cozum']}"), text_color=RENK["eksik"])
            self._model_btn.configure(state="disabled")
        elif model and model["durum"] != "tamam":
            self._model_durum.configure(text=saglik_cevir(f"! {model['aciklama']} (~7 GB)"), text_color=RENK["uyari"])
            self._model_btn.configure(state="normal")
        else:
            self._model_durum.configure(text=_("✓ Hazır: {aciklama}").format(aciklama=saglik_cevir(model['aciklama'] if model else "Ollama")), text_color=RENK["tamam"])
            self._model_btn.configure(state="disabled")

    def _siralayici_goster(self, hata=""):
        """İndirilmişse açma/kapama anahtarı, değilse indirme düğmesi."""
        if not self._sirala_kutu.winfo_exists():
            return
        for c in self._sirala_kutu.winfo_children():
            c.destroy()
        if siralayici.indirildi_mi():
            s = ctk.CTkSwitch(self._sirala_kutu, text=_("Bulunan parçaları yeniden sırala"),
                              command=lambda: ayarlar.kaydet(siralayici=bool(s.get())))
            if ayarlar.al("siralayici", True):
                s.select()
            s.pack(anchor="w")
            return
        self._sirala_btn = ctk.CTkButton(self._sirala_kutu, text=_("İndir ({mb} MB)").format(mb=siralayici.BOYUT_MB),
                                         width=170, fg_color=ACCENT_COLOR, command=self._siralayici_indir)
        self._sirala_btn.pack(side="left")
        self._sirala_durum = ctk.CTkLabel(self._sirala_kutu, text=hata, font=("Arial", 11), text_color=RENK["eksik"],
                                          wraplength=280)
        self._sirala_durum.pack(side="left", padx=8)

    def _siralayici_indir(self):
        self._sirala_btn.configure(state="disabled")

        def ilerle(yuzde):
            self.after(0, lambda: self._sirala_durum.winfo_exists()
                       and self._sirala_durum.configure(text=f"⏳ %{yuzde}", text_color=TEXT_LIGHT))

        def calis():
            hata = ""
            try:
                siralayici.indir(ilerle)
            except Exception as e:
                hata = _("✗ İndirilemedi: {e}").format(e=e)
            self.after(0, lambda: (self._siralayici_goster(hata), self._kontrol_yenile()))
        threading.Thread(target=calis, daemon=True).start()

    def _modelleri_indir(self):
        self._model_btn.configure(state="disabled")

        def calis():
            import ollama
            yuklu = saglik.ollama_modelleri() or []
            eksik = [m for m in saglik.modeller() if not saglik.model_var_mi(m, yuklu)]
            try:
                for ad in eksik:
                    for d in ollama.pull(ad, stream=True):
                        tamam, toplam = d.get("completed") or 0, d.get("total") or 0
                        yuzde = f" %{100 * tamam // toplam}" if toplam else ""
                        metin = f"⏳ {ad}: {d.get('status', '')}{yuzde}"
                        self.after(0, lambda m=metin: self._model_durum.winfo_exists()
                                   and self._model_durum.configure(text=m, text_color=TEXT_LIGHT))
            except Exception as e:
                hata = str(e)
                self.after(0, lambda: self._model_durum.configure(text=_("✗ İndirilemedi: {e}").format(e=hata),
                                                                  text_color=RENK["eksik"]))
                return
            self.after(0, self._kontrol_yenile)
        threading.Thread(target=calis, daemon=True).start()
