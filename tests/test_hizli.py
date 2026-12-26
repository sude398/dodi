"""Hızlı testler: Ollama, internet, Groq ya da Gmail gerekmez."""
import os
import io
import re
import wave
import base64
import random
from datetime import datetime, timedelta

import pytest

from dodi import rag
from dodi import hatirlatma as H
from dodi import pano
from dodi import brifing
from dodi import mail_ekleri
from dodi import kaynak_ac
from dodi import ses

PERSEMBE_GECE = datetime(2026, 12, 17, 21, 30)      # Perşembe
OGLE = datetime(2026, 12, 17, 13, 0)
SABAH = datetime(2026, 12, 17, 8, 0)


# ---------------------------------------------------------------- hatırlatma zamanı
@pytest.mark.parametrize("metin, simdi, beklenen_zaman, beklenen_metin", [
    ("yarın 10'da dişçiyi hatırlat", PERSEMBE_GECE, "2026-12-18 10:00", "dişçiyi"),
    ("20 dakika sonra çayı hatırlat", PERSEMBE_GECE, "2026-12-17 21:50", "çayı"),
    ("yarım saat sonra fırını hatırlat", PERSEMBE_GECE, "2026-12-17 22:00", "fırını"),
    ("1 saat 30 dakika sonra ilacımı hatırlat", PERSEMBE_GECE, "2026-12-17 23:00", "ilacımı"),
    ("beni iki saat sonra uyar", PERSEMBE_GECE, "2026-12-17 23:30", ""),
    ("cuma günü faturayı ödemeyi hatırlat", PERSEMBE_GECE, "2026-12-18 09:00", "faturayı ödemeyi"),
    ("haftaya salı sunumu hatırlat", PERSEMBE_GECE, "2026-12-29 09:00", "sunumu"),
    ("perşembe 15'te dersi hatırlat", PERSEMBE_GECE, "2026-12-24 15:00", "dersi"),
    ("25 aralık saat 14:30'da annemi aramayı hatırlat", PERSEMBE_GECE, "2026-12-25 14:30", "annemi aramayı"),
    ("5 ocak doğum günü hatırlat", PERSEMBE_GECE, "2027-01-05 09:00", "doğum günü"),
    ("28.12 kira öde hatırlat", PERSEMBE_GECE, "2026-12-28 09:00", "kira öde"),
    ("28.12 saat 18:00'de kira öde hatırlat", PERSEMBE_GECE, "2026-12-28 18:00", "kira öde"),
    ("bana akşam 8'de spor yapmayı hatırlat", PERSEMBE_GECE, "2026-12-18 20:00", "spor yapmayı"),
    ("yarın sabah 7 buçukta otobüsü hatırlat", PERSEMBE_GECE, "2026-12-18 07:30", "otobüsü"),
    ("öbür gün saat 9.15'te randevuyu hatırlat", PERSEMBE_GECE, "2026-12-19 09:15", "randevuyu"),
    ("yarın öğleden sonra 3'te veterinere götürmeyi hatırlat", PERSEMBE_GECE, "2026-12-18 15:00", "veterinere götürmeyi"),
    ("gece 2'de hatırlat", PERSEMBE_GECE, "2026-12-18 02:00", ""),
    ("3'te çamaşırı hatırlat", PERSEMBE_GECE, "2026-12-18 15:00", "çamaşırı"),
    ("3'te çamaşırı hatırlat", OGLE, "2026-12-17 15:00", "çamaşırı"),
    ("10'da toplantıyı hatırlat", OGLE, "2026-12-18 10:00", "toplantıyı"),
    ("10'da toplantıyı hatırlat", SABAH, "2026-12-17 10:00", "toplantıyı"),
    ("sabah 6'da koşuyu hatırlat", SABAH, "2026-12-18 06:00", "koşuyu"),
])
def test_hatirlatma_zamani(metin, simdi, beklenen_zaman, beklenen_metin):
    zaman, kalan = H.zamani_coz(metin, simdi)
    assert zaman.strftime("%Y-%m-%d %H:%M") == beklenen_zaman
    assert kalan == beklenen_metin


def test_zamansiz_hatirlatma_bulunmaz():
    assert H.zamani_coz("ödevi hatırlat", PERSEMBE_GECE) is None


def test_hatirlatma_kaydet_listele_ertele(veri):
    gecmis = H.ekle("ilaç", datetime.now() - timedelta(minutes=1), not_olarak_kaydet=False)
    H.ekle("dişçi", datetime.now() + timedelta(days=1), not_olarak_kaydet=False)
    assert [h["metin"] for h in H.bekleyenler()] == ["ilaç"]
    H.ertele(gecmis["id"], 10)
    assert H.bekleyenler() == []
    H.sil(gecmis["id"])
    assert [h["metin"] for h in H.listele()] == ["dişçi"]


@pytest.mark.parametrize("metin, beklenen", [
    ("yarın 10'da dişçiyi hatırlat", "ekle"),
    ("hatırlatmalarımı göster", "liste"),
    ("dişçi hatırlatmasını iptal et", "iptal"),
    ("yarın takvime toplantı ekle, hatırlat", None),
    ("notlarımı göster", None),
])
def test_hatirlatma_komutlari(metin, beklenen):
    assert H.komut_mu(metin) == beklenen


# ---------------------------------------------------------------- yönlendirme (Ollama gerekmeyen yollar)
@pytest.mark.parametrize("metin, yol", [
    ("not al: dolap şifresi 4821", "not_ekle"),
    ("anneme çiçek almayı not al", "not_ekle"),
    ("notlarımı göster", "not_liste"),
    ("son notumu sil", "not_sil"),
    ("yarın 10'da dişçiyi hatırlat", "hatirlatma_ekle"),
    ("brifing", "brifing"),
    ("Ahmet'ten gelen maildeki eki belgelerime ekle", "mail_ekle"),
    ("https://ornek.com/sayfa bunu ekle", "web"),
    ("web sayfalarımı güncelle", "web_guncelle"),
])
def test_yerel_yonlendirme(beyin, metin, yol):
    assert beyin.yonlendir(metin)[0] == yol


def test_bos_not_komutu_not_olusturmaz(beyin):
    assert beyin.yonlendir("bunu not al")[0] != "not_ekle"


@pytest.mark.parametrize("metin, tur", [
    ("panodakini not al", "not"), ("kopyaladığımı not et", "not"), ("panodaki metni not olarak ekle", "not"),
    ("panodakini belgelerime ekle", "belge"), ("kopyaladığımı kaydet", "belge"),
    ("bu notu kaydet", None), ("not al: pano temizliği", None),
])
def test_pano_komutlari(metin, tur):
    assert pano.komut_mu(metin) == tur


def test_brifing_komutlari():
    assert brifing.komut_mu("günün özeti")
    assert not brifing.komut_mu("bugün takvimimde ne var")


# ---------------------------------------------------------------- parçalama
def test_parcalar_kayipsiz_birlesir():
    norm = lambda x: re.sub(r"\s+", " ", x).strip()
    kelimeler = ["staj", "rapor", "ders", "sınav", "proje", "öğrenci"]
    for tohum in range(100):
        rnd = random.Random(tohum)
        metin = "\n\n".join(" ".join(rnd.choice(kelimeler) for _ in range(rnd.randint(5, 500)))
                            for _ in range(rnd.randint(1, 15)))
        assert norm(rag._parcalari_birlestir(rag._parcala(metin))) == norm(metin)


def test_farkli_sayfalar_birlesirken_silinmez():
    """Eski hata: her parçanın ilk 200 karakteri 'örtüşme' diye atılıyordu."""
    birlesik = rag._parcalari_birlestir(["Birinci sayfanın kısa metni burada.", "İkinci sayfa da kısa."])
    assert "İkinci sayfa da kısa." in birlesik


def test_soru_kelimeleri_aramayi_bozmaz():
    kokler = set(rag._kokler("Depozito ne kadar? Abone numaram kaçtı?")) - rag.SORU_KELIMELERI
    assert kokler == {"depoz", "abone", "numar"}


# ---------------------------------------------------------------- notlar (indeksleme olmadan)
def test_notlar_yazilma_sirasinda(veri, monkeypatch):
    monkeypatch.setattr(rag, "dosyalari_indeksle", lambda yollar: None)
    rag.not_ekle("spor salonu şifresi")
    rag.not_ekle("anneme çiçek al")            # aynı saniyede; alfabetik sıra yanıltmasın
    assert [m for _, m in rag.notlari_getir()] == ["spor salonu şifresi", "anneme çiçek al"]


def test_ayni_saniyedeki_notlar_dosya_saatinden_bagimsiz_siralanir(veri, monkeypatch):
    """Windows'ta dosya saati ~15 ms çözünürlüklü: iki not aynı mtime'ı alabilir. Sıra yine doğru olmalı."""
    monkeypatch.setattr(rag, "dosyalari_indeksle", lambda yollar: None)
    yollar = [rag.not_ekle(m) for m in ("zeytin al", "bilet al", "anahtar yaptır")]
    for y in yollar:
        os.utime(y, ns=(1_000_000_000, 1_000_000_000))           # hepsi aynı dosya saati
    assert [m for _, m in rag.notlari_getir()] == ["zeytin al", "bilet al", "anahtar yaptır"]
    assert rag.kaynak_adi(yollar[0]).startswith("📝 Not – ")


def test_eski_bicimli_not_adlari_okunur(veri):
    os.makedirs(rag.NOT_DIR, exist_ok=True)
    for ad, metin in [("2026-12-10_090000_eski.md", "eski not"), ("2026-12-11_090000_01_yeni.md", "yeni not")]:
        with open(os.path.join(rag.NOT_DIR, ad), "w", encoding="utf-8") as f:
            f.write(f"Not:\n{metin}\n")
    assert [m for _, m in rag.notlari_getir()] == ["eski not", "yeni not"]


# ---------------------------------------------------------------- mail ekleri
def test_mail_sorgusu():
    assert mail_ekleri.sorgu_olustur("Ahmet'ten gelen maildeki eki belgelerime ekle") == "from:ahmet has:attachment"
    assert mail_ekleri.sorgu_olustur("son maili belgelerime ekle") == "in:inbox"
    assert 'subject:"fatura"' in mail_ekleri.sorgu_olustur("konusu fatura olan maildeki eki belgelerime ekle")


@pytest.mark.parametrize("ad, beklenen", [
    ("../../fatura.pdf", "fatura.pdf"), ("..\\..\\x.docx", "x.docx"), ("  ", "dosya"), ("a/b/c.txt", "c.txt"),
])
def test_ek_adlari_guvenli(ad, beklenen):
    assert mail_ekleri._guvenli_ad(ad) == beklenen


# ---------------------------------------------------------------- kaynak açma
def test_sayfa_numarasi():
    assert [kaynak_ac.sayfa_no(k) for k in ["s.3", "s.12, OCR", "slayt 4", "sayfa 'A'", ""]] == [3, 12, 4, None, None]


def test_pdf_sayfada_acilir(veri, tmp_path, monkeypatch):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    acilan = []
    monkeypatch.setattr(kaynak_ac, "_baslat", acilan.append)
    monkeypatch.setattr(kaynak_ac, "pdf_komutu", lambda yol, s: ["goruntuleyici", f"--sayfa={s}", yol])
    monkeypatch.setattr(kaynak_ac, "IS_WINDOWS", False)
    monkeypatch.setattr(kaynak_ac, "IS_MAC", False)
    kaynak_ac.ac(str(pdf), "s.3")
    assert acilan == [["goruntuleyici", "--sayfa=3", str(pdf)]]
    assert kaynak_ac.ac(rag.NOT_DIR + "/x.md")                  # karışık ayırıcı (Windows) da tanınmalı == "not"
    with pytest.raises(FileNotFoundError):
        kaynak_ac.ac(str(tmp_path / "yok.docx"))


# ---------------------------------------------------------------- ses
def test_okunacak_metin_temizlenir():
    m = ses.okunacak_metin("⏰ **Tamam**, yarın 10:00 [1] hatırlatacağım.\n- madde\n\n📚 Kaynaklar:\n• a.pdf")
    assert m == "Tamam, yarın 10:00 hatırlatacağım.\nmadde"


def _wav(yol, ornekler, hiz=16000):
    import numpy as np
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(hiz)
        w.writeframes(np.asarray(ornekler, dtype="<i2").tobytes())


def test_wav_okuma_ve_gurultu(tmp_path):
    import numpy as np
    sessiz, gurultu = tmp_path / "s.wav", tmp_path / "g.wav"
    _wav(sessiz, np.zeros(22050), hiz=22050)                    # 22 kHz -> 16 kHz'e çevrilmeli
    _wav(gurultu, np.random.default_rng(0).uniform(-32000, 32000, 32000))
    assert abs(len(ses.wav_oku(str(sessiz))) - 16000) <= 1
    assert not ses.gurultu_mu(str(sessiz))
    assert ses.gurultu_mu(str(gurultu))


# ---------------------------------------------------------------- brifing (sahte kaynaklar)
def test_brifing_bir_kaynak_bozuksa_digerleri_gelir(veri):
    simdi = datetime(2026, 12, 18, 8, 30)
    H.ekle("dişçi", datetime(2026, 12, 18, 10, 0), not_olarak_kaydet=False)
    def hata():
        raise RuntimeError("bağlantı yok")
    m = brifing.brifing(simdi, {"takvim": lambda: ["• 09:30  Ders"], "mail": lambda: (3, []), "hava": hata})
    assert "Günaydın" in m and "09:30  Ders" in m and "10:00  dişçi" in m and "3 okunmamış" in m
    assert "Alınamayan: hava durumu" in m


def test_brifing_gunde_bir_kez(veri):
    simdi = datetime(2026, 12, 18, 8, 0)
    assert brifing.gunun_ilki_mi(simdi)
    brifing.gosterildi(simdi)
    assert not brifing.gunun_ilki_mi(simdi)
    assert brifing.gunun_ilki_mi(simdi + timedelta(days=1))
    assert not brifing.gunun_ilki_mi(datetime(2026, 12, 19, 4, 0))   # 05:00'ten önce gösterme


# ---------------------------------------------------------------- sonsuz tekrar koruması
def test_tekrar_eden_akis_kesilir(monkeypatch):
    """Eski hata: küçük model aynı maddeyi 50 kez yazıyordu; akış 3. tekrarda kesilmeli."""
    class SahteIstemci:
        def chat(self, **k):
            yield {"message": {"content": "- Giriş maddesi burada yazıyor.\n"}}
            for _ in range(100):
                yield {"message": {"content": "- Kiracı evdeki eşyalara dikkat etmelidir.\n"}}
    monkeypatch.setattr(rag, "_ollama_istemci", lambda: SahteIstemci())
    cikti = "".join(rag._sohbet_akis([{"role": "user", "content": "x"}]))
    assert cikti.count("Kiracı evdeki") <= 3
    assert cikti.startswith("- Giriş maddesi")


def test_ozetteki_ek_bilgi_satiri_atilir():
    akis = iter(["- Bir madde\n", "💡 Ek bilgi: belgede olmayan şey\n", "- İki"])
    assert "".join(rag._ek_bolumleri_at(akis)) == "- Bir madde\n- İki"


# ---------------------------------------------------------------- belge yolu → Groq'a düşme
def _sahte_belge(monkeypatch, beyin, cevap_parcalari):
    sonuc = [{"metin": "x", "dosya": "a.md", "yol": "/a.md", "konum": "", "skor": 0.55, "kapsama": 0.2}]
    monkeypatch.setattr(beyin, "yonlendir", lambda q: ("belge", (sonuc, q)))
    monkeypatch.setattr(rag, "belgelerden_cevapla_akis", lambda *a, **k: iter(cevap_parcalari))
    monkeypatch.setattr(rag, "gecmis_ekle", lambda *a: None)
    monkeypatch.setattr(rag, "gecmis_getir", lambda: [])


def test_belgede_yoksa_groqa_duser_ve_sadece_kullanici_cumlesi_gider(beyin, monkeypatch):
    _sahte_belge(monkeypatch, beyin, ["Belgelerinde bununla ", "ilgili bir bilgi bulamadım."])
    cevap = "".join(beyin.dodi_cevap_akisi("D vitamini eksikliği neden olur?"))
    assert beyin.groqa_giden == ["D vitamini eksikliği neden olur?"]
    assert cevap.endswith("(GROQ)") and "bulamadım" not in cevap and beyin.oturum.son_yol == "ajan"


def test_belgede_cevap_varsa_akis_bozulmadan_gelir(beyin, monkeypatch):
    parcalar = ["Depozito ", "37.000 TL'dir [1]. ", "Çıkışta hasar yoksa 15 gün içinde iade edilir.",
                "\n\n📚 Kaynaklar:\n[1] a.md"]
    _sahte_belge(monkeypatch, beyin, parcalar)
    assert "".join(beyin.dodi_cevap_akisi("depozito?")) == "".join(parcalar)
    assert beyin.groqa_giden == []


def test_kisa_belge_cevabi_da_gelir(beyin, monkeypatch):
    _sahte_belge(monkeypatch, beyin, ["40 iş günü [1].", "\n\n📚 Kaynaklar:\n[1] a.md"])
    assert "".join(beyin.dodi_cevap_akisi("staj kaç gün?")).startswith("40 iş günü")
    assert beyin.groqa_giden == []


def test_acikca_belge_istenince_groqa_dusmez(beyin, monkeypatch):
    """'belgelerimde ...' diye sorulduysa (arama tahmini değil) bulunamadı cevabı kullanıcıya gösterilir."""
    monkeypatch.setattr(beyin, "yonlendir", lambda q: ("belge", (None, q)))
    monkeypatch.setattr(rag, "ara", lambda q, **k: [])
    monkeypatch.setattr(rag, "belgelerden_cevapla_akis", lambda *a, **k: iter(["Belgelerinde bununla ilgili bir bilgi bulamadım."]))
    monkeypatch.setattr(rag, "gecmis_ekle", lambda *a: None)
    assert "bulamadım" in "".join(beyin.dodi_cevap_akisi("belgelerimde uçuş saati var mı?"))
    assert beyin.groqa_giden == []


@pytest.mark.parametrize("skor,kapsama,beklenen", [
    (0.50, 0.0, True), (0.47, 0.51, True), (0.41, 0.95, True),
    (0.48, 0.0, False), (0.44, 0.6, False), (0.39, 0.58, False)])
def test_belgeyle_ilgili_mi(beyin, skor, kapsama, beklenen):
    assert beyin.belgeyle_ilgili_mi([{"skor": skor, "kapsama": kapsama}]) is beklenen


@pytest.mark.parametrize("metin", ["Bu hafta kaç etkinliğim var?", "yarınki toplantımı iptal et",
                                   "okunmamış maillerim var mı"])
def test_mail_takvim_sorulari_groqa(veri, beyin, monkeypatch, metin):
    monkeypatch.setattr(rag, "ara", lambda q, **k: pytest.fail("mail/takvim sorusu için belgelerde arama yapılmamalı"))
    assert beyin.yonlendir(metin)[0] == "ajan"


@pytest.mark.parametrize("cevap, ret", [
    ("Belgelerinde bununla ilgili bir bilgi bulamadım.", True),
    ("Belgelerinde bununla ilgili bir bilgi bulamadım. [1]\n\n📚 Kaynaklar:\n• a.txt", True),
    ("Depozito 37.000 TL'dir [1]. İade süresiyle ilgili bilgiyi bulamadım ama sözleşme 1 Mart'ta başlıyor ve "
     "bir yıl sürüyor; fesih için 30 gün önceden bildirim gerekiyor [1].", False),
    ("Depozito 37.000 TL [1].", False)])
def test_ret_cevabi(cevap, ret):
    assert rag.ret_mi(cevap) is ret


def test_atifli_ret_de_groqa_duser(beyin, monkeypatch):
    _sahte_belge(monkeypatch, beyin, ["Belgelerinde bununla ilgili bir bilgi bulamadım. [1]", "\n\n📚 Kaynaklar:\n• a.md"])
    assert "".join(beyin.dodi_cevap_akisi("D vitamini eksikliği neden olur?")).endswith("(GROQ)")


def test_not_guncelle_ve_sabitle(veri, monkeypatch):
    from dodi import rag
    monkeypatch.setattr(rag, "_gom", lambda m: [[0.1] * 8 for _ in m])
    yol = rag.not_ekle("ilk hali")
    with open(yol, encoding="utf-8") as f:
        ilk_satir = f.readline()
    rag.not_guncelle(yol, "ikinci hali")
    with open(yol, encoding="utf-8") as f:
        assert f.read() == ilk_satir + "ikinci hali\n"            # tarih satırı korunur
    assert rag.notlari_getir() == [(yol, "ikinci hali")]
    rag.not_sabitle(yol)
    assert rag.sabit_notlar() == {os.path.basename(yol)}
    rag.not_sil(yol)
    assert rag.sabit_notlar() == set()                            # silinen not sabit listesinde görünmez
    with pytest.raises(ValueError):
        rag.not_guncelle("/etc/passwd", "x")


def test_dosya_adindaki_kelime_belgeye_yonlendirir(beyin):
    """Eşiğe kıl payı yetişmeyen soru, ayırt edici kelimesi ("Eskişehir") dosya adında geçiyorsa belge sorusudur."""
    s = [{"skor": 0.486, "kapsama": 0.37, "dosya": "kira_sozlesmesi_eskisehir_eski.docx"}]
    assert beyin.belgeyle_ilgili_mi(s, "Eskişehir'deki evde evcil hayvan beslemek serbest miydi?")
    assert not beyin.belgeyle_ilgili_mi(s, "Ankara'daki evde evcil hayvan beslemek serbest miydi?")
