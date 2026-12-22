"""İki dil (Türkçe/İngilizce) ve kurulum: dil algılama, mesaj kataloğu, İngilizce zaman ifadeleri,
sistem kontrolü, .env yazımı, kurulum betiği. Ollama, Groq ve ağ kullanılmaz."""
import os
import re
import string
import subprocess
import sys
from datetime import datetime

import pytest

from dodi import ayarlar, dil, hatirlatma as H, rag, saglik, son_dosyalar as S

SIMDI = datetime(2026, 12, 18, 15, 0)          # Cuma


@pytest.fixture(autouse=True)
def turkce_baslat():
    dil.ayarla("tr")
    yield
    dil.ayarla("tr")


# ================================================================ dil algılama
@pytest.mark.parametrize("metin, beklenen", [
    ("kira sözleşmem nerede?", "tr"), ("where is my rent contract?", "en"),
    ("yarın 10'da dişçiyi hatırlat", "tr"), ("remind me tomorrow at 10 to call mom", "en"),
    ("dün ne üzerinde çalıştım", "tr"), ("what was I working on yesterday", "en"),
    ("kira_2025 ile kira_2026'yı karşılaştır", "tr"), ("compare kira_2025 with kira_2026", "en"),
    ("LightGBM nedir", "tr"), ("What is LightGBM", "en"), ("depozito ne kadar", "tr"),
    ("how much is the deposit", "en"), ("hepsini ekle", "tr"), ("add all", "en")])
def test_dil_algilama(metin, beklenen):
    assert dil.algila(metin, "?") == beklenen


@pytest.mark.parametrize("metin", ["ok", "1, 3", "rapor_v2.pdf", "👍"])
def test_kararsiz_mesaj_onceki_dili_korur(metin):
    assert dil.algila(metin, "en") == "en" and dil.algila(metin, "tr") == "tr"


def test_ayardaki_sabit_dil_gecerli(veri):
    assert dil.cevap_dili("where is my file") == "en"
    ayarlar.kaydet(dil="tr")
    assert dil.cevap_dili("where is my file") == "tr"
    ayarlar.kaydet(dil="otomatik")
    assert dil.cevap_dili("dosyam nerede", onceki="en") == "tr"


def test_katalogda_iki_dil_ayni_alanlari_kullanir():
    alanlar = lambda m: {a for _, a, _, _ in string.Formatter().parse(m) if a}  # noqa: E731
    for anahtar, (tr, en) in dil.MESAJLAR.items():
        assert tr and en and alanlar(tr) == alanlar(en), anahtar


def test_kodda_gecen_her_mesaj_anahtari_katalogda():
    kok = os.path.join(os.path.dirname(__file__), "..", "dodi")
    kullanilan = set()
    for dizin, _, dosyalar in os.walk(kok):
        for d in dosyalar:
            if d.endswith(".py") and d != "dil.py":          # dil.py'nin açıklamasındaki örnek sayılmaz
                with open(os.path.join(dizin, d), encoding="utf-8") as f:
                    kullanilan |= set(re.findall(r"""(?<![\w.])(?:dil\.)?m\(\s*["'](\w+)["']""", f.read()))
    assert kullanilan - set(dil.MESAJLAR) == set()


# ================================================================ İngilizce komutlar
@pytest.mark.parametrize("metin, beklenen, kalan", [
    ("remind me tomorrow at 10 to call mom", datetime(2026, 12, 19, 10, 0), "call mom"),
    ("remind me in 20 minutes to check the tea", datetime(2026, 12, 18, 15, 20), "check the tea"),
    ("remind me on friday at 7pm to pay the bill", datetime(2026, 12, 25, 19, 0), "pay the bill"),
    ("remind me to submit the report next monday", datetime(2026, 12, 21, 9, 0), "submit the report"),
    ("remind me tonight to water the plants", datetime(2026, 12, 18, 21, 0), "water the plants"),
    ("remind me jan 5 to renew my passport", datetime(2027, 1, 5, 9, 0), "renew my passport"),
    ("remind me in half an hour to stretch", datetime(2026, 12, 18, 15, 30), "stretch"),
    ("remind me this evening at 8 to call dad", datetime(2026, 12, 18, 20, 0), "call dad"),
    ("yarın 10da dişçiyi hatırlat", datetime(2026, 12, 19, 10, 0), "dişçiyi")])     # kesme işaretsiz saat
def test_hatirlatma_zamani_iki_dilde(metin, beklenen, kalan):
    assert H.zamani_coz(metin, SIMDI) == (beklenen, kalan)


def test_zamansiz_ingilizce_hatirlatma_none():
    assert H.zamani_coz("remind me to buy milk", SIMDI) is None


@pytest.mark.parametrize("metin, bas, bit", [
    ("yesterday", datetime(2026, 12, 17), datetime(2026, 12, 18)),
    ("last week", datetime(2026, 12, 7), datetime(2026, 12, 14)),
    ("in the last 3 days", datetime(2026, 12, 15, 15), SIMDI),
    ("last friday", datetime(2026, 12, 11), datetime(2026, 12, 12)),
    ("on monday", datetime(2026, 12, 14), datetime(2026, 12, 15)),
    ("over the weekend", datetime(2026, 12, 12), datetime(2026, 12, 14))])
def test_son_dosyalar_ingilizce_zaman(metin, bas, bit):
    assert S.aralik(f"files I edited {metin}", SIMDI)[:2] == (bas, bit)


@pytest.mark.parametrize("cevap, ret", [
    ("I couldn't find anything about this in your documents.", True),
    ("I could not find that in your documents [1].", True),
    ("The deposit is 37,000 TL [1].", False)])
def test_ingilizce_ret_algilanir(cevap, ret):
    assert rag.ret_mi(cevap) is ret


def test_ingilizce_soruya_ingilizce_cevap(veri, beyin):
    cevap = "".join(beyin.dodi_cevap_akisi("take a note: locker code 4821"))
    assert cevap.startswith("📝 Noted: locker code 4821") and beyin.oturum.dil == "en"
    assert "".join(beyin.dodi_cevap_akisi("show my notes")).startswith("📝 Your notes:")
    assert "".join(beyin.dodi_cevap_akisi("notlarımı göster")).startswith("📝 Notların:")
    assert beyin.oturum.dil == "tr"


def test_ingilizce_hatirlatma_cevabi(veri, beyin):
    cevap = "".join(beyin.dodi_cevap_akisi("remind me tomorrow at 10 to call mom"))
    assert cevap == "⏰ Okay, I'll remind you tomorrow at 10:00: call mom"


# ================================================================ sistem kontrolü
def test_saglik_eksik_ve_uyarilar(tmp_path, monkeypatch):
    for a in ("GROQ_API_KEY", "WEATHER_API_KEY"):
        monkeypatch.delenv(a, raising=False)                     # gerçek .env'den yüklenmiş olabilir
    k = {x["ad"]: x for x in saglik.kontroller(kok=str(tmp_path), env={}, ollama=lambda: None, paketler=["chromadb"])}
    assert k["Sanal ortam"]["durum"] == "eksik" and k["Ollama"]["durum"] == "eksik"
    assert k["Python paketleri"]["aciklama"] == "Eksik: chromadb"
    assert k["Groq anahtarı"]["durum"] == "uyari" and "console.groq.com" in k["Groq anahtarı"]["cozum"]
    assert not saglik.hazir_mi(list(k.values()))


def test_saglik_modeller_ve_latest(tmp_path):
    env = {"GROQ_API_KEY": "x", "DODI_LLM": "qwen3-vl:8b-instruct"}
    k = {x["ad"]: x for x in saglik.kontroller(kok=str(tmp_path), env=env, ollama=lambda: ["bge-m3:latest"])}
    assert k["Yerel modeller"]["durum"] == "eksik" and "qwen3-vl:8b-instruct" in k["Yerel modeller"]["aciklama"]
    k = {x["ad"]: x for x in saglik.kontroller(kok=str(tmp_path), env=env,
                                                ollama=lambda: ["bge-m3:latest", "qwen3-vl:8b-instruct"])}
    assert k["Yerel modeller"]["durum"] == "tamam" and k["Groq anahtarı"]["durum"] == "tamam"


def test_env_oku_ve_yaz(tmp_path, monkeypatch):
    yol = tmp_path / ".env"
    yol.write_text("# yorum\nGROQ_API_KEY=\nDODI_SEHIR=\"Ankara\"\n")
    monkeypatch.setenv("GROQ_API_KEY", "")
    ayarlar.env_yaz("GROQ_API_KEY", "gsk_1", yol=str(yol))
    ayarlar.env_yaz("WEATHER_API_KEY", "w1", yol=str(yol))
    assert saglik.env_oku(str(yol)) == {"GROQ_API_KEY": "gsk_1", "DODI_SEHIR": "Ankara", "WEATHER_API_KEY": "w1"}
    assert yol.read_text().startswith("# yorum\n") and os.environ["GROQ_API_KEY"] == "gsk_1"


def test_ayarlar_kaydet_ve_varsayilan(veri):
    assert ayarlar.al("dil") == "otomatik" and ayarlar.al("kurulum_tamam") is False
    ayarlar.kaydet(dil="en")
    ayarlar.kaydet(kurulum_tamam=True)
    assert ayarlar.hepsi()["dil"] == "en" and ayarlar.al("kurulum_tamam") is True


# ================================================================ kurulum betiği
KUR = os.path.join(os.path.dirname(__file__), "..", "kurulum", "kur.py")


def test_kurulum_kontrol_modu_calisir():
    """--kontrol hiçbir şey kurmadan rapor verir (sistem Python'uyla da çalışır: yalnızca stdlib)."""
    s = subprocess.run([sys.executable, KUR, "--kontrol", "--dil", "tr"], capture_output=True, text=True, timeout=120)
    assert "Sistem kontrolü" in s.stdout and "Python" in s.stdout and s.returncode in (0, 1)


def test_kurulum_ingilizce_konusur():
    """--lang en: raporda Türkçe harf kalmaz (yollar hariç)."""
    s = subprocess.run([sys.executable, KUR, "--check", "--lang", "en"], capture_output=True, text=True, timeout=120)
    assert "System check" in s.stdout and s.returncode in (0, 1)
    assert not set("çğıöşüÇĞİÖŞÜ") & set(s.stdout.split("System check")[1]), s.stdout


def test_linux_kisayol_icerigi():
    sys.path.insert(0, os.path.dirname(KUR))
    import kur
    icerik = kur.linux_desktop_icerigi("/ev/dodi", "/ev/dodi/dodi_data/dodi.png")
    assert 'Exec="/ev/dodi/dodi.sh"' in icerik and "Path=/ev/dodi" in icerik and "Icon=/ev/dodi/dodi_data/dodi.png" in icerik
    assert icerik.startswith("[Desktop Entry]\nType=Application\nName=Dodi\n")


@pytest.mark.parametrize("metin, var", [("January 12, 2027", True), ("Jan. 12", True), ("12th of January", True),
                                        ("January 11-12", True), ("12 Ocak", True), ("January 120", False),
                                        ("February 12", False), ("Jan 2", False)])
def test_ingilizce_tarih_belgede_dogrulanir(metin, var):
    from datetime import date
    from dodi.belgeden_takvime import tarih_belgede_mi
    assert tarih_belgede_mi(date(2027, 1, 12), metin) is var
