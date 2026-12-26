"""Retrieval comparison: BM25, dense, hybrid RRF, and the hybrid with two rerankers (Dodi ships the small one), on the same
chunks and questions.

    python -m degerlendirme.arama --set xquad                      # BM25, dense, RRF (needs Ollama with bge-m3)
    python -m degerlendirme.arama --set acik --bolum gelistirme    # open-document set, development split
    python -m degerlendirme.arama --set acik --bolum test --reranker-python ~/rr/bin/python

The small reranker (dodi/siralayici.py) runs here, on the CPU, if it is downloaded. The large one is not a Dodi dependency:
--reranker-python points at any Python with torch + transformers (GPU); the script
runs itself there. Chunking, embeddings and BM25 come from dodi/rag.py; the RRF formula is the one in rag.ara().
A chunk is relevant if it is from the right document and contains the evidence text.
Only retrieval is measured, not the written answer.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from collections import defaultdict

BURASI = os.path.dirname(os.path.abspath(__file__))
ADAY, RRF_K = 20, 60
RERANKER, RERANKER_SURUM = "BAAI/bge-reranker-v2-m3", "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
YONTEMLER = {"bm25": "BM25", "dense": "Dense (bge-m3)", "rrf": "Hybrid RRF",
             "kucuk": "Hybrid + small reranker (Dodi)", "rerank": "Hybrid + large reranker"}
XQUAD = "https://datasets-server.huggingface.co/rows?dataset=google/xquad&config=xquad.tr&split=validation&offset={}&length=100"


# ---------------------------------------------------------------- data: {"belgeler": {name: text}, "sorular": [...]}
def xquad_yukle(onbellek):
    import urllib.request
    yol = os.path.join(onbellek, "xquad_tr.json")
    if not os.path.exists(yol):
        satirlar = []
        for o in range(0, 1190, 100):
            with urllib.request.urlopen(XQUAD.format(o), timeout=60) as r:
                satirlar += [x["row"] for x in json.load(r)["rows"]]
        os.makedirs(onbellek, exist_ok=True)
        with open(yol, "w", encoding="utf-8") as f:
            json.dump(satirlar, f, ensure_ascii=False)
    with open(yol, encoding="utf-8") as f:
        satirlar = json.load(f)
    no = {c: str(i) for i, c in enumerate(dict.fromkeys(x["context"] for x in satirlar))}
    return {"belgeler": {i: c for c, i in no.items()}, "dosya_adi": False,
            "sorular": [{"id": x["id"], "soru": x["question"], "belge": no[x["context"]], "kanit": x["answers"]["text"][0]}
                        for x in satirlar]}


def acik_yukle(bolum):
    kok = os.path.join(BURASI, "acik")
    with open(os.path.join(kok, "sorular.json"), encoding="utf-8") as f:
        sorular = [s for s in json.load(f) if s["bolum"] == bolum and s.get("kanit")]
    belgeler = {}
    for ad in sorted(os.listdir(os.path.join(kok, "belgeler"))):
        with open(os.path.join(kok, "belgeler", ad), encoding="utf-8") as f:
            belgeler[ad] = f.read()
    return {"belgeler": belgeler, "sorular": sorular, "dosya_adi": True}


# ---------------------------------------------------------------- the methods
def _gom(rag, metinler, bekle):
    """rag._gom with a pause after each batch, so a long run stays cool and quiet."""
    vektorler = []
    for i in range(0, len(metinler), 32):
        vektorler += rag._gom(metinler[i:i + 32])
        time.sleep(bekle)
    return vektorler


def sirala(veri, bekle=0.0):
    import numpy as np
    from dodi import rag
    kimlik, metin, md = [], [], []
    for ad, icerik in veri["belgeler"].items():
        for j, p in enumerate(rag._parcala(icerik)):
            kimlik.append(f"{ad}#{j}")
            metin.append(p)
            md.append({"dosya": ad if veri["dosya_adi"] else ""})
    duz = [" ".join(m.split()) for m in metin]
    V = np.array(_gom(rag, metin, bekle))
    Q = np.array(_gom(rag, [s["soru"] for s in veri["sorular"]], bekle))
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    bm, sonuc = rag._BM25(kimlik, metin, md), []
    for s, v in zip(veri["sorular"], Q):
        kanit = " ".join(s["kanit"].split())
        ilgili = [k for k, d in zip(kimlik, duz) if k.rsplit("#", 1)[0] == s["belge"] and kanit in d]
        if not ilgili:
            raise ValueError(f"evidence is not inside a single chunk: {s['id']}")
        b = [k for k, _, _ in bm.ara(s["soru"], ADAY)]
        d = [kimlik[i] for i in np.argsort(-(V @ v), kind="stable")[:ADAY]]
        r = defaultdict(float)
        for liste in (d, b):
            for i, k in enumerate(liste):
                r[k] += 1 / (RRF_K + i)
        sonuc.append({**s, "ilgili": ilgili, "bm25": b, "dense": d, "rrf": sorted(r, key=lambda k: -r[k])})
    return dict(zip(kimlik, metin)), sonuc


def kucukle_sirala(metin, sorular, bekle=0.0):
    """Adds the "kucuk" order: the reranker Dodi ships, on the CPU, through the same code as the app."""
    from dodi import siralayici
    siralayici.puanla("ısınma", ["ısınma"])                             # load, not timed
    sure = []
    for s in sorular:
        t = time.time()
        adaylar = s["rrf"][:ADAY]
        s["kucuk"] = [adaylar[i] for i in siralayici.sira(siralayici.puanla(s["soru"], [metin[k] for k in adaylar]), 6)]
        sure.append(time.time() - t)
        time.sleep(min(bekle, 0.2))
    return {"model": siralayici.MODEL, "revision": siralayici.SURUM, "device": "cpu", "size_mb": siralayici.BOYUT_MB,
            "median_ms": round(1000 * sorted(sure)[len(sure) // 2])}


def yeniden_sirala(dosya):
    """Runs inside --reranker-python: rewrites the file with a "rerank" order for each question."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    with open(dosya, encoding="utf-8") as f:
        d = json.load(f)
    kaynak = {} if os.path.isdir(d["reranker"]) else {"revision": RERANKER_SURUM}
    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(d["reranker"], **kaynak)
    model = AutoModelForSequenceClassification.from_pretrained(
        d["reranker"], dtype=torch.float16 if cihaz == "cuda" else torch.float32, **kaynak).to(cihaz).eval()

    @torch.inference_mode()
    def puanla(soru, adaylar):
        g = tok([[soru, d["metin"][k]] for k in adaylar], padding=True, truncation=True, max_length=512,
                return_tensors="pt").to(cihaz)
        return model(**g).logits.view(-1).float().tolist()

    puanla(d["sorular"][0]["soru"], d["sorular"][0]["rrf"][:ADAY])      # warm-up, not timed
    sure = []
    for s in d["sorular"]:
        t = time.time()
        adaylar = s["rrf"][:ADAY]
        p = dict(zip(adaylar, puanla(s["soru"], adaylar)))
        s["rerank"] = sorted(adaylar, key=lambda k: -p[k])
        sure.append(time.time() - t)
        time.sleep(d["bekle"])
    d["reranker_bilgi"] = {"device": cihaz, "median_ms": round(1000 * sorted(sure)[len(sure) // 2]),
                           "vram_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if cihaz == "cuda" else None,
                           "torch": torch.__version__}
    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


# ---------------------------------------------------------------- scores
def sira_no(sirali, ilgili):
    """1-based rank of the first relevant chunk; None if it is not in the list."""
    return next((i for i, k in enumerate(sirali, 1) if k in ilgili), None)


def olc(sorular, yontem):
    r = [sira_no(s[yontem], set(s["ilgili"])) for s in sorular]
    return {"hit1": [float(x == 1) for x in r], "hit3": [float(bool(x) and x <= 3) for x in r],
            "hit6": [float(bool(x) and x <= 6) for x in r], "mrr10": [1 / x if x and x <= 10 else 0.0 for x in r]}


def fark(a, b, grup, tekrar=5000):
    """Mean difference a-b in points with a 95% bootstrap interval. Whole documents are resampled, because questions
    about the same document are not independent."""
    import numpy as np
    kume = defaultdict(list)
    for x, y, g in zip(a, b, grup):
        kume[g].append(x - y)
    top, adet = np.array([sum(v) for v in kume.values()]), np.array([len(v) for v in kume.values()])
    i = np.random.default_rng(0).integers(0, len(top), (tekrar, len(top)))
    alt, ust = np.percentile(top[i].sum(1) / adet[i].sum(1), [2.5, 97.5]) * 100
    return round(100 * top.sum() / adet.sum(), 1), round(float(alt), 1), round(float(ust), 1)


def ortam():
    def cik(*k):
        try:
            return subprocess.run(k, capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    from dodi import rag
    islemci = ""
    if os.path.exists("/proc/cpuinfo"):
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            islemci = next((s.split(":", 1)[1].strip() for s in f if s.startswith("model name")), "")
    ozet = next((m.get("digest", "")[:12] for m in rag._ollama_istemci().list().model_dump()["models"]
                 if m["model"].split(":")[0] == rag.EMBED_MODEL.split(":")[0]), "")
    return {"date": time.strftime("%Y-%m-%d"), "commit": cik("git", "-C", BURASI, "rev-parse", "--short", "HEAD"),
            "embedding": rag.EMBED_MODEL, "embedding_digest": ozet, "ollama": cik("ollama", "--version").split()[-1:],
            "chunk_chars": rag.PARCA_BOYU, "overlap_chars": rag.ORTUSME, "candidates": ADAY, "rrf_k": RRF_K,
            "python": platform.python_version(), "os": platform.system(), "cpu": islemci,
            "gpu": cik("nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader")}


# Written by hand from the tables; check them again after a new run.
BULGULAR = [
    "- **The small reranker, which Dodi ships, puts the right passage first more often on the open documents.** Its gain in "
    "the top 6 is established on the development split only; on the test split the interval just touches 0. On XQuAD, where the "
    "hybrid is already near 100% in the top 6, it makes no established difference.",
    "- **The large reranker is better at rank 1** (on the open documents the interval just touches 0). In the top 6 the two are "
    "about equal.",
    "- **How the small one was chosen:** three quantized models were compared on the development split only: mMARCO MiniLM "
    "(Hit@1 80.3, 0.23 s on the CPU), GTE multilingual base (72.1, 0.78 s) and an int8 version of the large one (86.1, 1.8 s). "
    "MiniLM was the best that adds little waiting time.",
    "- **It fails on spreadsheets.** In the [88-question run](SONUC.md) it moved a budget table from rank 1 to ranks 10 and 11, "
    "and two questions lost their answer. Dodi therefore always keeps the search's own top 2 among the 6 passages. That rule "
    "changed no Hit@k score on the development split. The document sets on this page contain no spreadsheets.",
]


def rapor_yaz():
    """ARAMA.md from the saved results in arama_sonuclari/."""
    def oku(ad):
        with open(os.path.join(BURASI, "arama_sonuclari", ad + ".json"), encoding="utf-8") as f:
            return json.load(f)
    test, gel, xq = oku("acik_test"), oku("acik_gelistirme"), oku("xquad")
    with open(os.path.join(BURASI, "acik", "sorular.json"), encoding="utf-8") as f:
        notlar = {s["id"]: s.get("belirsiz") for s in json.load(f)}
    y = ["# Retrieval comparison", "",
         "Which search method puts the right passage in front of the model? Five methods, same chunks, same questions. "
         "Dodi ships the hybrid with the small reranker and gives the model the top 6 passages, so **Hit@6** is the number that decides "
         "whether the model can answer. This measures retrieval only, not the written answers.", ""]
    for baslik, d in (("Open Turkish documents, test split", test), ("Open Turkish documents, development split", gel),
                      ("XQuAD Turkish", xq)):
        y += [f"## {baslik}", "", f"{d['questions']} questions, {d['chunks']} chunks.", "",
              "| Method | Hit@1 | Hit@3 | Hit@6 | MRR@10 |", "|---|---|---|---|---|"]
        y += [f"| {YONTEMLER[m]} | " + " | ".join(f"{v:.1f}" for v in p.values()) + " |" for m, p in d["scores"].items()]
        y += ["", "| Difference in points (95% interval) | Hit@1 | Hit@6 |", "|---|---|---|"]
        for ad, f in d["differences"].items():
            a, b = ad.split("-")
            y.append(f"| {YONTEMLER[a]} − {YONTEMLER[b]} | " + " | ".join(
                f"{o:+.1f} ({alt:+.1f} to {ust:+.1f})" for o, alt, ust in f.values()) + " |")
        y.append("")
    y += ["Intervals come from a bootstrap over whole documents (paragraphs for XQuAD). An interval that includes 0 means "
          "the difference is not established.", "",
          "## What this shows", "",
          *BULGULAR,
          "- **Hybrid clearly beats BM25** on every set.",
          "- **Hybrid is not clearly better than dense search.** On XQuAD it gains 0.6 points in the top 6; on the open "
          "documents, where the questions avoid the wording of the text, it is slightly behind.",
          f"- **Cost:** the small reranker is a {test['small_reranker']['size_mb']} MB download and takes about "
          f"{test['small_reranker']['median_ms']} ms per question on the CPU. The large one takes about "
          f"{test['reranker']['median_ms']} ms on the laptop GPU below, {test['reranker']['vram_gb']} GB of GPU memory and a "
          "2.3 GB download. On an 8 GB card the answer model already fills that memory, which is why Dodi ships the small one.", "",
          "## Data", "",
          "- **Open documents:** 57 Turkish texts from Wikipedia, Wikibooks, Wikisource, Wikivoyage, Wikinews and the Python "
          "documentation ([sources and licences](acik/SOURCES.md)), 304 questions. Passages were drawn at random; each "
          "question has an evidence quote that is checked automatically.",
          "- **Split by document** (23 development, 34 test), so no document has questions in both. No setting was tuned on "
          "either split: chunk size, candidate count and the RRF constant are the ones Dodi already used.",
          "- **XQuAD Turkish:** 1,190 questions on 240 professionally translated Wikipedia paragraphs (CC BY-SA 4.0), downloaded on "
          "first use.", "",
          "## Limits", "",
          "- **An AI model wrote all 304 questions and evidence quotes.** No second person has checked them. "
          "[How to add questions](acik/SORU_YAZMA.md).",
          "- A passage counts as right only if it contains the evidence quote. If another passage also answers the question, it "
          "counts as a miss, so the scores are a lower bound.",
          "- File names are descriptive and BM25 sees them, as in Dodi. Folders with names like `scan_003.pdf` will do worse.",
          "- The texts are encyclopedic, legal and technical, not personal notes.", "",
          "## Missed questions (open documents)", "",
          "Every question that at least one method failed to place in the top 6. Numbers are ranks; – means not in the "
          "candidate list.", "",
          "| Split | Question | Document | " + " | ".join(YONTEMLER[m] for m in test["scores"]) + " |",
          "|---|---|---|" + "---|" * len(test["scores"])]
    for ad, d in (("test", test), ("dev", gel)):
        for k in d["missed_in_top6"]:
            soru = k["soru"].replace("|", "/") + (f" *(ambiguous: {notlar[k['id']]})*" if notlar.get(k["id"]) else "")
            y.append(f"| {ad} | {soru} | `{k['belge']}` | " + " | ".join(str(v or "–") for v in k["sira"].values()) + " |")
    a, r, kr = test["settings"], test["reranker"], test["small_reranker"]
    y += ["", f"XQuAD misses ({len(xq['missed_in_top6'])}) are in [`arama_sonuclari/xquad.json`](arama_sonuclari/xquad.json).", "",
          "## Settings", "", "| | |", "|---|---|",
          f"| Date | {a['date']} |", f"| Embedding | {a['embedding']} (Ollama {a['ollama'][0]}, digest {a['embedding_digest']}) |",
          f"| Small reranker | {kr['model']} @ {kr['revision'][:12]}, uint8 ONNX, CPU |",
          f"| Large reranker | {r['model']} @ {r['revision'][:12]}, {'fp16' if r['device'] == 'cuda' else 'fp32'}, torch {r['torch']} |",
          f"| Chunks | {a['chunk_chars']} characters, {a['overlap_chars']} overlap |",
          f"| Candidates | top {a['candidates']} from each method; RRF k = {a['rrf_k']}; the rerankers see the top {a['candidates']} of the hybrid |",
          f"| Hardware | {a['cpu']}, {a['gpu']} |", f"| Software | Python {a['python']}, {a['os']} |", "",
          "## Run it again", "", "```bash", "python -m degerlendirme.arama --set acik --bolum test",
          "python -m degerlendirme.arama --set xquad",
          "# with the large reranker: any Python that has torch + transformers",
          "python -m degerlendirme.arama --set acik --bolum test --reranker-python ~/rr/bin/python", "```", "",
          "`--bekle 2` pauses between batches to keep a laptop quiet.", ""]
    with open(os.path.join(BURASI, "ARAMA.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(y))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--set", choices=["xquad", "acik"], default="xquad")
    p.add_argument("--bolum", choices=["gelistirme", "test"], default="gelistirme", help="split of the open-document set")
    p.add_argument("--reranker-python", help="Python with torch + transformers; omit to skip the reranker")
    p.add_argument("--reranker", default=RERANKER, help="model name or local folder")
    p.add_argument("--onbellek", default=os.path.join(tempfile.gettempdir(), "dodi_arama"), help="download folder")
    p.add_argument("--bekle", type=float, default=0.0, help="pause in seconds between batches (cooler, quieter, slower)")
    p.add_argument("--kaydet", help="write the result (scores, settings, misses) to this JSON file")
    p.add_argument("--rapor", action="store_true", help="only rebuild ARAMA.md from the saved results")
    a = p.parse_args()
    if a.rapor:
        return rapor_yaz()
    veri = xquad_yukle(a.onbellek) if a.set == "xquad" else acik_yukle(a.bolum)
    metin, sorular = sirala(veri, a.bekle)
    from dodi import siralayici
    bilgi = kucuk = None
    if siralayici.indirildi_mi():
        kucuk = kucukle_sirala(metin, sorular, a.bekle)
    else:
        print("small reranker not downloaded (python -m dodi.siralayici); skipped")
    if a.reranker_python:
        with tempfile.TemporaryDirectory() as g:
            dosya = os.path.join(g, "adaylar.json")
            with open(dosya, "w", encoding="utf-8") as f:
                json.dump({"metin": metin, "sorular": sorular, "reranker": a.reranker, "bekle": a.bekle}, f, ensure_ascii=False)
            subprocess.run([os.path.expanduser(a.reranker_python), os.path.abspath(__file__), "--yeniden-sirala", dosya], check=True)
            with open(dosya, encoding="utf-8") as f:
                d = json.load(f)
        sorular, bilgi = d["sorular"], d["reranker_bilgi"]
    yontemler = [y for y in YONTEMLER if y in sorular[0]]
    puan = {y: olc(sorular, y) for y in yontemler}
    tablo = {y: {m: round(100 * sum(v) / len(v), 1) for m, v in puan[y].items()} for y in yontemler}
    grup = [s["belge"] for s in sorular]
    farklar = {f"{x}-{y}": {m: fark(puan[x][m], puan[y][m], grup) for m in ("hit1", "hit6")}
               for x, y in (("rrf", "bm25"), ("rrf", "dense"), ("kucuk", "rrf"), ("rerank", "rrf"), ("rerank", "kucuk"))
               if x in puan and y in puan}
    print(f"{a.set} {a.bolum if a.set == 'acik' else ''} · {len(sorular)} questions · {len(metin)} chunks")
    print(f"{'':32s} Hit@1  Hit@3  Hit@6  MRR@10")
    for y in yontemler:
        print(f"{YONTEMLER[y]:32s}", "  ".join(f"{v:5.1f}" for v in tablo[y].values()))
    for ad, f in farklar.items():
        print(ad, {m: f"{o:+.1f} [{alt:+.1f}, {ust:+.1f}]" for m, (o, alt, ust) in f.items()})
    if a.kaydet:
        kacan = [{"id": s["id"], "soru": s["soru"], "belge": s["belge"],
                  "sira": {y: sira_no(s[y], set(s["ilgili"])) for y in yontemler}}
                 for i, s in enumerate(sorular) if not all(puan[y]["hit6"][i] for y in yontemler)]
        with open(a.kaydet, "w", encoding="utf-8") as f:
            json.dump({"set": a.set, "split": a.bolum if a.set == "acik" else None, "questions": len(sorular), "chunks": len(metin),
                       "scores": tablo, "differences": farklar, "settings": ortam(),
                       "reranker": {"model": RERANKER, "revision": RERANKER_SURUM, **bilgi} if bilgi else None,
                       "small_reranker": kucuk, "missed_in_top6": kacan}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--yeniden-sirala"]:
        yeniden_sirala(sys.argv[2])
    else:
        main()
