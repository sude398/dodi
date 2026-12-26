"""Sadakat ölçerinin ölçümü: python -m degerlendirme.sadakat [--hatalar]

dodi/sadakat.py'nin hakemini degerlendirme/sadakat_seti.py'deki etiketli iddialarla sınar. Üç yöntem karşılaştırılır:
yalnız sayı denetimi, yalnız yerel model, ikisi birlikte (uygulamadaki). Sonuç sadakat_sonuclari/ içine yazılır.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
SONUC_DIR = os.path.join(KOK, "degerlendirme", "sadakat_sonuclari")

from dodi import rag, sadakat  # noqa: E402
from degerlendirme.sadakat_seti import KAYNAKLAR, SET  # noqa: E402

YONTEMLER = {"sayi": {"sayi": True, "model": False}, "model": {"sayi": False, "model": True},
             "ikisi": {"sayi": True, "model": True}}


def ozet(kararlar):
    """kararlar: [(etiket, destekli)]. kacan: dayanaksız iddiaya "destekli" deme; yanlis_alarm: tersi."""
    olculen = [(e, d) for e, d in kararlar if d is not None]
    dogru_i = [d for e, d in olculen if e]
    yanlis_i = [d for e, d in olculen if not e]
    yuzde = lambda x, n: round(100 * x / n, 1) if n else None  # noqa: E731
    return {"n": len(kararlar), "olculemeyen": len(kararlar) - len(olculen),
            "isabet": yuzde(sum(e == d for e, d in olculen), len(olculen)),
            "kacan": yuzde(sum(bool(d) for d in yanlis_i), len(yanlis_i)),
            "yanlis_alarm": yuzde(sum(not d for d in dogru_i), len(dogru_i))}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--hatalar", action="store_true", help="yanlış kararları yaz")
    ap.add_argument("--model", help="hakem modeli (varsayılan: cevap modeli)")
    ap.add_argument("--kaydetme", action="store_true")
    a = ap.parse_args()
    if a.model:
        rag.LLM_MODEL = a.model
    rag._ollama_kontrol()
    kayit = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "model": rag.LLM_MODEL, "yontemler": {}}
    for ad, ayar in YONTEMLER.items():
        t, kararlar, hatalar = time.time(), [], []
        for belge, soru, iddia, etiket in SET:
            dosya, metin = KAYNAKLAR[belge]
            s = sadakat.denetle(soru, iddia, sadakat._kaynak_metni([{"dosya": dosya, "metin": metin}]), **ayar)
            kararlar.append((etiket, s["destekli"]))
            if s["destekli"] != etiket:
                hatalar.append({"belge": belge, "iddia": iddia, "etiket": etiket, "karar": s["neden"] or "destekli",
                                "alinti": s["alinti"]})
        o = {**ozet(kararlar), "sure": round((time.time() - t) / len(SET), 2)}
        kayit["yontemler"][ad] = {**o, "hatalar": hatalar}
        print(f"{ad:6s} isabet %{o['isabet']} · kaçan %{o['kacan']} · yanlış alarm %{o['yanlis_alarm']} · "
              f"ölçülemeyen {o['olculemeyen']} · iddia başına {o['sure']} sn")
        if a.hatalar and ad != "sayi":
            for h in hatalar:
                print(f"    [{h['belge']}] {h['iddia']}  → {h['karar']} (doğrusu: {'destekli' if h['etiket'] else 'dayanaksız'})")
    if not a.kaydetme:
        os.makedirs(SONUC_DIR, exist_ok=True)
        with open(os.path.join(SONUC_DIR, f"{datetime.now():%Y-%m-%d_%H%M}.json"), "w", encoding="utf-8") as f:
            json.dump(kayit, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
