"""Uzun görevler, sadakat ölçümü ve pano: modelsiz (sahte model cevaplarıyla) ve bir uçtan uca Ollama testi."""
import json
import os
import threading
import time

import pytest

from dodi import dil, genel_bakis, gorevler as G, niyetler as N, olcum_panosu, rag, sadakat as S
from dodi.oturum import Oturum


# ---------------------------------------------------------------- sadakat
def test_iddialar_baslik_kaynak_ve_oneri_sayilmaz():
    cevap = ("## Kira\n- **Depozito** 37.000 TL [1]\n- Dr. Elif Kaya onayladı. Ev sahibi Mehmet. [1, 2]\n\n"
             "💡 Önerilerim\n1. Avukata danış.\n\n📚 Kaynaklar:\n• kira.md")
    assert S.iddialar(cevap) == ["Kira: Depozito 37.000 TL", "Kira: Dr. Elif Kaya onayladı.", "Kira: Ev sahibi Mehmet."]


def test_iddialar_ust_madde_alt_maddeye_eklenir():
    assert S.iddialar("Kişiler:\n- Ece\n  - testleri yürütecek [6]\n- Deniz: backend") == [
        "Kişiler: Ece: testleri yürütecek", "Kişiler: Deniz: backend"]


def test_iddialar_ret_cumlesi_iddia_degil():
    assert S.iddialar("Belgelerinde bununla ilgili bir bilgi bulamadım.") == []
    assert S.puan([]) is None


@pytest.mark.parametrize("iddia, kaynak, uygun", [
    ("Kira 18.500 TL", "bedel 18500", True), ("2 staj var", "Iki staj yapilir", True),
    ("Kontrol 12.01.2027", "12 Ocak 2027", True), ("Çökme %3,1", "oran %3,1", True), ("Riskler 4 seviye", "dört seviyede", True),
    ("Kira 19.000 TL", "bedel 18.500", False), ("Süre 45 gün", "40 is gunudur", False)])
def test_sayi_denetimi(iddia, kaynak, uygun):
    assert S.denetle("", iddia, kaynak, model=False)["destekli"] is uygun


def test_hakem_bozuk_cevap_verirse_puana_girmez(monkeypatch):
    def bozuk(*a):
        raise ValueError("kesik json")
    monkeypatch.setattr(S, "modele_sor", bozuk)
    o = S.olc("s", "Kira var.", [{"metin": "Kira var.", "dosya": "a"}])
    assert o["puan"] is None and o["iddialar"][0]["destekli"] is None


# ---------------------------------------------------------------- görevler
@pytest.fixture
def sahte(veri, monkeypatch):
    """İki belge; plan, bulgu, hakem ve yazar sahte. "UYDURMA" içeren bulgu dayanaksız sayılır."""
    yollar = ["/b/kira.md", "/b/rapor.md"]
    durum = {"plan": {"kapsam": "secili", "adimlar": [{"gorev": "kirayı bul", "belge": 1}, {"gorev": "bütçeyi bul", "belge": 2}]},
             "bulgu": lambda g: [f"{g} sonucu", "UYDURMA bilgi"], "cagri": []}
    monkeypatch.setattr(rag, "_ollama_kontrol", lambda: None)
    monkeypatch.setattr(rag, "indeks_durumu", lambda: {y: {"mtime": 1} for y in yollar})
    monkeypatch.setattr(genel_bakis, "belgeler", lambda: yollar)
    monkeypatch.setattr(genel_bakis, "indeksten_metin", lambda y, n=None: "metin " + y)

    def model(sistem, kullanici, sema, en_fazla):
        if sema is G._PLAN_SEMA:
            return durum["plan"]
        gorev = kullanici.split("TASK: ")[1]
        durum["cagri"].append(gorev)
        return {"bulgular": durum["bulgu"](gorev)}
    monkeypatch.setattr(G, "_model_json", model)
    monkeypatch.setattr(S, "modele_sor", lambda s, i, k: {"alinti": "", "karar": "yok" if "UYDURMA" in i else "destekli"})
    monkeypatch.setattr(rag, "_sohbet", lambda mesajlar, **k: durum.setdefault("yazar", mesajlar) and "Rapor cümlesi. [1]\nUYDURMA cümle.")
    monkeypatch.setattr(G, "_dinleyiciler", [])
    yield durum
    dil.ayarla("tr")


def test_gorev_bolunur_denetlenir_raporlanir(sahte):
    g = G.calistir(G.olustur("kira ve bütçe"))
    assert g["durum"] == "bitti" and [a["belge"] for a in g["adimlar"]] == ["kira.md", "rapor.md"]
    assert g["adimlar"][0]["bulgular"] == ["kirayı bul sonucu"]
    assert g["adimlar"][0]["elenen"] == [{"metin": "UYDURMA bilgi", "neden": "yok"}]
    assert "UYDURMA" not in sahte["yazar"][1]["content"]              # elenen bulgu yazara gitmez
    assert g["sadakat"] == 0.5 and "⚠" in g["rapor"] and "[1] kira.md" in g["rapor"]
    assert G.yukle(g["id"])["rapor"] == g["rapor"]


def test_butun_belgeler_belge_basina_bir_alt_ajan(sahte, monkeypatch):
    sahte["plan"] = {"kapsam": "butun_belgeler", "adimlar": [{"gorev": "x", "belge": 0}]}
    monkeypatch.setattr(G, "EN_FAZLA_BELGE", 1)
    g = G.calistir(G.olustur("bütün belgelerimdeki tarihler"))
    assert [a["yol"] for a in g["adimlar"]] == ["/b/kira.md"] and g["kapsam_disi"] == ["rapor.md"]
    assert "1 belgeye bakılmadı" in g["rapor"]


def test_bozuk_plan_tek_aramaya_duser(sahte):
    sahte["plan"] = {}
    adimlar, _ = G.planla("istek", "tr")
    assert [(a["gorev"], a["yol"]) for a in adimlar] == [("istek", None)]


def test_bir_alt_ajanin_hatasi_otekileri_durdurmaz(sahte):
    def bulgu(g):
        if "kira" in g:
            raise RuntimeError("okunamadı")
        return ["bütçe 5"]
    sahte["bulgu"] = bulgu
    monkey = G.calistir(G.olustur("i"))
    assert [a["durum"] for a in monkey["adimlar"]] == ["hata", "bitti"] and monkey["durum"] == "bitti"
    assert "❌" in monkey["rapor"]


def test_iptal_ve_devam_yalniz_kalani_yapar(sahte):
    g = G.olustur("i")
    G._calisan[g["id"]] = threading.Event()
    asil = sahte["bulgu"]
    def bulgu(gorev):
        if "bütçe" in gorev:
            G.iptal(g["id"])
        return asil(gorev)
    sahte["bulgu"] = bulgu
    G.calistir(g)
    assert g["durum"] == "iptal" and [a["durum"] for a in g["adimlar"]] == ["bitti", "bekliyor"]
    sahte["bulgu"], sahte["cagri"][:] = asil, []
    G.devam(g["id"])
    son = time.time() + 5
    while g["id"] in G._calisan and time.time() < son:
        time.sleep(0.02)
    assert G.yukle(g["id"])["durum"] == "bitti" and sahte["cagri"] == ["bütçeyi bul"]


def test_dodi_kapaninca_gorev_yarim_gorunur(sahte):
    g = G.olustur("i")
    g.update(durum="calisiyor", adimlar=[G._adim(1, "a"), G._adim(2, "b")])
    g["adimlar"][0]["durum"], g["adimlar"][1]["durum"] = "bitti", "calisiyor"
    G._kaydet(g)
    y = G.yukle(g["id"])
    assert y["durum"] == "yarim" and [a["durum"] for a in y["adimlar"]] == ["bitti", "bekliyor"]


def test_hicbir_sey_bulunamazsa_rapor_uydurulmaz(sahte):
    sahte["bulgu"] = lambda g: []
    g = G.calistir(G.olustur("kasko"))
    assert g["durum"] == "bitti" and g["sadakat"] is None and rag.ret_mi(g["rapor"]) and "yazar" not in sahte


def test_kimlik_dosya_yolu_olamaz(veri):
    with pytest.raises(ValueError):
        G.yukle("../sir")


def test_onek_kesin_yoldur_ve_belge_yoksa_baslamaz(veri):
    i = N.Istek("görev: iki sözleşmeyi incele", Oturum())
    assert N.kesin_yol(i) == ("gorev_baslat", "iki sözleşmeyi incele")
    assert "belge yok" in "".join(N.cevapla(i, "gorev_baslat", "x")) and G.listele() == []


# ---------------------------------------------------------------- pano
def test_pano_bos_kurulumda_da_acilir(veri, tmp_path, monkeypatch):
    monkeypatch.setattr(olcum_panosu, "OLCUM_DIR", str(tmp_path / "yok"))
    with open(olcum_panosu.yaz("tr"), encoding="utf-8") as f:
        assert "Henüz ölçüm yok" in f.read()


@pytest.mark.parametrize("d", ["tr", "en"])
def test_pano_kayitlari_ve_gorevleri_kacisli_yazar(sahte, d):
    G.calistir(G.olustur("<script>alert(1)</script>"))
    sayfa = olcum_panosu.html(d)
    assert "&lt;script&gt;alert(1)" in sayfa and "<script>alert" not in sayfa and "<svg" in sayfa
    assert "http" not in sayfa                                         # dışarı bağlantı yok
    assert os.path.dirname(olcum_panosu.yaz(d)) == str(rag.DATA_DIR)   # kişisel veri depo klasörüne yazılmaz


# ---------------------------------------------------------------- gerçek model
@pytest.mark.ollama
def test_gercek_modelle_iki_belgeli_gorev(veri, ornek_belgeler):
    dil.ayarla("tr")
    rag.klasor_ekle(str(ornek_belgeler))
    rag.indeksle()
    g = G.calistir(G.olustur("Kira sözleşmesindeki depozitoyu ve staj yönetmeliğindeki zorunlu staj süresini raporla."))
    assert g["durum"] == "bitti", g["hata"]
    assert "37.000" in g["rapor"] and "40" in g["rapor"], json.dumps(g, ensure_ascii=False, indent=1)
    assert g["sadakat"] >= 0.5
