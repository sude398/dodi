"""
Ortak test düzeneği.

Çalıştırma:   .venv/bin/python -m pytest            (hepsi; Ollama kapalıysa o testler atlanır)
              .venv/bin/python -m pytest -m "not ollama"   (sadece hızlı testler, ~birkaç saniye)

Testler gerçek dodi_data klasörüne, Groq'a, Gmail'e ya da internete dokunmaz.
"""
import os
import sys
import socket
import threading
import http.server
import functools

import pytest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from dodi import rag, anlam  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line("markers", "ollama: yerel Ollama modelleri gerekir (kapalıysa atlanır)")
    config.addinivalue_line("markers", "groq: gerçek Groq API'sini çağırır; sadece DODI_GROQ_TEST=1 ile çalışır")


def _ollama_acik():
    try:
        return rag._ollama_calisiyor()
    except Exception:
        return False


def _ses_modelleri_var():
    """Whisper ve Piper sesi daha önce indirilmiş mi? (Testler ~500 MB indirmesin.)"""
    from dodi import ses
    onnx = ses._ses_dosyalari()[1]
    hub = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub",
                       f"models--Systran--faster-whisper-{ses.WHISPER_MODEL}")
    return os.path.exists(onnx) and os.path.isdir(hub)


@pytest.fixture(autouse=True)
def _siralayici_kapali(request, monkeypatch):
    """Hızlı testler indirilmiş modele bağlı olmasın; Ollama testleri gerçek akışı (varsa sıralayıcıyla) dener."""
    if "ollama" not in request.keywords:
        from dodi import siralayici
        monkeypatch.setattr(siralayici, "ACIK", False)


def pytest_collection_modifyitems(config, items):
    groq_atla = pytest.mark.skip(reason="Groq testleri için DODI_GROQ_TEST=1 (API kullanır)")
    ollama_atla = None if _ollama_acik() else pytest.mark.skip(reason="Ollama çalışmıyor")
    ses_atla = None if _ses_modelleri_var() else pytest.mark.skip(reason="Whisper/Piper modelleri indirilmemiş")
    for item in items:
        if "ses" in item.keywords and ses_atla:
            item.add_marker(ses_atla)
        if "groq" in item.keywords and os.getenv("DODI_GROQ_TEST") != "1":
            item.add_marker(groq_atla)
        if "ollama" in item.keywords and ollama_atla:
            item.add_marker(ollama_atla)
        if "arayuz" in item.keywords and os.getenv("DODI_ARAYUZ_TEST") != "1":
            item.add_marker(pytest.mark.skip(reason="Arayüz testi ekranda pencere açar: DODI_ARAYUZ_TEST=1"))


@pytest.fixture
def veri(tmp_path):
    """Her test kendi boş dodi_data klasörünü kullanır."""
    rag.veri_dizinini_ayarla(tmp_path / "dodi_data")
    yield tmp_path / "dodi_data"
    rag.veri_dizinini_ayarla(os.path.join(KOK, "dodi_data"))


@pytest.fixture
def beyin(monkeypatch):
    """beyin; Groq ajanı yerine sahte cevap (testler Groq'a gitmez)."""
    from dodi import beyin
    giden = []
    monkeypatch.setattr(beyin, "_ajan_cevabi", lambda q: giden.append(q) or "(GROQ)")
    monkeypatch.setattr(beyin, "_hafiza_onerisi", lambda q: None)   # öneri testleri kendisi açar
    from dodi.oturum import Oturum
    monkeypatch.setattr(beyin, "oturum", Oturum())          # her test temiz bir sohbetle başlar
    beyin.groqa_giden = giden
    return beyin


@pytest.fixture
def ornek_belgeler(tmp_path):
    """Kira sözleşmesi (md) + ders notları (docx) + 3 sayfalık staj yönetmeliği (pdf)."""
    import docx
    klasor = tmp_path / "belgeler"
    klasor.mkdir()
    (klasor / "kira_sozlesmesi.md").write_text(
        "# Kira Sözleşmesi\n\nKiracı: Ayşe Yılmaz. Ev sahibi: Mehmet Demir.\n"
        "Daire Kadıköy, Moda Caddesi No: 12 adresindedir.\n\n"
        "Aylık kira bedeli 18.500 TL'dir ve her ayın 5'ine kadar ödenir.\n"
        "Depozito iki aylık kira, yani 37.000 TL'dir.\n\n"
        "Sözleşme 1 Mart 2026'da başlar ve bir yıl sürer.", encoding="utf-8")
    d = docx.Document()
    d.add_paragraph("LightGBM, gradyan artırmalı karar ağaçlarına dayanan hızlı bir kütüphanedir. Aşırı öğrenmeye "
                    "karşı num_leaves ve min_data_in_leaf parametreleri dikkatle ayarlanmalıdır.")
    d.add_paragraph("Vize sınavı 14 Kasım'da, final sınavı 9 Ocak'ta yapılacak.")
    d.save(klasor / "ml_ders_notlari.docx")
    pdf_yaz(klasor / "staj_yonetmeligi.pdf", [
        "Staj Yonetmeligi\nGiris ve amac bolumu. Bu belge staj kurallarini anlatir.",
        "Basvuru\nStaj basvurulari bolum sekreterligine yapilir.",
        "Sure\nZorunlu staj suresi 40 is gunudur. Rapor 15 gun icinde teslim edilir."])
    return klasor


from degerlendirme.belgeler import pdf_yaz  # noqa: E402,F401  (testler de aynı PDF üreticisini kullanır)


@pytest.fixture
def yerel_site(tmp_path):
    """İnternete çıkmadan web testi: geçici klasörü 127.0.0.1'de yayınlar. Taban adresi döner."""
    site = tmp_path / "site"
    site.mkdir()
    class Sessiz(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    isleyici = functools.partial(Sessiz, directory=str(site))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    sunucu = http.server.ThreadingHTTPServer(("127.0.0.1", port), isleyici)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    yield site, f"http://127.0.0.1:{port}"
    sunucu.shutdown()


@pytest.fixture(autouse=True)
def _anlam_kapali(monkeypatch):
    """Anlam katmanı (bge-m3 + yerel model) testlerde kapalı: yönlendirme kurallarla, modelsiz ve tekrarlanabilir.
    tests/test_anlam.py kendisi açar."""
    monkeypatch.setattr(anlam, "ACIK", False)


SAHTE_DOSYALAR = ["Belgeler/kira_sozlesmesi_2025.txt", "Belgeler/kira_sozlesmesi_2026.txt", "Okul/butce_2026.xlsx",
                  "Okul/sinav_programi.pdf", "Is/rapor_v1.md", "Is/rapor_v2.md", "Is/rapor_final.md"]


@pytest.fixture
def sahte_ev(veri, tmp_path, monkeypatch):
    """Sahte ev klasörü; belgelerde eşleşme yok (genel sorular Groq'a), dosya bulucu yalnızca bu dosyaları görür."""
    from dodi import dosya_bulucu as DB
    kok = tmp_path / "ev"
    for ad in SAHTE_DOSYALAR:
        (kok / ad).parent.mkdir(parents=True, exist_ok=True)
        (kok / ad).write_text("x")
    monkeypatch.setattr(DB, "ARAMA_KOKLERI", [str(kok)])
    monkeypatch.setattr(DB, "_ev_listesi", [])
    monkeypatch.setattr(rag, "ara", lambda *a, **k: [])
    monkeypatch.setattr(rag, "dosya_bul", lambda q: None)
    return kok
