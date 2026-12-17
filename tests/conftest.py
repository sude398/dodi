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

from dodi import rag  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line("markers", "ollama: yerel Ollama modelleri gerekir (kapalıysa atlanır)")
    config.addinivalue_line("markers", "groq: gerçek Groq API'sini çağırır; sadece DODI_GROQ_TEST=1 ile çalışır")


def _ollama_acik():
    try:
        return rag._ollama_calisiyor()
    except Exception:
        return False


def pytest_collection_modifyitems(config, items):
    groq_atla = pytest.mark.skip(reason="Groq testleri için DODI_GROQ_TEST=1 (API kullanır)")
    ollama_atla = None if _ollama_acik() else pytest.mark.skip(reason="Ollama çalışmıyor")
    for item in items:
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
    monkeypatch.setattr(beyin, "_son_yol", None)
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


def pdf_yaz(yol, sayfalar):
    """Bağımlılıksız, metin içeren basit bir PDF (her eleman bir sayfa; sadece ASCII)."""
    nesneler = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for metin in sayfalar:
        akis = "BT /F1 14 Tf 50 750 Td " + " ".join(f"({s}) Tj 0 -20 Td" for s in metin.split("\n")) + " ET"
        nesneler.append(f"<< /Length {len(akis)} >>\nstream\n{akis}\nendstream")
        nesneler.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {len(nesneler)} 0 R "
                        f"/Resources << /Font << /F1 3 0 R >> >> >>")
        kids.append(f"{len(nesneler)} 0 R")
    nesneler[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    cikti, ofsetler = b"%PDF-1.4\n", []
    for i, n in enumerate(nesneler, 1):
        ofsetler.append(len(cikti))
        cikti += f"{i} 0 obj\n{n}\nendobj\n".encode("latin-1")
    xref = len(cikti)
    cikti += f"xref\n0 {len(nesneler) + 1}\n0000000000 65535 f \n".encode()
    cikti += b"".join(f"{o:010d} 00000 n \n".encode() for o in ofsetler)
    cikti += f"trailer << /Size {len(nesneler) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    with open(yol, "wb") as f:
        f.write(cikti)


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
