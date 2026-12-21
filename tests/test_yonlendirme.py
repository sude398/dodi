"""Yönlendirme tablosu: dodi/niyetler.py'deki her örnek cümle beklediği yola gitmeli.

Yeni bir yol eklendiğinde eski bir yolun cümlesini "çalarsa" bu test, cümleyi ve onu eşleyen bütün yolları
öncelik sırasıyla yazar. Örnekler sahte bir ev klasöründe denenir; Ollama, Groq ve gerçek dosyalar kullanılmaz.
"""
import pytest

from dodi import rag, dosya_bulucu as DB, niyetler as N
from dodi.oturum import Oturum

DOSYALAR = ["Belgeler/kira_sozlesmesi_2025.txt", "Belgeler/kira_sozlesmesi_2026.txt", "Okul/butce_2026.xlsx",
            "Okul/sinav_programi.pdf", "Is/rapor_v1.md", "Is/rapor_v2.md", "Is/rapor_final.md"]
DURUM_GEREKTIREN = {"onay_cevabi", "quiz_cevap"}       # örnekleri ancak Dodi bir soru sorduktan sonra anlamlı (ayrı testleri var)
ORNEKLER = [(c, beklenen, y.ad) for y in N.YOLLAR for c, beklenen in y.ornekler.items()]


@pytest.fixture
def sahte_ev(veri, tmp_path, monkeypatch):
    kok = tmp_path / "ev"
    for ad in DOSYALAR:
        (kok / ad).parent.mkdir(parents=True, exist_ok=True)
        (kok / ad).write_text("x")
    monkeypatch.setattr(DB, "ARAMA_KOKLERI", [str(kok)])
    monkeypatch.setattr(DB, "_ev_listesi", [])
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])          # belgelerde eşleşme yok: genel sorular Groq'a
    monkeypatch.setattr(rag, "dosya_bul", lambda q: None)
    return kok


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
