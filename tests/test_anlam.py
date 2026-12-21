"""Anlam katmanı (dodi/anlam.py) ve niyetle yönlendirme (niyetler.niyetle).

Çoğu test sahte vektörlerle çalışır (Ollama gerekmez). Gerçek modelle doğruluk ölçümü en altta (@ollama).
"""
import json

import numpy as np
import pytest

from dodi import anlam, rag, niyetler as N
from dodi.niyet_ornekleri import NIYETLER, TANIMLAR
from dodi.oturum import Oturum


def karar(niyet):
    return anlam.Karar(niyet, 0.9, 0.2, "vektör", [(niyet, 0.9)])


def yonlendir(metin, niyet, oturum=None):
    return N.niyetle(N.Istek(metin, oturum or Oturum()), karar(niyet))


# ---------------------------------------------------------------- katalog
def test_her_niyetin_tanimi_ve_yolu_var():
    assert set(TANIMLAR) == set(NIYETLER)
    yolsuz = [n for n in NIYETLER if n not in N.NIYET_YOLU and not n.startswith("ajan_")]
    assert not yolsuz, f"Yolu olmayan niyetler: {yolsuz}"
    assert set(N.NIYET_YOLU) <= set(NIYETLER), "niyetler.py'de örneği olmayan niyet adı var"


def test_ornekler_tekil_ve_yeterli():
    tum = [c for ks in NIYETLER.values() for c in ks]
    tekrar = {c for c in tum if tum.count(c) > 1}
    assert not tekrar, f"Birden çok niyette ya da iki kez geçen örnekler: {tekrar}"
    az = [n for n, ks in NIYETLER.items() if len(ks) < 7]
    assert not az, f"7'den az örneği olan niyetler: {az}"


def test_olcum_seti_orneklerden_bagimsiz():
    from degerlendirme.niyet_seti import SET
    tum = {rag._kucuk(c) for ks in NIYETLER.values() for c in ks}
    kopya = [c for c, _ in SET if rag._kucuk(c) in tum]
    assert not kopya, f"Ölçüm cümleleri örnek listesinde de var (ölçüm ezber ölçer): {kopya}"
    assert {n for _, n in SET} <= set(NIYETLER)


# ---------------------------------------------------------------- niyet → yol (veri hazırlama)
@pytest.mark.parametrize("metin, niyet, beklenen", [
    ("bugün ne var ne yok", "brifing", "brifing"),
    ("adresimi hafızandan çıkar", "hafiza_unut", "hafiza_unut"),
    ("hakkımda neler biliyorsun", "hafiza_liste", "hafiza_liste"),
    ("eski sohbetlerimizde kiradan bahsetmiş miydik", "sohbet_ara", "sohbet_ara"),
    ("ping me at 8 to submit the form", "hatirlatma_ekle", "hatirlatma_ekle"),
    ("drop the laundry reminder", "hatirlatma_iptal", "hatirlatma_iptal"),
    ("do I have any reminders set", "hatirlatma_liste", "hatirlatma_liste"),
    ("ekonometri notundan mini test yapalım", "quiz", "quiz"),
    ("tüm dokümanlarıma göz at", "genel_bakis", "genel_bakis"),
    ("aldığım notlara bakalım", "not_liste", "not_liste"),
    ("get rid of my last note", "not_sil", "not_sil"),
    ("kaydettiğim siteleri bir daha indir", "web_guncelle", "web_guncelle"),
    ("hocamın attığı maildeki ödevi belgelerime al", "mail_ekle", "mail_ekle"),
    ("dün akşam hangi dosyayı düzenliyordum", "son_dosyalar", "son_liste"),
    ("en son indirdiğim pdf'i aç", "son_dosyalar", "son_ac"),
    ("sinav programını nereye koymuştum", "dosya_bul", "dosya_bul"),
    ("bütçe tablosunu getir", "dosya_ac", "dosya_ac"),
    ("iki rapor sürümünü kıyasla", "karsilastir", "karsilastir_sec"),
    ("kira_sozlesmesi_2025 ile kira_sozlesmesi_2026", "karsilastir", "karsilastir"),
    ("yeni mail var mı", "ajan_mail", "ajan"),
    ("perşembe takvimim dolu mu", "ajan_takvim", "ajan"),
    ("transformer nasıl çalışır", "soru", "ajan"),          # belgelerde karşılığı yok: Groq
])
def test_niyet_dogru_yola_gider(sahte_ev, metin, niyet, beklenen):
    assert yonlendir(metin, niyet)[0] == beklenen


def test_dosya_bul_bulunan_dosyayi_tasir(sahte_ev):
    yol, bulunan = yonlendir("sinav programım nerede kayıtlı", "dosya_bul")
    assert yol == "dosya_bul" and bulunan and bulunan[0]["yol"].endswith("sinav_programi.pdf")


def test_not_ekle_metni_ayiklanir(sahte_ev, monkeypatch):
    monkeypatch.setattr(anlam, "icerik_cikar", lambda m, n: pytest.fail("kural yetiyorsa model çağrılmaz"))
    assert yonlendir("bunu bir kenara yaz: anahtar komşuda", "not_ekle") == ("not_ekle", "anahtar komşuda")
    assert yonlendir("make a note that the gym closes at 10", "not_ekle") == ("not_ekle", "the gym closes at 10")


def test_not_ekle_kural_yetmezse_model_ayiklar(sahte_ev, monkeypatch):
    monkeypatch.setattr(anlam, "icerik_cikar", lambda m, n: "anahtar komşuda")
    assert yonlendir("anahtarın komşuda olduğunu bir kenara yazsana", "not_ekle") == ("not_ekle", "anahtar komşuda")


def test_hafiza_ekle_kural_yetmezse_model_ayiklar(sahte_ev, monkeypatch):
    monkeypatch.setattr(anlam, "icerik_cikar", lambda m, n: "en sevdiğim renk bordo")
    assert yonlendir("en sevdiğim rengin bordo olduğunu bil", "hafiza_ekle") == (
        "hafiza_ekle", ("en sevdiğim renk bordo", None))


def test_veri_cikmazsa_bilgi_sorusu_olur(sahte_ev, monkeypatch):
    """Not metni ayıklanamadı → not eklenmez; mesaj bilgi sorusu gibi (burada Groq'a) gider."""
    monkeypatch.setattr(anlam, "icerik_cikar", lambda m, n: None)
    assert yonlendir("not", "not_ekle") == ("ajan", None)


def test_belgelerle_ilgisiz_oneri_groqa(sahte_ev):
    assert yonlendir("hafta sonu için bir film önerir misin", "oneri") == ("ajan", None)


def test_oneri_az_once_konusulan_belgeyle(sahte_ev):
    o = Oturum()
    yol = str(sahte_ev / "Belgeler/kira_sozlesmesi_2026.txt")
    o.son_dosyayi_hatirla(yol, rag.NOT_DIR)
    o.son_yol = "belge"
    assert yonlendir("bu durumda ne yapsam", "oneri", o) == ("oneri", ("dosya", yol))


def test_takvim_niyetinde_belge_kelimeleri_belgeye_kaydirmaz(sahte_ev, monkeypatch):
    monkeypatch.setattr(rag, "dosya_bul", lambda q: "/x/fatura.pdf")
    assert yonlendir("faturayla ilgili maili bul", "ajan_mail") == ("ajan", None)


def test_ozet_niyeti_dosya_bulunca_ozet(sahte_ev, monkeypatch):
    monkeypatch.setattr(rag, "dosya_bul", lambda q: "/x/sigorta.pdf")
    assert yonlendir("sigorta poliçesine bir bak", "ozet") == ("ozet", "/x/sigorta.pdf")


# ---------------------------------------------------------------- katmanlar
def test_kesin_kurallar_modelden_once(sahte_ev, monkeypatch):
    monkeypatch.setattr(anlam, "ACIK", True)
    monkeypatch.setattr(anlam, "karar", lambda m: pytest.fail("kesin kural varken model çağrılmaz"))
    assert N.yonlendir(N.Istek("not al: dolap şifresi 4821", Oturum())) == ("not_ekle", "dolap şifresi 4821")
    assert N.yonlendir(N.Istek("hatırla: kahvemi sütsüz içerim", Oturum()))[0] == "hafiza_ekle"
    assert N.yonlendir(N.Istek("https://ornek.com/a bunu ekle", Oturum()))[0] == "web"
    o = Oturum()
    o.beklet("quiz", {"sorular": [{"soru": "s", "cevap": "c", "alinti": "c"}], "sira": 0, "puanlar": [],
                      "kaynaklar": ["a"], "yol": None})
    assert N.yonlendir(N.Istek("mitokondri", o))[0] == "quiz_cevap"


def test_anlam_calismazsa_kurallar(sahte_ev, monkeypatch):
    monkeypatch.setattr(anlam, "ACIK", True)
    monkeypatch.setattr(rag, "_gom", lambda m: (_ for _ in ()).throw(ConnectionError("Ollama kapalı")))
    anlam.sifirla()
    assert anlam.karar("notlarımı göster") is None
    assert N.yonlendir(N.Istek("notlarımı göster", Oturum())) == ("not_liste", None)


def test_anlam_karari_kullanilir(sahte_ev, monkeypatch):
    monkeypatch.setattr(anlam, "ACIK", True)
    monkeypatch.setattr(anlam, "karar", lambda m: karar("not_ekle"))
    # Kurallar bu cümleyi tanımıyordu (Groq'a giderdi); anlam katmanı not olduğunu biliyor
    assert N.yonlendir(N.Istek("bunu bir kenara yaz: anahtar komşuda", Oturum())) == ("not_ekle", "anahtar komşuda")


# ---------------------------------------------------------------- vektörler ve karar eşikleri (sahte gömme)
def _sahte_gom(metinler):
    """Kelime torbası vektörü: aynı kelimeler → yakın vektör. Gerçek modelin yerine, deterministik."""
    vektorler = []
    for m in metinler:
        v = np.zeros(256, dtype=np.float32)
        for w in rag._kucuk(m).split():
            v[hash(w) % 256] += 1
        vektorler.append(v + 1e-3)
    return vektorler


@pytest.fixture
def sahte_vektor(veri, monkeypatch):
    sayac = {"gom": 0}

    def gom(m):
        sayac["gom"] += len(m)
        return _sahte_gom(m)
    monkeypatch.setattr(rag, "_gom", gom)
    monkeypatch.setattr(anlam, "ACIK", True)
    anlam.sifirla()
    yield sayac
    anlam.sifirla()


def test_vektorler_onbellege_yazilir_ve_okunur(sahte_vektor):
    anlam.hazirla()
    ornek_sayisi = sum(len(ks) for ks in NIYETLER.values())
    assert sahte_vektor["gom"] == ornek_sayisi
    anlam.sifirla()
    anlam.hazirla()                                    # diskten: yeniden gömülmez
    assert sahte_vektor["gom"] == ornek_sayisi


def test_ornekler_degisince_yeniden_hesaplanir(sahte_vektor, monkeypatch):
    anlam.hazirla()
    anlam.sifirla()
    monkeypatch.setitem(NIYETLER, "brifing", NIYETLER["brifing"] + ["yeni bir brifing cümlesi"])
    anlam.hazirla()
    assert sahte_vektor["gom"] > 2 * sum(len(ks) for ks in NIYETLER.values()) - 5


def test_acik_farkla_onde_ise_model_cagrilmaz(sahte_vektor, monkeypatch):
    monkeypatch.setattr(anlam, "modele_sor", lambda m, a: pytest.fail("açık farkta model çağrılmaz"))
    monkeypatch.setattr(anlam, "sirala", lambda m: [("not_liste", 0.9), ("not_sil", 0.7), ("soru", 0.5)])
    k = anlam.karar("notlarımı göster")
    assert (k.niyet, k.kaynak) == ("not_liste", "vektör")


def test_kararsizsa_model_secer(sahte_vektor, monkeypatch):
    sorulan = {}
    monkeypatch.setattr(anlam, "sirala", lambda m: [("hafiza_unut", 0.72), ("quiz", 0.70), ("soru", 0.6),
                                                    ("oneri", 0.5), ("brifing", 0.4)])
    monkeypatch.setattr(anlam, "modele_sor", lambda m, a: sorulan.setdefault("adaylar", a) and "quiz")
    k = anlam.karar("sinav icin beni bu dosyadan sina")
    assert (k.niyet, k.kaynak) == ("quiz", "model")
    assert sorulan["adaylar"] == ["hafiza_unut", "quiz", "soru", "oneri"]


def test_model_hata_verirse_vektorun_birincisi(sahte_vektor, monkeypatch):
    monkeypatch.setattr(anlam, "sirala", lambda m: [("quiz", 0.55), ("soru", 0.54)])
    monkeypatch.setattr(anlam, "modele_sor", lambda m, a: (_ for _ in ()).throw(TimeoutError()))
    assert anlam.karar("x").niyet == "quiz"


def test_sahte_vektorle_gercek_siralama(sahte_vektor):
    sira = anlam.sirala("notlarımı göster")
    assert sira[0][0] == "not_liste" and len(sira) == len(NIYETLER)


class _SahteIstemci:
    def __init__(self, cevap):
        self.cevap = cevap

    def chat(self, **k):
        return {"message": {"content": json.dumps(self.cevap)}}


def test_model_aday_disi_niyet_veremez(monkeypatch):
    monkeypatch.setattr(rag, "_ollama_istemci", lambda: _SahteIstemci({"niyet": "brifing"}))
    assert anlam.modele_sor("x", ["quiz", "soru"]) == "quiz"


def test_icerik_cikar_uydurmayi_reddeder(monkeypatch):
    monkeypatch.setattr(rag, "_ollama_istemci", lambda: _SahteIstemci({"metin": "the key is with the neighbour"}))
    assert anlam.icerik_cikar("anahtarın komşuda olduğunu bir kenara yaz", "not_ekle") is None
    monkeypatch.setattr(rag, "_ollama_istemci", lambda: _SahteIstemci({"metin": "anahtarın komşuda"}))
    assert anlam.icerik_cikar("anahtarın komşuda olduğunu bir kenara yaz", "not_ekle") == "anahtarın komşuda"


# ---------------------------------------------------------------- gerçek model: doğruluk
@pytest.mark.ollama
def test_gercek_modelle_dogruluk(veri, monkeypatch):
    """Örneklerden bağımsız ölçüm setinde en az %90 (ölçüldüğünde %95). Ayrıntı: python -m degerlendirme.niyet"""
    from degerlendirme.niyet_seti import SET
    monkeypatch.setattr(anlam, "ACIK", True)
    anlam.sifirla()
    yanlis = [(c, b, k.niyet) for c, b in SET if (k := anlam.karar(c)).niyet != b]
    anlam.sifirla()
    assert len(yanlis) <= len(SET) * 0.10, "\n".join(f"{c!r}: beklenen {b}, çıkan {g}" for c, b, g in yanlis)


def test_hicbir_niyete_yakin_degilse_soru_ve_model_cagrilmaz(sahte_vektor, monkeypatch):
    monkeypatch.setattr(anlam, "modele_sor", lambda m, a: pytest.fail("düşük puanda model çağrılmaz"))
    monkeypatch.setattr(anlam, "sirala", lambda m: [("oneri", 0.43), ("soru", 0.42), ("hatirlatma_ekle", 0.38)])
    assert anlam.karar("L1 düzenlileştirme ağırlıklara ne yapar?").niyet == "soru"


def test_model_adaylarinda_soru_hep_var(sahte_vektor, monkeypatch):
    sorulan = {}
    monkeypatch.setattr(anlam, "sirala", lambda m: [("not_ekle", 0.58), ("oneri", 0.57), ("dosya_bul", 0.55),
                                                    ("son_dosyalar", 0.54), ("soru", 0.50)])
    monkeypatch.setattr(anlam, "modele_sor", lambda m, a: sorulan.setdefault("a", a) and "soru")
    assert anlam.karar("Spor salonundaki dolap şifrem neydi?").niyet == "soru"
    assert sorulan["a"][-1] == "soru"


def test_soru_karari_kurallara_birakilir(sahte_ev, monkeypatch):
    """Bilgi sorusunda kurallar karar verir: "X nerede?" dosya bulucuya, belge araması, Groq."""
    monkeypatch.setattr(anlam, "ACIK", True)
    monkeypatch.setattr(anlam, "karar", lambda m: karar("soru"))
    assert N.yonlendir(N.Istek("kira sözleşmem nerede?", Oturum()))[0] == "dosya_bul"
    assert N.yonlendir(N.Istek("python ve java farkı", Oturum()))[0] == "ajan"
