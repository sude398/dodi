"""
Değerlendirme panosu: ölçüm sonuçları ve uzun görevler tek bir yerel sayfada. `python -m dodi.olcum_panosu`

Okudukları: degerlendirme/ içindeki kayıtlı ölçümler (RAG, alt ajan karşılaştırması, sadakat hakeminin sınavı) ve bu
bilgisayardaki görevler. Hiçbir ölçüm çalıştırmaz. Sayfa dodi_data/degerlendirme_panosu.html'e yazılır: görev metinleri
kişiseldir, git'e girmez. Sayfa internete bağlanmaz (dış yazı tipi, betik yok).
"""
import glob
import json
import os
from html import escape

from dodi import gorevler, rag
from dodi.yollar import KOK

OLCUM_DIR = os.path.join(KOK, "degerlendirme")

YAZI = {   # anahtar: (Türkçe, İngilizce)
    "baslik": ("Dodi değerlendirme panosu", "Dodi evaluation board"),
    "alt": ("Son ölçüm: {tarih} · {model} · {n} soru", "Last run: {tarih} · {model} · {n} questions"),
    "olcum_yok": ("Henüz ölçüm yok. Çalıştır: python -m degerlendirme", "No runs yet. Run: python -m degerlendirme"),
    "sadakat": ("Sadakat", "Faithfulness"),
    "sadakat_a": ("Cevap cümlelerinin belgede yazan kısmı", "Share of answer sentences found in the source passages"),
    "dogruluk": ("Doğru cevap", "Correct answers"),
    "dogruluk_a": ("Cevabı belgelerde olan sorularda", "On questions answered in the documents"),
    "uydurma": ("Uydurma", "Made-up answers"),
    "uydurma_a": ("Cevabı belgelerde olmayan sorularda; düşük iyi", "On questions with no answer in the documents; lower is better"),
    "kaynak_isabeti": ("Doğru kaynak", "Correct source"),
    "kaynak_isabeti_a": ("Gösterilen kaynaklarda doğru belge var", "The right document is among the cited sources"),
    "ortanca_sure": ("Ortanca süre", "Median time"),
    "ortanca_sure_a": ("Soru başına, saniye; düşük iyi", "Per question, seconds; lower is better"),
    "zaman": ("Ölçümler zaman içinde", "Runs over time"),
    "zaman_a": ("Her nokta bir çalıştırma. Soru sayısı arttığı için ilk çalıştırmalar sonrakilerle bire bir aynı sınav değil.",
                "Each point is one run. The question set grew, so early runs are not exactly the same test."),
    "tek_nokta": ("ilk ölçüm", "first run"),
    "gorev": ("Uzun görevler: alt ajanlar ve tek cevap", "Long tasks: sub-agents vs. one answer"),
    "gorev_a": ("Aynı istek, aynı model, aynı belgeler. {n} görev, {b} beklenen bilgi. {tarih}",
                "Same request, model and documents. {n} tasks, {b} expected facts. {tarih}"),
    "ajan": ("Alt ajanlar", "Sub-agents"), "tek": ("Tek cevap", "One answer"),
    "kapsama": ("Kapsama (beklenen bilgilerin bulunanı)", "Coverage (expected facts found)"),
    "ort_sure": ("Ortalama süre", "Average time"), "is": ("Görev", "Task"), "eksik": ("Alt ajanların kaçırdığı", "Missed by sub-agents"),
    "bos_dogru": ("boş, doğru", "empty, correct"), "bos_degil": ("boş değil", "not empty"),
    "hakem": ("Sadakat ölçerine ne kadar güvenilir?", "How reliable is the faithfulness judge?"),
    "hakem_a": ("{n} etiketli iddiayla sınandı. Hakem, cevabı yazan modelin kendisi; puan mutlak not değil, sürümleri karşılaştırma aracı.",
                "Tested on {n} labelled claims. The judge is the answer model itself: use the score to compare versions, not as an absolute grade."),
    "yontem": ("Yöntem", "Method"), "isabet": ("İsabet", "Accuracy"), "kacan": ("Kaçan dayanaksız", "Missed unsupported"),
    "yanlis_alarm": ("Yanlış alarm", "False alarms"),
    "y_sayi": ("Yalnız sayı denetimi", "Number check only"), "y_model": ("Yalnız model", "Model only"),
    "y_ikisi": ("İkisi (Dodi'nin kullandığı)", "Both (what Dodi uses)"),
    "senin": ("Senin görevlerin", "Your tasks"),
    "senin_a": ("🔒 Yalnızca bu bilgisayarda. Son {n} görev.", "🔒 Only on this computer. Last {n} tasks."),
    "gorev_yok": ("Henüz görev yok.", "No tasks yet."),
    "durum": ("Durum", "Status"), "adim": ("Alt ajan", "Sub-agents"), "elenen": ("Elenen bulgu", "Dropped findings"),
    "sure": ("Süre", "Time"),
    "d_sirada": ("🕓 sırada", "🕓 queued"), "d_calisiyor": ("⏳ çalışıyor", "⏳ running"), "d_bitti": ("✓ bitti", "✓ done"),
    "d_hata": ("✕ hata", "✕ failed"), "d_iptal": ("⏹ iptal", "⏹ cancelled"), "d_yarim": ("⏸ yarım", "⏸ interrupted"),
    "bak": ("Elle bakılacaklar (son ölçüm)", "Check by hand (last run)"),
    "bak_yok": ("Yanlış cevap ya da dayanaksız cümle yok.", "No wrong answers or unsupported sentences."),
    "yanlis": ("Yanlış cevap", "Wrong answer"), "dayanaksiz": ("Dayanaksız cümle", "Unsupported sentence"),
    "tur": ("Tür", "Type"), "soru": ("Soru", "Question"), "ayrinti": ("Ayrıntı", "Detail"),
    "calistirmalar": ("Bütün çalıştırmalar", "All runs"), "tarih": ("Tarih", "Date"), "etiket": ("Etiket", "Label"),
    "soru_sayisi": ("Soru", "Questions"),
}


def _oku(alt_klasor):
    kayitlar = []
    for yol in sorted(glob.glob(os.path.join(OLCUM_DIR, alt_klasor, "*.json"))):
        try:
            with open(yol, encoding="utf-8") as f:
                kayitlar.append(json.load(f))
        except (OSError, ValueError):
            continue
    return kayitlar


def _deger(v, birim="%", d="tr"):
    if v is None:
        return "–"
    s = f"{v:g}" if birim == "%" else f"{v:.2f}".rstrip("0").rstrip(".")
    if d == "tr":
        s = s.replace(".", ",")
    return (f"%{s}" if d == "tr" else f"{s}%") if birim == "%" else f"{s} {'sn' if d == 'tr' else 's'}"


def _cizgi(kayitlar, anahtar, t, birim, d):
    """Bir ölçünün çalıştırmalar boyunca çizgisi (tek seri: başlık adını söyler, gösterge gerekmez)."""
    noktalar = [(k, k["ozet"][anahtar]) for k in kayitlar if k["ozet"].get(anahtar) is not None]
    if not noktalar:
        return ""
    g, y, sol, sag, ust, alt = 320, 150, 40, 58, 12, 24
    if birim == "%":
        en_az = 0 if min(v for _, v in noktalar) < 50 else 50
        en_cok = 100 if en_az or max(v for _, v in noktalar) > 50 else 50
    else:
        en_az, en_cok = 0, max(1, -(-max(v for _, v in noktalar) // 1))
    px = lambda i: sol + (g - sol - sag) * (i / (len(noktalar) - 1) if len(noktalar) > 1 else 0.5)  # noqa: E731
    py = lambda v: ust + (y - ust - alt) * (1 - (v - en_az) / (en_cok - en_az))  # noqa: E731
    s = [f'<svg viewBox="0 0 {g} {y}" role="img" aria-label="{escape(t(anahtar))}">']
    for v in (en_az, (en_az + en_cok) / 2, en_cok):
        s.append(f'<line class="izgara" x1="{sol}" x2="{g - sag}" y1="{py(v):.1f}" y2="{py(v):.1f}"/>'
                 f'<text class="eksen" x="{sol - 6}" y="{py(v) + 4:.1f}" text-anchor="end">{_deger(v, birim, d)}</text>')
    if len(noktalar) > 1:
        s.append('<polyline class="cizgi" points="' + " ".join(f"{px(i):.1f},{py(v):.1f}" for i, (_, v) in enumerate(noktalar)) + '"/>')
    for i, (k, v) in enumerate(noktalar):
        ipucu = escape(f"{k['tarih']} · {_deger(v, birim, d)}" + (f" · {k['etiket']}" if k.get("etiket") else ""))
        s.append(f'<g class="nokta" tabindex="0" data-ipucu="{ipucu}"><circle class="hedef" cx="{px(i):.1f}" cy="{py(v):.1f}" r="13"/>'
                 f'<circle class="isaret" cx="{px(i):.1f}" cy="{py(v):.1f}" r="4"/></g>')
    s.append(f'<text class="uc" x="{px(len(noktalar) - 1) + 10:.1f}" y="{py(noktalar[-1][1]) + 4:.1f}">{_deger(noktalar[-1][1], birim, d)}</text>')
    if len(noktalar) == 1:
        s.append(f'<text class="eksen" x="{px(0):.1f}" y="{y - 6}" text-anchor="middle">{t("tek_nokta")}</text>')
    else:
        s.append(f'<text class="eksen" x="{sol}" y="{y - 6}">{escape(noktalar[0][0]["tarih"][:10])}</text>'
                 f'<text class="eksen" x="{g - sag}" y="{y - 6}" text-anchor="end">{escape(noktalar[-1][0]["tarih"][:10])}</text>')
    return f'<figure><figcaption>{t(anahtar)}<small>{t(anahtar + "_a")}</small></figcaption>{"".join(s)}</svg></figure>'


def _cubuklar(baslik, degerler, birim, d):
    """[(ad, sınıf, değer)] yatay çubuklar; değer çubuğun ucunda."""
    en_cok = 100 if birim == "%" else max((v or 0) for _, _, v in degerler) or 1
    satirlar = "".join(
        f'<div class="cubuk-satir"><span>{escape(ad)}</span><div class="ray"><div class="cubuk {sinif}" '
        f'style="width:{0.8 * 100 * (v or 0) / en_cok:.1f}%"></div><b>{_deger(v, birim, d)}</b></div></div>' for ad, sinif, v in degerler)
    return f'<div class="cubuk-grup"><h3>{escape(baslik)}</h3>{satirlar}</div>'


def _tablo(basliklar, satirlar):
    return ('<div class="kaydir"><table><thead><tr>' + "".join(f"<th>{escape(b)}</th>" for b in basliklar) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{escape(str(h))}</td>" for h in s) + "</tr>" for s in satirlar) + "</tbody></table></div>")


def html(d="tr"):
    t = lambda k, **v: (YAZI[k][d == "en"].format(**v) if v else YAZI[k][d == "en"])  # noqa: E731
    rag_olcum, gorev_olcum, hakem = _oku("sonuclar"), _oku("gorev_sonuclari"), _oku("sadakat_sonuclari")
    b = [f"<h1>{t('baslik')}</h1>"]
    if rag_olcum:
        son = rag_olcum[-1]
        o = son["ozet"]
        b.append(f'<p class="alt">{escape(t("alt", tarih=son["tarih"], model=son["model"], n=o["soru_sayisi"]))}</p><div class="kutular">')
        for k, birim in (("dogruluk", "%"), ("sadakat", "%"), ("uydurma", "%"), ("kaynak_isabeti", "%"), ("ortanca_sure", "sn")):
            b.append(f'<div class="kutu"><span>{t(k)}</span><strong>{_deger(o.get(k), birim, d)}</strong><small>{t(k + "_a")}</small></div>')
        b.append(f"</div><section><h2>{t('zaman')}</h2><p>{t('zaman_a')}</p><div class=\"cizgiler\">")
        b += [_cizgi(rag_olcum, k, t, birim, d) for k, birim in (("dogruluk", "%"), ("sadakat", "%"), ("uydurma", "%"), ("ortanca_sure", "sn"))]
        b.append("</div></section>")
    else:
        b.append(f'<p class="alt">{t("olcum_yok")}</p>')
    if gorev_olcum:
        g = gorev_olcum[-1]
        a, tek = g["ozet"]["ajan"], g["ozet"]["tek"]
        b.append(f'<section><h2>{t("gorev")}</h2><p>{escape(t("gorev_a", n=len(g["sonuclar"]), b=a["beklenen"], tarih=g["tarih"]))}</p>'
                 f'<div class="cubuklar">')
        for k, baslik, birim in (("kapsama", t("kapsama"), "%"), ("sadakat", t("sadakat"), "%"), ("ortalama_sure", t("ort_sure"), "sn")):
            b.append(_cubuklar(baslik, [(t("ajan"), "bir", a[k]), (t("tek"), "iki", tek[k])], birim, d))
        def hucre(x):
            return t("bos_dogru" if x.get("bos_dogru") else "bos_degil") if x["bulunan"] is None else f"{x['bulunan']}/{x['beklenen']}"
        b.append("</div>" + _tablo([t("is"), t("ajan"), t("tek"), t("eksik")],
                                   [(r["istek"], hucre(r["ajan"]), hucre(r["tek"]), ", ".join(r["ajan"]["eksik"]) or "–")
                                    for r in g["sonuclar"]]) + "</section>")
    gorev_listesi = gorevler.listele()[:20]
    b.append(f'<section><h2>{t("senin")}</h2>')
    if gorev_listesi:
        b.append(f"<p>{t('senin_a', n=len(gorev_listesi))}</p>" + _tablo(
            [t("tarih"), t("is"), t("durum"), t("adim"), t("sadakat"), t("elenen"), t("sure")],
            [(x["baslangic"][:16], x["istek"], t("d_" + x["durum"]), "{}/{}".format(*gorevler.ilerleme(x)),
              _deger(None if x["sadakat"] is None else round(100 * x["sadakat"]), "%", d),
              sum(len(s["elenen"]) for s in x["adimlar"]), _deger(round(x["sure"]), "sn", d)) for x in gorev_listesi]))
    else:
        b.append(f"<p>{t('gorev_yok')}</p>")
    b.append("</section>")
    if hakem:
        y = hakem[-1]["yontemler"]
        b.append(f'<section><h2>{t("hakem")}</h2><p>{t("hakem_a", n=y["ikisi"]["n"])}</p>' + _tablo(
            [t("yontem"), t("isabet"), t("kacan"), t("yanlis_alarm")],
            [(t("y_" + k), *(_deger(y[k][x], "%", d) for x in ("isabet", "kacan", "yanlis_alarm"))) for k in ("ikisi", "model", "sayi")])
            + "</section>")
    if rag_olcum:
        satirlar = [(t("yanlis"), s["soru"], s["neden"]) for s in son["sonuclar"] if not s["dogru"]]
        satirlar += [(t("dayanaksiz"), s["soru"], i["metin"]) for s in son["sonuclar"] for i in s.get("iddialar", [])
                     if i["destekli"] is False]
        b.append(f'<section><h2>{t("bak")}</h2>' + (_tablo([t("tur"), t("soru"), t("ayrinti")], satirlar) if satirlar
                                                    else f"<p>{t('bak_yok')}</p>") + "</section>")
        alanlar = (("soru_sayisi", ""), ("dogruluk", "%"), ("sadakat", "%"), ("uydurma", "%"), ("kaynak_isabeti", "%"), ("ortanca_sure", "sn"))
        b.append(f'<section><h2>{t("calistirmalar")}</h2>' + _tablo(
            [t("tarih"), "Model", t("etiket"), *(t(k) for k, _ in alanlar)],
            [(k["tarih"], k["model"], k.get("etiket") or "–",
              *(k["ozet"].get(a) if not birim else _deger(k["ozet"].get(a), birim, d) for a, birim in alanlar))
             for k in reversed(rag_olcum)]) + "</section>")
    return SAYFA.replace("@DIL@", d).replace("@BASLIK@", t("baslik")).replace("@GOVDE@", "\n".join(b))


SAYFA = """<!DOCTYPE html>
<html lang="@DIL@"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>@BASLIK@</title><style>
:root{color-scheme:light dark;--zemin:#F9F0F1;--kart:#fff;--yazi:#3A1F28;--soluk:#75606A;--cizgi:#EADDE0;--bir:#8E3B4F;--iki:#9A8D92}
@media (prefers-color-scheme:dark){:root{--zemin:#1D1316;--kart:#281B1F;--yazi:#F3E6E9;--soluk:#BCA7AE;--cizgi:#432F36;--bir:#D0748A;--iki:#8A7C81}}
*{box-sizing:border-box}body{margin:0;background:var(--zemin);color:var(--yazi);font:15px/1.5 Ubuntu,"Segoe UI","Helvetica Neue",sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 20px 64px}h1{font-size:28px;line-height:1.2;margin:0}h2{font-size:19px;margin:0 0 4px}h3{font-size:14px;margin:0 0 8px}
p{margin:0 0 16px;color:var(--soluk);max-width:75ch}.alt{margin:6px 0 24px}
section{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:20px;margin-top:20px}
.kutular{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.kutu{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:16px}.kutu span,.kutu small{display:block}
.kutu strong{display:block;font-size:30px;line-height:1.25}.kutu small,figcaption small{color:var(--soluk);font-size:12px;line-height:1.4}
.cizgiler{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:24px}
figure{margin:0;min-width:0}figcaption{font-weight:600}figcaption small{display:block;font-weight:400}svg{width:100%;height:auto;display:block;margin-top:6px}
.izgara{stroke:var(--cizgi)}.eksen{fill:var(--soluk);font-size:10px}.uc{fill:var(--yazi);font-size:12px;font-weight:600}
.cizgi{fill:none;stroke:var(--bir);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.isaret{fill:var(--bir);stroke:var(--kart);stroke-width:2}.hedef{fill:transparent}.nokta{outline:none}.nokta:hover .isaret,.nokta:focus .isaret{r:6px}
.cubuklar{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:24px;margin-bottom:20px}
.cubuk-satir{display:grid;grid-template-columns:84px 1fr;align-items:center;gap:8px;margin-bottom:6px;font-size:13px}
.ray{display:flex;align-items:center;gap:8px}.ray b{white-space:nowrap}.cubuk{height:18px;min-width:2px;border-radius:0 4px 4px 0}.bir{background:var(--bir)}.iki{background:var(--iki)}
.kaydir{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--soluk);font-weight:600;white-space:nowrap}th,td{padding:8px 12px 8px 0;border-bottom:1px solid var(--cizgi);vertical-align:top}tr:last-child td{border-bottom:0}
#ipucu{position:fixed;pointer-events:none;background:var(--yazi);color:var(--kart);padding:5px 9px;border-radius:6px;font-size:12px;opacity:0;white-space:nowrap}
</style></head><body><main>@GOVDE@</main><div id="ipucu" role="status"></div><script>
const k=document.getElementById("ipucu");
document.querySelectorAll(".nokta").forEach(n=>{
 const ac=()=>{const r=n.querySelector(".isaret").getBoundingClientRect();k.textContent=n.dataset.ipucu;
  k.style.left=Math.max(6,Math.min(innerWidth-k.offsetWidth-6,r.left+r.width/2-k.offsetWidth/2))+"px";k.style.top=(r.top-34)+"px";k.style.opacity=1};
 const kapat=()=>k.style.opacity=0;
 n.addEventListener("mouseenter",ac);n.addEventListener("focus",ac);n.addEventListener("mouseleave",kapat);n.addEventListener("blur",kapat)});
</script></body></html>
"""


def yaz(d=None):
    """Panoyu üretir, dosyanın yolunu döner."""
    if d is None:
        from dodi.arayuz import ceviri
        d = ceviri.dil()
    os.makedirs(rag.DATA_DIR, exist_ok=True)
    yol = os.path.join(rag.DATA_DIR, "degerlendirme_panosu.html")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(html(d))
    return yol


if __name__ == "__main__":
    print(yaz())
