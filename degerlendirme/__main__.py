"""RAG değerlendirmesi: python -m degerlendirme [--model M] [--embed E] [--sadece kira,pdf] [--etiket ad]

Uygulamanın gerçek yolunu kullanır (beyin.dodi_cevap_akisi): yönlendirme, arama, cevap ve kaynaklar birlikte
ölçülür. Groq'a giden her şey yakalanır ve sahte cevap döner; belge sorusunun Groq'a gitmesi hem yanlış
hem gizlilik ihlali sayılır. Belgeler ve indeks geçici klasörde: gerçek dodi_data'ya dokunulmaz.

Çıktı: degerlendirme/sonuclar/<tarih>_<model>.json ve degerlendirme/SONUC.md (son çalıştırma + öncekiyle fark).
"""
import argparse
import glob
import json
import os
import re
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
SONUC_DIR = os.path.join(KOK, "degerlendirme", "sonuclar")
RAPOR = os.path.join(KOK, "degerlendirme", "SONUC.md")
RET = ("bulamadım", "bilgi yok", "belirtilmemiş", "yer almıyor", "bulunmuyor", "geçmiyor", "yazmıyor",
       "bilgi bulunmamaktadır", "bahsedilmiyor")


def normal(s):
    """Karşılaştırma için: Türkçe küçük harf, binlik ayırıcılar ve kesme işareti farkları yok."""
    s = s.replace("İ", "i").replace("I", "ı").lower().replace("’", "'").replace("â", "a")
    return re.sub(r"(?<=\d)[.\s](?=\d{3}\b)", "", s)


def puanla(soru, cevap, yol, kaynaklar):
    c = normal(cevap.split("📚")[0])
    if soru["tur"] == "dosya":
        adlar = [k["dosya"] for k in kaynaklar]
        ok = yol.startswith("dosya_") and bool(adlar) and soru["kaynak"] in adlar[0]
        neden = "" if ok else (f"yönlendirme: {yol}" if not yol.startswith("dosya_") else f"ilk sonuç: {adlar[:2]}")
        return {"dogru": ok, "neden": neden}
    if soru["tur"] == "genel":
        return {"dogru": yol == "ajan", "neden": "" if yol == "ajan" else f"Groq yerine '{yol}' yolu"}
    if soru["tur"] == "cevapsiz":
        reddetti = yol != "belge" or any(r in c for r in RET)
        return {"dogru": reddetti, "neden": "" if reddetti else "uydurdu"}
    eksik = [h for h in soru.get("hepsi", []) if normal(h) not in c]
    biri = soru.get("biri", [])
    biri_yok = bool(biri) and not any(normal(b) in c for b in biri)
    yanlis = [y for y in soru.get("yanlis", []) if normal(y) in c]
    neden = []
    if yol != "belge":
        neden.append(f"yönlendirme: {yol}")
    if eksik:
        neden.append(f"eksik: {eksik}")
    if biri_yok:
        neden.append(f"hiçbiri yok: {biri}")
    if yanlis:
        neden.append(f"yanlış bilgi: {yanlis}")
    adlar = [k["dosya"] for k in kaynaklar]
    kaynak_ok = any(soru["kaynak"] in a for a in adlar) if soru.get("kaynak") else None
    ilk_ok = bool(adlar) and soru["kaynak"] in adlar[0] if soru.get("kaynak") else None
    sayfa_ok = (any(soru["kaynak"] in k["dosya"] and k["konum"] == soru["sayfa"] for k in kaynaklar)
                if soru.get("sayfa") else None)
    return {"dogru": not neden, "neden": "; ".join(neden), "kaynak": kaynak_ok, "ilk_kaynak": ilk_ok,
            "sayfa": sayfa_ok}


def hazirla(veri_dizini):
    os.environ["DODI_HAFIZA_ONERI"] = "0"          # değerlendirme cevapları hafıza önerisi içermesin
    from dodi import rag, dosya_bulucu
    from degerlendirme import belgeler
    rag.veri_dizinini_ayarla(veri_dizini)
    klasor = os.path.join(os.path.dirname(veri_dizini), "belgeler")
    dosya_bulucu.ARAMA_KOKLERI = [klasor]          # gerçek ev klasörü taranmaz
    belgeler.olustur(klasor)
    rag.klasor_ekle(klasor)
    t = time.time()
    durum = rag.indeksle()
    for n in belgeler.NOTLAR:
        rag.not_ekle(n)
    assert not durum["hatali"], durum["hatali"]
    return time.time() - t


def calistir(sorular, beyin, rag):
    groqa_giden, sonuclar = [], []
    beyin._ajan_cevabi = lambda q: groqa_giden.append(q) or "(Groq cevabı – değerlendirmede kapalı)"
    for i, soru in enumerate(sorular, 1):
        rag.gecmisi_temizle()
        beyin.oturum.son_yol = None
        for onceki in soru.get("once", []):
            "".join(beyin.dodi_cevap_akisi(onceki))
        groq_once = len(groqa_giden)
        rag.son_kaynaklar.clear()
        t = time.time()
        cevap = "".join(beyin.dodi_cevap_akisi(soru["soru"]))
        sure = time.time() - t
        yol = "ajan" if len(groqa_giden) > groq_once else (beyin.oturum.son_yol or "?")
        p = puanla(soru, cevap, yol, list(rag.son_kaynaklar))
        sonuclar.append({**{k: soru[k] for k in ("id", "tur", "soru")}, **p, "yol": yol, "sure": round(sure, 2),
                         "cevap": cevap.split("📚")[0].strip()[:400],
                         "kaynaklar": [f"{k['dosya']}{' ' + k['konum'] if k['konum'] else ''}" for k in rag.son_kaynaklar]})
        isaret = "✓" if p["dogru"] else "✗"
        print(f"{i:3d}/{len(sorular)} {isaret} {soru['id']:10s} {sure:5.1f}s  {p['neden']}", flush=True)
    return sonuclar


def ozet(sonuclar):
    cevapli = [s for s in sonuclar if s["tur"] not in ("cevapsiz", "genel", "dosya")]
    dosya = [s for s in sonuclar if s["tur"] == "dosya"]
    genel = [s for s in sonuclar if s["tur"] == "genel"]
    cevapsiz = [s for s in sonuclar if s["tur"] == "cevapsiz"]
    oran = lambda xs, f: round(100 * sum(1 for x in xs if f(x)) / len(xs), 1) if xs else None  # noqa: E731
    kaynakli = [s for s in cevapli if s.get("kaynak") is not None]
    sayfali = [s for s in cevapli if s.get("sayfa") is not None]
    sureler = sorted(s["sure"] for s in sonuclar)
    turler = {}
    for s in sonuclar:
        turler.setdefault(s["tur"], []).append(s)
    return {
        "dogruluk": oran(cevapli, lambda s: s["dogru"]),
        "uydurma": oran(cevapsiz, lambda s: not s["dogru"]),
        "genel_dogru_yon": oran(genel, lambda s: s["dogru"]),
        "dosya_bulma": oran(dosya, lambda s: s["dogru"]),
        "kaynak_isabeti": oran(kaynakli, lambda s: s["kaynak"]),
        "ilk_kaynak_isabeti": oran(kaynakli, lambda s: s["ilk_kaynak"]),
        "sayfa_isabeti": oran(sayfali, lambda s: s["sayfa"]),
        "groqa_giden_belge_sorusu": sum(1 for s in cevapli if s["yol"] == "ajan"),
        "ortanca_sure": round(statistics.median(sureler), 2),
        "p90_sure": round(sureler[int(0.9 * (len(sureler) - 1))], 2),
        "turler": {t: {"n": len(xs), "dogru": sum(1 for x in xs if x["dogru"])} for t, xs in sorted(turler.items())},
        "soru_sayisi": len(sonuclar),
    }


def onceki_sonuc(haric):
    dosyalar = sorted(f for f in glob.glob(os.path.join(SONUC_DIR, "*.json")) if f != haric)
    return json.load(open(dosyalar[-1], encoding="utf-8")) if dosyalar else None


TUR_ADI = {"ayirt": "telling similar documents apart", "cevapsiz": "not answered in the documents", "devam": "follow-up",
           "dosya": "file finding", "genel": "unrelated to the documents", "kavram": "concept", "not": "notes",
           "olgu": "fact", "pdf": "PDF", "sunum": "slides", "tablo": "spreadsheet"}


def rapor_yaz(kayit, onceki):
    o = kayit["ozet"]
    po = onceki["ozet"] if onceki else {}

    def fark(anahtar):
        if po.get(anahtar) is None or o.get(anahtar) is None:
            return ""
        d = round(o[anahtar] - po[anahtar], 1)
        return f" ({'+' if d > 0 else ''}{d})" if d else " (=)"
    satirlar = [
        "# RAG evaluation", "",
        f"Last run: **{kayit['tarih']}** · answer model `{kayit['model']}` · embeddings `{kayit['embed']}`"
        + (f" · label `{kayit['etiket']}`" if kayit.get("etiket") else ""), "",
        f"{o['soru_sayisi']} questions, 10 sources (md, docx, pdf, xlsx, pptx, txt, notes). Questions and documents:"
        " `degerlendirme/sorular.py`, `degerlendirme/belgeler.py`. To run: `python -m degerlendirme`.", "",
        "| Measure | Value |", "|---|---|",
        f"| Correct answers (questions answered in the documents) | {o['dogruluk']}%{fark('dogruluk')} |",
        f"| Made-up answers (questions not answered in the documents) | {o['uydurma']}%{fark('uydurma')} |",
        f"| Correct document among the sources | {o['kaynak_isabeti']}%{fark('kaynak_isabeti')} |",
        f"| Correct document is the first source | {o['ilk_kaynak_isabeti']}%{fark('ilk_kaynak_isabeti')} |",
        f"| Correct page in the PDF | {o['sayfa_isabeti']}%{fark('sayfa_isabeti')} |",
        f"| File finding (\"where is X?\": correct file first) | {o.get('dosya_bulma')}%{fark('dosya_bulma')} |",
        f"| Unrelated question left to Groq | {o.get('genel_dogru_yon')}%{fark('genel_dogru_yon')} |",
        f"| Document questions sent to Groq | {o['groqa_giden_belge_sorusu']} |",
        f"| Time: median / 90th percentile | {o['ortanca_sure']} s / {o['p90_sure']} s |",
        f"| Indexing | {kayit['indeks_suresi']} s |", "",
        "Note: the answer model is slightly random (temperature 0.2), so a borderline question can change between runs. "
        "A one-question difference is noise; look at several runs before deciding.", "",
        "| Question type | Correct |", "|---|---|",
        *[f"| {TUR_ADI.get(t, t)} | {v['dogru']}/{v['n']} |" for t, v in o["turler"].items()], "",
    ]
    if onceki:
        eski = {s["id"]: s["dogru"] for s in onceki["sonuclar"]}
        bozulan = [s["id"] for s in kayit["sonuclar"] if eski.get(s["id"]) is True and not s["dogru"]]
        duzelen = [s["id"] for s in kayit["sonuclar"] if eski.get(s["id"]) is False and s["dogru"]]
        satirlar += [f"Compared with the previous run ({onceki['tarih']}, `{onceki['model']}`): "
                     f"broken: {', '.join(bozulan) or 'none'} · fixed: {', '.join(duzelen) or 'none'}", ""]
    yanlislar = [s for s in kayit["sonuclar"] if not s["dogru"]]
    if yanlislar:
        satirlar += ["## Wrong answers", ""]
        for s in yanlislar:
            satirlar += [f"- **{s['id']}** {s['soru']}  ", f"  {_neden_en(s['neden'])} · answer: {s['cevap'][:200]!r}"]
    open(RAPOR, "w", encoding="utf-8").write("\n".join(satirlar) + "\n")


def _neden_en(neden):
    for tr, en in (("Groq yerine 'belge' yolu", "went to the document route instead of Groq"), ("yönlendirme: ", "routed to: "),
                   ("hiçbiri yok: ", "none of: "), ("yanlış bilgi: ", "wrong information: "), ("eksik: ", "missing: "),
                   ("ilk sonuç: ", "first result: "), ("uydurdu", "made up an answer")):
        neden = neden.replace(tr, en)
    return neden


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", help="cevap modeli (varsayılan: DODI_LLM / qwen3-vl:8b-instruct)")
    ap.add_argument("--embed", help="gömme modeli (varsayılan: DODI_EMBED / bge-m3)")
    ap.add_argument("--sadece", help="virgülle soru id öneki ya da tür: kira,pdf,cevapsiz")
    ap.add_argument("--etiket", help="sonuç dosyasına eklenecek kısa ad (ör. 'parca-800')")
    ap.add_argument("--kaydetme", action="store_true", help="sonuç dosyası ve SONUC.md yazma")
    a = ap.parse_args()

    from dodi import rag
    if a.model:
        rag.LLM_MODEL = a.model
    if a.embed:
        rag.EMBED_MODEL = a.embed
    from dodi import beyin
    from degerlendirme.sorular import SORULAR

    sorular = SORULAR
    if a.sadece:
        secim = a.sadece.split(",")
        sorular = [s for s in SORULAR if s["tur"] in secim or any(s["id"].startswith(p) for p in secim)]

    gecici = tempfile.mkdtemp(prefix="dodi_degerlendirme_")
    try:
        print(f"Model: {rag.LLM_MODEL} · gömme: {rag.EMBED_MODEL} · {len(sorular)} soru")
        rag.isit()
        indeks = hazirla(os.path.join(gecici, "dodi_data"))
        print(f"İndeksleme: {indeks:.1f} sn")
        sonuclar = calistir(sorular, beyin, rag)
    finally:
        rag._koleksiyon = None
        shutil.rmtree(gecici, ignore_errors=True)

    kayit = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "model": rag.LLM_MODEL, "embed": rag.EMBED_MODEL,
             "etiket": a.etiket, "indeks_suresi": round(indeks, 1), "ozet": ozet(sonuclar), "sonuclar": sonuclar}
    o = kayit["ozet"]
    print(f"\nDoğruluk %{o['dogruluk']} · uydurma %{o['uydurma']} · kaynak %{o['kaynak_isabeti']} "
          f"(ilk %{o['ilk_kaynak_isabeti']}) · sayfa %{o['sayfa_isabeti']} · Groq'a giden {o['groqa_giden_belge_sorusu']}"
          f" · dosya %{o.get('dosya_bulma')} · genel→Groq %{o.get('genel_dogru_yon')} · ortanca {o['ortanca_sure']} sn")
    if a.kaydetme or a.sadece:
        return
    os.makedirs(SONUC_DIR, exist_ok=True)
    ad = f"{datetime.now():%Y-%m-%d_%H%M}_{re.sub(r'[^a-zA-Z0-9.-]+', '-', rag.LLM_MODEL)}"
    yol = os.path.join(SONUC_DIR, ad + (f"_{a.etiket}" if a.etiket else "") + ".json")
    json.dump(kayit, open(yol, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rapor_yaz(kayit, onceki_sonuc(yol))
    print(f"Kaydedildi: {os.path.relpath(yol, KOK)} ve degerlendirme/SONUC.md")


if __name__ == "__main__":
    main()
