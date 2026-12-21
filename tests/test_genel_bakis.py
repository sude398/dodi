"""Belgelere genel bakış ve belgeye dayalı öneri (Ollama ve Groq olmadan)."""
import os

import pytest

from dodi import genel_bakis as G, oneri as O, niyetler as N, rag, dil, gizli
from dodi.oturum import Oturum

KIRA = ("Kira Sözleşmesi. Kiracı Ayşe Yılmaz. Aylık kira 18.500 TL, her ayın 5'ine kadar ödenir. "
        "Depozito 37.000 TL'dir. Sözleşme 1 Mart 2026'da başlar.")
STAJ = "Staj Yönetmeliği. Zorunlu staj 40 iş günüdür. Staj raporu 15 gün içinde teslim edilir."


@pytest.fixture(autouse=True)
def turkce():
    dil.ayarla("tr")
    yield
    dil.ayarla("tr")


@pytest.fixture
def belgeler(veri, tmp_path, monkeypatch):
    """İndekste 2 belge, 1 not, 1 anahtar dosyası; metinler indeks yerine sözlükten."""
    kok = tmp_path / "belgeler"
    kok.mkdir()
    yollar = {"kira": str(kok / "kira_sozlesmesi.pdf"), "staj": str(kok / "staj_yonetmeligi.pdf"),
              "anahtar": str(kok / "groq_api_key.txt"), "not": os.path.join(rag.NOT_DIR, "2026-12-21_not.md")}
    for y in yollar.values():
        os.makedirs(os.path.dirname(y), exist_ok=True)
        open(y, "w").write("x")
    rag._json_yaz(rag.DURUM_DOSYASI, {y: {"mtime": 1.0, "boyut": 1, "parca": 1} for y in yollar.values()})
    metinler = {yollar["kira"]: KIRA, yollar["staj"]: STAJ}
    monkeypatch.setattr(G, "indeksten_metin", lambda yol, en_fazla=None: metinler.get(yol, "")[:en_fazla or None])
    cagri = []

    def model(metin, ad):
        cagri.append(ad)
        if "kira" in ad:
            return {"ozet": "Ayşe Yılmaz'ın kira sözleşmesi; aylık kira 18.500 TL. Depozito 99.000 TL.",
                    "tur": "sozlesme", "dikkat": "Kira her ayın 5'ine kadar ödenmeli."}
        return {"ozet": "Staj yönetmeliği; zorunlu staj 40 iş günü.", "tur": "is",
                "dikkat": "Rapor 20 gün içinde teslim edilmeli."}            # 20 belgede yok: atılır
    monkeypatch.setattr(G, "_model", model)
    monkeypatch.setattr(rag, "_ollama_kontrol", lambda: None)
    return yollar, cagri


# ---------------------------------------------------------------- komut
@pytest.mark.parametrize("metin", [
    "belgelerimi özetle", "tüm belgelerimi özetler misin", "dökümanlarımı özetle", "hangi belgelerim var?",
    "belgelerimde neler var?", "dosyalarımı özetle", "belgelerime genel bakış", "what documents do I have?",
    "summarize my documents", "give me an overview of my docs"])
def test_genel_bakis_komutu(metin):
    assert G.komut_mu(metin)


@pytest.mark.parametrize("metin", [
    "belgelerimde depozito ne kadar yazıyor?", "kira sözleşmesini özetle", "dün indirdiğim dosyaları özetle",
    "son açtığım dosyaları göster", "what's the deposit in my documents?", "notlarımı göster"])
def test_genel_bakis_komutu_degil(metin):
    assert not G.komut_mu(metin)


@pytest.mark.parametrize("metin", [
    "kira sözleşmeme göre ne yapmalıyım?", "bunlar için ne önerirsin?", "bu sorunu nasıl çözerim",
    "bir çözüm önerir misin", "tavsiyen ne", "what should I do about this?", "any suggestions?",
    "how can I fix this?"])
def test_oneri_komutu(metin):
    assert O.komut_mu(metin)


@pytest.mark.parametrize("metin", ["kira ne kadar?", "belgelerimi özetle", "yarın hava nasıl",
                                   "Doktor günde ne kadar D vitamini önerdi?", "Staj için önerilen şirketler hangileri?",
                                   "doktorun önerdiği ilacın adı ne", "günde 2 litre su önerilir mi"])
def test_oneri_komutu_degil(metin):
    assert not O.komut_mu(metin)


# ---------------------------------------------------------------- kartlar
def test_sayilar_belgede_dogrulanir():
    kaynak = G._sayilar(KIRA)
    assert G._temizle("Kira 18.500 TL. Depozito 99.000 TL. Ayşe kiracı.", kaynak) == "Kira 18.500 TL. Ayşe kiracı."
    assert G._dogrula("1 Mart 2026'da başlar", kaynak) and not G._dogrula("2027'de biter", kaynak)


def test_kartlar_uretilir_saklanir_ve_dogrulanir(belgeler):
    yollar, cagri = belgeler
    kartlar = G.kartlari_hazirla(G.belgeler())
    assert set(kartlar) == {yollar["kira"], yollar["staj"]}                 # not ve anahtar dosyası yok
    kira, staj = kartlar[yollar["kira"]], kartlar[yollar["staj"]]
    assert "18.500" in kira["ozet"] and "99.000" not in kira["ozet"] and kira["tur"] == "sozlesme"
    assert kira["dikkat"] == "Kira her ayın 5'ine kadar ödenmeli." and staj["dikkat"] is None
    assert len(cagri) == 2
    G.kartlari_hazirla(G.belgeler())                                       # önbellekten
    assert len(cagri) == 2
    dil.ayarla("en")
    G.kartlari_hazirla(G.belgeler())                                       # başka dil: yeniden üretilir
    assert len(cagri) == 4
    dil.ayarla("tr")
    durum = rag.indeks_durumu()
    durum[yollar["kira"]]["mtime"] = 2.0                                   # dosya değişti
    rag._json_yaz(rag.DURUM_DOSYASI, durum)
    G.kartlari_hazirla(G.belgeler())
    assert cagri[-1] == "kira_sozlesmesi.pdf" and len(cagri) == 5


def test_genel_bakis_metni(belgeler):
    yollar, _ = belgeler
    kartlar = G.kartlari_hazirla(G.belgeler())
    metin = G.metin(kartlar, G.belgeler(), notlar=G.not_sayisi())
    assert metin.startswith("📚 2 belgen var. Ayrıca 1 notun var.")
    assert metin.index("📝 Sözleşmeler") < metin.index("💼 İş ve staj")      # tür sırası
    assert "• kira_sozlesmesi.pdf — " in metin and "⚠️ Dikkat isteyenler" in metin
    assert "groq_api_key" not in metin
    assert G.metin({}, []).startswith("📚 Henüz")


def test_genel_bakis_ve_bunlar_icin_oneri_akisi(belgeler, monkeypatch):
    yollar, _ = belgeler
    giden = {}

    def sahte_akis(mesajlar, **k):
        giden["mesajlar"] = mesajlar
        yield "📄 Belgende\n- Kira ayın 5'ine kadar ödenir [1].\n💡 Önerilerim\n1. Otomatik ödeme talimatı ver."
    monkeypatch.setattr(rag, "_sohbet_akis", sahte_akis)
    o = Oturum()
    ad, veri = N.yonlendir(N.Istek("belgelerimi özetle", o))
    assert ad == "genel_bakis"
    o.son_yol = ad
    o.bekleyenleri_unut()
    cevap = "".join(N.cevapla(N.Istek("belgelerimi özetle", o), ad, veri))
    assert "Sözleşmeler" in cevap
    ad, veri = N.yonlendir(N.Istek("bunlar için ne önerirsin?", o))
    assert ad == "oneri" and veri[0] == "kart"
    cevap = "".join(N.cevapla(N.Istek("bunlar için ne önerirsin?", o), ad, veri))
    assert "Otomatik ödeme" in cevap and "kira_sozlesmesi.pdf" in cevap and "genel bilgiye dayanır" in cevap
    baglam = giden["mesajlar"][-1]["content"]
    assert "[1] (kira_sozlesmesi.pdf)" in baglam and "Staj" not in baglam    # sadece dikkat isteyen belge
    assert rag.son_kaynaklar[0]["yol"] == yollar["kira"]
    rag.son_kaynaklar.clear()


def test_oneri_az_once_konusulan_belgeden(belgeler, monkeypatch):
    yollar, _ = belgeler
    monkeypatch.setattr(rag, "_sohbet_akis", lambda m, **k: iter(["📄 x [1]\n💡 y"]))
    o = Oturum(son_yol="ozet", son_dosya=yollar["staj"])
    ad, veri = N.yonlendir(N.Istek("peki ne yapmalıyım?", o))
    assert (ad, veri) == ("oneri", ("dosya", yollar["staj"]))
    o2 = Oturum(son_yol="ajan", son_dosya=yollar["staj"])                  # konu belge değildi: belgeye bağlanmaz
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])
    assert N.yonlendir(N.Istek("peki ne yapmalıyım?", o2))[0] != "oneri"
    rag.son_kaynaklar.clear()


def test_oneri_baglami_maskeli(monkeypatch):
    giden = {}
    def akis(mesajlar, **k):
        giden["m"] = mesajlar[-1]["content"]
        yield "tamam [1]"
    monkeypatch.setattr(rag, "_sohbet_akis", akis)
    monkeypatch.setattr(rag, "_ollama_kontrol", lambda: None)
    parca = {"metin": "Kurulum: API_KEY=gsk_" + "a" * 40, "dosya": "kurulum.md", "yol": "/x/kurulum.md", "konum": ""}
    "".join(O.cevapla_akis("bunu nasıl çözerim?", [parca]))
    assert "gsk_" not in giden["m"] and gizli.MASKE in giden["m"]
    rag.son_kaynaklar.clear()


def test_tarif():
    assert O.tarif("sinav_programi dosyasına göre nasıl çalışmalıyım, ne önerirsin?") == "sinav_programi"
    assert O.tarif("what should I do based on the staj file?") == "staj"
