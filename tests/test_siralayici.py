"""Yeniden sıralayıcı: sıralama, yedek yol, indirme denetimi (model indirilmeden)."""
import hashlib
import io
import os

import pytest

from dodi import ayarlar, rag, saglik, siralayici


def parca(ad, skor=0.7):
    return {"metin": ad, "dosya": ad, "yol": "/" + ad, "konum": "", "skor": skor, "kapsama": 0.0}


@pytest.fixture
def acik(monkeypatch):
    monkeypatch.setattr(siralayici, "acik_mi", lambda: True)


def test_ilgili_parca_one_gelir_ve_alanlar_degismez(acik, monkeypatch):
    adaylar = [parca(f"p{i}", skor=0.7 - i / 100) for i in range(20)]
    monkeypatch.setattr(siralayici, "puanla", lambda s, m: [1.0 if x == "p15" else -i for i, x in enumerate(m)])
    sonuc = rag.yeniden_sirala("soru", adaylar)
    assert [s["dosya"] for s in sonuc] == ["p15", "p0", "p1", "p2", "p3", "p4"]
    assert len(sonuc) == 6
    assert sonuc[0] == adaylar[15]                         # skor aramanın skoru: alakali_mi eşikleri ona bakar


@pytest.mark.parametrize("ikincinin_puani, beklenen", [(1.0, [19, 18, 17, 16, 0, 1]), (15.5, [19, 18, 17, 16, 1, 0])])
def test_aramanin_ilk_ikisi_hep_kalir(ikincinin_puani, beklenen):
    """Sıralayıcı Excel satırlarını sona atıyordu ("spor salonuna ayda ne ödüyorum?"): aramanın birincisi kaybolmamalı."""
    puanlar = [float(i) for i in range(20)]                # aramanın birincisi en düşük puanlı
    puanlar[1] = ikincinin_puani
    s = siralayici.sira(puanlar, 6)
    assert s[:6] == beklenen and sorted(s) == list(range(20))


def test_kapaliyken_aramanin_sirasi(monkeypatch):
    monkeypatch.setattr(siralayici, "acik_mi", lambda: False)
    monkeypatch.setattr(siralayici, "puanla", lambda *a: pytest.fail("kapalıyken model çalışmamalı"))
    adaylar = [parca(f"p{i}") for i in range(20)]
    assert rag.yeniden_sirala("soru", adaylar) == adaylar[:6]


def test_model_hata_verirse_aramanin_sirasi(acik, monkeypatch):
    def patla(*a):
        raise RuntimeError("bozuk model")
    monkeypatch.setattr(siralayici, "puanla", patla)
    adaylar = [parca(f"p{i}") for i in range(20)]
    assert rag.yeniden_sirala("soru", adaylar) == adaylar[:6]


def test_ayar_ve_dosya_yoksa_kapali(veri, tmp_path, monkeypatch):
    monkeypatch.setattr(siralayici, "ACIK", True)
    monkeypatch.setattr(siralayici, "KLASOR", str(tmp_path))
    assert not siralayici.acik_mi()                        # indirilmemiş
    for ad in siralayici.DOSYALAR:
        (tmp_path / ad).write_bytes(b"x")
    assert siralayici.acik_mi()
    ayarlar.kaydet(siralayici=False)
    assert not siralayici.acik_mi()


@pytest.mark.parametrize("bozuk", [False, True])
def test_indirme_ozeti_denetler(tmp_path, monkeypatch, bozuk):
    ozet = hashlib.sha256(b"model").hexdigest()
    monkeypatch.setattr(siralayici, "KLASOR", str(tmp_path / "m"))
    monkeypatch.setattr(siralayici, "DOSYALAR", {"model.onnx": ("onnx/m", ozet)})
    monkeypatch.setattr(siralayici.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"baska" if bozuk else b"model"))
    if bozuk:
        with pytest.raises(OSError):
            siralayici.indir()
        assert os.listdir(tmp_path / "m") == []            # bozuk dosya kalmaz
    else:
        siralayici.indir()
        assert siralayici.indirildi_mi()


@pytest.mark.parametrize("ilk_alti, beklenen", [(0.1, "ajan"), (0.8, "belge")])
def test_yalnizca_belgeye_giden_soru_siralanir(veri, beyin, acik, monkeypatch, ilk_alti, beklenen):
    """Karar aramanın ilk 6 parçasına bakar: 7. sıradan sonrası soruyu belgeye çekmez, genel soru sıralama beklemez."""
    adaylar = [parca(f"p{i}", skor=ilk_alti if i < 6 else 0.9) for i in range(20)]
    monkeypatch.setattr(rag, "ara", lambda q, k=6, **a: adaylar[:k])
    calisti = []
    monkeypatch.setattr(siralayici, "puanla", lambda s, m: calisti.append(s) or [float(i) for i in range(len(m))])
    yol, bilgi = beyin.yonlendir("depozito kaç lira acaba")
    assert yol == beklenen and bool(calisti) == (beklenen == "belge")
    if beklenen == "belge":
        assert [s["dosya"] for s in bilgi[0]][0] == "p19"


def test_sistem_kontrolu_eksik_modeli_uyari_sayar(tmp_path):
    k = {x["ad"]: x for x in saglik.kontroller(kok=str(tmp_path), env={}, ollama=lambda: None)}
    assert k["Yeniden sıralayıcı"]["durum"] == "uyari"     # isteğe bağlı: Dodi'nin açılmasını engellemez


@pytest.mark.skipif(not siralayici.indirildi_mi(), reason="yeniden sıralayıcı indirilmemiş")
def test_gercek_model_dogru_parcayi_secer():
    p = siralayici.puanla("Kira depozitosu ne kadar?",
                          ["Evcil hayvan beslemek yasaktır.", "Depozito iki aylık kira bedeli olan 30.000 TL'dir.",
                           "Kira her ayın beşinde ödenir."])
    assert max(range(3), key=p.__getitem__) == 1
