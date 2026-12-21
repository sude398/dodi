"""Uzun süreli hafıza: komutlar, projeler, ilgili kayıtlar, öneri onayı, Groq bağlamı (Ollama'sız)."""
import pytest

from dodi import hafiza as H, rag


@pytest.fixture
def ollamasiz(monkeypatch, veri):
    """Gömme yok (kelime eşleşmesine düşülür); yerel sohbet modeli çağrılırsa test söyler."""
    monkeypatch.setattr(rag, "_gom", lambda m: (_ for _ in ()).throw(rag.OllamaYok("kapalı")))
    monkeypatch.setattr(rag, "_sohbet", lambda *a, **k: (_ for _ in ()).throw(rag.OllamaYok("kapalı")))
    return veri


@pytest.mark.parametrize("cumle, beklenen", [
    ("hatırla: kahvemi sütsüz içerim", ("kahvemi sütsüz içerim", None)),
    ("Bunu hatırla: annemin doğum günü 3 Mayıs", ("annemin doğum günü 3 Mayıs", None)),
    ("hafızana ekle: vegan değilim", ("vegan değilim", None)),
    ("Dodi projesi için hatırla: arayüz CustomTkinter", ("arayüz CustomTkinter", "Dodi")),
    ("hatırla: bitirme projesi için: teslim 5 Haziran", ("teslim 5 Haziran", "Bitirme")),
    ("toplantılar hep salı günleri diye hatırla", ("toplantılar hep salı günleri", None)),
    ("remember: I prefer short answers", ("I prefer short answers", None)),
    ("for the thesis project remember: use APA style", ("use APA style", "Thesis")),
    ("yarın 10'da dişçiyi hatırlat", None),
    ("beni yarın uyandırmayı hatırlat", None),
    ("remember that the wifi password is 1234", None),           # bu not olarak kalır
    ("hatırladın mı dün ne konuştuk", None),
    ("hatırla", None),
])
def test_komut_coz(cumle, beklenen):
    assert H.komut_coz(cumle) == beklenen


def test_ekle_proje_tasi_sil(ollamasiz):
    k = H.ekle("Kahvesini sütsüz içer")
    assert k["proje"] == H.GENEL and k["vektor"] is None
    d = H.ekle("Arayüz CustomTkinter ile", proje="dodi")
    assert d["proje"] == "Dodi"
    assert H.ekle("Testler pytest ile", proje="DODİ")["proje"] == "Dodi"   # aynı proje, harf farkı yok sayılır
    assert H.projeler() == [H.GENEL, "Dodi"]
    H.tasi(k["id"], "Kişisel")
    assert [x["metin"] for x in H.gruplu()["Kişisel"]] == ["Kahvesini sütsüz içer"]
    H.proje_yeniden_adlandir("Kişisel", "Ben")
    assert "Kişisel" not in H.projeler() and H.kayitlar("Ben")
    H.proje_sil("Dodi")                                        # kayıtlar Genel'e geçer, silinmez
    assert len(H.kayitlar(H.GENEL)) == 2 and "Dodi" not in H.projeler()
    assert H.sil(d["id"]) and not H.sil(d["id"])
    with pytest.raises(ValueError):
        H.proje_sil(H.GENEL)


def test_proje_tahmini(ollamasiz, monkeypatch):
    H.proje_ekle("Dodi")
    H.proje_ekle("Bitirme tezi")
    assert H.proje_tahmin_et("Dodi'nin ikonu kuzu") == "Dodi"            # ad geçiyor: modele gidilmez
    assert H.proje_tahmin_et("hiçbir şey") == H.GENEL                    # model kapalı → Genel
    monkeypatch.setattr(rag, "_sohbet", lambda *a, **k: "- bitirme TEZİ.")
    assert H.proje_tahmin_et("danışmanım APA istiyor") == "Bitirme tezi"
    monkeypatch.setattr(rag, "_sohbet", lambda *a, **k: "Yepyeni Proje")  # listede yoksa yeni açılmaz
    assert H.proje_tahmin_et("x y z") == H.GENEL


def test_ilgili_ve_groq_baglami(ollamasiz, monkeypatch):
    assert H.baglam_metni("kahve") == ""
    H.ekle("Kahvesini sütsüz içer", tahmin=False)
    H.ekle("Arayüz CustomTkinter ile yazıldı", proje="Dodi")
    assert [k["metin"] for k in H.ilgili("kahve sipariş edecek misin?")] == ["Kahvesini sütsüz içer"]
    blok = H.baglam_metni("Dodi arayüzü hangi kütüphaneyle yazıldı?")
    assert "CustomTkinter" in blok and "proje: Dodi" in blok and "Kahve" not in blok
    # gömme varsa kosinüs kullanılır
    vektorler = {"a": [1, 0], "b": [0, 1]}
    monkeypatch.setattr(rag, "_gom", lambda m: [vektorler["a" if "kahve" in rag._kucuk(m[0]) else "b"]])
    H.ekle("Kahve: sütsüz", tahmin=False)
    assert sorted(k["metin"] for k in H.ilgili("kahve")) == ["Kahve: sütsüz", "Kahvesini sütsüz içer"]
    assert all(k["vektor"] for k in H.kayitlar())               # Ollama gelince eksik vektörler tamamlandı


def test_oneri_suzgeci(ollamasiz, monkeypatch):
    cagrildi = []
    monkeypatch.setattr(rag, "_sohbet", lambda *a, **k: cagrildi.append(1) or "Kahvesini sütsüz içer.")
    assert H.oneri("hava nasıl olacak yarın?") is None                     # soru: modele hiç gitmez
    assert H.oneri("teşekkürler") is None
    assert not cagrildi
    assert H.oneri("ben kahvemi hep sütsüz içerim") == "Kahvesini sütsüz içer."
    H.ekle("Kahvesini sütsüz içer.", tahmin=False)
    assert H.oneri("ben kahvemi hep sütsüz içerim") is None                # zaten biliyor
    monkeypatch.setattr(rag, "_sohbet", lambda *a, **k: "YOK")
    assert H.oneri("ben bugün çok yorgunum ama") is None
    monkeypatch.setenv("DODI_HAFIZA_ONERI", "0")
    monkeypatch.setattr(rag, "_sohbet", lambda *a, **k: "Python kullanır.")
    assert H.oneri("ben hep Python kullanıyorum") is None


def test_sohbette_kaydet_listele_unut(ollamasiz, beyin):
    sor = lambda q: "".join(beyin.dodi_cevap_akisi(q))  # noqa: E731
    assert "Hafızamda henüz" in sor("hafızanda neler var?")
    assert "Hafızama ekledim (Dodi)" in sor("Dodi projesi için hatırla: ikon kuzu resmi")
    assert "Hafızama ekledim (Genel)" in sor("hatırla: kahvemi sütsüz içerim")
    liste = sor("neler hatırlıyorsun?")
    assert "📁 Dodi" in liste and "• ikon kuzu resmi" in liste and "📁 Genel" in liste
    assert "kahve" not in sor("Dodi projesinde hafızanda neler var?")
    assert "Unuttum: ikon kuzu resmi" in sor("hafızandan sil: kuzu ikon")
    assert "Unuttum: kahvemi sütsüz içerim" in sor("bunu unut")
    assert not beyin.groqa_giden


def test_oneri_onayi(ollamasiz, beyin, monkeypatch):
    monkeypatch.setattr(beyin, "_hafiza_onerisi",
                        lambda q: {"metin": "Vegan beslenir.", "proje": H.GENEL} if "vegan" in q else None)
    cevap = "".join(beyin.dodi_cevap_akisi("ben veganım bu arada, bir tarif önerir misin"))
    assert "(GROQ)" in cevap and "Bunu hafızama ekleyeyim mi?" in cevap and "Vegan beslenir." in cevap
    assert "Hafızama ekledim" in "".join(beyin.dodi_cevap_akisi("evet"))
    assert [k["metin"] for k in H.kayitlar()] == ["Vegan beslenir."]
    "".join(beyin.dodi_cevap_akisi("ben veganım"))
    assert "eklemedim" in "".join(beyin.dodi_cevap_akisi("hayır"))
    assert len(H.kayitlar()) == 1
    "".join(beyin.dodi_cevap_akisi("ben veganım"))
    "".join(beyin.dodi_cevap_akisi("hava nasıl"))                   # başka bir şey sorulunca öneri düşer
    assert "Hafızama" not in "".join(beyin.dodi_cevap_akisi("evet"))
