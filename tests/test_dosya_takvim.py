"""Dosya bulucu ve belgeden takvime (Ollama, Google ve ev klasörü olmadan)."""
import os
from datetime import date, time

import pytest

from dodi import rag, dosya_bulucu as DB, belgeden_takvime as BT, kaynak_ac


# ================================================================ dosya bulucu
@pytest.fixture
def ev(veri, tmp_path, monkeypatch):
    """Sahte ev klasörü; içerik araması kapalı (rag.ara boş döner)."""
    kok = tmp_path / "ev"
    for ad in ["Belgeler/Ev/kira_sozlesmesi_kadikoy.pdf", "Belgeler/Ev/kira_sozlesmesi_eskisehir.docx",
               "Indirilenler/ozgecmis_2026.pdf", "Indirilenler/IMG_2041.jpg", "Masaustu/Okul/Veri Yapilari Odev2.docx",
               "Masaustu/Okul/butce_2026.xlsx", "Masaustu/Okul/butce_notlari.txt", ".gizli/sifreler.txt",
               "proje/node_modules/kira_paketi.js", "Sunumlar/yapay_zeka_etigi.pptx"]:
        (kok / ad).parent.mkdir(parents=True, exist_ok=True)
        (kok / ad).write_text("x")
    monkeypatch.setattr(DB, "ARAMA_KOKLERI", [str(kok)])
    monkeypatch.setattr(DB, "_ev_listesi", [])
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])
    return kok


@pytest.mark.parametrize("metin, tur, acik", [
    ("kira sözleşmem nerede?", "bul", False), ("bütçe tablom hangi klasörde?", "bul", True),
    ("proje raporu dosyalarımı bul", "bul", True), ("sunumumu aç", "ac", True),
    ("özgeçmişimi açar mısın", "ac", False), ("where is my resume", "bul", False)])
def test_niyet(metin, tur, acik):
    assert DB.niyet(metin) == {"tur": tur, "acik": acik}


@pytest.mark.parametrize("metin", ["depozito ne kadar?", "yarın hava nasıl", "not al: süt"])
def test_dosya_istegi_olmayanlar(metin):
    assert DB.niyet(metin) is None


def test_ekli_turkce_ad_eslesir(ev):
    adlar = [os.path.basename(s["yol"]) for s in DB.bul("kira sözleşmem nerede?")]
    assert set(adlar[:2]) == {"kira_sozlesmesi_kadikoy.pdf", "kira_sozlesmesi_eskisehir.docx"}
    assert "kira_paketi.js" not in adlar                       # node_modules atlanır


def test_tur_kelimesi_uzantiyi_one_alir(ev):
    assert os.path.basename(DB.bul("bütçe tablom nerede")[0]["yol"]) == "butce_2026.xlsx"


def test_yazim_hatasi_ve_rakamli_ad(ev):
    assert os.path.basename(DB.bul("veri yapilari odevimi bul")[0]["yol"]) == "Veri Yapilari Odev2.docx"
    assert os.path.basename(DB.bul("özgecmişim nerde")[0]["yol"]) == "ozgecmis_2026.pdf"


def test_gizli_klasor_aranmaz(ev):
    assert DB.bul("şifreler dosyası nerede") == []


def test_sadece_tur_soylenirse_son_dosyalar(ev):
    assert [os.path.basename(s["yol"]) for s in DB.bul("sunumumu aç")] == ["yapay_zeka_etigi.pptx"]


def test_icerikten_bulma(ev, monkeypatch):
    hedef = str(ev / "Belgeler/Ev/kira_sozlesmesi_kadikoy.pdf")
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [{"yol": hedef, "skor": 0.62}])
    s = DB.bul("içinde depozito geçen dosyayı bul")
    assert s[0]["yol"] == hedef and s[0]["neden"] == "içerik"


def test_cevap_ve_kaynak_dugmeleri(ev):
    metin = DB.cevap("bütçe tablom nerede")
    assert "butce_2026.xlsx" in metin and "Masaustu" in metin
    assert rag.son_kaynaklar[0]["klasor"] is True


def test_ac_tek_aday_varsa_acar(ev):
    acilan = []
    assert DB.cevap("özgeçmişimi aç", "ac", ac=acilan.append).startswith("↗ Açtım: ozgecmis_2026.pdf")
    assert acilan == [str(ev / "Indirilenler/ozgecmis_2026.pdf")]


def test_ac_birden_cok_esit_aday_varsa_sorar(ev):
    acilan = []
    assert "Hangisini açayım" in DB.cevap("kira sözleşmemi aç", "ac", ac=acilan.append) and acilan == []


def test_yonlendirme(ev, beyin):
    assert beyin.yonlendir("kira sözleşmem nerede?")[0] == "dosya_bul"
    assert beyin.yonlendir("Ayşe nerede çalışıyor?")[0] == "ajan"      # ada uyan dosya yok: dosya sorusu değil
    assert beyin.yonlendir("yarınki toplantı nerede?")[0] == "ajan"     # takvim sorusu


def test_klasorde_goster(tmp_path, monkeypatch):
    dosya = tmp_path / "a b.pdf"; dosya.write_text("x")
    komutlar = []
    monkeypatch.setattr(kaynak_ac, "_baslat", komutlar.append)
    kaynak_ac.klasorde_goster(str(dosya))
    assert komutlar and (str(dosya) in " ".join(komutlar[0]) or dosya.as_uri() in " ".join(komutlar[0])
                         or str(tmp_path) in " ".join(komutlar[0]))


# ================================================================ belgeden takvime
@pytest.mark.parametrize("metin, beklenen", [
    ("hepsini ekle", [1, 2, 3, 4]), ("evet", [1, 2, 3, 4]), ("tamam ekle", [1, 2, 3, 4]),
    ("1 ve 3'ü ekle", [1, 3]), ("sadece 2", [2]), ("1-3 ekle", [1, 2, 3]), ("2 hariç hepsi", [1, 3, 4]),
    ("3", [3]), ("vazgeç", []), ("hayır ekleme", []), ("9'u ekle", None),
    ("depozito ne kadar?", None), ("yarın hava nasıl", None)])
def test_onay_secimi(metin, beklenen):
    assert BT.secim(metin, 4) == beklenen


@pytest.mark.parametrize("metin", ["bu sınav programını takvimime ekle", "staj_yonetmeligi'ndeki tarihleri takvime aktar",
                                   "belgedeki tarihleri takvime işle"])
def test_takvime_ekle_komutu(metin):
    assert BT.komut_mu(metin)


@pytest.mark.parametrize("gun, var", [(date(2027, 1, 14), True), (date(2027, 1, 12), True), (date(2027, 1, 18), True),
                                      (date(2027, 1, 20), True), (date(2027, 2, 1), True), (date(2027, 1, 15), False),
                                      (date(2027, 3, 14), False)])
def test_tarih_belgede_mi(gun, var):
    metin = ("Veri Yapıları 14 Ocak 2027. ML: 12.01.2027. İstatistik 18 Ocak'ta. Final haftası 19-20 Ocak. "
             "Bütünleme 1 Şubat'ta başlar.")
    assert BT.tarih_belgede_mi(gun, metin) is var


def test_cikar_uydurma_gecmis_ve_tekrar_ayiklanir(monkeypatch):
    monkeypatch.setattr(BT, "_model_cagir", lambda metin, bugun: [
        {"baslik": "ML vizesi", "tarih": "2027-01-12", "baslangic": "10:00", "bitis": "12:00", "yer": "B204"},
        {"baslik": "ML vizesi", "tarih": "2027-01-12", "baslangic": "10:00", "bitis": None, "yer": None},  # tekrar
        {"baslik": "Uydurma toplantı", "tarih": "2027-01-15", "baslangic": "09:00"},                        # belgede yok
        {"baslik": "Eski sonuç", "tarih": "2026-09-05", "baslangic": None},                                 # geçmiş
        {"baslik": "Teslim", "tarih": "2027-01-21", "baslangic": "25:99", "bitis": "08:00"},                # bozuk saat
        {"baslik": "", "tarih": "2027-01-21"}, {"baslik": "Tarihsiz", "tarih": "yakında"}])
    metin = "ML vizesi 12.01.2027 10:00 B204. Proje teslimi 21 Ocak 2027. Sonuçlar 5 Eylül 2026'da açıklandı."
    s = BT.cikar("x.docx", bugun=date(2026, 12, 17), metin=metin)
    assert [(e["baslik"], e["tarih"], e["baslangic"]) for e in s["etkinlikler"]] == [
        ("ML vizesi", date(2027, 1, 12), time(10, 0)), ("Teslim", date(2027, 1, 21), None)]
    assert s["atlanan_gecmis"] == 1 and s["dogrulanamayan"] == ["Uydurma toplantı (15.01.2027)"]
    liste = BT.liste_metni(s, "program.docx")
    assert "1. ML vizesi" in liste and "12 Ocak 2027 Salı, 10:00–12:00 · 📍 B204" in liste
    assert "doğrulayamadığım" in liste


def test_ekle_ve_zaten_var(monkeypatch):
    etk = [{"baslik": b, "tarih": date(2027, 1, d), "bitis_tarihi": None, "baslangic": None, "bitis": None, "yer": None}
           for b, d in [("A", 10), ("B", 11), ("C", 12)]]
    cagri = []
    def sahte(baslik, tarih, baslangic, bitis, yer=None, aciklama=None, bitis_tarihi=None):
        cagri.append((baslik, aciklama)); return None if baslik == "B" else f"id-{baslik}"
    s = BT.ekle(etk, [1, 2], "program.pdf", ekle_fn=sahte)
    assert s["eklenen"] == [("A", "id-A")] and s["zaten_var"] == [("B", None)]
    assert cagri[0][1] == "Dodi: program.pdf belgesinden eklendi."
    assert "geri al" in BT.ekleme_metni(s)


class SahteTakvim:
    def __init__(self, var=()):
        self.eklenen, self.var = [], [{"summary": s} for s in var]
    def events(self): return self
    def list(self, **k): return self._cevap({"items": self.var})
    def insert(self, calendarId, body): self.eklenen.append(body); return self._cevap({"id": "yeni"})
    def _cevap(self, v): return type("R", (), {"execute": staticmethod(lambda: v)})


def test_takvim_govdesi_tum_gun_ve_saatli(veri, monkeypatch):
    from dodi.araclar import takvim
    monkeypatch.setattr(takvim, "islem_kaydet", lambda *a, **k: None)
    t = SahteTakvim()
    takvim.etkinlik_ekle("Final haftası", date(2027, 1, 11), bitis_tarihi=date(2027, 1, 22), servis=t)
    takvim.etkinlik_ekle("ML", date(2027, 1, 12), time(10), None, yer="B204", servis=t)
    assert t.eklenen[0]["start"] == {"date": "2027-01-11"} and t.eklenen[0]["end"] == {"date": "2027-01-23"}
    assert t.eklenen[1]["start"]["dateTime"] == "2027-01-12T10:00:00" and t.eklenen[1]["end"]["dateTime"] == "2027-01-12T11:00:00"
    assert t.eklenen[1]["location"] == "B204"
    assert takvim.etkinlik_ekle("ml", date(2027, 1, 12), servis=SahteTakvim(var=["ML"])) is None


def test_beyin_akisi_ve_bayat_onay(veri, beyin, monkeypatch, tmp_path):
    belge = tmp_path / "program.docx"; belge.write_text("x")
    etk = [{"baslik": "ML", "tarih": date(2027, 1, 12), "bitis_tarihi": None, "baslangic": time(10), "bitis": None, "yer": None}]
    monkeypatch.setattr(BT, "cikar", lambda yol: {"etkinlikler": etk, "atlanan_gecmis": 0, "dogrulanamayan": []})
    monkeypatch.setattr(rag, "dosya_bul", lambda q: str(belge) if "program" in q else None)
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])
    eklenen = []
    monkeypatch.setattr(BT, "ekle", lambda e, s, ad: eklenen.append(s) or {"eklenen": [("ML", "id1")], "zaten_var": [], "hata": []})
    sor = lambda q: "".join(beyin.dodi_cevap_akisi(q))  # noqa: E731
    assert "1. ML" in sor("program dosyasındaki sınavları takvimime ekle") and beyin.oturum.son_yol == "belgeden_takvime"
    sor("bugün hava nasıl")                       # başka soru: bekleyen liste düşer
    sor("evet")
    assert eklenen == [] and beyin.groqa_giden == ["bugün hava nasıl", "evet"]
    sor("program dosyasındaki sınavları takvimime ekle")
    assert "ekledim" in sor("hepsini ekle") and eklenen == [[1]]
    assert beyin.groqa_giden == ["bugün hava nasıl", "evet"]       # belge içeriği ve onay Groq'a gitmedi
    from dodi.araclar import takvim
    silinen = []
    monkeypatch.setattr(takvim, "etkinlikleri_sil", lambda ids: silinen.extend(ids) or len(ids))
    assert "sildim" in sor("bunları geri al") and silinen == ["id1"]


def test_gun_ay_karismasi_duzeltilir(monkeypatch):
    monkeypatch.setattr(BT, "_model_cagir", lambda metin, bugun: [
        {"baslik": "Bütünleme", "tarih": "2027-01-02", "baslangic": None}])      # belgede: 1 Şubat
    s = BT.cikar("x.docx", bugun=date(2026, 12, 17), metin="Bütünleme sınavları 1 Şubat'ta başlar.")
    assert [e["tarih"] for e in s["etkinlikler"]] == [date(2027, 2, 1)] and s["dogrulanamayan"] == []


def test_tek_kelimelik_icerik_aramasi(ev, monkeypatch):
    hedef = str(ev / "Belgeler/Ev/kira_sozlesmesi_kadikoy.pdf")
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [{"yol": hedef, "skor": 0.35, "kapsama": 1.0},
                                                    {"yol": str(ev / "Indirilenler/ozgecmis_2026.pdf"), "skor": 0.39, "kapsama": 0.0}])
    assert [s["yol"] for s in DB.bul("depozitonun yazdığı dosya nerede?")] == [hedef]


def test_cok_gunlu_etkinlik_yazisi():
    e = {"tarih": date(2027, 1, 11), "bitis_tarihi": date(2027, 1, 22), "baslangic": None, "bitis": None}
    assert BT.zaman_yazisi(e) == "11–22 Ocak 2027 (tüm gün)"
    e.update(tarih=date(2027, 1, 30), bitis_tarihi=date(2027, 2, 2))
    assert BT.zaman_yazisi(e) == "30 Ocak – 2 Şubat 2027 (tüm gün)"
    e.update(tarih=date(2026, 12, 28), bitis_tarihi=date(2027, 1, 3))
    assert BT.zaman_yazisi(e) == "28 Aralık 2026 – 3 Ocak 2027 (tüm gün)"
