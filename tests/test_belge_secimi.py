"""Hangi dosyalar indekse girer: veri setleri ve Dodi'nin kendi klasörü atlanır, tek dosya beklemeden eklenir."""
import os
import threading

import pytest

from dodi import rag
from dodi.arayuz.yakinlastirma import sinirla


@pytest.fixture
def sahte_model(veri, monkeypatch):
    monkeypatch.setattr(rag, "_ollama_kontrol", lambda: None)
    monkeypatch.setattr(rag, "_ollama_calisiyor", lambda: True)
    monkeypatch.setattr(rag, "_gom", lambda metinler: [[1.0, float(len(m)), 0.5] for m in metinler])


def _doldur(klasor, n, uzanti):
    klasor.mkdir(parents=True)
    for i in range(n):
        (klasor / f"{i}{uzanti}").write_bytes(b"0 0.5 0.5 0.1 0.1")


def _goreli(kok):
    return {os.path.relpath(p, kok).replace(os.sep, "/") for p in rag._dosyalari_tara()}


def test_veri_seti_atlanir_belgeler_kalir(veri, tmp_path):
    k = tmp_path / "indirilenler"
    _doldur(k / "kaggle" / "images" / "train", 320, ".jpg")
    _doldur(k / "kaggle" / "labels" / "train", 320, ".txt")
    (k / "kaggle" / "README.md").write_text("veri seti notu")
    _doldur(k / "slaytlar", 84, ".jpg")
    (k / "ders.pdf").write_bytes(b"x")
    rag.klasor_ekle(str(k))
    bulunan = _goreli(k)
    assert {"ders.pdf", "kaggle/README.md", "slaytlar/0.jpg"} <= bulunan
    assert not any("images" in b for b in bulunan)
    assert (str(k / "kaggle" / "images"), 320) in rag.atlanan_veri_setleri


def test_etiketleriyle_birlikte_veri_seti_butun_atlanir(veri, tmp_path):
    k = tmp_path / "indirilenler"
    _doldur(k / "set" / "images", 300, ".jpg")
    _doldur(k / "set" / "labels", 300, ".txt")
    rag.klasor_ekle(str(k))
    assert _goreli(k) == set() and rag.atlanan_veri_setleri == [(str(k / "set"), 600)]


def test_dogrudan_eklenen_gorsel_klasoru_atlanmaz(veri, tmp_path):
    k = tmp_path / "taramalar"
    _doldur(k, 310, ".jpg")
    rag.klasor_ekle(str(k))
    assert len(_goreli(k)) == 310


def test_proje_dosyalari_atlanir_kullanicininki_kalir(veri, tmp_path, monkeypatch):
    k = tmp_path / "Dodi"
    for ad in ("README.md", "docs/OZELLIKLER.md", "dersler/README.md", "dersler/docs/n.md", "notum.md"):
        (k / ad).parent.mkdir(parents=True, exist_ok=True)
        (k / ad).write_text("metin")
    monkeypatch.setattr(rag, "BASE_DIR", str(k))
    rag.klasor_ekle(str(k))
    assert _goreli(k) == {"dersler/README.md", "dersler/docs/n.md", "notum.md"}


def test_tek_dosya_eklenir_kalir_ve_cikarilir(sahte_model, tmp_path):
    a = tmp_path / "a.md"; a.write_text("Depozito 5000 TL")
    s = rag.dosya_ekle([str(a), str(tmp_path / "b.csv")])
    assert s["eklenen"] == 1 and s["hatali"] == [("b.csv", "desteklenmeyen tür")]
    rag.indeksle()                                    # klasör taraması tek dosyayı silmez
    assert str(a) in rag.indeks_durumu()
    rag.dosya_cikar(str(a))
    assert rag.indeks_durumu() == {} and rag.tek_dosyalar() == []


def test_uzun_indeksleme_surerken_tek_dosya_beklemez(sahte_model, tmp_path, monkeypatch):
    k = tmp_path / "k"; k.mkdir()
    (k / "yavas.md").write_text("yavaş belge")
    (k / "cikan.md").write_text("bu arada klasör çıkarılacak")
    tek = tmp_path / "tek.md"; tek.write_text("acil belge")
    basladi, devam = threading.Event(), threading.Event()
    asil = rag.OKUYUCULAR[".md"]

    def oku(yol, bildir=None):
        if str(k) in yol:
            basladi.set()
            assert devam.wait(10)
        return asil(yol, bildir)
    monkeypatch.setitem(rag.OKUYUCULAR, ".md", oku)
    rag.klasor_ekle(str(k))
    is_ = threading.Thread(target=rag.indeksle); is_.start()
    assert basladi.wait(10)
    ekle = threading.Thread(target=rag.dosya_ekle, args=([str(tek)],)); ekle.start(); ekle.join(10)
    assert not ekle.is_alive() and str(tek) in rag.indeks_durumu()
    rag.klasor_cikar(str(k))
    devam.set(); is_.join(10)
    assert list(rag.indeks_durumu()) == [str(tek)]    # çıkarılan klasörün dosyaları geri gelmez


@pytest.mark.parametrize("girdi, beklenen", [(1.0, 1.0), (1.234, 1.25), (9, 2.0), (0.1, 0.8), ("bozuk", 1.0),
                                              (None, 1.0), (float("nan"), 1.0)])
def test_olcek_sinirlari(girdi, beklenen):
    assert sinirla(girdi) == beklenen


def test_buyutec_goruntunun_disina_tasmaz():
    from dodi.arayuz.buyutec import gorunen_alan
    assert gorunen_alan(500, 600, 1.0, 40, -5) == (0, 0, 500, 600)
    assert gorunen_alan(500, 600, 2.0, 400, 100) == (250, 100, 500, 400)
