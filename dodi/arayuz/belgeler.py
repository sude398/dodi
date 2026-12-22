"""Belgeler sekmesi: klasörler, web sayfaları, mail ekleri, indeksleme."""
import logging
import os
import threading

import customtkinter as ctk

from dodi import mail_ekleri
from dodi import pano
from dodi import rag, gizli, genel_bakis
from dodi import dosya_secici
from dodi.arayuz import ceviri
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_COLOR, ACCENT_YAZI, BORDER, TAB_BG_INACTIVE, TEXT_COLOR, TEXT_LIGHT,
                              WHITE_CARD)

log = logging.getLogger(__name__)


class BelgelerMixin:
    def init_docs_ui(self):
        self.docs_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self._indeksleniyor = False
        self._tekrar_indeksle = False

        ust = ctk.CTkFrame(self.docs_frame, fg_color="transparent")
        ust.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(ust, text=_("📚 Belgelerim"), font=("Arial", 16, "bold"), text_color=TEXT_COLOR).pack(side="left")
        ctk.CTkLabel(ust, text=_("🔒 yerel: {model}").format(model=rag.LLM_MODEL), font=("Arial", 10), text_color=TEXT_LIGHT).pack(side="right")

        butonlar = ctk.CTkFrame(self.docs_frame, fg_color="transparent")
        butonlar.pack(fill="x", pady=(0, 8))
        ctk.CTkButton(butonlar, text=_("+  Klasör Ekle"), fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color=BORDER,
                      border_width=1, corner_radius=10, height=36, width=60, hover_color=TAB_BG_INACTIVE,
                      command=self.docs_klasor_ekle).pack(side="left", expand=True, fill="x", padx=(0, 5))
        ctk.CTkButton(butonlar, text=_("+  Dosya Ekle"), fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color=BORDER,
                      border_width=1, corner_radius=10, height=36, width=60, hover_color=TAB_BG_INACTIVE,
                      command=self.docs_dosya_ekle).pack(side="left", expand=True, fill="x", padx=(5, 0))
        ctk.CTkButton(butonlar, text=_("🌐  Web Sayfası"), fg_color=WHITE_CARD, text_color=TEXT_COLOR, border_color=BORDER,
                      border_width=1, corner_radius=10, height=36, width=60, hover_color=TAB_BG_INACTIVE,
                      command=self.docs_web_ekle).pack(side="left", expand=True, fill="x", padx=5)
        self.docs_indeks_btn = ctk.CTkButton(butonlar, text=_("🔄  İndeksle"), fg_color=ACCENT_COLOR, text_color=ACCENT_YAZI,
                                             corner_radius=10, height=36, width=60, command=self.docs_indeksle)
        self.docs_indeks_btn.pack(side="left", expand=True, fill="x", padx=(5, 0))

        durum_satiri = ctk.CTkFrame(self.docs_frame, fg_color="transparent")
        durum_satiri.pack(fill="x", pady=(0, 5))
        ctk.CTkButton(durum_satiri, text=_("📋  Genel bakış"), fg_color=WHITE_CARD, text_color=TEXT_COLOR,
                      border_color=BORDER, border_width=1, corner_radius=10, height=28, width=120,
                      hover_color=TAB_BG_INACTIVE, font=("Arial", 11),
                      command=lambda: self.sohbete_sor(_("belgelerimi özetle"))).pack(side="right")
        self.docs_durum = ctk.CTkLabel(durum_satiri, text="", font=("Arial", 11), text_color=TEXT_LIGHT,
                                       anchor="w", justify="left", wraplength=360)
        self.docs_durum.pack(side="left", fill="x", expand=True)

        self.docs_scroll = ctk.CTkScrollableFrame(self.docs_frame, fg_color="transparent")
        self.docs_scroll.pack(expand=True, fill="both")

        ctk.CTkLabel(self.docs_frame, text=_("💬 Sohbette: \"dreamer_v3 özetle\", \"belgelerimde X ne diyor?\", \"not al: ...\", bir link yapıştır  ·  🔁 klasörler izleniyor"),
                     font=("Arial", 10, "italic"), text_color=TEXT_LIGHT, anchor="w").pack(fill="x", pady=(5, 0))
        self.docs_listeyi_yenile()

    def docs_listeyi_yenile(self):
        for w in self.docs_scroll.winfo_children(): w.destroy()
        klasorler = rag.klasorleri_getir()
        durum = rag.indeks_durumu()
        if not self._indeksleniyor:
            toplam_parca = sum(d.get("parca", 0) for d in durum.values())
            self.docs_durum.configure(text=_("{dosya} dosya, {parca} parça indekste.").format(dosya=len(durum), parca=toplam_parca) if durum
                                      else _("Henüz indeks yok. Klasör ekleyip 'İndeksle'ye bas."))
        web = rag.web_listesi()
        kayitlar = pano.kaydedilenler()
        if kayitlar:
            kart = self._docs_kart(_("📋 Panodan kaydedilenler ({n})").format(n=len(kayitlar)))
            for yol, ilk in kayitlar[:10]:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                ctk.CTkLabel(satir, text=f"• {ilk if len(ilk) <= 80 else ilk[:77] + '…'}", font=("Arial", 11),
                             text_color=TEXT_LIGHT, anchor="w", justify="left", wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, y=yol: self._docs_arkada(lambda: pano.kaydedileni_sil(y)))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        mailler = mail_ekleri.eklenen_mailler()
        if mailler:
            kart = self._docs_kart(_("✉️ Maillerden eklenenler ({n})").format(n=len(mailler)))
            for klasor, bilgi in mailler[:10]:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                ekler = [d for d in bilgi.get("dosyalar", []) if d != "mail.md"]
                ctk.CTkLabel(satir, text=f"• {bilgi['konu']}" + (f"\n   📎 {', '.join(ekler)}" if ekler else ""),
                             font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w", justify="left",
                             wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, k=klasor: self._docs_arkada(lambda: mail_ekleri.mail_cikar(k)))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        tekler = rag.tek_dosyalar()
        if tekler:
            kart = self._docs_kart(_("📄 Tek eklenen dosyalar ({n})").format(n=len(tekler)))
            for yol in tekler:
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                parca = durum.get(yol, {}).get("parca")
                ad = os.path.basename(yol)
                metin = _("• {ad}  ({n} parça)").format(ad=ad, n=parca) if parca is not None else f"• {ad}  ⏳"
                ctk.CTkLabel(satir, text=metin, font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w", justify="left",
                             wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, y=yol: self._docs_arkada(lambda: rag.dosya_cikar(y), hep=True))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        if not (klasorler or web or mailler or kayitlar or tekler):
            ctk.CTkLabel(self.docs_scroll, text=_("Klasör ya da web sayfası eklenmedi."), font=("Arial", 12, "italic"),
                         text_color=TEXT_LIGHT).pack(pady=20)
            return
        if web:
            kart = self._docs_kart(_("🌐 Web sayfaları"))
            for url, bilgi in web.items():
                satir = ctk.CTkFrame(kart, fg_color="transparent")
                satir.pack(fill="x", padx=12, pady=(0, 2))
                parca = durum.get(bilgi["dosya"], {}).get("parca", 0)
                tarih = bilgi.get("alinma", "")[:10]
                tarih = f"{tarih[8:10]}.{tarih[5:7]}" if tarih else "?"
                uyari = _("\n   ⚠ son güncelleme başarısız: {hata}").format(hata=bilgi['hata']) if bilgi.get("hata") else ""
                ctk.CTkLabel(satir, text=_("• {baslik}  ({parca} parça, {tarih})\n   {url}{uyari}").format(baslik=bilgi['baslik'], parca=parca, tarih=tarih, url=url, uyari=uyari), font=("Arial", 11),
                             text_color=TEXT_LIGHT, anchor="w", justify="left", wraplength=420).pack(side="left", fill="x", expand=True)
                sil = ctk.CTkLabel(satir, text="✕", font=("Arial", 12, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
                sil.pack(side="right")
                sil.bind("<Button-1>", lambda e, u=url: self._docs_arkada(lambda: rag.web_cikar(u)))
            ctk.CTkFrame(kart, fg_color="transparent", height=6).pack()
        for klasor in klasorler:
            dosyalar = sorted((os.path.relpath(y, klasor), d.get("parca", 0), y) for y, d in durum.items()
                              if y.startswith(klasor + os.sep) and not gizli.gizli_dosya_mi(y))
            kart = ctk.CTkFrame(self.docs_scroll, fg_color=TAB_BG_INACTIVE, corner_radius=10)
            kart.pack(fill="x", pady=(0, 8))
            baslik = ctk.CTkFrame(kart, fg_color="transparent")
            baslik.pack(fill="x", padx=12, pady=(8, 2))
            ctk.CTkLabel(baslik, text=f"📁 {klasor}", font=("Arial", 12, "bold"), text_color=TEXT_COLOR,
                         anchor="w", wraplength=400, justify="left").pack(side="left", fill="x", expand=True)
            sil = ctk.CTkLabel(baslik, text="✕", font=("Arial", 13, "bold"), text_color=TEXT_LIGHT, cursor="hand2")
            sil.pack(side="right")
            sil.bind("<Button-1>", lambda e, k=klasor: self.docs_klasor_cikar(k))
            if dosyalar:
                gosterilen = "\n".join(_("• {ad}  ({n} parça)").format(ad=ad, n=p) + self._docs_ozet_satiri(y)
                                        for ad, p, y in dosyalar[:8])
                if len(dosyalar) > 8: gosterilen += _("\n… ve {n} dosya daha").format(n=len(dosyalar) - 8)
            else:
                gosterilen = _("Henüz indekslenmedi.") if os.path.isdir(klasor) else _("⚠ Klasör bu bilgisayarda yok.")
            atlanan = [(k, n) for k, n in rag.atlanan_veri_setleri if k.startswith(klasor + os.sep)]
            if atlanan:
                gosterilen += _("\n⏭ Veri seti sayılıp atlandı: {liste}").format(
                    liste=", ".join(f"{os.path.relpath(k, klasor)} ({n})" for k, n in atlanan[:4]))
            ctk.CTkLabel(kart, text=gosterilen, font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w",
                         justify="left", wraplength=450).pack(fill="x", padx=12, pady=(0, 8))

    def _docs_ozet_satiri(self, yol):
        """"📋 Genel bakış"ta hazırlanan kısa özet varsa dosyanın altında gösterilir (yeni model çağrısı yapmaz)."""
        try:
            kart = (genel_bakis.kayitli_kart(yol, ceviri.dil())
                    or genel_bakis.kayitli_kart(yol, "tr" if ceviri.dil() == "en" else "en"))
        except Exception:
            kart = None
        ozet = (kart or {}).get("ozet") or ""
        return f"\n   ↳ {ozet if len(ozet) <= 110 else ozet[:107] + '…'}" if ozet else ""

    def _docs_kart(self, baslik):
        kart = ctk.CTkFrame(self.docs_scroll, fg_color=TAB_BG_INACTIVE, corner_radius=10)
        kart.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(kart, text=baslik, font=("Arial", 12, "bold"), text_color=TEXT_COLOR,
                     anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        return kart

    def _docs_arkada(self, is_, hep=False):
        """Silme gibi işleri arka planda yapar, bitince listeyi yeniler. hep: indeksleme sürerken de çalışır."""
        if self._indeksleniyor and not hep: return
        def calis():
            try: is_()
            except Exception as e: self.after(0, lambda m=f"❌ {e}": self.docs_durum.configure(text=m))
            finally: self.after(0, self.docs_listeyi_yenile)
        threading.Thread(target=calis, daemon=True).start()

    def web_guncelleme_dongusu(self):
        if rag.web_listesi() and not self._indeksleniyor:
            def calis():
                try:
                    s = rag.web_guncelle()
                    if s["degisen"] or s["hatali"]:
                        mesaj = _("🌐 Web sayfaları güncellendi") + (f": {', '.join(s['degisen'])}" if s["degisen"] else "")
                        if s["hatali"]: mesaj += _("  ·  ⚠ {n} sayfaya ulaşılamadı").format(n=len(s['hatali']))
                        self.after(0, lambda: (self.docs_listeyi_yenile(), self.docs_durum.configure(text=mesaj)))
                except Exception as e:
                    log.warning(f"Web güncelleme: {e}")
            threading.Thread(target=calis, daemon=True).start()
        self.after(6 * 3600_000, self.web_guncelleme_dongusu)

    def docs_web_ekle(self):
        if self._indeksleniyor: return
        url = ctk.CTkInputDialog(text=_("Web sayfasının adresi (https://...):"), title=_("Dodi: web sayfası ekle")).get_input()
        if not url or not url.strip(): return
        self._indeksleniyor = True
        self.docs_indeks_btn.configure(state="disabled", text=_("⏳ Ekleniyor..."))
        def durum(m): self.after(0, lambda: self.docs_durum.configure(text=m))
        def calis():
            try:
                s = rag.web_ekle(url.strip(), durum)
                mesaj = _("✅ Eklendi: {baslik} ({parca} parça)").format(baslik=s['baslik'], parca=s['parca'])
            except Exception as e:
                mesaj = _("❌ Sayfa eklenemedi: {e}").format(e=e)
            def bitti():
                self._indeksleniyor = False
                self.docs_indeks_btn.configure(state="normal", text=_("🔄  İndeksle"))
                self.docs_listeyi_yenile()
                self.docs_durum.configure(text=mesaj)
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()

    def docs_klasor_ekle(self):
        def secildi(klasor):
            if klasor:
                rag.klasor_ekle(klasor)
                self.izleyici.baslat()
                self.docs_listeyi_yenile()
                self.docs_indeksle()
        dosya_secici.klasor_sec(self, _("Dodi hangi klasörü okusun?"), secildi)

    def docs_dosya_ekle(self):
        """Seçilen dosyalar klasör indekslemesi sürerken de beklemeden okunur."""
        def secildi(yollar):
            if not yollar: return
            def durum(m): self.after(0, lambda: self.docs_durum.configure(text=m))
            def calis():
                try:
                    s = rag.dosya_ekle(list(yollar), lambda i, n, ad: durum(f"⏳ {i}/{n}: {ad}"))
                    mesaj = _("✅ {n} dosya eklendi.").format(n=s["eklenen"])
                    if s["hatali"]:
                        mesaj += _("\n⚠ Okunamayan: {liste}").format(liste=", ".join(ad for ad, _h in s["hatali"][:5]))
                except Exception as e:
                    mesaj = f"❌ {e}"
                self.after(0, lambda: (self.docs_listeyi_yenile(), self.docs_durum.configure(text=mesaj)))
            threading.Thread(target=calis, daemon=True).start()
        desenler = [(_("Belgeler"), [f"*{u}" for u in sorted(rag.DESTEKLENEN)])]
        dosya_secici.dosyalar_sec(self, _("Dodi hangi dosyaları okusun?"), secildi, desenler=desenler)

    def docs_klasor_cikar(self, klasor):
        def calis():
            try: rag.klasor_cikar(klasor)
            finally:
                self.after(0, self.docs_listeyi_yenile)
                self.after(0, self.izleyici.baslat)
        threading.Thread(target=calis, daemon=True).start()

    def docs_indeksle(self, otomatik=False):
        """otomatik=True: klasör izleyicisinden ya da açılıştan geldi; değişiklik yoksa sessiz kalır."""
        if self._indeksleniyor:
            if otomatik: self._tekrar_indeksle = True     # bitince bir tur daha
            return
        self._indeksleniyor = True
        self._tekrar_indeksle = False
        self.docs_indeks_btn.configure(state="disabled", text=_("⏳ İndeksleniyor..."))
        def ilerleme(sira, toplam, ad):
            self.after(0, lambda: self.docs_durum.configure(text=f"⏳ {sira}/{toplam}: {ad}"))
        def calis():
            try:
                sonuc = rag.indeksle(ilerleme)
                mesaj = _("✅ {eklenen} dosya eklendi/güncellendi, {silinen} silindi, {degismeyen} değişmedi. Toplam {parca} "
                          "parça.").format(**{k: sonuc[k] for k in ("eklenen", "silinen", "degismeyen", "parca")})
                if sonuc["hatali"]:
                    mesaj += _("\n⚠ Okunamayan: {liste}").format(liste=", ".join(ad for ad, _h in sonuc["hatali"][:5]))
                if otomatik and not (sonuc["eklenen"] or sonuc["silinen"]):
                    mesaj = None                                  # değişiklik yok: sessiz kal
                elif otomatik:
                    mesaj = _("🔁 Otomatik: ") + mesaj[2:]
            except Exception as e:
                mesaj = f"❌ {e}"
            def bitti():
                self._indeksleniyor = False
                self.docs_indeks_btn.configure(state="normal", text=_("🔄  İndeksle"))
                self.docs_listeyi_yenile()
                if mesaj: self.docs_durum.configure(text=mesaj)
                if self._tekrar_indeksle:
                    self.after(1000, lambda: self.docs_indeksle(otomatik=True))
            self.after(0, bitti)
        threading.Thread(target=calis, daemon=True).start()
