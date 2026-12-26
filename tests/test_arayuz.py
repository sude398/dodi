"""Arayüz duman testi: gerçek pencereyi açar, her sekmeyi dolaşır, ekranda beklenen yazıları arar.
Google, Gmail ve hava durumu sahte veriyle değiştirilir; kullanıcı verisine dokunulmaz.
Ekranda pencere açtığı için sadece istenince çalışır:  DODI_ARAYUZ_TEST=1 python -m pytest -m arayuz"""
import os
import traceback

import pytest

pytestmark = pytest.mark.arayuz


class Sahte:
    def __init__(self, deger):
        self.deger = deger

    def invoke(self, args):
        return self.deger


MAIL = ("===DODI_MAIL_AYIRICI===\nID: abc123\nTarih: 17/12 09:30\nKimden: Prof. Kaya <kaya@uni.example>\n"
        "Konu: Proje teslim tarihi\nIcerik: Teslim 9 Ocak'a ertelendi.\nOkunmamis: True\nYildizli: False\nEk: True")


@pytest.fixture(autouse=True)
def _google_yok(monkeypatch):
    """Hiçbir pencere testi gerçek Gmail'e ya da takvime gitmez: Google izni dolmuşsa giriş sayfası açılıp test takılıyordu."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))


def _yazilar(w):
    sonuc = []
    try:
        sonuc.append(str(w.cget("text")))
    except Exception:
        pass
    for c in w.winfo_children():
        sonuc += _yazilar(c)
    return sonuc


def yazilar(w):
    return " | ".join(t for t in _yazilar(w) if t.strip())


def test_tum_sekmeler_acilir_ve_icerik_gorunur(veri, monkeypatch):
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import rag
    from dodi.araclar import hava

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setenv("WEATHER_API_KEY", "sahte")
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(MAIL))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date",
                        Sahte([{"etkinlik": "Diş hekimi", "tarih": "2026-12-17T15:00:00+03:00", "id": "e1"}]))
    monkeypatch.setattr(hava, "havayi_getir",
                        lambda sehir, key, dil="tr": {"basarili": True, "sehir": sehir, "sicaklik": 7.4, "durum": "Bulutlu"})
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, kontroller = [], []
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    def bekle(ad, alan, *parcalar):
        metin = yazilar(alan())
        kontroller.append((ad, [p for p in parcalar if p not in metin]))

    def mesaj_gonder():
        app.show_tab("Chat")
        app.chat_entry.insert(0, "not al: duman testi notu 7731")
        app.send_message()

    adim(300, app.toggle_window)
    for i, sekme in enumerate(["Chat", "Calendar", "Notes", "Mail", "Docs"]):
        adim(800 + i * 400, lambda s=sekme: app.show_tab(s))
    adim(4000, lambda: bekle("mail", lambda: app.mail_scroll, "Proje teslim tarihi", "Prof. Kaya"))
    adim(4000, lambda: bekle("takvim", lambda: app.calendar_frame, "Diş hekimi", "15:00"))
    adim(4000, lambda: bekle("hava", lambda: app.top_weather_label, "İstanbul: 7°C"))
    adim(4200, mesaj_gonder)
    adim(11000, lambda: (app.show_tab("Notes"), app.notes_yenile()))
    adim(12000, lambda: bekle("sohbet", lambda: app.chat_area, "duman testi notu 7731"))
    adim(12000, lambda: bekle("notlar", lambda: app.notes_frame, "7731"))
    adim(12500, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert [ad for ad, _ in kontroller] == ["mail", "takvim", "hava", "sohbet", "notlar"]
    assert all(not eksik for _, eksik in kontroller), kontroller
    assert any("7731" in metin for _, metin in rag.notlari_getir())


def test_gorevler_sekmesi_canli_gorev_iptal_ve_rapor(veri, monkeypatch):
    """Çalışan görev ilerlemesiyle, biten görev sadakat puanı ve raporuyla görünür; İptal düğmesi görevi durdurur."""
    import threading
    import customtkinter as ctk
    from dodi import ayarlar, gorevler as G
    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setattr(G, "_dinleyiciler", [])
    ayarlar.kaydet(kurulum_tamam=True)
    biten, calisan = G.olustur("biten iş"), G.olustur("süren iş")
    adim = {**G._adim(1, "depozitoyu bul"), "durum": "bitti", "bulgular": ["a", "b"], "elenen": [{"metin": "x", "neden": "yok"}]}
    biten.update(durum="bitti", adimlar=[adim], sadakat=0.94, rapor="Depozito 37.000 TL [1]")
    calisan.update(durum="calisiyor", asama="arastirma", adimlar=[adim, G._adim(2, "kirayı bul")])
    G._kaydet(biten), G._kaydet(calisan)
    G._calisan[calisan["id"]] = threading.Event()
    from dodi.arayuz.uygulama import DodiApp
    app, d, hatalar = DodiApp(), {}, []
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def dugmeye_bas(w, yazi):
        for c in w.winfo_children():
            if isinstance(c, ctk.CTkButton) and c.cget("text") == yazi:
                c.invoke()
                return True
            if dugmeye_bas(c, yazi):
                return True
        return False
    app.after(800, lambda: (app.show_tab("Tasks"), app._gorev_ac_kapa(biten["id"])))
    app.after(1600, lambda: d.update(yazi=yazilar(app.tasks_frame), basildi=dugmeye_bas(app.tasks_scroll, "⏹ İptal")))
    app.after(2200, app.kapat)
    try:
        app.mainloop()
        assert not hatalar, hatalar[0]
        for parca in ("süren iş", "1/2 alt ajan bitti", "Sadakat %94", "2 bulgu · 1 elendi", "kirayı bul"):
            assert parca in d["yazi"], (parca, d["yazi"])
        assert d["basildi"] and G._calisan[calisan["id"]].is_set()
    finally:
        G._calisan.pop(calisan["id"], None)


def test_hey_dodi_pencereyi_acar_komutu_gonderir_sesli_cevaplar(veri, monkeypatch):
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import rag, ses, uyandirma

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.delenv("DODI_HEY_DODI", raising=False)
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    okunan, durum = [], {}
    monkeypatch.setattr(ses, "oku", okunan.append)
    monkeypatch.setattr(ses, "_whisper_al", lambda: None)

    class SahteDinleyici:
        def __init__(self, uyandi, komut, hata):
            self.uyandi, self.komut = uyandi, komut
            durum["dinleyici"] = self
        def baslat(self):
            return self
        def durdur(self):
            durum["durdu"] = True
        def duraklat(self, evet=True):
            pass
    monkeypatch.setattr(uyandirma, "Dinleyici", SahteDinleyici)
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar = []
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    adim(300, app.hey_dodi_degistir)                                      # 👂 (pencere hâlâ simge)
    adim(600, lambda: durum["dinleyici"].uyandi())                        # "Hey Dodi"
    # uyanma olayı after(0) ile kuyruğa girer; kontrol de kuyruğa girsin ki ondan sonra çalışsın
    adim(900, lambda: app.after(0, lambda: durum.update(acik=app.is_expanded, sekme=app.chat_frame.winfo_ismapped())))
    adim(1000, lambda: durum["dinleyici"].komut("not al: hey dodi notu 5512"))

    def bitince_kapat(kalan=60):                                          # cevap bitip okunana kadar bekle (en çok ~18 sn)
        if okunan or not kalan:
            durum.update(sohbet=yazilar(app.chat_area))
            return app.destroy()
        app.after(300, bitince_kapat, kalan - 1)
    adim(1500, bitince_kapat)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert durum["acik"] and durum["sekme"]
    assert "hey dodi notu 5512" in durum["sohbet"] and '"Hey Dodi" açık' in durum["sohbet"]
    assert any("5512" in metin for _, metin in rag.notlari_getir())
    assert okunan, "sesle sorulan sorunun cevabı sesli okunmalı"
    assert durum.get("durdu") and uyandirma.ayar_acik() is True        # kapanışta mikrofon bırakıldı, seçim kaydedildi


def test_ilk_acilis_kurulum_penceresi(veri, monkeypatch, tmp_path):
    """İlk açılışta kurulum penceresi çıkar; dil ve anahtar kaydedilir, ikinci açılışta pencere çıkmaz."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    import dodi.arayuz.ayarlar as ayar_arayuzu
    from dodi import ayarlar, dil, saglik

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setenv("GROQ_API_KEY", "eski")                     # env_yaz değiştirir; test sonunda geri gelir
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    (tmp_path / ".env").write_text("# deneme\nGROQ_API_KEY=\n")
    monkeypatch.setattr(ayarlar, "ENV_YOLU", str(tmp_path / ".env"))
    monkeypatch.setattr(saglik, "KOK", str(tmp_path))
    monkeypatch.setattr(ayar_arayuzu, "KOK", str(tmp_path))
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    def doldur():
        p = app._ayar_penceresi
        durum["baslik"] = p.title()
        durum["yazilar"] = yazilar(p)
        app._ayar_dil.set("English"); app._dil_kaydet("en")
        app._ayar_girdileri["GROQ_API_KEY"].insert(0, "gsk_deneme123")
        app._ayar_kaydet_kapat()                                   # "Başla" düğmesi

    adim(2500, doldur)
    adim(5000, lambda: durum.update(kontrol=yazilar(app._kontrol_kutusu) if app._kontrol_kutusu.winfo_exists() else ""))
    adim(5200, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert durum["baslik"] == "Dodi: hoş geldin" and "Konuşma dili" in durum["yazilar"]
    assert "GROQ_API_KEY=gsk_deneme123" in (tmp_path / ".env").read_text()
    assert "# deneme" in (tmp_path / ".env").read_text()                      # diğer satırlar korunur
    assert ayarlar.al("dil") == "en" and ayarlar.al("kurulum_tamam") is True and dil.su_an() == "en"
    dil.ayarla("tr")


def test_ayarlarda_siralayici_indirilir_ve_kapatilir(veri, monkeypatch, tmp_path):
    """Model yokken indirme düğmesi, inince açma/kapama anahtarı görünür; anahtar ayara yazılır."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import ayarlar, siralayici

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    monkeypatch.setattr(siralayici, "KLASOR", str(tmp_path))

    def indir(ilerleme):
        ilerleme(50)
        for ad in siralayici.DOSYALAR:
            (tmp_path / ad).write_bytes(b"x")
    monkeypatch.setattr(siralayici, "indir", indir)
    ayarlar.kaydet(kurulum_tamam=True)
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    adim(1500, app.ayarlar_ac)
    adim(2300, lambda: durum.update(once=yazilar(app._sirala_kutu)))
    adim(2400, lambda: app._sirala_btn.invoke())
    adim(3200, lambda: durum.update(sonra=yazilar(app._sirala_kutu)))
    adim(3300, lambda: app._sirala_kutu.winfo_children()[0].toggle())
    adim(3500, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert "İndir (131 MB)" in durum["once"] and "Bulunan parçaları yeniden sırala" in durum["sonra"]
    assert ayarlar.al("siralayici") is False


def test_ayarlarda_hafiza_projeleri(veri, monkeypatch):
    """Ayarlar → Hafıza: projeler gruplu görünür; açılır, taşınır, silinir, proje adlandırılır."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import hafiza, rag

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    monkeypatch.setattr(rag, "_gom", lambda m: (_ for _ in ()).throw(rag.OllamaYok("kapalı")))
    kahve = hafiza.ekle("Kahvesini sütsüz içer", tahmin=False)
    hafiza.ekle("Arayüz CustomTkinter ile", proje="Dodi")
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    adim(1500, app.ayarlar_ac)
    adim(2500, lambda: durum.update(kapali=yazilar(app._hafiza_liste)))
    adim(2700, lambda: app._hafiza_ac_kapa("Dodi"))
    adim(2900, lambda: durum.update(acik=yazilar(app._hafiza_liste)))
    adim(3100, lambda: app._hafiza_tasi(kahve["id"], "Dodi"))
    adim(3300, lambda: monkeypatch.setattr(app, "_hafiza_sor", lambda *a: "Asistan"))
    adim(3400, lambda: app._hafiza_proje_adlandir("Dodi"))
    adim(3600, lambda: durum.update(son=yazilar(app._hafiza_liste)))
    adim(3800, lambda: app._hafiza_sil(kahve["id"]))
    adim(4200, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert "📁 Genel" in durum["kapali"] and "📁 Dodi" in durum["kapali"] and "CustomTkinter" not in durum["kapali"]
    assert "CustomTkinter" in durum["acik"]
    assert "📁 Asistan" in durum["son"] and "Kahvesini sütsüz içer" in durum["son"]
    assert [k["metin"] for k in hafiza.kayitlar()] == ["Arayüz CustomTkinter ile"]
    assert hafiza.projeler() == [hafiza.GENEL, "Asistan"]


def test_not_defteri(veri, monkeypatch):
    """Notlar: not defterine yazılır, Ctrl+S ile kaydedilir, kart olarak görünür; temizle + geri al çalışır."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import rag

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    monkeypatch.setattr(rag, "_gom", lambda m: [[0.1] * 8 for _ in m])
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    def yaz_kaydet():
        app.prompt_new_note()
        app._not_ipucu_gizle()
        app.not_alani.insert("1.0", "dolap şifresi 4821")
        durum["kisayol"] = bool(app.not_alani._textbox.bind("<Control-s>"))
        app.not_kaydet()

    def temizle_geri_al():
        app.not_alani.insert("1.0", "silinecek mi")
        app._not_temizle()
        durum["temiz"] = app.not_metni()
        app._not_duzen("<<Undo>>")
        durum["geri"] = app.not_metni()

    adim(1500, yaz_kaydet)
    adim(3500, lambda: durum.update(kartlar=yazilar(app.notes_scroll), alan=app.not_metni()))
    adim(3700, temizle_geri_al)
    adim(3900, lambda: (app._not_kucult(), durum.update(gizli=not app._not_govde.winfo_ismapped()), app._not_kucult()))
    adim(4200, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert [m for _, m in rag.notlari_getir()] == ["dolap şifresi 4821"]
    assert "dolap şifresi 4821" in durum["kartlar"] and durum["alan"] == ""
    assert durum["temiz"] == "" and durum["geri"] == "silinecek mi"
    assert durum["gizli"] and durum["kisayol"]


def test_sohbet_gecmisi_paneli(veri, monkeypatch):
    """Mesajlar kaydedilir; ☰ panelde görünür; yeni sohbet ekranı temizler; eski sohbet açılınca mesajlar ve
    Groq'un kısa hafızası geri gelir, yazılan yeni mesaj aynı sohbete eklenir."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import beyin, sohbetler

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.delenv("DODI_SOHBET_KAYDET", raising=False)
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    import dodi.arayuz.sohbet as sohbet_arayuzu
    monkeypatch.setattr(sohbet_arayuzu, "dodi_cevap_akisi", lambda q, durum=None: iter([f"cevap: {q}"]))
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    def gonder(metin):
        app.chat_entry.insert(0, metin)
        app.send_message()

    adim(1500, lambda: gonder("depozito ne kadar"))
    adim(2500, lambda: durum.update(ilk=app.aktif_sohbet))
    adim(2600, app.yeni_sohbet)
    adim(2700, lambda: gonder("dişçi cuma"))
    adim(3700, app.gecmis_ac_kapa)
    adim(4200, lambda: durum.update(panel=yazilar(app.gecmis_liste), genislik=app.winfo_width()))
    adim(4300, lambda: app.sohbet_ac(durum["ilk"]))
    adim(4600, lambda: durum.update(ekran=yazilar(app.chat_area), groq=list(beyin.sohbet_gecmisi),
                                     baslik=app.sohbet_basligi.cget("text")))
    adim(4700, lambda: gonder("peki ne zaman ödenir"))
    adim(5700, app.gecmis_ac_kapa)
    adim(6000, lambda: durum.update(kapali_genislik=app.winfo_width()))
    adim(6100, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert "depozito ne kadar" in durum["panel"] and "dişçi cuma" in durum["panel"] and "Bugün" in durum["panel"]
    assert "cevap: depozito ne kadar" in durum["ekran"] and "dişçi" not in durum["ekran"]
    assert durum["groq"] == [("user", "depozito ne kadar"), ("assistant", "cevap: depozito ne kadar")]
    assert durum["baslik"] == "depozito ne kadar"
    assert [m["metin"] for m in sohbetler.yukle(durum["ilk"])["mesajlar"]] == [
        "depozito ne kadar", "cevap: depozito ne kadar", "peki ne zaman ödenir", "cevap: peki ne zaman ödenir"]
    assert len(sohbetler.listele()) == 2
    assert durum["genislik"] > durum["kapali_genislik"]


def test_ingilizce_arayuz(veri, monkeypatch):
    """Arayüz dili English iken sekmeler, sohbet ve ayarlar İngilizce görünür; mail sekmeleri yine çalışır."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi.arayuz import ceviri

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setattr(ceviri, "_dil", "en")
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(MAIL))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    adim(800, lambda: durum.update(ana=yazilar(app)))
    adim(900, lambda: app.show_tab("Calendar"))
    adim(1300, lambda: durum.update(takvim=yazilar(app.calendar_frame)))
    adim(1400, lambda: app.show_tab("Mail"))
    adim(1500, lambda: app.mail_tabs.set("Unread"))
    adim(1600, lambda: durum.update(sekme=app._mail_sekmesi()))
    adim(1700, app.ayarlar_ac)
    adim(2400, lambda: durum.update(ayarlar=yazilar(app._ayar_penceresi)))
    adim(2500, lambda: app._ayar_penceresi.destroy())
    adim(2600, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    for parca in ("💬 Chat", "🗓 Calendar", "📄 Notes", "📚 Docs", "Your personal assistant", "＋  New chat"):
        assert parca in durum["ana"], parca
    assert "Sohbet" not in durum["ana"]
    assert any(ay in durum["takvim"] for ay in ceviri.AYLAR["en"])
    assert durum["sekme"] == "Okunmamış"
    for parca in ("Welcome to Dodi", "Interface language", "Conversation language", "🧠 Memory", "Start"):
        assert parca in durum["ayarlar"], parca


def test_not_duzenle_ve_sabitle(veri, monkeypatch):
    """Karta tıklayınca not defterinde açılır, Kaydet aynı notu günceller; 📌 sabitlenen not en üstte durur."""
    import dodi.arayuz.mail as mail_arayuzu
    import dodi.arayuz.takvim as takvim_arayuzu
    from dodi import rag

    monkeypatch.setenv("DODI_BRIFING", "0")
    monkeypatch.setattr(mail_arayuzu, "get_emails_by_filter", Sahte(""))
    monkeypatch.setattr(takvim_arayuzu, "get_events_on_date", Sahte([]))
    monkeypatch.setattr(rag, "_gom", lambda m: [[0.1] * 8 for _ in m])
    eski = rag.not_ekle("eski not: süt al")
    rag.not_ekle("yeni not: kargo kodu 9911")
    from dodi.arayuz.uygulama import DodiApp

    app = DodiApp()
    hatalar, durum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def adim(gecikme, f):
        def calis():
            try:
                f()
            except Exception:
                hatalar.append(traceback.format_exc())
        app.after(gecikme, calis)

    def duzenle():
        app.show_tab("Notes")
        app.not_duzenle(eski, "eski not: süt al")
        durum["baslik"] = app._not_baslik.cget("text")
        app.not_alani.insert("end", ", ekmek al")
        app.not_kaydet()

    adim(1200, duzenle)
    adim(3000, lambda: app.not_sabitle(eski))
    adim(3300, lambda: durum.update(kartlar=yazilar(app.notes_scroll), alan=app.not_metni()))
    adim(3500, app.destroy)
    app.mainloop()

    assert not hatalar, "\n".join(hatalar)
    assert durum["baslik"].startswith("✎")
    metinler = [m for _, m in rag.notlari_getir()]
    assert metinler == ["eski not: süt al, ekmek al", "yeni not: kargo kodu 9911"]     # yeni not açılmadı
    assert durum["alan"] == ""
    assert durum["kartlar"].index("ekmek al") < durum["kartlar"].index("kargo kodu")    # sabit olan önce
    assert "📌" in durum["kartlar"]


def test_yakinlastirma_pencereyi_buyutur_ve_saklanir(veri, monkeypatch):
    from dodi import ayarlar
    monkeypatch.setenv("DODI_BRIFING", "0")
    from dodi.arayuz.uygulama import DodiApp
    app = DodiApp()
    monkeypatch.setattr(app, "update_weather", lambda *a: None)
    hatalar, olcum = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def olc(ad):
        olcum[ad] = (app.olcek, app.winfo_width(), app.winfo_height(), app.tab_buttons["Chat"].winfo_height())
    def adimlar(*isler):                       # sırayla: açılıştaki yoğunluk adımları birbirine yapıştırmasın
        if isler:
            isler[0]()
            app.after(4000, lambda: adimlar(*isler[1:]))
    app.after(6000, lambda: adimlar(
        lambda: (app.focus_force(), app.update(), olc("once"), olcum.update(kistirma=app._kistirma is not None), app.show_tab("Docs"),
                 app.event_generate("<Control-plus>"), app.event_generate("<Control-Button-4>"),
                 app.event_generate("<Control-Button-4>")),
        lambda: (app.focus_force(), app.update(), olc("buyuk"), app.event_generate("<Control-Key-0>")),
        lambda: (olc("sifir"), app.yakinlastir(1.3)),
        lambda: (olc("son"), app.kapat())))
    app.mainloop()
    import customtkinter as ctk
    ctk.set_widget_scaling(1.0)
    print(olcum)
    assert not hatalar, hatalar[0]
    assert olcum["buyuk"][0] == 1.2 and olcum["buyuk"][1] > olcum["once"][1] and olcum["buyuk"][3] > olcum["once"][3]
    assert abs(olcum["sifir"][1] - olcum["once"][1]) <= 4 and olcum["son"][0] == 1.3
    assert abs(olcum["son"][1] - 1.3 * olcum["once"][1]) <= 4
    assert ayarlar.al("olcek") == 1.3


def test_kistirma_pencereyi_degistirmeden_buyutur(veri, monkeypatch):
    from dodi import ayarlar
    monkeypatch.setenv("DODI_BRIFING", "0")
    ayarlar.kaydet(kurulum_tamam=True)
    from dodi.arayuz.uygulama import DodiApp
    app = DodiApp()
    hatalar, d = [], {}
    app.report_callback_exception = lambda *a: hatalar.append("".join(traceback.format_exception(*a)))

    def kistir(*olaylar):
        monkeypatch.setattr(app._kistirma, "oku", lambda: list(olaylar))
        app._kistirma_oku()
        app.update()

    def dene():
        app.update()
        d["once"] = (app.winfo_width(), app.winfo_height(), app.olcek)
        kistir(("basla", 1.0, 100, 200, 0, 0), ("surdur", 1.5, 100, 200, 0, 0), ("surdur", 2.0, 100, 200, 0, 0),
               ("bitir", 2.0, 100, 200, 0, 0))
        b = app._buyutec
        d["buyuk"] = (app.winfo_width(), app.winfo_height(), app.olcek)
        d["durum"] = (b.olcek, round(b.sol), round(b.ust), b.goruntu.size, len(set(b.goruntu.resize((40, 40)).getdata())))
        b.tuval.event_generate("<Button-5>")
        d["kaydi"] = b.ust
        if os.getenv("DODI_GORUNTU"):
            app.after(100, app.quit); app.mainloop()
            app._kistirma.goruntu(*d["once"][:2]).save(os.environ["DODI_GORUNTU"])
        kistir(("basla", 1.0, 9, 9, 0, 0), ("surdur", 0.5, 9, 9, 0, 0), ("bitir", 0.5, 9, 9, 0, 0))
        d["kapandi"] = app._buyutec is None
        kistir(("basla", 1.0, 9, 9, 0, 0), ("surdur", 3.0, 9, 9, 0, 0), ("bitir", 3.0, 9, 9, 0, 0))
        app._buyutec.tuval.event_generate("<Button-1>", x=5, y=5)
        app._buyutec.tuval.event_generate("<ButtonRelease-1>", x=5, y=5)
        d["tikla"] = app._buyutec.acik
        app.kapat()
    app.after(3000, dene)
    app.mainloop()
    assert not hatalar, hatalar[0]
    assert d["buyuk"] == d["once"]                       # pencere ve arayüz ölçeği aynı kaldı
    assert d["durum"][:3] == (2.0, 50, 100) and d["durum"][3] == d["once"][:2] and d["durum"][4] > 5
    assert d["kaydi"] > 100 and d["kapandi"] and not d["tikla"]


@pytest.mark.parametrize("olcek", [1.0, 1.55])
def test_profil_resmi_her_olcekte_kesilmeden_gorunur(veri, monkeypatch, olcek):
    from dodi import ayarlar
    monkeypatch.setenv("DODI_BRIFING", "0")
    ayarlar.kaydet(kurulum_tamam=True, olcek=olcek)
    from dodi.arayuz.uygulama import DodiApp
    app = DodiApp()
    d = {}

    def olc():
        p = app._profil_penceresi
        etiket = p.winfo_children()[0]
        d.update(pencere=(p.winfo_width(), p.winfo_height()), gereken=(p.winfo_reqwidth(), p.winfo_reqheight()),
                 resim=app._profil_buyuk.cget("size"), etiket=(etiket.winfo_width(), etiket.winfo_height()))
        if os.getenv("DODI_GORUNTU"):
            app._kistirma._pencere = p.winfo_id()
            app._kistirma.goruntu(*d["pencere"]).save(f"{os.environ['DODI_GORUNTU']}_{olcek}.png")
        app.kapat()
    app.after(2500, app.profil_buyut)
    app.after(4500, olc)
    app.mainloop()
    import customtkinter as ctk
    ctk.set_widget_scaling(1.0)
    assert d["pencere"][0] == d["pencere"][1]
    assert min(d["etiket"]) >= round(d["resim"][0] * olcek) - 2          # resim kesilmedi
    assert max(d["gereken"]) <= d["pencere"][0] + 4
