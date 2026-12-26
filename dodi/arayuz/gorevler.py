"""Görevler sekmesi: uzun görevlerin alt ajanları canlı izlenir, iptal edilir, sürdürülür; rapor ve sadakat puanı okunur."""
import logging
import threading

import customtkinter as ctk

from dodi import gorevler, kaynak_ac, olcum_panosu, rag, sohbetler
from dodi.arayuz.ceviri import _
from dodi.arayuz.tema import (ACCENT_COLOR, ACCENT_YAZI, BASARI, BORDER, HOVER, SOLUK_YAZI, TAB_BG_INACTIVE, TEHLIKE,
                              TEXT_COLOR, TEXT_LIGHT, UYARI, WHITE_CARD)

log = logging.getLogger(__name__)

YENILEME = 700                 # ms; yalnızca sekme açıkken ve bir görev çalışırken
GOSTERILEN = 15
SIMGE = {"bekliyor": ("○", SOLUK_YAZI), "calisiyor": ("⏳", ACCENT_COLOR), "bitti": ("✓", BASARI), "hata": ("✕", TEHLIKE)}


def sadakat_rengi(puan):
    return BASARI if puan >= 0.9 else UYARI if puan >= 0.7 else TEHLIKE


class GorevlerMixin:
    def init_tasks_ui(self):
        self.tasks_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self._gorev_imza = None
        self._gorev_acik = set()                    # ayrıntısı açık kartlar
        ust = ctk.CTkFrame(self.tasks_frame, fg_color="transparent")
        ust.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(ust, text=_("🧩 Görevler"), font=("Arial", 16, "bold"), text_color=TEXT_COLOR).pack(side="left")
        self.pano_btn = self._gorev_dugmesi(ust, _("📊  Değerlendirme panosu"), self.olcum_panosu_ac)
        self.pano_btn.pack(side="right")
        satir = ctk.CTkFrame(self.tasks_frame, fg_color="transparent")
        satir.pack(fill="x", pady=(0, 8))
        self.gorev_entry = ctk.CTkEntry(satir, placeholder_text=_("Uzun bir iş yaz: bütün belgelerimdeki son tarihleri çıkar"),
                                        height=36, corner_radius=10, fg_color=WHITE_CARD, border_color=BORDER,
                                        border_width=1, text_color=TEXT_COLOR)
        self.gorev_entry.pack(side="left", expand=True, fill="x", padx=(0, 8))
        self.gorev_entry.bind("<Return>", lambda e: self.gorev_baslat())
        ctk.CTkButton(satir, text=_("Başlat"), width=80, height=36, corner_radius=10, fg_color=ACCENT_COLOR,
                      text_color=ACCENT_YAZI, command=self.gorev_baslat).pack(side="right")
        self.tasks_scroll = ctk.CTkScrollableFrame(self.tasks_frame, fg_color="transparent")
        self.tasks_scroll.pack(expand=True, fill="both")
        ctk.CTkLabel(self.tasks_frame, text=_("🔒 Alt ajanlar yerel modelle, sırayla çalışır; belgelerin internete gitmez."),
                     font=("Arial", 10, "italic"), text_color=TEXT_LIGHT, anchor="w").pack(fill="x", pady=(5, 0))
        gorevler.bitince(lambda g: self.after(0, self._gorev_bitti, g))
        self.gorevleri_yenile()
        self.after(YENILEME, self._gorev_dongusu)

    def _gorev_dugmesi(self, ana, yazi, komut, renk=TEXT_COLOR):
        return ctk.CTkButton(ana, text=yazi, width=60, height=26, corner_radius=10, font=("Arial", 11), fg_color=WHITE_CARD,
                             text_color=renk, border_width=1, border_color=BORDER, hover_color=HOVER, command=komut)

    # ---------------------------------------------------------------- işlemler
    def gorev_baslat(self):
        from dodi import dil
        istek = self.gorev_entry.get().strip()
        if not istek:
            return
        if not rag.indeks_durumu():
            return self._gorev_uyarisi(_("Önce 📚 Belgeler sekmesinden bir klasör ekle."))
        self.gorev_entry.delete(0, "end")
        dil.ayarla(dil.cevap_dili(istek, dil.su_an()))
        gorevler.baslat(istek)
        self.gorevleri_yenile()

    def _gorev_uyarisi(self, metin):
        self._gorev_imza = None
        for w in self.tasks_scroll.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.tasks_scroll, text=metin, text_color=UYARI, wraplength=420).pack(pady=20)

    def _gorev_bitti(self, g):
        """Rapor, görevin başlatıldığı sohbete yazılır; o sohbet ekrandaysa hemen görünür."""
        metin = gorevler.bitti_metni(g)
        if g["sohbet"] and sohbetler.acik_mi():
            try:
                sohbetler.ekle(g["sohbet"], "dodi", metin)
            except (KeyError, ValueError):
                log.info("Görevin sohbeti silinmiş; rapor Görevler sekmesinde")
        if g["sohbet"] == self.aktif_sohbet:
            self.add_message(metin)
        self.gorevleri_yenile()

    def _gorev_islem(self, f, kimlik):
        try:
            f(kimlik)
        except (KeyError, ValueError) as e:
            log.warning("Görev işlemi yapılamadı: %s", e)
        self.gorevleri_yenile()

    def olcum_panosu_ac(self):
        def calis():
            try:
                kaynak_ac.ac(olcum_panosu.yaz(), "")
            except Exception as e:
                log.exception("Pano açılamadı")
                hata = str(e)
                self.after(0, lambda: self._gorev_uyarisi(_("Pano açılamadı: {e}").format(e=hata)))
        threading.Thread(target=calis, daemon=True).start()

    # ---------------------------------------------------------------- görünüm
    def _gorev_dongusu(self):
        if self.tasks_frame.winfo_ismapped() and gorevler._calisan:
            self.gorevleri_yenile()
        self.after(YENILEME, self._gorev_dongusu)

    def gorevleri_yenile(self):
        """Yalnızca bir şey değiştiyse yeniden çizer: kaydırma yeri ve tıklamalar bozulmasın."""
        liste = gorevler.listele()[:GOSTERILEN]
        imza = [(g["id"], g["durum"], g["asama"], [a["durum"] for a in g["adimlar"]], g["id"] in self._gorev_acik)
                for g in liste]
        if imza == self._gorev_imza:
            return
        self._gorev_imza = imza
        for w in self.tasks_scroll.winfo_children():
            w.destroy()
        if not liste:
            ctk.CTkLabel(self.tasks_scroll, text=_("Henüz görev yok. Yukarıya uzun bir iş yaz ya da sohbette "
                                                   "\"arka planda ... araştır\" de."),
                         font=("Arial", 12, "italic"), text_color=TEXT_LIGHT, wraplength=400).pack(pady=30)
        for g in liste:
            self._gorev_karti(g)

    def _gorev_karti(self, g):
        kart = ctk.CTkFrame(self.tasks_scroll, fg_color=WHITE_CARD, corner_radius=12, border_width=1, border_color=BORDER)
        kart.pack(fill="x", pady=(0, 8), padx=2)
        ctk.CTkLabel(kart, text=g["istek"], font=("Arial", 13, "bold"), text_color=TEXT_COLOR, anchor="w", justify="left",
                     wraplength=440).pack(fill="x", padx=12, pady=(10, 2))
        calisiyor, (biten, toplam) = g["durum"] not in gorevler.BITMIS, gorevler.ilerleme(g)
        bilgi = ctk.CTkFrame(kart, fg_color="transparent")
        bilgi.pack(fill="x", padx=12)
        ctk.CTkLabel(bilgi, text=self._gorev_durumu(g, biten, toplam), font=("Arial", 11), text_color=TEXT_LIGHT,
                     anchor="w", justify="left", wraplength=300).pack(side="left")
        if g["sadakat"] is not None:
            ctk.CTkLabel(bilgi, text=_("Sadakat %{puan}").format(puan=gorevler.yuzde(g["sadakat"])),
                         font=("Arial", 11, "bold"), text_color=sadakat_rengi(g["sadakat"])).pack(side="right")
        if calisiyor and toplam:
            cubuk = ctk.CTkProgressBar(kart, height=6)
            cubuk.pack(fill="x", padx=12, pady=(4, 0))
            cubuk.set(biten / toplam)
        acik = calisiyor or g["id"] in self._gorev_acik
        if acik:
            self._gorev_adimlari(kart, g)
            if g["rapor"]:
                rapor = ctk.CTkTextbox(kart, height=230, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, wrap="word",
                                       font=("Arial", 12), corner_radius=8)
                rapor.insert("1.0", g["rapor"])
                rapor.configure(state="disabled")
                rapor.pack(fill="x", padx=12, pady=(6, 0))
        dugmeler = ctk.CTkFrame(kart, fg_color="transparent")
        dugmeler.pack(fill="x", padx=12, pady=(6, 10))
        if calisiyor:
            self._gorev_dugmesi(dugmeler, _("⏹ İptal"), lambda: self._gorev_islem(gorevler.iptal, g["id"]), TEHLIKE).pack(side="left")
            return
        self._gorev_dugmesi(dugmeler, _("▴ Kapat") if acik else _("▾ Rapor ve adımlar"),
                            lambda: self._gorev_ac_kapa(g["id"])).pack(side="left")
        if g["durum"] != "bitti":
            self._gorev_dugmesi(dugmeler, _("▶ Sürdür"), lambda: self._gorev_islem(gorevler.devam, g["id"]),
                                ACCENT_COLOR).pack(side="left", padx=6)
        sil = self._gorev_dugmesi(dugmeler, "🗑", None, SOLUK_YAZI)
        def sil_tikla():
            if sil.cget("text") == _("sil?"):                  # ikinci tık: gerçekten sil
                return self._gorev_islem(gorevler.sil, g["id"])
            sil.configure(text=_("sil?"), text_color=TEHLIKE)
            self.after(3000, lambda: sil.winfo_exists() and sil.configure(text="🗑", text_color=SOLUK_YAZI))
        sil.configure(command=sil_tikla)
        sil.pack(side="right")

    def _gorev_durumu(self, g, biten, toplam):
        asama = {"plan": _("⏳ İş alt ajanlara bölünüyor..."), "rapor": _("⏳ Rapor yazılıyor..."),
                 "denetim": _("⏳ Rapor belgelerle karşılaştırılıyor...")}
        if g["durum"] == "calisiyor":
            return asama.get(g["asama"]) or _("⏳ {biten}/{toplam} alt ajan bitti").format(biten=biten, toplam=toplam)
        return {"sirada": _("🕓 Sırada"), "bitti": _("✅ Bitti · {n} alt ajan · {sure} sn").format(n=toplam, sure=round(g["sure"])),
                "hata": "❌ " + g["hata"], "iptal": _("⏹ İptal edildi · {biten}/{toplam}").format(biten=biten, toplam=toplam),
                "yarim": _("⏸ Yarım kaldı · {biten}/{toplam}").format(biten=biten, toplam=toplam)}[g["durum"]]

    def _gorev_adimlari(self, kart, g):
        for a in g["adimlar"]:
            simge, renk = SIMGE[a["durum"]]
            satir = ctk.CTkFrame(kart, fg_color="transparent")
            satir.pack(fill="x", padx=12, pady=(3, 0))
            ctk.CTkLabel(satir, text=simge, width=20, text_color=renk, font=("Arial", 12, "bold")).pack(side="left", anchor="n")
            sonuc = ""
            if a["durum"] == "bitti":
                sonuc = _("{n} bulgu").format(n=len(a["bulgular"]))
                if a["elenen"]:
                    sonuc += _(" · {n} elendi").format(n=len(a["elenen"]))
                sonuc += f" · {a['sure']:.0f}s"
            ctk.CTkLabel(satir, text=sonuc, font=("Arial", 10), text_color=TEXT_LIGHT).pack(side="right", anchor="n")
            # "bütün belgeler" işlerinde görev metni her adımda aynı: belge adı yeter
            yazi = a["belge"] if a["belge"] and a["gorev"] == g["istek"] else a["gorev"] + (f"  ({a['belge']})" if a["belge"] else "")
            for ek in (a["not"], a["hata"]):
                yazi += f"\n{ek}" if ek else ""
            ctk.CTkLabel(satir, text=yazi, font=("Arial", 11), text_color=TEXT_COLOR, anchor="w", justify="left",
                         wraplength=330).pack(side="left", fill="x", expand=True)

    def _gorev_ac_kapa(self, kimlik):
        self._gorev_acik ^= {kimlik}
        self.gorevleri_yenile()
