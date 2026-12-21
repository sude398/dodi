"""Ders çalışma (quiz): komut, soru üretme ve doğrulama, değerlendirme, sohbet akışı (Ollama olmadan)."""
import random

import pytest

from dodi import calisma as C, niyetler as N, dil, rag
from dodi.oturum import Oturum

KAYNAK = ("Mitokondri hücrenin enerji santralidir ve ATP üretir. Ribozomlar protein sentezini yapar. "
          "Hücre zarı seçici geçirgendir; madde alışverişini denetler.")


@pytest.fixture(autouse=True)
def turkce():
    dil.ayarla("tr")
    yield
    dil.ayarla("tr")


@pytest.mark.parametrize("metin", [
    "ML hafta 6'dan bana 5 soru sor", "istatistik notlarımdan beni test et", "kira sözleşmesinden 3 soru hazırla",
    "biyoloji notlarından soru üret", "bana bu belgeden soru sorar mısın", "kendimi test etmek istiyorum",
    "quiz me on dreamer_v3", "ask me 3 questions about the lease", "make me 5 practice questions from week 6"])
def test_komut(metin):
    assert C.komut_mu(metin)


@pytest.mark.parametrize("metin", [
    "sana bir soru sorabilir miyim?", "bu sorunun cevabı ne?", "soru işareti nasıl yazılır",
    "belgelerimde depozito ne kadar?", "yarın 10'da dişçiyi hatırlat", "I have a question about my lease"])
def test_komut_degil(metin):
    assert not C.komut_mu(metin)


def test_soru_sayisi_ve_konu():
    assert C.soru_sayisi("ML hafta 6'dan bana 3 soru sor") == 3
    assert C.soru_sayisi("beni test et") == C.VARSAYILAN_SORU
    assert C.soru_sayisi("bana 40 soru sor") == C.EN_FAZLA_SORU
    assert C.konu("biyoloji notlarımdan bana 5 soru sor") == "biyoloji notlarım"
    assert C.konu("quiz me on cell biology") == "cell biology"


def test_alinti_kaynakta_mi():
    assert C.alinti_kaynakta_mi("Mitokondri hücrenin enerji santralidir", KAYNAK)
    assert C.alinti_kaynakta_mi("mitokondri, hücrenin enerji santrali olup ATP üretir", KAYNAK) is False
    assert C.alinti_kaynakta_mi("Ribozomlar protein sentezini yapar.", KAYNAK)
    assert not C.alinti_kaynakta_mi("Lizozomlar hücre içi sindirimi yapar", KAYNAK)
    assert not C.alinti_kaynakta_mi("", KAYNAK)


def test_uydurma_ve_tekrar_sorular_atilir(monkeypatch):
    monkeypatch.setattr(C, "_model", lambda *a: {"sorular": [
        {"soru": "Hücrenin enerji santrali nedir?", "cevap": "Mitokondri", "alinti": "Mitokondri hücrenin enerji santralidir"},
        {"soru": "Hücrenin enerji santrali nedir?", "cevap": "Mitokondri", "alinti": "Mitokondri hücrenin enerji santralidir"},
        {"soru": "Lizozom ne yapar?", "cevap": "Sindirim", "alinti": "Lizozomlar hücre içi sindirimi yapar"},
        {"soru": "", "cevap": "x", "alinti": "Ribozomlar protein sentezini yapar"},
        {"soru": "Protein sentezini ne yapar?", "cevap": "Ribozomlar", "alinti": "Ribozomlar protein sentezini yapar."},
        "bozuk"]})
    sorular = C.uret(KAYNAK, 5)
    assert [s["cevap"] for s in sorular] == ["Mitokondri", "Ribozomlar"]


def test_bozuk_model_cevabi_bos_liste(monkeypatch):
    monkeypatch.setattr(C, "_model", lambda *a: {"sorular": "yok"})
    assert C.uret(KAYNAK) == []
    assert C.uret("   ") == []


def test_degerlendir(monkeypatch):
    soru = {"soru": "Hücrenin enerji santrali nedir?", "cevap": "Mitokondri", "alinti": "Mitokondri ..."}
    cagri = []
    monkeypatch.setattr(C, "_model", lambda *a: cagri.append(a) or {"sonuc": "kismen", "aciklama": "Eksik."})
    assert C.degerlendir(soru, "mitokondri") == ("dogru", "")            # birebir: model çağrılmaz
    assert C.degerlendir(soru, "bence mitokondri") == ("dogru", "")
    assert C.degerlendir(soru, "   ") == ("yanlis", "")
    assert not cagri
    assert C.degerlendir(soru, "hücrenin içindeki bir organel") == ("kismen", "Eksik.")
    monkeypatch.setattr(C, "_model", lambda *a: {"sonuc": "harika"})
    assert C.degerlendir(soru, "çekirdek")[0] == "yanlis"


def test_komutlar():
    assert C.komut("geç") == "gec" and C.komut("bilmiyorum") == "gec" and C.komut("skip") == "gec"
    assert C.komut("bitir") == "bitir" and C.komut("stop") == "bitir"
    assert C.komut("mitokondri") is None


def test_uzun_belgede_pencere(monkeypatch):
    import dodi.belgeden_takvime as BT
    metin = "\n".join(f"satır {i} " + "x" * 50 for i in range(400))
    monkeypatch.setattr(BT, "belge_metni", lambda yol: metin)
    parca, adlar, yol = C.kaynak_metni(("dosya", "/a/ders.txt"), rastgele=random.Random(1))
    assert len(parca) <= C.PENCERE and parca.startswith("satır ") and adlar == ["ders.txt"] and yol == "/a/ders.txt"


# ---------------------------------------------------------------- sohbet akışı
@pytest.fixture
def quiz(monkeypatch):
    """Sahte kaynak ve model: 2 soru; değerlendirme 'yanlis' der (birebir eşleşmeyenler için)."""
    monkeypatch.setattr(C, "kaynak_bul", lambda metin, son: ("dosya", "/ders/biyoloji.txt"))
    monkeypatch.setattr(C, "kaynak_metni", lambda k: (KAYNAK, ["biyoloji.txt"], "/ders/biyoloji.txt"))

    def model(sistem, kullanici, sema, en_fazla):
        if sema is C.SEMA:
            return {"sorular": [
                {"soru": "Hücrenin enerji santrali nedir?", "cevap": "Mitokondri",
                 "alinti": "Mitokondri hücrenin enerji santralidir"},
                {"soru": "Protein sentezini ne yapar?", "cevap": "Ribozomlar",
                 "alinti": "Ribozomlar protein sentezini yapar"}]}
        return {"sonuc": "yanlis", "aciklama": "Ribozomlar yapar."}
    monkeypatch.setattr(C, "_model", model)
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])
    monkeypatch.setattr(rag, "dosya_bul", lambda q: None)
    return Oturum()


def _konus(oturum, metin):
    istek = N.Istek(metin, oturum)
    ad, veri = N.yonlendir(istek)
    oturum.bekleyenleri_unut()
    return ad, "".join(N.cevapla(N.Istek(metin, oturum), ad, veri))


def test_quiz_akisi(quiz):
    ad, cevap = _konus(quiz, "biyoloji notlarımdan bana 2 soru sor")
    assert ad == "quiz" and "Soru 1/2: Hücrenin enerji santrali nedir?" in cevap and "biyoloji.txt" in cevap
    ad, cevap = _konus(quiz, "mitokondri")
    assert ad == "quiz_cevap" and "✅ Doğru!" in cevap and "Soru 2/2" in cevap
    ad, cevap = _konus(quiz, "çekirdek")
    assert ad == "quiz_cevap" and "❌" in cevap and "Doğru cevap: Ribozomlar" in cevap
    assert "2 sorudan 1 doğru" in cevap and "2" in cevap.split("bakmak isteyebileceğin sorular:")[1]
    assert rag.son_kaynaklar and rag.son_kaynaklar[-1]["yol"] == "/ders/biyoloji.txt"
    rag.son_kaynaklar.clear()
    assert quiz.bekleyen("quiz") is None                                  # bitti: sonraki mesaj cevap sayılmaz


def test_quiz_gec_ve_bitir(quiz):
    _konus(quiz, "biyoloji notlarımdan bana 2 soru sor")
    ad, cevap = _konus(quiz, "geç")
    assert "Geçtik" in cevap and "Mitokondri" in cevap and "Soru 2/2" in cevap
    ad, cevap = _konus(quiz, "bitir")
    assert ad == "quiz_cevap" and "1 sorudan 0 doğru" in cevap
    assert quiz.bekleyen("quiz") is None


def test_quiz_sirasinda_baska_soru_quizi_bitirir(quiz):
    _konus(quiz, "biyoloji notlarımdan bana 2 soru sor")
    ad, _ = _konus(quiz, "yarın 10'da dişçiyi hatırlat")       # soru işareti yok: cevap sayılır
    assert ad == "quiz_cevap"
    ad, _ = _konus(quiz, "yarın hava nasıl olacak acaba?")
    assert ad != "quiz_cevap" and quiz.bekleyen("quiz") is None


def test_kaynak_yoksa_sorar(quiz, monkeypatch):
    monkeypatch.setattr(C, "kaynak_bul", lambda metin, son: None)
    ad, cevap = _konus(quiz, "beni test et")
    assert ad == "quiz" and "Hangi belgeden" in cevap


def test_kaynak_bul_konudan(monkeypatch):
    import dodi.belgeden_takvime as BT, dodi.dosya_bulucu as DB
    monkeypatch.setattr(BT, "hedef_dosya", lambda metin, son: None)
    monkeypatch.setattr(DB, "bul", lambda *a, **k: [])
    sonuc = {"metin": KAYNAK, "dosya": "bio.md", "yol": "/n/bio.md", "konum": "", "skor": 0.7, "kapsama": 1}
    zayif = dict(sonuc, skor=0.1, kapsama=0.1)
    aranan = []
    monkeypatch.setattr(rag, "ara", lambda q, **k: aranan.append(q) or [sonuc, zayif])
    tur, veri = C.kaynak_bul("hücre biyolojisinden bana 3 soru sor")
    assert tur == "parca" and veri == [sonuc] and aranan == ["hücre biyolojisi"]
    assert C.kaynak_bul("notlarımdan soru sor", son_dosya="/d/x.pdf") == ("dosya", "/d/x.pdf")
    assert C.kaynak_bul("beni test et") is None


def test_ingilizce(quiz):
    dil.ayarla("en")
    ad, cevap = _konus(quiz, "quiz me on biology, 2 questions")
    assert ad == "quiz" and "Question 1/2" in cevap and "skip" in cevap
