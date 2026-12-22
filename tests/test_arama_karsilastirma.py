"""Arama karşılaştırması: puanlama ve soru setinin tutarlılığı (Ollama gerekmez)."""
import json
import os

import pytest

pytest.importorskip("numpy")
from degerlendirme import arama  # noqa: E402

ACIK = os.path.join(arama.BURASI, "acik")


def test_puanlar_elle_hesaplananla_ayni():
    s = [{"ilgili": ["a"], "x": ["a", "b"]}, {"ilgili": ["c", "z"], "x": ["a", "b", "z", "c"]}, {"ilgili": ["y"], "x": ["a"]}]
    p = arama.olc(s, "x")
    assert p["hit1"] == [1, 0, 0] and p["hit3"] == [1, 1, 0] and p["mrr10"] == [1, 1 / 3, 0]


def test_fark_belgeleri_kume_sayar():
    """Tek belgeden gelen çok soru, aralığı yapay olarak daraltmaz."""
    a, b = [1.0] * 20 + [0.0] * 20, [0.0] * 40
    ayri = arama.fark(a, b, list(range(40)))
    ayni = arama.fark(a, b, [i // 20 for i in range(40)])
    assert ayri[0] == ayni[0] == 50.0
    assert ayni[2] - ayni[1] > ayri[2] - ayri[1]


@pytest.mark.skipif(not os.path.exists(os.path.join(ACIK, "sorular.json")), reason="açık belge seti yok")
def test_acik_set_tutarli():
    from dodi import rag
    with open(os.path.join(ACIK, "sorular.json"), encoding="utf-8") as f:
        sorular = json.load(f)
    assert len({s["id"] for s in sorular}) == len({s["soru"] for s in sorular}) == len(sorular) >= 300
    bolum = {}
    for s in sorular:
        assert bolum.setdefault(s["belge"], s["bolum"]) == s["bolum"], "bir belge iki bölümde birden olamaz"
    parcalar = {}
    for s in sorular:
        if s["belge"] not in parcalar:
            with open(os.path.join(ACIK, "belgeler", s["belge"]), encoding="utf-8") as f:
                parcalar[s["belge"]] = [" ".join(p.split()) for p in rag._parcala(f.read())]
        if s.get("kanit"):
            assert any(" ".join(s["kanit"].split()) in p for p in parcalar[s["belge"]]), s["id"]
