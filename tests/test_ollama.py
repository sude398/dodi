"""Yerel modelle uçtan uca testler. Ollama kapalıysa atlanır. Groq/Gmail/internet kullanılmaz."""
import base64
import io
import os

import pytest

from dodi import rag

pytestmark = pytest.mark.ollama


@pytest.fixture
def indeksli(veri, ornek_belgeler):
    rag.klasor_ekle(str(ornek_belgeler))
    sonuc = rag.indeksle()
    assert sonuc["eklenen"] == 3 and not sonuc["hatali"]
    return ornek_belgeler


def sor(beyin, soru):
    return "".join(beyin.dodi_cevap_akisi(soru))


def test_indeks_degismeyen_dosyayi_tekrar_islemez(indeksli):
    assert rag.indeksle()["degismeyen"] == 3


def test_belge_sorusu_ve_soru_kelimeleri(indeksli, beyin):
    cevap = sor(beyin, "Depozito ne kadar?")              # eski hata: "ne kadar" yüzünden Groq'a gidiyordu
    assert "37.000" in cevap and beyin.oturum.son_yol == "belge"
    assert beyin.groqa_giden == []


def test_devam_sorusu(indeksli, beyin):
    sor(beyin, "Depozito ne kadar?")
    assert "1 Mart" in sor(beyin, "peki sözleşme ne zaman başlıyor?")
    assert "18.500" in sor(beyin, "ya aylık kira?")


def test_devam_sonrasi_groqa_kullanicinin_cumlesi_gider(indeksli, beyin):
    """Gizlilik: yeniden yazılmış soru (belge bilgisi içerebilir) Groq'a gitmez."""
    sor(beyin, "Depozito ne kadar?")
    sor(beyin, "yarın takvimimde ne var")
    assert beyin.groqa_giden == ["yarın takvimimde ne var"]


def test_pdf_sayfasi_kaynakta(indeksli, beyin):
    assert "40" in sor(beyin, "zorunlu staj süresi kaç gün?")
    assert {"dosya": "staj_yonetmeligi.pdf", "konum": "s.3"}.items() <= rag.son_kaynaklar[0].items()


def test_ozet_kisa_belgede_uydurmaz_ve_dongüye_girmez(indeksli, beyin):
    cevap = sor(beyin, "kira_sozlesmesi özetle")
    assert beyin.oturum.son_yol == "ozet"
    govde = cevap.split("📚")[0]
    assert len(govde) < 1200
    assert len([s for s in govde.splitlines() if s.strip().startswith(("-", "•", "*"))]) <= 5
    assert "18.500" in govde or "37.000" in govde


def test_cok_sayfali_kisa_pdf_ozeti_tum_sayfalari_gorur(indeksli, beyin):
    """Eski hata: sayfaların ilk 200 karakteri atılıyor, özet uyduruluyordu."""
    cevap = sor(beyin, "staj_yonetmeligi özetle")
    assert "40" in cevap and "15" in cevap


def test_dosya_adi_devam_sorusunda_bozulmaz(indeksli, beyin):
    sor(beyin, "Depozito ne kadar?")
    sor(beyin, "ml_ders_notlari özetle")
    assert beyin.oturum.son_yol == "ozet"


def test_not_al_ve_ara(veri, beyin):
    sor(beyin, "not al: spor salonu dolabımın şifresi 4821")
    assert "4821" in sor(beyin, "dolap şifrem neydi?")
    assert rag.son_kaynaklar[0]["dosya"].startswith("📝")


def test_hatirlatma_not_olarak_aranir(veri, beyin):
    assert "hatırlatacağım" in sor(beyin, "yarın 10'da dişçiyi hatırlat")
    assert "dişçi" in sor(beyin, "notlarımda dişçi var mı?").lower()


def test_web_sayfasi_yerel_sunucudan(veri, beyin, yerel_site):
    site, taban = yerel_site
    (site / "duyuru.html").write_text(
        "<html><head><title>Kulüp Duyurusu</title></head><body><article><h1>Kulüp Duyurusu</h1>"
        "<p>Satranç kulübünün yıl sonu turnuvası 27 Aralık Cumartesi günü saat 13.00'te B blok 204 numaralı "
        "salonda yapılacaktır. Katılım ücreti 150 TL'dir ve kayıtlar 24 Aralık'ta kapanır.</p>"
        "<p>Turnuvada beş tur oynanacak, her oyuncunun toplam düşünme süresi 15 dakikadır.</p></article></body></html>",
        encoding="utf-8")
    url = taban + "/duyuru.html"
    assert "Kulüp Duyurusu" in sor(beyin, f"{url} ekle")
    assert "150" in sor(beyin, "satranç turnuvasının katılım ücreti ne kadar?")
    yol = rag.web_listesi()[url]["dosya"]
    mtime = rag.indeks_durumu()[yol]["mtime"]
    assert rag.web_guncelle(0)["degisen"] == []                    # aynı içerik: yeniden gömme yok
    assert rag.indeks_durumu()[yol]["mtime"] == mtime
    (site / "duyuru.html").write_text((site / "duyuru.html").read_text().replace("150 TL", "200 TL"))
    assert rag.web_guncelle(0)["degisen"] == ["Kulüp Duyurusu"]
    assert "200" in sor(beyin, "satranç turnuvasının katılım ücreti ne kadar?")


def test_mail_eki_belgelere(veri, beyin):
    import docx
    from dodi import mail_ekleri
    d = docx.Document()
    d.add_paragraph("FATURA No: 2026-118. Ödenecek tutar: 1.284,60 TL. Son ödeme tarihi 28 Aralık 2026.")
    tampon = io.BytesIO(); d.save(tampon)
    k = lambda b: base64.urlsafe_b64encode(b).decode()
    payload = {"headers": [{"name": "Subject", "value": "Kasım elektrik faturanız"},
                           {"name": "From", "value": "Enerji <fatura@enerji.example>"}],
               "parts": [{"mimeType": "text/plain", "body": {"data": k("Abone no: 55102.".encode())}},
                         {"filename": "../../fatura.docx", "body": {"attachmentId": "A1"}},
                         {"filename": "virus.exe", "body": {"attachmentId": "A2"}}]}

    class Sahte:
        def users(self): return self
        def messages(self): return self
        def attachments(self): return self
        def get(self, userId, id, messageId=None, format=None):
            sonuc = {"payload": payload} if messageId is None else {"data": k(tampon.getvalue())}
            return type("R", (), {"execute": staticmethod(lambda: sonuc)})

    s = mail_ekleri.maili_belgelere_ekle("abcdef1234567890", servis=Sahte())
    assert s["dosyalar"] == ["mail.md", "fatura.docx"] and s["atlanan"] == ["virus.exe"]
    assert os.path.dirname(os.path.join(s["klasor"], "fatura.docx")) == s["klasor"]
    assert "1.284,60" in sor(beyin, "elektrik faturamın tutarı ne kadar?")
    assert "55102" in sor(beyin, "abone numaram kaçtı?")
    mail_ekleri.mail_cikar(s["klasor"])
    assert not [y for y in rag.indeks_durumu() if "/mail/" in y]


def test_pano_belge_olarak(veri, beyin):
    from dodi import pano
    metin = ("Toplantı tutanağı 16 Aralık\n\nKararlar: Bütçe 250.000 TL olarak onaylandı. "
             "Lansman tarihi 3 Şubat 2027'ye ertelendi.")
    "".join(pano.isle_akis("belge", metin))
    assert "3 Şubat" in sor(beyin, "lansman ne zamana ertelendi?")
    assert rag.son_kaynaklar[0]["dosya"].startswith("📋")


# ---------------------------------------------------------------- belgeden takvime (gerçek model)
def _sinav_programi(yol):
    import docx
    d = docx.Document()
    d.add_paragraph("Bilgisayar Mühendisliği – 2026-2027 Güz Dönemi Final Sınav Programı")
    d.add_paragraph("Final haftası 11-22 Ocak 2027 tarihleri arasındadır. Bütünleme sınavları 1 Şubat'ta başlar.")
    t = d.add_table(rows=1, cols=4)
    for i, v in enumerate(["Ders", "Tarih", "Saat", "Derslik"]):
        t.rows[0].cells[i].text = v
    for satir in [("Makine Öğrenmesi", "12.01.2027 Salı", "10:00-12:00", "B204"),
                  ("Veri Yapıları", "14 Ocak 2027 Perşembe", "13:30", "A101"),
                  ("Olasılık ve İstatistik", "18 Ocak", "09:00-10:30", "Amfi 2")]:
        c = t.add_row().cells
        for i, v in enumerate(satir):
            c[i].text = v
    d.add_paragraph("Not: Geçen dönemin bütünleme sonuçları 5 Eylül 2026'da açıklanmıştır. Staj süresi 40 iş günüdür.")
    d.save(yol)


def test_sinav_programindan_etkinlik_cikarma(tmp_path):
    from datetime import date, time
    from dodi import belgeden_takvime as BT
    yol = tmp_path / "sinav_programi.docx"
    _sinav_programi(yol)
    s = BT.cikar(str(yol), bugun=date(2026, 12, 17))
    bulunan = {(e["tarih"], e["baslangic"]) for e in s["etkinlikler"]}
    assert {(date(2027, 1, 12), time(10)), (date(2027, 1, 14), time(13, 30)), (date(2027, 1, 18), time(9))} <= bulunan
    assert all(e["tarih"] >= date(2026, 12, 17) for e in s["etkinlikler"])           # 5 Eylül 2026 yok
    ml = next(e for e in s["etkinlikler"] if e["tarih"] == date(2027, 1, 12))
    assert ml["bitis"] == time(12) and ml["yer"] == "B204" and "makine" in ml["baslik"].lower()
    assert not any("Makine" in d or "Veri" in d for d in s["dogrulanamayan"])


def test_ozetten_sonra_bu_belgeyi_takvime_ekle(veri, beyin, tmp_path, monkeypatch):
    from dodi import belgeden_takvime as BT
    klasor = tmp_path / "okul"; klasor.mkdir()
    _sinav_programi(klasor / "sinav_programi.docx")
    rag.klasor_ekle(str(klasor)); rag.indeksle()
    sor(beyin, "sinav_programi özetle")
    liste = sor(beyin, "bu belgedeki sınavları takvimime ekle")
    assert beyin.oturum.son_yol == "belgeden_takvime" and "Makine" in liste
    eklenen = []
    monkeypatch.setattr(BT, "ekle", lambda e, s, ad: eklenen.append([e[i - 1]["baslik"] for i in s])
                        or {"eklenen": [], "zaten_var": [], "hata": []})
    sor(beyin, "1'i ekle")
    assert len(eklenen) == 1 and len(eklenen[0]) == 1
    assert beyin.groqa_giden == []


def test_icerikten_dosya_bulma(indeksli, beyin, monkeypatch):
    from dodi import dosya_bulucu
    monkeypatch.setattr(dosya_bulucu, "ARAMA_KOKLERI", [str(indeksli)])
    monkeypatch.setattr(dosya_bulucu, "_ev_listesi", [])
    cevap = sor(beyin, "depozitonun yazdığı dosya nerede?")
    assert beyin.oturum.son_yol == "dosya_bul" and "kira_sozlesmesi" in cevap
    assert rag.son_kaynaklar[0]["dosya"].startswith("kira_sozlesmesi")
