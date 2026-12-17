"""Yerel modelle uçtan uca testler. Ollama kapalıysa atlanır. Groq/Gmail/internet kullanılmaz."""
import base64
import io
import os

import pytest

import dodi_rag

pytestmark = pytest.mark.ollama


@pytest.fixture
def indeksli(veri, ornek_belgeler):
    dodi_rag.klasor_ekle(str(ornek_belgeler))
    sonuc = dodi_rag.indeksle()
    assert sonuc["eklenen"] == 3 and not sonuc["hatali"]
    return ornek_belgeler


def sor(beyin, soru):
    return "".join(beyin.dodi_cevap_akisi(soru))


def test_indeks_degismeyen_dosyayi_tekrar_islemez(indeksli):
    assert dodi_rag.indeksle()["degismeyen"] == 3


def test_belge_sorusu_ve_soru_kelimeleri(indeksli, beyin):
    cevap = sor(beyin, "Depozito ne kadar?")              # eski hata: "ne kadar" yüzünden Groq'a gidiyordu
    assert "37.000" in cevap and beyin._son_yol == "belge"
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
    assert {"dosya": "staj_yonetmeligi.pdf", "konum": "s.3"}.items() <= dodi_rag.son_kaynaklar[0].items()


def test_ozet_kisa_belgede_uydurmaz_ve_dongüye_girmez(indeksli, beyin):
    cevap = sor(beyin, "kira_sozlesmesi özetle")
    assert beyin._son_yol == "ozet"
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
    assert beyin._son_yol == "ozet"


def test_not_al_ve_ara(veri, beyin):
    sor(beyin, "not al: spor salonu dolabımın şifresi 4821")
    assert "4821" in sor(beyin, "dolap şifrem neydi?")
    assert dodi_rag.son_kaynaklar[0]["dosya"].startswith("📝")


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
    yol = dodi_rag.web_listesi()[url]["dosya"]
    mtime = dodi_rag.indeks_durumu()[yol]["mtime"]
    assert dodi_rag.web_guncelle(0)["degisen"] == []                    # aynı içerik: yeniden gömme yok
    assert dodi_rag.indeks_durumu()[yol]["mtime"] == mtime
    (site / "duyuru.html").write_text((site / "duyuru.html").read_text().replace("150 TL", "200 TL"))
    assert dodi_rag.web_guncelle(0)["degisen"] == ["Kulüp Duyurusu"]
    assert "200" in sor(beyin, "satranç turnuvasının katılım ücreti ne kadar?")


def test_mail_eki_belgelere(veri, beyin):
    import docx
    import dodi_mail_ekleri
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

    s = dodi_mail_ekleri.maili_belgelere_ekle("abcdef1234567890", servis=Sahte())
    assert s["dosyalar"] == ["mail.md", "fatura.docx"] and s["atlanan"] == ["virus.exe"]
    assert os.path.dirname(os.path.join(s["klasor"], "fatura.docx")) == s["klasor"]
    assert "1.284,60" in sor(beyin, "elektrik faturamın tutarı ne kadar?")
    assert "55102" in sor(beyin, "abone numaram kaçtı?")
    dodi_mail_ekleri.mail_cikar(s["klasor"])
    assert not [y for y in dodi_rag.indeks_durumu() if "/mail/" in y]


def test_pano_belge_olarak(veri, beyin):
    import dodi_pano
    metin = ("Toplantı tutanağı 16 Aralık\n\nKararlar: Bütçe 250.000 TL olarak onaylandı. "
             "Lansman tarihi 3 Şubat 2027'ye ertelendi.")
    "".join(dodi_pano.isle_akis("belge", metin))
    assert "3 Şubat" in sor(beyin, "lansman ne zamana ertelendi?")
    assert dodi_rag.son_kaynaklar[0]["dosya"].startswith("📋")
