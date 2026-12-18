"""Belge karşılaştırma ve son dosyalar (Ollama, Groq ve gerçek ev klasörü olmadan)."""
import os
from datetime import datetime, timedelta

import docx
import pytest

from dodi import rag, dosya_bulucu as DB, karsilastir as K, son_dosyalar as S

SIMDI = datetime(2026, 12, 18, 15, 0)          # Cuma


def _yaz(yol, metin="x", zaman=None):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(metin, encoding="utf-8")
    if zaman:
        os.utime(yol, (zaman.timestamp(), zaman.timestamp()))
    return yol


@pytest.fixture
def ev(veri, tmp_path, monkeypatch):
    kok = tmp_path / "ev"
    kok.mkdir()
    monkeypatch.setattr(DB, "ARAMA_KOKLERI", [str(kok)])
    monkeypatch.setattr(DB, "_ev_listesi", [])
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])
    return kok


# ================================================================ son dosyalar
@pytest.mark.parametrize("metin", [
    "dün üzerinde çalıştığım dosya neydi?", "bugün hangi dosyalarla çalıştım", "geçen hafta düzenlediğim excel'ler",
    "son 3 günde kaydettiğim pdfler", "geçen cuma açtığım sunum", "en son ne üzerinde çalıştım", "son dosyalarım",
    "en son indirdiğim pdf'i aç"])
def test_son_niyet(metin):
    assert S.niyet(metin)


@pytest.mark.parametrize("metin", ["kira sözleşmem nerede?", "dünya nüfusu ne kadar", "yarın hava nasıl",
                                   "not al: süt", "makine öğrenmesi nedir"])
def test_son_niyet_degil(metin):
    assert S.niyet(metin) is None


def test_mail_takvim_sorusu_son_dosya_sayilmaz():
    assert S.niyet("dün yazdığım mail", mail_takvim=True) is None
    assert S.niyet("dün düzenlediğim toplantı dosyası", mail_takvim=True)


@pytest.mark.parametrize("metin, bas, bit", [
    ("dün", datetime(2026, 12, 17), datetime(2026, 12, 18)),
    ("bugün", datetime(2026, 12, 18), SIMDI),
    ("geçen hafta", datetime(2026, 12, 7), datetime(2026, 12, 14)),
    ("bu hafta", datetime(2026, 12, 14), SIMDI),
    ("son 3 gün", datetime(2026, 12, 15, 15), SIMDI),
    ("iki gün önce", datetime(2026, 12, 16), datetime(2026, 12, 17)),
    ("pazartesi", datetime(2026, 12, 14), datetime(2026, 12, 15)),
    ("geçen cuma", datetime(2026, 12, 11), datetime(2026, 12, 12)),
    ("cuma", datetime(2026, 12, 18), SIMDI),
    ("hafta sonu", datetime(2026, 12, 12), datetime(2026, 12, 14)),
    ("geçen ay", datetime(2026, 11, 1), datetime(2026, 12, 1))])
def test_zaman_araligi(metin, bas, bit):
    assert S.aralik(metin + " çalıştığım dosya", SIMDI)[:2] == (bas, bit)


def test_zaman_yoksa_none():
    assert S.aralik("en son çalıştığım dosya", SIMDI) is None


def test_dun_calisilan_dosyalar(ev):
    dun = SIMDI - timedelta(days=1)
    _yaz(ev / "Okul/odev.docx", zaman=dun.replace(hour=14))
    _yaz(ev / "Okul/butce.xlsx", zaman=dun.replace(hour=20))
    _yaz(ev / "Okul/eski.pdf", zaman=SIMDI - timedelta(days=5))
    _yaz(ev / "Resimler/ekran.png", zaman=dun.replace(hour=15))         # tür söylenmedi: görsel listelenmez
    _yaz(ev / "kod/main.py", zaman=dun.replace(hour=16))                # kod da
    s = S.listele("dün üzerinde çalıştığım dosya neydi?", SIMDI)
    assert [os.path.basename(d["yol"]) for d in s["dosyalar"]] == ["butce.xlsx", "odev.docx"]
    metin = S.cevap("dün üzerinde çalıştığım dosya neydi?", sonuc=s, simdi=SIMDI)
    assert "dün 20:00" in metin and "butce.xlsx" in metin and rag.son_kaynaklar[0]["klasor"] is True


def test_tur_ve_ad_suzgeci(ev):
    t = SIMDI - timedelta(hours=2)
    _yaz(ev / "a/butce_2026.xlsx", zaman=t)
    _yaz(ev / "a/rapor.docx", zaman=t)
    _yaz(ev / "a/tatil.jpg", zaman=t)
    _yaz(ev / "a/main.py", zaman=t)
    ad = lambda q: [os.path.basename(d["yol"]) for d in S.listele(q, SIMDI)["dosyalar"]]  # noqa: E731
    assert ad("bugün düzenlediğim excel") == ["butce_2026.xlsx"]
    assert ad("bugün çektiğim fotoğraflar") == ["tatil.jpg"]
    assert ad("bugün yazdığım kod") == ["main.py"]
    assert ad("bugün çalıştığım bütçe dosyası") == ["butce_2026.xlsx"]
    s = S.listele("bugün çalıştığım muhasebe dosyası", SIMDI)
    assert s["ad_tutmadi"] and len(s["dosyalar"]) == 2                 # adı tutmadı: o günün tüm belgeleri


@pytest.mark.skipif(os.name == "nt", reason="GNOME son kullanılanlar listesi yalnızca Linux'ta")
def test_gnome_listesi_okunur(ev, tmp_path):
    dosya = _yaz(ev / "okunan.pdf", zaman=SIMDI - timedelta(days=40))   # eski dosya, dün açıldı
    xbel = tmp_path / "recently-used.xbel"
    acilma = (SIMDI - timedelta(days=1)).replace(hour=11).astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
    xbel.write_text(f'<?xml version="1.0"?><xbel><bookmark href="file://{dosya.as_posix()}" '
                    f'added="{acilma}" modified="{acilma}" visited="{acilma}"/></xbel>')
    assert S.gnome_son_kullanilanlar(str(xbel)) == {str(dosya): pytest.approx(
        (SIMDI - timedelta(days=1)).replace(hour=11).timestamp())}


def test_acilan_dosya_listede_gorunur(ev, monkeypatch):
    dosya = _yaz(ev / "okunan.pdf", zaman=SIMDI - timedelta(days=40))
    monkeypatch.setattr(DB, "ARAMA_KOKLERI", None)                        # gerçek kullanımdaki gibi
    monkeypatch.setattr(DB, "_kokler", lambda: [str(ev)])
    monkeypatch.setattr(S, "gnome_son_kullanilanlar",
                        lambda: {str(dosya): (SIMDI - timedelta(days=1)).replace(hour=11).timestamp()})
    s = S.listele("dün açtığım pdf", SIMDI)
    assert [(os.path.basename(d["yol"]), d["nasil"]) for d in s["dosyalar"]] == [("okunan.pdf", "acildi")]


def test_bulamazsa_ipucu(ev):
    assert "bulamadım" in S.cevap("dün çalıştığım dosya", simdi=SIMDI)


def test_son_dosyayi_ac(ev):
    _yaz(ev / "sunum.pptx", zaman=SIMDI - timedelta(hours=1))
    acilan = []
    metin = S.cevap("en son çalıştığım sunumu aç", "ac", ac=acilan.append, simdi=SIMDI)
    assert metin.startswith("↗ Açtım: sunum.pptx") and acilan == [str(ev / "sunum.pptx")]


# ================================================================ karşılaştırma: farklar
ESKI = ("Kira Sözleşmesi\nAylık kira bedeli 18.500 TL'dir ve her ayın 5'ine kadar ödenir. "
        "Depozito 37.000 TL'dir.\nEvcil hayvan beslenemez.")
YENI = ("Kira Sözleşmesi\nAylık kira bedeli 21.000 TL'dir ve her ayın 5'ine kadar ödenir. "
        "Depozito 37.000 TL'dir.\nSözleşme 2 yıl sürer.")


def test_farklar_cumle_cumle():
    f = K.farklar(ESKI, YENI)
    assert len(f["degisen"]) == 1 and f["eklenen"] == ["Sözleşme 2 yıl sürer."]
    assert f["cikarilan"] == ["Evcil hayvan beslenemez."] and 0.6 < f["oran"] < 0.95
    assert K.kelime_farki(*f["degisen"][0]) == "18.500 → 21.000"


def test_ayni_metin_ve_bosluk_farki():
    f = K.farklar(ESKI, ESKI.replace(" ", "  ").upper())
    assert not (f["degisen"] or f["eklenen"] or f["cikarilan"]) and f["oran"] == 1.0


def test_pdf_satir_kirilmasi_birlesir():
    assert K.birimler("Aylık kira bedeli\n21.000 TL'dir. Depozito\nikidir.\n- Madde bir\n- Madde iki") == [
        "Aylık kira bedeli", "21.000 TL'dir.", "Depozito ikidir.", "- Madde bir", "- Madde iki"]


# ================================================================ karşılaştırma: dosya seçimi
@pytest.fixture
def surumler(ev):
    SIMDI = datetime.now()                                 # beyin testi gerçek saatle listeler
    _yaz(ev / "Ev/kira_sozlesmesi_2025.txt", ESKI, SIMDI - timedelta(days=300))
    _yaz(ev / "Ev/kira_sozlesmesi_2026.txt", YENI, SIMDI - timedelta(days=3))
    _yaz(ev / "Is/rapor_v1.md", "Rapor. Satış 10 adet.", SIMDI - timedelta(days=9))
    _yaz(ev / "Is/rapor_v2.md", "Rapor. Satış 14 adet.", SIMDI - timedelta(days=2))
    _yaz(ev / "Is/rapor_final.md", "Rapor. Satış 15 adet.", SIMDI - timedelta(days=1))
    return ev


@pytest.mark.parametrize("metin", ["eski sözleşmeyle yenisini karşılaştır", "kira sözleşmelerimi kıyasla",
                                   "kira_sozlesmesi_2025 ile kira_sozlesmesi_2026 arasında ne değişti?"])
def test_iki_surum_bulunur_eskisi_once(surumler, metin):
    c = K.dosyalari_coz(metin)
    assert [os.path.basename(y) for y in c["dosyalar"]] == ["kira_sozlesmesi_2025.txt", "kira_sozlesmesi_2026.txt"]


def test_tek_haneli_surum_numarasi(surumler):
    c = K.dosyalari_coz("rapor_v1 ile rapor_v2'yi karşılaştır")
    assert [os.path.basename(y) for y in c["dosyalar"]] == ["rapor_v1.md", "rapor_v2.md"]


def test_belirsizse_aday_listesi_ve_secim(surumler):
    c = K.dosyalari_coz("raporları karşılaştır")
    assert len(c["adaylar"]) == 3
    assert K.secim("1 ile 3", 3) == (1, 3) and K.secim("2 ve 3'ü karşılaştır", 3) == (2, 3)
    assert K.secim("1 ile 5", 3) is None and K.secim("saat 1 ile 3 arası buluşalım", 3) is None


def test_bu_belge_son_konusulan(surumler):
    son = str(surumler / "Ev/kira_sozlesmesi_2026.txt")
    c = K.dosyalari_coz("bu belgeyi kira_sozlesmesi_2025 ile karşılaştır", son_dosya=son)
    assert c["dosyalar"] == [son, str(surumler / "Ev/kira_sozlesmesi_2025.txt")]


def test_genel_fark_sorusu_dosya_bulmaz(surumler):
    assert K.dosyalari_coz("makine öğrenmesi ile derin öğrenme arasındaki fark ne") is None


def test_docx_okunur(ev):
    d = docx.Document(); d.add_paragraph("Teslim tarihi 5 Ocak."); d.save(ev / "a.docx")
    assert "Teslim tarihi 5 Ocak." in K.metin_oku(str(ev / "a.docx"))
    with pytest.raises(ValueError):
        K.metin_oku(str(_yaz(ev / "arsiv.zip")))


def test_akis_ollama_kapaliyken_ayrintilari_verir(surumler, monkeypatch):
    def kapali():
        raise rag.OllamaYok("kapalı")
    monkeypatch.setattr(rag, "_ollama_kontrol", kapali)
    metin = "".join(K.karsilastir_akis(str(surumler / "Ev/kira_sozlesmesi_2025.txt"),
                                       str(surumler / "Ev/kira_sozlesmesi_2026.txt")))
    assert "1 değişen, 1 eklenen, 1 çıkarılan" in metin and "18.500 → 21.000" in metin
    assert "özet yazamadım" in metin and len(rag.son_kaynaklar) == 2


# ================================================================ beyin yönlendirmesi
def test_beyin_karsilastirma_ve_son_dosyalar(surumler, beyin, monkeypatch):
    monkeypatch.setattr(rag, "_ollama_kontrol", lambda: (_ for _ in ()).throw(rag.OllamaYok("kapalı")))
    sor = lambda q: "".join(beyin.dodi_cevap_akisi(q))  # noqa: E731
    assert "18.500 → 21.000" in sor("eski kira sözleşmemle yenisini karşılaştır") and beyin.oturum.son_yol == "karsilastir"
    assert "Hangi iki dosyayı" in sor("raporları karşılaştır")
    assert "Karşılaştırma" in sor("1 ile 2") and beyin.oturum.son_yol == "karsilastir"
    assert sor("1 ile 2") == "(GROQ)"                                      # liste tek cevaplık
    assert "üzerinde çalıştığın dosyalar" in sor("son 30 günde çalıştığım dosyalar")
    assert beyin.oturum.son_yol == "son_liste"
    sor("makine öğrenmesi ile derin öğrenme arasındaki fark ne")
    assert beyin.groqa_giden[-1] == "makine öğrenmesi ile derin öğrenme arasındaki fark ne"


@pytest.mark.parametrize("soru", ["L2 ile L1 düzenlileştirme arasındaki fark ne?", "python ve java farkı",
                                  "son değişiklikler neler", "rapor ile sunum arasındaki fark ne"])
def test_genel_fark_sorulari_karsilastirmaya_gitmez(surumler, beyin, soru):
    _yaz(surumler / "Kod/python_notlari.md"); _yaz(surumler / "Kod/java_notlari.md")
    _yaz(surumler / "son_degisiklikler.md"); _yaz(surumler / "son_hali.md")
    assert not beyin.yonlendir(soru)[0].startswith("karsilastir")
