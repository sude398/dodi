"""Niyet ölçümü: python -m degerlendirme.niyet [--hatalar]

degerlendirme/niyet_seti.py'deki cümleleri üç yolla sınıflandırır ve karşılaştırır:
- kurallar: eski regex yönlendirmesi (anlam katmanı kapalıyken olan), sahte bir ev klasöründe
- vektör:   yalnız bge-m3 benzerliği (model yardımı yok)
- karma:    uygulamanın kullandığı: kesin kurallar, sonra anlam.karar (vektör + kararsızsa yerel model)
Gerçek dodi_data'ya dokunmaz. Ollama çalışıyor olmalı.
"""
import argparse
import os
import sys
import tempfile
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from dodi import rag, anlam, niyetler as N, dosya_bulucu as DB  # noqa: E402
from dodi.oturum import Oturum  # noqa: E402
from degerlendirme.niyet_seti import SET  # noqa: E402

# Kuralların yol adları → niyet adları (kurallar "belge" ile "ajan"ı ayırır; niyet setinde ikisi de "soru")
_KURAL_NIYETI = {"son_liste": "son_dosyalar", "son_ac": "son_dosyalar", "karsilastir_sec": "karsilastir",
                 "karsilastir_yok": "karsilastir", "belge": "soru"}
_SAHTE_DOSYALAR = ["Belgeler/kira_sozlesmesi_2025.txt", "Belgeler/sigorta_policesi.pdf", "Okul/transkript.pdf",
                   "Okul/kimya_notlari.md", "Is/cv_eski.docx", "Is/cv_yeni.docx", "Belgeler/vergi_levhasi.pdf",
                   "Okul/ders_programi.pdf", "Okul/ML_hafta_7.md"]


def kurallarla_olc(gecici):
    kok = os.path.join(gecici, "ev")
    for ad in _SAHTE_DOSYALAR:
        os.makedirs(os.path.dirname(os.path.join(kok, ad)), exist_ok=True)
        open(os.path.join(kok, ad), "w").write("x")
    eski = DB.ARAMA_KOKLERI, DB._ev_listesi, rag.ara, rag.dosya_bul
    DB.ARAMA_KOKLERI, DB._ev_listesi, rag.ara, rag.dosya_bul = [kok], [], (lambda *a, **k: []), (lambda q: None)
    try:
        sonuc = []
        for c, b in SET:
            yol = N.kurallarla(N.Istek(c, Oturum()))[0]
            g = _KURAL_NIYETI.get(yol, yol)
            # Kurallar mail, takvim ve genel soruları ayırmaz: hepsi "ajan" → doğru sayılır
            dogru = g == b or (yol == "ajan" and b in ("soru", "ajan_mail", "ajan_takvim"))
            sonuc.append((c, b, yol, dogru))
        return sonuc
    finally:
        DB.ARAMA_KOKLERI, DB._ev_listesi, rag.ara, rag.dosya_bul = eski


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--hatalar", action="store_true", help="yanlış sınıflanan cümleleri yaz")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as gecici:
        rag.veri_dizinini_ayarla(os.path.join(gecici, "dodi_data"))
        kural = kurallarla_olc(gecici)
        t = time.time()
        anlam.hazirla()
        print(f"Örnek vektörleri: {time.time() - t:.1f} sn ({sum(1 for _ in anlam.hazirla()[0])} örnek)")
        vektor, karma, sureler, modele = [], [], [], 0
        for c, b in SET:
            vektor.append((c, b, anlam.sirala(c)[0][0]))
            t = time.time()
            kesin = N.kesin_yol(N.Istek(c, Oturum()))     # uygulamadaki sıra: önce kesin kurallar
            if kesin:
                k = anlam.Karar(_KURAL_NIYETI.get(kesin[0], kesin[0]), 1.0, 1.0, "kural", [])
            else:
                k = anlam.karar(c)
            sureler.append(time.time() - t)
            modele += k.kaynak == "model"
            karma.append((c, b, k.niyet, k))
    n = len(SET)
    d_kural = sum(x[3] for x in kural)
    d_vektor = sum(b == g for _, b, g in vektor)
    d_karma = sum(b == g for _, b, g, _ in karma)
    print(f"\n{n} cümle (örneklerden bağımsız)")
    print(f"  kurallar  {d_kural:>3}  %{100 * d_kural / n:.0f}")
    print(f"  vektör    {d_vektor:>3}  %{100 * d_vektor / n:.0f}")
    print(f"  karma     {d_karma:>3}  %{100 * d_karma / n:.0f}   (modele sorulan {modele}; ortalama "
          f"{1000 * sum(sureler) / n:.0f} ms, en uzun {1000 * max(sureler):.0f} ms)")
    if a.hatalar:
        print("\nKarma yanlışları:")
        for c, b, g, k in karma:
            if b != g:
                print(f"  {c!r}: beklenen {b}, çıkan {g} ({k.kaynak}; "
                      + ", ".join(f"{x} {p:.2f}" for x, p in k.adaylar[:3]) + ")")
        print("\nKuralların yanlışları:")
        for c, b, yol, dogru in kural:
            if not dogru:
                print(f"  {c!r}: beklenen {b}, giden {yol}")


if __name__ == "__main__":
    main()
