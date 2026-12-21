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
                        lambda sehir, key: {"basarili": True, "sehir": sehir, "sicaklik": 7.4, "durum": "Bulutlu"})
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
