"""Yönlendirme tablosu: dodi/niyetler.py'deki her örnek cümle beklediği yola gitmeli.

Yeni bir yol eklendiğinde eski bir yolun cümlesini "çalarsa" bu test, cümleyi ve onu eşleyen bütün yolları
öncelik sırasıyla yazar. Örnekler sahte bir ev klasöründe (conftest.sahte_ev) KURALLARLA denenir: anlam katmanı testlerde kapalıdır
(tests/test_anlam.py ayrıca dener). Ollama, Groq ve gerçek dosyalar kullanılmaz.
"""
import pytest

from dodi import niyetler as N
from dodi.oturum import Oturum

DURUM_GEREKTIREN = {"onay_cevabi", "quiz_cevap"}       # örnekleri ancak Dodi bir soru sorduktan sonra anlamlı (ayrı testleri var)
ORNEKLER = [(c, beklenen, y.ad) for y in N.YOLLAR for c, beklenen in y.ornekler.items()]


@pytest.mark.parametrize("cumle, beklenen, sahibi", ORNEKLER, ids=[c for c, _, _ in ORNEKLER])
def test_ornek_dogru_yola_gider(sahte_ev, cumle, beklenen, sahibi):
    istek = N.Istek(cumle, Oturum())
    giden = N.yonlendir(istek)[0]
    assert giden == beklenen, (f"\"{cumle}\" ({sahibi} örneği) → beklenen '{beklenen}', giden '{giden}'.\n"
                               f"Eşleyen yollar, öncelik sırasıyla: {N.eslesenler(N.Istek(cumle, Oturum()))}")


def test_her_yolun_ornegi_var():
    eksik = [y.ad for y in N.YOLLAR if not y.ornekler and y.ad not in DURUM_GEREKTIREN]
    assert not eksik, f"Örneksiz yollar (tests/test_yonlendirme.py bunları deneyemez): {eksik}"


def test_her_yol_adinin_isleyicisi_var():
    beklenenler = {b for _, b, _ in ORNEKLER} | {"takvim_onay", "takvim_geri_al", "karsilastir_yok", "ozet"}
    assert not beklenenler - set(N.ISLEYICILER), f"İşleyicisi olmayan yollar: {beklenenler - set(N.ISLEYICILER)}"


def test_yol_adlari_tekil():
    adlar = [y.ad for y in N.YOLLAR]
    assert len(adlar) == len(set(adlar))


def test_tablo_tum_yollari_listeler():
    t = N.tablo()
    assert all(y.ad in t for y in N.YOLLAR) and "ajan" in t
