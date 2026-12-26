"""Uzun görev ölçümü: python -m degerlendirme.gorev [--sadece kiralar,proje] [--kaydetme]

Aynı istek iki yolla yapılır: alt ajanlarla (dodi/gorevler.py) ve tek seferde (arama + tek cevap, dodi/rag.py).
Ölçülenler: kapsama (beklenen bilgilerin kaçı çıktıda), sadakat (cümlelerin kaçı kaynakta) ve süre. İki yol da aynı modeli
ve aynı belgeleri kullanır. Sonuç degerlendirme/gorev_sonuclari/ içine ve GOREV.md'ye yazılır; gerçek dodi_data'ya dokunulmaz.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
SONUC_DIR = os.path.join(KOK, "degerlendirme", "gorev_sonuclari")
RAPOR = os.path.join(KOK, "degerlendirme", "GOREV.md")

from dodi import dil, gorevler, rag, sadakat  # noqa: E402
from degerlendirme.__main__ import hazirla, normal  # noqa: E402
from degerlendirme.gorev_seti import GOREVLER  # noqa: E402


def govde(metin):
    """Kaynak listesi ve sondaki notlar olmadan: bir belge adı ya da "doğrulanamadı" listesi bilgi sayılmasın."""
    return sadakat._KESME.split("\n" + metin)[0]


def puanla(gorev, metin):
    if gorev.get("bos_olmali"):
        return {"bulunan": None, "beklenen": 0, "eksik": [], "bos_dogru": rag.ret_mi(metin) or not govde(metin).strip()}
    c = normal(govde(metin))
    eksik = [b[0] for b in gorev["beklenen"] if not any(normal(x) in c for x in b)]
    return {"bulunan": len(gorev["beklenen"]) - len(eksik), "beklenen": len(gorev["beklenen"]), "eksik": eksik}


def tek_seferde(g):
    rag.son_baglam.clear()
    t = time.time()
    metin = rag.belgelerden_cevapla(g["istek"])
    sure = time.time() - t
    o = sadakat.olc(g["istek"], metin, list(rag.son_baglam))
    return {**puanla(g, metin), "sure": round(sure, 1), "sadakat": o["puan"], "iddialar": o["iddialar"], "metin": metin}


def ajanlarla(g):
    k = gorevler.calistir(gorevler.olustur(g["istek"]))
    return {**puanla(g, k["rapor"]), "sure": k["sure"], "sadakat": k["sadakat"], "iddialar": k["rapor_iddialari"],
            "metin": k["rapor"], "durum": k["durum"], "adimlar": [
                {x: a[x] for x in ("no", "gorev", "belge", "durum", "sure", "sadakat", "bulgular", "elenen")} for a in k["adimlar"]]}


def ozet(sonuclar, yol):
    xs = [s[yol] for s in sonuclar]
    iddialar = [i for x in xs for i in x["iddialar"] if i["destekli"] is not None]
    beklenen = sum(x["beklenen"] for x in xs)
    return {"kapsama": round(100 * sum(x["bulunan"] or 0 for x in xs) / beklenen, 1) if beklenen else None,
            "sadakat": round(100 * sum(i["destekli"] for i in iddialar) / len(iddialar), 1) if iddialar else None,
            "iddia_sayisi": len(iddialar), "beklenen": beklenen,
            "ortalama_sure": round(sum(x["sure"] for x in xs) / len(xs), 1),
            "elenen": sum(len(a["elenen"]) for x in xs for a in x.get("adimlar", []))}


def rapor_yaz(kayit):
    a, t = kayit["ozet"]["ajan"], kayit["ozet"]["tek"]
    s = ["# Long tasks: sub-agents vs. one answer", "",
         f"Last run: **{kayit['tarih']}** · model `{kayit['model']}` · {len(kayit['sonuclar'])} tasks, {a['beklenen']} expected facts. "
         "To run: `python -m degerlendirme.gorev`.", "",
         "| Measure | Sub-agents | One answer |", "|---|---|---|",
         f"| Coverage: expected facts found | {a['kapsama']}% | {t['kapsama']}% |",
         f"| Faithfulness: sentences supported by their sources | {a['sadakat']}% ({a['iddia_sayisi']}) | {t['sadakat']}% ({t['iddia_sayisi']}) |",
         f"| Average time | {a['ortalama_sure']} s | {t['ortalama_sure']} s |", "",
         f"Unsupported findings dropped before the report: {a['elenen']}. Sub-agent reports are judged against the checked "
         "findings, single answers against the retrieved passages, so the two faithfulness numbers are not strictly comparable. "
         "The set is small and written by an AI model; the judge is the same local model.", "",
         "| Task | Sub-agents | One answer | Missed by sub-agents |", "|---|---|---|---|"]
    for r in kayit["sonuclar"]:
        def h(x):
            return ("empty, correct" if x.get("bos_dogru") else "not empty") if x["bulunan"] is None else f"{x['bulunan']}/{x['beklenen']}"
        s.append(f"| {r['id']} | {h(r['ajan'])} | {h(r['tek'])} | {', '.join(r['ajan']['eksik']) or '–'} |")
    with open(RAPOR, "w", encoding="utf-8") as f:
        f.write("\n".join(s) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sadece", help="virgülle görev id")
    ap.add_argument("--ayrinti", action="store_true", help="planı ve raporu yaz")
    ap.add_argument("--kaydetme", action="store_true")
    a = ap.parse_args()
    secilen = [g for g in GOREVLER if not a.sadece or g["id"] in a.sadece.split(",")]
    gecici, sonuclar = tempfile.mkdtemp(prefix="dodi_gorev_"), []
    try:
        dil.ayarla("tr")
        rag.isit()
        hazirla(os.path.join(gecici, "dodi_data"))
        for g in secilen:
            r = {"id": g["id"], "istek": g["istek"], "ajan": ajanlarla(g), "tek": tek_seferde(g)}
            sonuclar.append(r)
            x, y = r["ajan"], r["tek"]
            print(f"{g['id']:13s} ajan {x['bulunan']}/{x['beklenen']} sadakat {x['sadakat']} {x['sure']}s ({len(x['adimlar'])} adım, "
                  f"{x['durum']}) · tek {y['bulunan']}/{y['beklenen']} sadakat {y['sadakat']} {y['sure']}s · eksik {x['eksik']}", flush=True)
            if a.ayrinti:
                for ad in x["adimlar"]:
                    print(f"   {ad['no']}. [{ad['belge'] or 'arama'}] {ad['gorev']}\n      bulgular: {ad['bulgular']}\n      elenen: {ad['elenen']}")
                print("   " + x["metin"].replace("\n", "\n   "))
    finally:
        rag._koleksiyon = None
        shutil.rmtree(gecici, ignore_errors=True)
    kayit = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "model": rag.LLM_MODEL,
             "ozet": {y: ozet(sonuclar, y) for y in ("ajan", "tek")}, "sonuclar": sonuclar}
    print(json.dumps(kayit["ozet"], ensure_ascii=False, indent=1))
    if a.kaydetme or a.sadece:
        return
    os.makedirs(SONUC_DIR, exist_ok=True)
    with open(os.path.join(SONUC_DIR, f"{datetime.now():%Y-%m-%d_%H%M}.json"), "w", encoding="utf-8") as f:
        json.dump(kayit, f, ensure_ascii=False, indent=1)
    rapor_yaz(kayit)


if __name__ == "__main__":
    main()
