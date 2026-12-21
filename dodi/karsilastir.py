"""
Belge karşılaştırma: "eski sözleşmeyle yenisini karşılaştır", "rapor_v1 ile rapor_v2 arasında ne değişti?",
"bu belgeyi kira_eskisehir ile kıyasla".

1. İki dosya bulunur: adlarıyla ya da "bu belge" denirse son konuşulan belgeyle. Emin olunamazsa numaralı
   aday listesi gösterilir; kullanıcı "1 ile 3" diye seçer.
2. Metinler YEREL olarak okunur. Farkları cümle cümle difflib çıkarır, model değil: liste uydurma içermez.
3. Yerel model yalnızca bu fark listesini okuyup önemli değişiklikleri özetler. Ollama kapalıysa liste yine
   gösterilir. Belge içeriği Groq'a gitmez.
"""
import os
import re
from datetime import datetime
from difflib import SequenceMatcher

from dodi import rag, dosya_bulucu as DB
from dodi.dosya_bulucu import katla
from dodi import dil, gizli
from dodi.dil import m

AYRINTI_SAYISI = 12           # cevabın sonunda gösterilen en fazla fark
MODEL_SINIRI = 10000          # modele giden fark listesinin en fazla karakteri (8k bağlama sığsın)
FARKLI_BELGE_ORANI = 0.3      # benzerlik bunun altındaysa iki belge birbirinin sürümü sayılmaz
METIN_UZANTILARI = {".csv", ".tsv", ".json", ".py", ".html", ".xml", ".tex", ".log", ".ini", ".yaml", ".yml",
                    ".rtf"}

_GUCLU = re.compile(r"karsilastir|kiyasla|\bcompare\b|\bdiff\b")
_ZAYIF = re.compile(r"\bfark(i|lari|lar|lar[iı]n[iı]?)?\b|\bne(ler)?\s+degis|\bdegisen\w*|\bdegisiklik\w*|"
                    r"\bwhat('s|\s+is|\s+has)?\s+changed\b|\bdifferences?\s+between\b|\bhow\s+(do|does)\b.*\bdiffer\b")
_ISARET = re.compile(r"\b(bu|su)\s+(belge|dosya|pdf|metin|sozlesme|rapor)\w*|\bbunu(nla)?\b|\bbunun(la)?\b|"
                     r"\b(this|that)\s+(document|file|pdf|contract|report|one)\b|\bcompare\s+it\b")
# "A ile B", "A ve B", "A, B", "A'yla B", "sözleşmeyle yenisini"
_AYIR = re.compile(r"\s+(?:ile|ve|vs\.?|versus|with|and)\s+|,\s*|'y?l[ae]\b\s*|(?<=\w{3}[aeiou])yl[ae]\b\s*")
# Karşılaştırmayı anlatan kelimeler dosya adında aranmaz. Tam kelime eşleşir: "eskisini" atılır, "eskisehir" kalır.
_KARS_DOLGU = re.compile(r"^((eski|yeni)(si|sini|siyle|sinde|sine|sinin|yi|ye|yle|den|ler|leri)?|onceki\w{0,3}|"
                         r"sonraki\w{0,3}|versiyon\w*|surum\w*|karsilas\w*|kiyas\w*|fark\w*|degis\w*|arasin\w*|"
                         r"iki|ikisi\w*|bunlar\w*|bunu\w*|bunun\w*|metin\w*|hal(i|ini|leri)?|compare|diff|nedir|neler|"
                         r"olmus|var|versions?|bu|su|"
                         r"old|older|new|newer|latest|previous|between|changed|change|changes|difference|differences|"
                         r"differ|what|whats|has|how|do|does|the|my|two|both|them|this|that|one|ones|it|against|to|"
                         r"draft|drafts|copy|copies)$")


# ---------------------------------------------------------------- niyet
def niyet(metin):
    """"guclu": karşılaştır/kıyasla dendi; "zayif": fark/ne değişti dendi (iki dosya bulunursa sayılır)."""
    k = katla(metin)
    if _GUCLU.search(k):
        return "guclu"
    if _ZAYIF.search(k):
        return "zayif"
    return None


def _kelimeler(parca):
    """Dosyayı anlatan kelimeler. Tek haneli sayılar da kalır: "rapor_v1" ile "rapor_v2" ayrılabilsin."""
    return [w for w in DB._kelimeler(parca)
            if (len(w) >= 2 or w.isdigit()) and w not in DB.DOLGU and not w.startswith(DB._TUR_KOKLERI)
            and not _KARS_DOLGU.match(w)]


def _adlara_gore(kelimeler, haric=(), esik=0.6, n=6):
    """Adı kelimelere uyan dosyalar, en iyiden başlayarak: [{"yol", "skor"}]."""
    adaylar, _ = DB._adaylar()
    puanli = [(DB.ad_puani(kelimeler, y), y) for y in adaylar if y not in haric]
    sirali = sorted(((p, y) for p, y in puanli if p >= esik), key=lambda x: (-x[0], -_mtime(x[1])))
    return [{"yol": y, "skor": p} for p, y in sirali if os.path.exists(y)][:n]


def _mtime(yol):
    try:
        return os.path.getmtime(yol)
    except OSError:
        return 0


def _en_iyi(kelimeler, haric=(), esik=0.6):
    """Kelimelere adıyla en iyi uyan dosya; yakın ikinci varsa (emin değilsek) None ve adaylar."""
    adaylar = _adlara_gore(kelimeler, haric, esik)
    if not adaylar:
        return None, []
    if len(adaylar) == 1 or adaylar[0]["skor"] - adaylar[1]["skor"] >= 0.1:
        return adaylar[0]["yol"], adaylar
    return None, adaylar


def _anlamli(kelimeler):
    """En az bir gerçek kelime var mı? (Yalnızca "2", "v" gibi parçalar her dosyaya uyar.)"""
    return any(len(w) >= 3 and not w.isdigit() for w in kelimeler)


def dosya_adi_gibi(metin):
    """Metinde dosya adına benzeyen bir şey var mı: "kira_2025", "rapor.pdf"."""
    return bool(re.search(r"\w_\w|\.(pdf|docx?|xlsx?|pptx?|txt|md|csv|odt)\b", metin.lower()))


def dosyalari_coz(metin, son_dosya=None, kesin=False):
    """{"dosyalar": [eski, yeni]} | {"adaylar": [yol, ...]} (hangisi? diye sorulur) | None (dosya yok).
    kesin: "fark ne?" gibi zayıf isteklerde iki dosyanın da adı güçlü eşleşmeli; tahmin yürütülmez."""
    k = katla(metin)
    esik = 0.85 if kesin else 0.6
    parcalar = [p for p in _AYIR.split(k, maxsplit=1) if p is not None]
    kelime_gruplari = [g if _anlamli(g) else [] for g in (_kelimeler(p) for p in parcalar)]
    tum = [w for g in kelime_gruplari for w in g]

    # "bu belgeyi X ile karşılaştır": biri son konuşulan belge
    if son_dosya and os.path.exists(son_dosya) and _ISARET.search(k):
        diger = [w for g in kelime_gruplari for w in g]
        yol, adaylar = _en_iyi(diger, haric={son_dosya}, esik=esik) if diger else (None, [])
        if yol:
            return {"dosyalar": [son_dosya, yol]}
        if adaylar:
            return {"adaylar": [son_dosya] + [a["yol"] for a in adaylar]}

    # "A ile B": iki tarafın da kendi kelimeleri var
    if len(kelime_gruplari) == 2 and all(kelime_gruplari):
        a, a_aday = _en_iyi(kelime_gruplari[0], esik=esik)
        b, b_aday = _en_iyi(kelime_gruplari[1], haric={a} if a else (), esik=esik)
        if a and b and a != b:
            return {"dosyalar": [a, b]}
        adaylar = list(dict.fromkeys(x["yol"] for x in a_aday + b_aday))
        if len(adaylar) >= 2:
            return {"adaylar": adaylar[:6]}

    # "eski sözleşmeyle yenisini", "iki kira sözleşmemi karşılaştır": aynı tarife uyan iki dosya
    if tum and not kesin:
        adaylar = _adlara_gore(list(dict.fromkeys(tum)))
        if len(adaylar) == 2 or (len(adaylar) > 2 and adaylar[1]["skor"] - adaylar[2]["skor"] >= 0.1):
            return {"dosyalar": sorted((s["yol"] for s in adaylar[:2]), key=_mtime)}   # eskisi önce
        if len(adaylar) > 2:
            return {"adaylar": [s["yol"] for s in adaylar]}
    return None


def secim(metin, n):
    """Aday listesinden "1 ile 3", "2 ve 4", "1,2" → (i, j) (1'den); değilse None."""
    sayilar = [int(x) for x in re.findall(r"\d+", metin)]
    if len(sayilar) != 2 or sayilar[0] == sayilar[1] or not all(1 <= s <= n for s in sayilar):
        return None
    kalan = re.findall(r"\w+", re.sub(r"\d+\.?('\w{0,3})?", " ", katla(metin)))     # "3'ü", "1."
    return tuple(sayilar) if all(w in _SECIM_KELIMELERI for w in kalan) else None


_SECIM_KELIMELERI = {"ile", "ve", "and", "numara", "numarali", "numaralari", "karsilastir", "kiyasla", "lutfen",
                     "dosya", "dosyalari", "sec", "sectim", "olsun", "with", "compare", "please", "number", "numbers",
                     "files", "file", "the", "to"}


def aday_metni(adaylar):
    satirlar = [m("kars_hangi")]
    for i, y in enumerate(adaylar, 1):
        satirlar.append(f"{i}. {os.path.basename(y)}  ·  {datetime.fromtimestamp(_mtime(y)):%d.%m.%Y}\n"
                        f"   📁 {DB.kisa_yol(os.path.dirname(y))}")
    rag.son_kaynaklar.clear()
    for y in adaylar:
        rag.son_kaynaklar.append({"dosya": os.path.basename(y), "yol": y, "konum": "", "klasor": True})
    return "\n".join(satirlar)


# ---------------------------------------------------------------- metin ve farklar
def metin_oku(yol):
    uzanti = os.path.splitext(yol)[1].lower()
    if uzanti in rag.OKUYUCULAR:
        okuyucu = rag.OKUYUCULAR[uzanti]
    elif uzanti in METIN_UZANTILARI:
        okuyucu = rag._metin_oku_txt
    else:
        raise ValueError(m("okuyamiyorum", ad=os.path.basename(yol), uzanti=uzanti or "—"))
    return gizli.maskele("\n\n".join(m for m, _ in okuyucu(yol, None)))   # anahtarlar farkta da görünmez


_CUMLE_SONU = re.compile(r"(?<=[.!?])\s+(?=[\"“(\dA-ZÇĞİÖŞÜ])")
_MADDE = re.compile(r"^([-•*▪◦]|\d+[.)]|[a-zA-Z][.)])\s")


def birimler(metin):
    """Metni karşılaştırma birimlerine (cümle, tablo satırı, madde) böler.
    PDF'te satır sonunda kesilen cümleler ("...bedeli\\naylık 750 TL") birleştirilir."""
    satirlar, sonuc = [s.strip() for s in metin.replace("\r", "").split("\n")], []
    for s in satirlar:
        if not s:
            continue
        devam = (sonuc and not re.search(r"[.!?:;|]$", sonuc[-1]) and s[0].islower() and not _MADDE.match(s))
        if devam:
            sonuc[-1] += " " + s
        else:
            sonuc.append(s)
    return [c.strip() for satir in sonuc for c in _CUMLE_SONU.split(satir) if c.strip()]


def _anahtar(birim):
    return re.sub(r"\s+", " ", katla(birim)).strip(" .")


def kelime_farki(eski, yeni, en_fazla=3):
    """Değişen cümlede yalnızca değişen kelimeler: "18.500 TL → 21.000 TL". Çok yer değiştiyse None."""
    a, b = eski.split(), yeni.split()
    sm = SequenceMatcher(None, [katla(x) for x in a], [katla(x) for x in b], autojunk=False)
    parcalar = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        e, y = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        parcalar.append(f"{e} → {y}" if e and y else (f"+ {y}" if y else f"− {e}"))
    if not parcalar or len(parcalar) > en_fazla:
        return None
    return "; ".join(parcalar)


def farklar(eski_metin, yeni_metin):
    """{"oran": 0..1, "degisen": [(eski, yeni)], "eklenen": [...], "cikarilan": [...]}"""
    ua, ub = birimler(eski_metin), birimler(yeni_metin)
    ka, kb = [_anahtar(u) for u in ua], [_anahtar(u) for u in ub]
    sm = SequenceMatcher(None, ka, kb, autojunk=False)
    sonuc = {"degisen": [], "eklenen": [], "cikarilan": []}
    esit = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            esit += sum(len(x) for x in ka[i1:i2])
        elif tag == "delete":
            sonuc["cikarilan"] += ua[i1:i2]
        elif tag == "insert":
            sonuc["eklenen"] += ub[j1:j2]
        else:                                       # replace: benzer cümleleri eşleştir, kalanlar ekleme/çıkarma
            kalan = list(range(j1, j2))
            for i in range(i1, i2):
                en_iyi, en_iyi_oran = None, 0.5
                for j in kalan:
                    r = SequenceMatcher(None, ka[i], kb[j], autojunk=False)
                    if r.quick_ratio() > en_iyi_oran and r.ratio() > en_iyi_oran:
                        en_iyi, en_iyi_oran = j, r.ratio()
                if en_iyi is None:
                    sonuc["cikarilan"].append(ua[i])
                else:
                    kalan.remove(en_iyi)
                    sonuc["degisen"].append((ua[i], ub[en_iyi]))
                    esit += en_iyi_oran * len(ka[i])
            sonuc["eklenen"] += [ub[j] for j in kalan]
    toplam = sum(map(len, ka)) + sum(map(len, kb))
    sonuc["oran"] = 1.0 if not toplam else min(1.0, 2 * esit / toplam)
    return sonuc


def _kisalt(metin, n=160):
    metin = re.sub(r"\s+", " ", metin).strip()
    return metin if len(metin) <= n else metin[:n - 1].rstrip() + "…"


def ayrinti_satirlari(f):
    satirlar = []
    for e, y in f["degisen"]:
        kf = kelime_farki(e, y)
        satirlar.append(f"✏️ {_kisalt(y, 110)}\n   ({kf})" if kf else f"✏️ «{_kisalt(e)}»\n   → «{_kisalt(y)}»")
    satirlar += [f"➕ {_kisalt(x)}" for x in f["eklenen"]]
    satirlar += [f"➖ {_kisalt(x)}" for x in f["cikarilan"]]
    return satirlar


# ---------------------------------------------------------------- model özeti
TALIMAT = ("Sen Dodi'sin. Bir belgenin iki sürümü arasındaki farkların listesi verilecek. Sadece listedeki "
           "farklara dayanarak en önemli değişiklikleri {dil}, kısa maddelerle anlat. Tutar, tarih, süre, kişi, "
           "yükümlülük ve şart değişikliklerini öne çıkar; eski ve yeni değeri birlikte yaz. Yazım ve biçim "
           "düzeltmelerini tek maddede topla. Listede olmayan bir şey ekleme, yorum, tavsiye ya da soru yazma. "
           "En fazla {n} madde.")
TALIMAT_FARKLI = ("Sen Dodi'sin. İki belge verilecek; birbirinin sürümü değiller. Sadece metinlere dayanarak "
                  "ikisini konu, amaç ve önemli bilgiler (tarih, tutar, kişiler) açısından {dil}, kısa maddelerle "
                  "karşılaştır. Metinde olmayan bir şey ekleme, tavsiye ya da soru yazma. En fazla 6 madde.")


def model_istegi(ad_a, ad_b, f, metin_a, metin_b):
    if f["oran"] < FARKLI_BELGE_ORANI:
        yarim = MODEL_SINIRI // 2
        return [{"role": "system", "content": TALIMAT_FARKLI.format(dil=dil.ad())},
                {"role": "user", "content": f"BELGE 1: {ad_a}\n{metin_a[:yarim]}\n\nBELGE 2: {ad_b}\n{metin_b[:yarim]}"}]
    bolumler = []
    if f["degisen"]:
        bolumler.append("DEĞİŞEN (eski → yeni):\n" + "\n".join(f"- «{e}» → «{y}»" for e, y in f["degisen"]))
    if f["eklenen"]:
        bolumler.append("YENİ SÜRÜMDE EKLENEN:\n" + "\n".join(f"- {x}" for x in f["eklenen"]))
    if f["cikarilan"]:
        bolumler.append("YENİ SÜRÜMDE ÇIKARILAN:\n" + "\n".join(f"- {x}" for x in f["cikarilan"]))
    liste = "\n\n".join(bolumler)
    if len(liste) > MODEL_SINIRI:
        liste = liste[:MODEL_SINIRI] + "\n(… liste uzun olduğu için kesildi)"
    n = max(2, min(8, len(f["degisen"]) + len(f["eklenen"]) + len(f["cikarilan"])))
    return [{"role": "system", "content": TALIMAT.format(n=n, dil=dil.ad())},
            {"role": "user", "content": f"ESKİ: {ad_a}\nYENİ: {ad_b}\n\n{liste}"}]


# ---------------------------------------------------------------- akış
def karsilastir_akis(yol_a, yol_b, durum=None, ozetle=True):
    """Cevabı parça parça verir: başlık, model özeti (yazıldıkça), ayrıntılar."""
    ad_a, ad_b = os.path.basename(yol_a), os.path.basename(yol_b)
    if durum: durum(m("kars_okunuyor", a=ad_a, b=ad_b))
    try:
        metin_a, metin_b = metin_oku(yol_a), metin_oku(yol_b)
    except ValueError as e:
        yield f"❌ {e}"
        return
    rag.son_kaynaklar.clear()
    for y in (yol_a, yol_b):
        rag.son_kaynaklar.append({"dosya": os.path.basename(y), "yol": y, "konum": "", "klasor": True})
    f = farklar(metin_a, metin_b)
    sayi = len(f["degisen"]) + len(f["eklenen"]) + len(f["cikarilan"])
    tarih = lambda y: f"{datetime.fromtimestamp(_mtime(y)):%d.%m.%Y}"  # noqa: E731
    baslik = f"{m('kars_baslik')}\n1️⃣ {ad_a} ({tarih(yol_a)})\n2️⃣ {ad_b} ({tarih(yol_b)})\n"
    if not metin_a.strip() or not metin_b.strip():
        yield baslik + m("kars_metin_yok")
        return
    if sayi == 0:
        yield baslik + m("kars_ayni")
        return
    farkli_belge = f["oran"] < FARKLI_BELGE_ORANI
    if farkli_belge:
        yield baslik + m("kars_farkli_belge", oran=round(f["oran"] * 100))
    else:
        yield baslik + m("kars_ozet_satiri", oran=round(f["oran"] * 100), d=len(f["degisen"]),
                         e=len(f["eklenen"]), c=len(f["cikarilan"]))

    if ozetle:
        if durum: durum(m("kars_ozetleniyor"))
        try:
            rag._ollama_kontrol()
            yield m("ozet_basligi")
            yield from rag._ek_bolumleri_at(rag._sohbet_akis(model_istegi(ad_a, ad_b, f, metin_a, metin_b),
                                                              en_fazla=700, sicaklik=0.1))
            yield "\n"
        except Exception:
            yield m("kars_model_kapali")
    if farkli_belge:
        return
    satirlar = ayrinti_satirlari(f)
    yield m("kars_ayrinti") + "\n".join(satirlar[:AYRINTI_SAYISI])
    if len(satirlar) > AYRINTI_SAYISI:
        yield m("kars_daha", n=len(satirlar) - AYRINTI_SAYISI)
