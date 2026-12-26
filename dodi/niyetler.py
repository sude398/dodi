"""
Dodi'nin yolları: her mesaj hangi işe gider?

Karar üç katmanda verilir:
1. KESİN kurallar (modelsiz): süren quiz'e cevap, Dodi'nin sorduğu soruya cevap ("hepsini ekle"), yapıştırılan link,
   "not al: …" / "hatırla: …" gibi açık önekler. Bunlar @yol(..., kesin=...) ile işaretlidir.
2. ANLAM katmanı (dodi/anlam.py): mesaj, dodi/niyet_ornekleri.py'deki örnek cümlelerle anlamca karşılaştırılır,
   kararsız kalınırsa yerel model seçer. Bir EYLEM niyeti çıkarsa o yol çağrılır; yol yalnızca VERİYİ hazırlar
   (hangi dosya, hangi not metni). Veri çıkmazsa ya da uymazsa karar kurallara kalır.
3. KURALLAR: bilgi sorularında ("soru" niyeti), anlam katmanı çalışmıyorsa (Ollama kapalı) ve 2'de veri çıkmazsa.
   Eşleştiriciler bu dosyadaki TANIM SIRASIYLA denenir, ilk eşleşen kazanır; i.niyet None iken her eşleştirici
   kendi regex kuralına bakar. Belge araması bilgi sorularında burada karar verir.

Her yol @yol ile kaydedilen bir eşleştirici ve @isleyici ile kaydedilen işleyicilerden oluşur. Eşleştiriciler
örnek cümleler taşır ({"cümle": "beklenen yol"}); tests/test_yonlendirme.py bunları kurallarla dener. Anlam
katmanının ölçümü: `python -m degerlendirme.niyet`. Yolların tablosu: `python -m dodi.niyetler`.

Kural: belge içeriği yalnızca yerel yollarda işlenir; Groq'a (ajan yolu) kullanıcının kendi cümlesi ve
hafızadan o soruyla ilgili birkaç kayıt gider (dodi/hafiza.py; kullanıcının seçimi).
"""
import datetime
import logging
import os
import re
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, Callable, Iterator

from dodi import (rag, siralayici, hatirlatma, mail_ekleri, brifing, dosya_bulucu, belgeden_takvime, karsilastir, son_dosyalar,
                  hafiza, sohbetler, calisma, genel_bakis, oneri, anlam, gorevler)
from dodi.dil import m
from dodi.oturum import Oturum

log = logging.getLogger(__name__)


# ================================================================ kayıt
@dataclass
class Istek:
    metin: str
    oturum: Oturum
    ajan: Callable[[str], str] = lambda q: "(Groq kapalı)"   # Groq'a soru: SADECE kullanıcının cümlesi
    durum: Callable[[str], Any] | None = None               # "⏳ bölüm 2/5 okunuyor" gibi ara bilgiler
    ad: str = ""                                            # yönlendirme sonucu (işleyici kendini bilsin)
    niyet: str | None = None                                # anlam katmanının kararı; None: eski kurallar
    karar: Any = None                                       # anlam.Karar (puanlar, hata ayıklama için)

    @cached_property
    def k(self):
        """Küçük harfli metin (Türkçe İ/ı doğru)."""
        return rag._kucuk(self.metin)

    @cached_property
    def mail_takvim(self):
        return any(w in self.k for w in MAIL_TAKVIM_KELIMELERI)

    def bildir(self, metin):
        if self.durum:
            self.durum(metin)


@dataclass
class Yol:
    ad: str
    eslestir: Callable[[Istek], tuple[str, Any] | None]
    ornekler: dict = field(default_factory=dict)       # cümle → beklenen yol adı (tests/test_yonlendirme.py)
    aciklama: str = ""
    niyetler: tuple = ()                               # anlam katmanının bu yola gönderdiği niyetler
    kesin: Callable[[Istek], bool] | None = None       # True ise anlam katmanından ÖNCE kuralla denenir


YOLLAR: list[Yol] = []
ISLEYICILER: dict[str, Callable[[Istek, Any], Iterator[str]]] = {}


NIYET_YOLU: dict[str, Yol] = {}


def yol(ad, ornekler=None, niyetler=(), kesin=None):
    """Eşleştirici kaydeder. Tanım sırası kuralların öncelik sırasıdır.
    niyetler: anlam katmanının bu yola gönderdiği niyet adları (dodi/niyet_ornekleri.py).
    kesin: mesajın kesin olarak bu yola ait olduğunu söyleyen koşul (modelden önce bakılır)."""
    def kaydet(f):
        y = Yol(ad, f, dict(ornekler or {}), (f.__doc__ or "").strip().split("\n")[0], tuple(niyetler), kesin)
        YOLLAR.append(y)
        for n in niyetler:
            assert n not in NIYET_YOLU, f"'{n}' niyeti iki yola bağlı"
            NIYET_YOLU[n] = y
        return f
    return kaydet


def isleyici(*adlar):
    def kaydet(f):
        for a in adlar:
            assert a not in ISLEYICILER, f"'{a}' için iki işleyici var"
            ISLEYICILER[a] = f
        return f
    return kaydet


def yonlendir(istek: Istek):
    """(yol adı, veri). Kesin kurallar → anlam katmanı → (o çalışmazsa) eski kurallar. Hiçbiri: ("ajan", None)."""
    sonuc = kesin_yol(istek)
    if sonuc:
        return sonuc
    karar = anlam.karar(istek.metin)
    if karar is None or karar.niyet == "soru":
        # Bilgi sorusu ya da anlam katmanı yok: kurallar (belge araması, "X nerede?", mail/takvim → Groq)
        istek.karar = karar
        return kurallarla(istek)
    return niyetle(istek, karar)


def kesin_yol(istek: Istek):
    """Modelsiz, kesin kurallar: süren quiz, bekleyen onay, link, açık "not al:" / "hatırla:" önekleri."""
    for y in YOLLAR:
        if y.kesin and y.kesin(istek):
            sonuc = y.eslestir(istek)
            if sonuc:
                return sonuc
    return None


def niyetle(istek: Istek, karar):
    """Anlam katmanının seçtiği niyetin yolu veriyi hazırlar. Veri çıkmazsa ya da uymuyorsa karar kurallara kalır
    (belge araması, dosya bulucu, Groq)."""
    istek.niyet, istek.karar = karar.niyet, karar
    if karar.niyet.startswith("ajan_"):
        # mail/takvim: Groq. "dahiliye randevum ne zaman?" gibi cevabı belgede olabilecek sorulara belgeler bakar.
        return (_randevu_belgede(istek) if istek.mail_takvim else None) or ("ajan", None)
    y = NIYET_YOLU[karar.niyet]
    sonuc = y.eslestir(istek)
    if sonuc:
        return sonuc
    log.info("'%s' niyetinin verisi çıkmadı; kurallar karar veriyor", karar.niyet)
    return kurallarla(istek)


def kurallarla(istek: Istek):
    """İlk eşleşen kural: bilgi sorularında, anlam katmanı kapalıyken ve tests/test_yonlendirme.py'de."""
    istek.niyet = None
    for y in YOLLAR:
        sonuc = y.eslestir(istek)
        if sonuc:
            return sonuc
    return "ajan", None


def eslesenler(istek: Istek):
    """Mesajı KURALLARLA eşleyen bütün yollar, sırayla (hata ayıklama: hangi yol öncelik çalıyor?)."""
    istek.niyet = None
    return [(y.ad, s[0]) for y in YOLLAR if (s := y.eslestir(istek))]


def cevapla(istek: Istek, ad, veri):
    """Yolun işleyicisini çalıştırır. Hata yerel kalır: kullanıcı anlaşılır bir mesaj görür."""
    istek.ad = ad
    try:
        yield from ISLEYICILER[ad](istek, veri)
    except rag.OllamaYok as e:
        yield str(e)
    except Exception as e:
        log.exception("Yerel yol '%s' hata verdi", ad)
        yield f"❌ {e}" if ad == "web" else m("hata_belge", e=e)


# ================================================================ ortak kelimeler
BELGE_KELIMELERI = ("belge", "doküman", "döküman", "dosya", "pdf", "makale", "slayt", "sunum",
                    "rapor", "notlarım", "notlarımda", "ders not", "document", "my docs", "my files", "my notes")
# (Türkçe ünsüz yumuşaması: "etkinlik" → "etkinliğim"; alt dize eşleşmesi için ikisi de listede)
MAIL_TAKVIM_KELIMELERI = ("mail", "e-posta", "eposta", "gelen kutu", "takvim", "etkinlik", "etkinliğ", "toplantı",
                          "randevu", "ajanda", "hatırlat", "geri al", "yıldız", "okundu", "çöp kutu",
                          "calendar", "email", "e-mail", "inbox", "meeting", "event", "appointment", "remind")
OZET_KELIMELERI = ("özetle", "özet", "summarize", "summarise", "summary", "anlat", "ne diyor", "tl;dr")
_ACIK_DOSYA = re.compile(r"dosya|belge|pdf|sözleşme|rapor|sürüm|versiyon|\b(file|document|contract|report|version|"
                         r"draft)s?\b|\.(docx|xlsx|pptx|txt|md|pdf)\b")


def _son_kaynagi_hatirla(istek, yol=None):
    if yol is None and rag.son_kaynaklar:
        yol = rag.son_kaynaklar[0]["yol"]
    istek.oturum.son_dosyayi_hatirla(yol, rag.NOT_DIR)


# ================================================================ yollar (sıra = öncelik)
# ---------------------------------------------------------------- süren quiz: cevaplar her şeyden önce
@yol("quiz_cevap", kesin=lambda i: True)
def _quiz_cevap(i):
    """Dodi soru sorduysa sonraki mesaj cevaptır ("mitokondri", "geç", "bitir").
    Uzun ve soru işaretiyle biten bir mesaj başka bir istektir: quiz biter, mesaj kendi yoluna gider."""
    durum = i.oturum.bekleyen("quiz")
    if not durum:
        return None
    if i.metin.strip().endswith("?") and len(i.metin.split()) >= 4 and not calisma.komut(i.metin):
        return None
    return "quiz_cevap", durum


@isleyici("quiz_cevap")
def _quiz_cevabi(i, durum):
    komut = calisma.komut(i.metin)
    if komut == "bitir":
        yield calisma.sonuc_metni(durum)
        return
    soru = durum["sorular"][durum["sira"]]
    if komut == "gec":
        durum["puanlar"].append("yanlis")
        yield m("quiz_gecildi") + " " + m("quiz_dogru_cevap", cevap=soru["cevap"])
    else:
        sonuc, aciklama = calisma.degerlendir(soru, i.metin)
        durum["puanlar"].append(sonuc)
        yield calisma.geri_bildirim(sonuc, aciklama, soru)
    durum["sira"] += 1
    if durum["sira"] >= len(durum["sorular"]):
        yield "\n\n" + calisma.sonuc_metni(durum)
        _quiz_kaynaklari(durum)
        return
    i.oturum.beklet("quiz", durum)
    yield "\n\n" + calisma.soru_metni(durum)


def _quiz_kaynaklari(durum):
    """Quiz bitince kaynak belge "↗ Aç" düğmesiyle gösterilir."""
    if durum.get("yol"):
        rag.son_kaynaklar.append({"dosya": durum["kaynaklar"][0], "konum": "", "yol": durum["yol"]})


# ---------------------------------------------------------------- brifing
@yol("brifing", {"brifing": "brifing", "günün özeti": "brifing", "daily brief": "brifing"}, niyetler=("brifing",))
def _brifing(i):
    """Günlük brifing: takvim, önemli mailler, hava, hatırlatmalar."""
    return ("brifing", None) if i.niyet or brifing.komut_mu(i.metin) else None


@isleyici("brifing")
def _brifing_cevap(i, _):
    i.bildir(m("brifing_bakiyor"))
    yield brifing.brifing()


# ---------------------------------------------------------------- uzun süreli hafıza
_HAFIZA_LISTE = re.compile(
    r"hafızan(da|dakiler)\b.*(ne|neler|göster|listele|var)|hafızamı\s*(göster|listele)|neler\s+hatırlıyorsun"
    r"|benim\s+hakkımda\s+(ne|neler)\s+(biliyorsun|hatırlıyorsun)|\bwhat\s+do\s+you\s+remember\b"
    r"|\b(show|list)\s+(me\s+)?(your|my)\s+memor(y|ies)\b")
_HAFIZA_UNUT = re.compile(r"^\s*(bunu|onu|son\s+hatırladığını|en\s+son\s+ekledi[ğg]ini)\s+unut\b|^\s*forget\s+(that|it)\b"
                          r"|hafızandan\s+(sil|çıkar|kaldır)|^\s*unut\s*[:,\-–]|\bremove\s+from\s+(your\s+)?memory\b"
                          r"|^\s*forget\s*[:,\-–]")
_PROJE_SOZU = re.compile(r"(?P<p>[\wçğıöşüÇĞİÖŞÜ .\-]{2,40}?)\s+proje(si|sinde|siyle)\b", re.I)


@yol("hafiza", {"hatırla: kahvemi sütsüz içerim": "hafiza_ekle",
                "Dodi projesi için hatırla: arayüz CustomTkinter ile yazıldı": "hafiza_ekle",
                "hafızana ekle: doğum günüm 3 Mayıs": "hafiza_ekle",
                "remember: I prefer short answers": "hafiza_ekle",
                "hafızanda neler var?": "hafiza_liste", "neler hatırlıyorsun?": "hafiza_liste",
                "what do you remember about me?": "hafiza_liste",
                "bunu unut": "hafiza_unut", "hafızandan sil: kahve": "hafiza_unut", "forget that": "hafiza_unut"},
     niyetler=("hafiza_ekle", "hafiza_liste", "hafiza_unut"),
     kesin=lambda i: ":" in i.metin and hafiza.komut_coz(i.metin) is not None)
def _hafiza(i):
    """Uzun süreli hafıza: "hatırla: ...", "hafızanda neler var?", "bunu unut"."""
    if i.niyet == "hafiza_unut" or (not i.niyet and _HAFIZA_UNUT.search(i.k)):
        return "hafiza_unut", None
    if i.niyet == "hafiza_liste" or (not i.niyet and _HAFIZA_LISTE.search(i.k)):
        es = _PROJE_SOZU.search(i.metin)
        return "hafiza_liste", (es.group("p").strip() if es else None)
    komut = hafiza.komut_coz(i.metin)
    if not komut and i.niyet == "hafiza_ekle":          # "en sevdiğim rengin bordo olduğunu aklında tut"
        bilgi = anlam.icerik_cikar(i.metin, "hafiza_ekle")
        komut = (bilgi, None) if bilgi else None
    return ("hafiza_ekle", komut) if komut else None


def _proje_adi(proje):
    return m("hafiza_genel") if proje == hafiza.GENEL else proje


@isleyici("hafiza_ekle")
def _hafiza_ekle(i, veri):
    bilgi, proje = veri
    k = hafiza.ekle(bilgi, proje)
    yield m("hafiza_kaydettim", proje=_proje_adi(k["proje"]), metin=k["metin"])


@isleyici("hafiza_liste")
def _hafiza_liste(i, proje):
    gruplar = {p: ks for p, ks in hafiza.gruplu().items() if ks}
    if proje:
        bulunan = hafiza._var_olan(list(gruplar), proje)
        if not bulunan:
            yield m("hafiza_proje_bos", proje=proje)
            return
        gruplar = {bulunan: gruplar[bulunan]}
    if not gruplar:
        yield m("hafiza_bos")
        return
    satirlar = [m("hafiza_baslik")]
    for p, ks in gruplar.items():
        satirlar.append(f"\n📁 {_proje_adi(p)}")
        satirlar += [f"• {k['metin']}" for k in ks]
    yield "\n".join(satirlar)


@isleyici("hafiza_unut")
def _hafiza_unut(i, _):
    es = re.search(r"[:,\-–]\s*(?P<m>.+)$", i.metin)
    hedef = None
    if es and len(es.group("m").strip()) >= 2:            # "hafızandan sil: kahve" → en yakın kayıt
        adaylar = hafiza.ilgili(es.group("m"), n=1, esik=0.0)
        hedef = adaylar[0] if adaylar else None
    else:
        hedef = hafiza.son_kayit()
    if not hedef:
        yield m("hafiza_silinecek_yok")
        return
    hafiza.sil(hedef["id"])
    yield m("hafiza_unuttum", metin=hedef["metin"])


@isleyici("hafiza_onay")
def _hafiza_onay(i, veri):
    evet, oneri = veri
    if not evet:
        yield m("hafiza_vazgectim")
        return
    k = hafiza.ekle(oneri["metin"], oneri["proje"])
    yield m("hafiza_kaydettim", proje=_proje_adi(k["proje"]), metin=k["metin"])


# ---------------------------------------------------------------- geçmiş sohbetler
# Katlanmış metinde: "konuşmuştuk", "bahsetmiştik", "sana sormuştum", "geçen sohbetimizde", "did we talk about"
_SOHBET_ARA = re.compile(
    r"\b(konus(tuk|mustuk|tugumuz\w*|tuklarimiz\w*|mustum|mus\s*tuk)|bahset(tik|mistik|tigimiz\w*|mistim|tigim\w*)|"
    r"sor(mustum|mustuk|dugum\w*)|(de|soyle)mistim|sana\s+(sordum|dedim|soyledim)|"
    r"(gecmis|onceki|eski|gecen)\s+(sohbet|konusma)\w*|sohbet(imiz|lerimiz)\w*|konusma(miz|larimiz)\w*)|"
    r"\b(did\s+we\s+(talk|chat|discuss)|we\s+(talked|discussed|chatted)|i\s+(asked|told)\s+you|"
    r"(past|previous|earlier|old|last)\s+(chats?|conversations?)|our\s+(chats?|conversations?))\b")
_SOHBET_DOLGU = re.compile(r"^(konus\w*|bahset\w*|sohbet\w*|sor\w*|de(dim|mistim|digim)\w*|soyle\w*|ne|neler|"
                           r"nelerden|hakkinda|ile|seninle|sana|biz|bizim|mi|mu|miydi|muydu|neydi|sey\w*|gecmis\w*|"
                           r"onceki|eski|konu\w*|ilgili|uzerine|talk\w*|chat\w*|discuss\w*|conversations?|asked|"
                           r"told|you|we|our|about|did|what|regarding|the|any|anything|ago|earlier|previous|past|old|"
                           r"tell|remind|me|i|did|do)$")


def sohbet_ara_kelimeleri(metin):
    """Konuyu anlatan kelimeler: zaman, soru ve "konuşmak" kelimeleri çıkarılır ("geçen hafta dişçi hakkında ne
    konuşmuştuk?" → ["disci"])."""
    return [w for w in dosya_bulucu._icerik_kelimeleri(metin) if len(w) >= 3 and not _SOHBET_DOLGU.match(w)
            and not son_dosyalar._SON_DOLGU.match(w)]


@yol("sohbet_ara", {"geçen hafta dişçi hakkında ne konuşmuştuk?": "sohbet_ara",
                    "kira konusunu daha önce konuşmuştuk": "sohbet_ara",
                    "sana dün tez hakkında ne sormuştum?": "sohbet_ara",
                    "geçmiş sohbetlerimizde staj geçiyor mu?": "sohbet_ara",
                    "what did we talk about yesterday?": "sohbet_ara",
                    "did we discuss the lease?": "sohbet_ara"}, niyetler=("sohbet_ara",))
def _sohbet_ara(i):
    """Geçmiş sohbetlerde arama: "geçen hafta X hakkında ne konuşmuştuk?" (yerel, Groq'a gitmez)."""
    if i.niyet or _SOHBET_ARA.search(dosya_bulucu.katla(i.metin)):
        return "sohbet_ara", None
    return None


@isleyici("sohbet_ara")
def _sohbet_ara_cevap(i, _):
    if not sohbetler.acik_mi():
        yield m("sohbet_ara_kapali")
        return
    zaman = son_dosyalar.aralik(i.metin)
    bas, son, etiket = zaman if zaman else (None, None, "")
    sonuc = sohbetler.ara(sohbet_ara_kelimeleri(i.metin), bas, son, haric=sohbetler.aktif)
    aralik = f" ({etiket})" if etiket else ""
    if not sonuc:
        yield m("sohbet_ara_yok", aralik=aralik)
        return
    def kisa(t, n=140):
        t = re.sub(r"\s+", " ", t).strip()
        return t if len(t) <= n else t[:n - 1].rstrip() + "…"
    satirlar = [m("sohbet_ara_baslik", aralik=aralik)]
    for s in sonuc:
        baslik = "" if s["soru"].startswith(s["baslik"].rstrip("…")) else f" · {s['baslik']}"
        satirlar.append(f"\n• {son_dosyalar.zaman_yazisi(s['zaman'])}{baslik}\n"
                        f"   {m('sohbet_ara_sen')}: “{kisa(s['soru'])}”" +
                        (f"\n   dodi: “{kisa(s['cevap'])}”" if s["cevap"] else ""))
        rag.son_kaynaklar.append({"dosya": s["baslik"], "konum": "", "yol": None, "sohbet": s["id"]})
    yield "\n".join(satirlar) + "\n" + m("sohbet_ara_ipucu")


# ---------------------------------------------------------------- hatırlatmalar
@yol("hatirlatma", {"yarın 10'da dişçiyi hatırlat": "hatirlatma_ekle", "hatırlatmalarımı göster": "hatirlatma_liste",
                    "dişçi hatırlatmasını iptal et": "hatirlatma_iptal",
                    "remind me tomorrow at 10 to call mom": "hatirlatma_ekle", "show my reminders": "hatirlatma_liste",
                    "cancel the dentist reminder": "hatirlatma_iptal"},
     niyetler=("hatirlatma_ekle", "hatirlatma_liste", "hatirlatma_iptal"))
def _hatirlatma(i):
    """Yerel hatırlatmalar: ekle, listele, iptal et."""
    if i.niyet:
        return i.niyet, None
    hk = hatirlatma.komut_mu(i.metin)
    return ("hatirlatma_" + hk, None) if hk else None


@isleyici("hatirlatma_ekle", "hatirlatma_liste", "hatirlatma_iptal")
def _hatirlatma_cevap(i, _):
    yield _hatirlatma_metni(i.ad, i.metin)


def _hatirlatma_metni(yol, user_input):
    H = hatirlatma
    if yol == "hatirlatma_ekle":
        sonuc = H.zamani_coz(user_input)
        if not sonuc:
            return m("hat_ne_zaman")
        zaman, metin = sonuc
        if zaman <= datetime.datetime.now():
            return m("hat_gecmis", zaman=f"{zaman:%d.%m.%Y %H:%M}")
        kayit = H.ekle(metin, zaman)
        return m("hat_tamam", zaman=H.zaman_yazisi(kayit["zaman"]), metin=kayit["metin"])
    bekleyen = H.listele()
    if yol == "hatirlatma_liste":
        if not bekleyen:
            return m("hat_yok")
        return m("hat_liste") + "\n" + "\n".join(f"• {H.zaman_yazisi(h['zaman'])}: {h['metin']}" for h in bekleyen)
    # iptal: sözü geçen kelimelerle eşleşeni bul
    if not bekleyen:
        return m("hat_iptal_yok")
    k = rag._kucuk(user_input)
    if re.search(r"\b(hepsi|hepsini|tüm|bütün|all)\b", k):
        for h in bekleyen:
            H.sil(h["id"])
        return m("hat_hepsi_iptal", n=len(bekleyen))
    kelimeler = {w for w in re.findall(r"\w+", k) if len(w) > 2 and not re.match(
        r"hatırla|iptal|sil|kaldır|edin|lütfen|şunu|bunu|olan|benim|cancel|delete|remove|reminder|the|my|for|please|about", w)}

    def eslesir(h):                                    # "çay" ~ "çayı", "dişçi" ~ "dişçiyi"
        sozler = re.findall(r"\w+", rag._kucuk(h["metin"]))
        return any(min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)) for a in kelimeler for b in sozler)
    eslesen = [h for h in bekleyen if eslesir(h)]
    if len(eslesen) == 1 or (not eslesen and len(bekleyen) == 1 and not kelimeler):
        h = (eslesen or bekleyen)[0]
        H.sil(h["id"])
        return m("hat_iptal", zaman=H.zaman_yazisi(h["zaman"]), metin=h["metin"])
    aday = eslesen or bekleyen
    return (m("hat_hangisi") + "\n"
            + "\n".join(f"• {H.zaman_yazisi(h['zaman'])}: {h['metin']}" for h in aday))


# ---------------------------------------------------------------- bekleyen sorulara cevaplar
@yol("onay_cevabi", kesin=lambda i: True)
def _onay_cevabi(i):
    """Dodi'nin az önce sorduğu soruya cevap: "hepsini ekle", "1 ile 3", "bunları geri al"."""
    oneri = i.oturum.bekleyen("hafiza")
    if oneri:
        if belgeden_takvime._EVET.search(i.k) and not belgeden_takvime._HAYIR.search(i.k):
            return "hafiza_onay", (True, oneri)
        if belgeden_takvime._HAYIR.search(i.k):
            return "hafiza_onay", (False, oneri)
    b = i.oturum.bekleyen("takvim")
    if b:
        s = belgeden_takvime.secim(i.metin, len(b["etkinlikler"]))
        if s is not None:
            return "takvim_onay", (s, b)
    adaylar = i.oturum.bekleyen("karsilastirma")
    if adaylar:
        s = karsilastir.secim(i.metin, len(adaylar))
        if s:
            return "karsilastir", (adaylar[s[0] - 1], adaylar[s[1] - 1])
    if i.oturum.son_toplu_ekleme and belgeden_takvime.geri_al_mi(i.metin):
        return "takvim_geri_al", None
    return None


@isleyici("takvim_onay")
def _takvim_onayi(i, veri):
    secilen, b = veri
    if not secilen:
        yield m("takvim_eklemedim")
        return
    sonuc = belgeden_takvime.ekle(b["etkinlikler"], secilen, b["dosya"])
    i.oturum.son_toplu_ekleme = [k for _, k in sonuc["eklenen"]]
    yield belgeden_takvime.ekleme_metni(sonuc)


@isleyici("takvim_geri_al")
def _toplu_geri_al(i, _):
    from dodi.araclar.takvim import etkinlikleri_sil
    kimlikler, i.oturum.son_toplu_ekleme = i.oturum.son_toplu_ekleme, []
    yield m("takvim_geri_aldim", n=etkinlikleri_sil(kimlikler))


# ---------------------------------------------------------------- ders çalışma: notlardan soru
@yol("quiz", {"ML hafta 6'dan bana 5 soru sor": "quiz", "istatistik notlarımdan beni test et": "quiz",
              "quiz me on dreamer_v3": "quiz", "ask me 3 questions about the lease": "quiz"}, niyetler=("quiz",))
def _quiz(i):
    """"ML hafta 6'dan bana 5 soru sor": sorular ve değerlendirme yerel modelle, kaynakta doğrulanarak."""
    if i.niyet or calisma.komut_mu(i.metin):
        return "quiz", None
    return None


@isleyici("quiz")
def _quiz_basla(i, _):
    kaynak = calisma.kaynak_bul(i.metin, i.oturum.son_dosya)
    if not kaynak:
        yield m("quiz_hangi")
        return
    n = calisma.soru_sayisi(i.metin)
    metin, adlar, yol_ = calisma.kaynak_metni(kaynak)
    i.bildir(m("quiz_okunuyor", ad=", ".join(adlar)))
    sorular = calisma.uret(metin, n)
    if not sorular:
        yield m("quiz_bulamadim")
        return
    if kaynak[0] == "dosya":
        _son_kaynagi_hatirla(i, yol_)
    durum = {"sorular": sorular, "sira": 0, "puanlar": [], "kaynaklar": adlar,
             "yol": yol_ if kaynak[0] == "dosya" else None}
    i.oturum.beklet("quiz", durum)
    yield calisma.baslangic_metni(durum)


# ---------------------------------------------------------------- uzun görevler (alt ajanlar)
@yol("gorev", {"arka planda bütün belgelerimdeki son tarihleri çıkar": "gorev_baslat",
               "görev: iki kira sözleşmesini maddeler halinde incele": "gorev_baslat",
               "write a detailed report on my leases in the background": "gorev_baslat",
               "görevlerim ne durumda?": "gorev_durum", "show my tasks": "gorev_durum"},
     niyetler=("gorev_baslat", "gorev_durum"), kesin=lambda i: bool(gorevler.onek(i.metin)))
def _gorev(i):
    """"arka planda ... araştır": iş alt ajanlara bölünür, Görevler sekmesinde izlenir (yerel model)."""
    acik = gorevler.onek(i.metin)
    if acik:
        return "gorev_baslat", acik
    if i.niyet == "gorev_durum" or (not i.niyet and gorevler.durum_mu(i.metin)):
        return "gorev_durum", None
    if i.niyet == "gorev_baslat" or (not i.niyet and gorevler.komut_mu(i.metin) and not i.mail_takvim):
        return "gorev_baslat", i.metin
    return None


@isleyici("gorev_baslat")
def _gorev_baslat(i, istek):
    if not rag.indeks_durumu():
        yield m("gorev_belge_yok")
        return
    rag._ollama_kontrol()
    gorevler.baslat(istek, sohbet=sohbetler.aktif)
    yield m("gorev_basladi")


@isleyici("gorev_durum")
def _gorev_durum(i, _):
    yield "\n".join(gorevler.durum_metni(g) for g in gorevler.listele()[:8]) or m("gorev_yok")


# ---------------------------------------------------------------- belgelere genel bakış
@yol("genel_bakis", {"belgelerimi özetle": "genel_bakis", "hangi belgelerim var?": "genel_bakis",
                     "belgelerimde neler var?": "genel_bakis", "what documents do I have?": "genel_bakis",
                     "summarize my documents": "genel_bakis"}, niyetler=("genel_bakis",))
def _genel_bakis(i):
    """"belgelerimi özetle": her belgeye kısa bir kart (yerel model, önbellekli), türe göre gruplu, dikkat isteyenler."""
    if (i.niyet or genel_bakis.komut_mu(i.metin)) and not rag.dosya_bul(i.metin):
        return "genel_bakis", None
    return None


@isleyici("genel_bakis")
def _genel_bakis_cevap(i, _):
    yollar = genel_bakis.belgeler()
    notlar = genel_bakis.not_sayisi()
    if not yollar:
        yield genel_bakis.metin({}, [], notlar)
        return
    rag._ollama_kontrol()
    kartlar = genel_bakis.kartlari_hazirla(yollar, i.bildir, en_fazla=genel_bakis.ANLIK_EN_FAZLA)
    kalan = [y for y in yollar if y not in kartlar]
    if kalan:
        genel_bakis.arkada_hazirla(kalan)
    i.oturum.beklet("genel_bakis", kartlar)
    yield genel_bakis.metin(kartlar, yollar, notlar, len(kalan))


# ---------------------------------------------------------------- belgeye dayalı öneri
@yol("oneri", {"sinav_programi dosyasına göre nasıl çalışmalıyım, ne önerirsin?": "oneri",
               "what should I do based on the sinav_programi file?": "oneri"}, niyetler=("oneri",))
def _oneri(i):
    """"kira sözleşmeme göre ne yapmalıyım?": belgede yazanlar [kaynaklı] + öneriler (yerel model).
    Belgelerle ilgisi yoksa ("film önerir misin?") None: genel öneri Groq'a gider."""
    if not i.niyet and (not oneri.komut_mu(i.metin) or i.mail_takvim):
        return None
    if oneri.gecmis_oneri_sorusu_mu(i.metin):        # "doktorun önerdiği ilaç neydi?": bilgi sorusu
        return None
    kartlar = i.oturum.bekleyen("genel_bakis")
    if kartlar and oneri.bunlar_mi(i.metin):
        return "oneri", ("kart", kartlar)
    yol_ = belgeden_takvime.hedef_dosya(i.metin, i.oturum.son_dosya) or oneri.adi_gecen_dosya(i.metin)
    if yol_:
        return "oneri", ("dosya", yol_)
    if (i.oturum.son_dosya and i.oturum.son_yol in ("belge", "ozet", "oneri", "quiz", "belgeden_takvime")
            and (oneri.bunlar_mi(i.metin) or len(i.metin.split()) <= 6)):
        return "oneri", ("dosya", i.oturum.son_dosya)    # "peki ne yapmalıyım?": az önce konuşulan belge
    try:
        adaylar = rag.ara(i.metin, k=siralayici.ADAY)
    except Exception:
        log.exception("Öneri için yerel arama başarısız")
        return None
    if adaylar and belgeyle_ilgili_mi(adaylar[:6], i.metin):
        return "oneri", ("parca", [s for s in rag.yeniden_sirala(i.metin, adaylar) if rag.alakali_mi(s)])
    return None                                           # belgelerle ilgisiz: genel öneri Groq'a


@isleyici("oneri")
def _oneri_cevap(i, veri):
    tur, kaynak = veri
    i.bildir(m("oneri_dusunuyor"))
    if tur == "dosya":
        parcalar = oneri.baglam_dosyadan(kaynak)
    elif tur == "kart":
        parcalar = oneri.baglam_kartlardan(kaynak)
    else:
        parcalar = kaynak
    cevap = ""
    for parca in oneri.cevapla_akis(i.metin, parcalar, rag.gecmis_getir()):
        cevap += parca
        yield parca
    rag.gecmis_ekle(i.metin, cevap)
    _son_kaynagi_hatirla(i, kaynak if tur == "dosya" else None)


# ---------------------------------------------------------------- belgeden takvime
@yol("belgeden_takvime", {"sınav programı dosyasındaki tarihleri takvimime ekle": "belgeden_takvime",
                          "add the dates in the sinav programi file to my calendar": "belgeden_takvime"},
     niyetler=("belgeden_takvime",))
def _belgeden_takvime(i):
    """"bu sınav programını takvimime ekle": belge yerelde okunur, tarihler doğrulanır."""
    if i.niyet or belgeden_takvime.komut_mu(i.metin):
        hedef = belgeden_takvime.hedef_dosya(i.metin, i.oturum.son_dosya)
        if hedef:
            return "belgeden_takvime", hedef
    return None


@isleyici("belgeden_takvime")
def _belgeden_takvime_cevap(i, yol):
    ad = os.path.basename(yol)
    i.bildir(m("belge_okunuyor_tarih", ad=ad))
    sonuc = belgeden_takvime.cikar(yol)
    if sonuc["etkinlikler"]:
        i.oturum.beklet("takvim", {"etkinlikler": sonuc["etkinlikler"], "dosya": ad})
    _son_kaynagi_hatirla(i, yol)
    yield belgeden_takvime.liste_metni(sonuc, ad)


# ---------------------------------------------------------------- mail eki → belge
@yol("mail_ekle", {"Ahmet'ten gelen maildeki eki belgelerime ekle": "mail_ekle",
                   "add the attachment from Ahmet's email to my documents": "mail_ekle"}, niyetler=("mail_ekle",))
def _mail_ekle(i):
    """Bir maili ve eklerini yerel belgelere ekler."""
    if i.niyet or mail_ekleri.komut_mu(i.metin):
        return "mail_ekle", mail_ekleri.sorgu_olustur(i.metin)
    return None


@isleyici("mail_ekle")
def _mail_ekle_cevap(i, sorgu):
    i.bildir(m("mail_aranıyor"))
    bulunan = mail_ekleri.mail_bul(sorgu)
    if not bulunan:
        yield m("mail_yok", sorgu=sorgu)
        return
    i.bildir(m("mail_indiriliyor"))
    s = mail_ekleri.maili_belgelere_ekle(bulunan[0])
    ekler = [d for d in s["dosyalar"] if d != "mail.md"]
    cevap = m("mail_eklendi", konu=s["konu"], kimden=s["kimden"])
    cevap += m("mail_ekler", ekler=", ".join(ekler)) if ekler else m("mail_eksiz")
    if s["atlanan"]:
        cevap += m("mail_eklenemeyen", liste=", ".join(s["atlanan"]))
    yield cevap + m("mail_sor")


# ---------------------------------------------------------------- notlar
# "not al: yarın 10'da dişçi", "şunu not et: ...", "anneme çiçek al diye not al"
_NOT_BAS = re.compile(r"^\s*(lütfen\s+)?((şunu|bunu)\s+)?(not\s*(al|et|ekle)|aklında\s+tut|unutma)\b\s*[:,\-–]?\s*(?P<m>.+)$",
                      re.I | re.S)
_NOT_SON = re.compile(r"^(?P<m>.+?)[\s,.]*(diye\s+)?(not\s*(al|et)|aklında\s+tut)\s*[.!]?\s*$", re.I | re.S)
# İngilizce: "take a note: ...", "note: ...", "remember that ...", "... – note that down"
_NOT_BAS_EN = re.compile(r"^\s*(please\s+)?(take\s+a\s+note|make\s+a\s+note|note\s+down|jot\s+down|write\s+down|"
                         r"note|remember\s+that)\b(\s+(that|of))?\s*[:,\-–]?\s*(?P<m>.+)$", re.I | re.S)
_NOT_SON_EN = re.compile(r"^(?P<m>.+?)[\s,.\-–]*(please\s+)?(take\s+a\s+note(\s+of\s+(that|it))?|note\s+(that|it)(\s+down)?|"
                         r"write\s+(that|it)\s+down)\s*[.!]?\s*$", re.I | re.S)
_NOT_LISTE = re.compile(r"notlar[ıi]m[ıi]?\s*(göster|listele|oku|neler|nedir)|ne(ler)?\s+not\s+(aldım|ettim)"
                        r"|tüm\s+notlar|\b(show|list|read)\s+(me\s+)?(all\s+)?(of\s+)?my\s+notes\b"
                        r"|\bwhat\s+notes\s+(do\s+i\s+have|did\s+i\s+take)|^\s*my\s+notes\s*\??\s*$")
# Açık önek: "not al: …", "take a note: …" (iki nokta şart): modelden önce, kesin olarak not
# ya da İngilizce açık kalıp ("make a note that …", "jot down …")
_NOT_ONEK = re.compile(r"^\s*(lütfen\s+|please\s+)?((not\s*(al|et|ekle)|take\s+a\s+note|note)\s*:|"
                       r"(take|make)\s+a\s+note\b|jot\s+down\b|note\s+down\b)", re.I)
_NOT_SIL = re.compile(r"son\s+not(u|umu|unu)?\s+sil|\b(delete|remove)\s+(my\s+|the\s+)?last\s+note\b")


def not_metni(user_input):
    for desen in (_NOT_BAS, _NOT_SON, _NOT_BAS_EN, _NOT_SON_EN):
        es = desen.match(user_input.strip())
        metin = es.group("m").strip() if es else ""
        if len(metin) >= 2 and rag._kucuk(metin).strip(" .,:") not in (
                "bunu", "şunu", "bunları", "şunları", "lütfen", "this", "that", "it", "please", "down"):
            return metin
    return None


@yol("notlar", {"not al: dolap şifresi 4821": "not_ekle", "anneme çiçek almayı not al": "not_ekle",
                "notlarımı göster": "not_liste", "son notumu sil": "not_sil",
                "take a note: locker code 4821": "not_ekle", "remember that the wifi password is 1234": "not_ekle",
                "show my notes": "not_liste", "delete my last note": "not_sil"},
     niyetler=("not_ekle", "not_liste", "not_sil"),
     kesin=lambda i: bool(_NOT_ONEK.match(i.metin)))
def _notlar(i):
    """Yerel notlar: not al, notlarımı göster, son notu sil."""
    if i.niyet in ("not_sil", "not_liste"):
        if dosya_bulucu.niyet(i.metin):                 # "ders notlarım nerede?": not listesi değil, dosya
            return None
        return i.niyet, None
    if not i.niyet:
        if _NOT_SIL.search(i.k):
            return "not_sil", None
        if _NOT_LISTE.search(i.k):
            return "not_liste", None
    metin = not_metni(i.metin)
    if not metin and i.niyet == "not_ekle":             # "bunu bir kenara yaz, anahtar komşuda"
        metin = _iki_noktadan_sonra(i.metin) or anlam.icerik_cikar(i.metin, "not_ekle")
    if metin and (i.niyet or ("takvim" not in i.k and "calendar" not in i.k)):
        return "not_ekle", metin
    return None


def _iki_noktadan_sonra(metin):
    """"bunu bir kenara yaz: anahtar komşuda" → "anahtar komşuda"."""
    bas, ayrac, son = metin.partition(":")
    return son.strip() if ayrac and len(bas.split()) <= 6 and len(son.strip()) >= 2 else None


@isleyici("not_ekle")
def _not_ekle(i, metin):
    rag.not_ekle(metin)
    yield m("not_aldim", metin=metin)


@isleyici("not_liste")
def _not_liste(i, _):
    notlar = rag.notlari_getir()
    if not notlar:
        yield m("not_hic")
        return
    satirlar = [f"• {rag.kaynak_adi(y).removeprefix('📝 Not – ')}: {m}" for y, m in notlar[-20:]]
    ek = m("not_toplam", n=len(notlar)) if len(notlar) > 20 else ""
    yield m("notlarin") + "\n" + "\n".join(satirlar) + ek


@isleyici("not_sil")
def _not_sil(i, _):
    notlar = rag.notlari_getir()
    if not notlar:
        yield m("not_silinecek_yok")
        return
    rag.not_sil(notlar[-1][0])
    yield m("not_sildim", metin=notlar[-1][1])


# ---------------------------------------------------------------- web sayfalarını güncelle
@yol("web_guncelle", {"web sayfalarımı güncelle": "web_guncelle", "update my web pages": "web_guncelle"},
     niyetler=("web_guncelle",))
def _web_guncelle(i):
    """Eklenen web sayfalarını yeniden indirir."""
    if i.niyet or re.search(r"(web\s+)?sayfalar[ıi]m?[ıi]?\s+(güncelle|yenile)|web\s+kaynaklar[ıi]n[ıi]?\s+(güncelle|yenile)|"
                 r"\b(update|refresh)\s+(my\s+|the\s+)?(saved\s+)?(web\s*)?pages\b", i.k):
        return "web_guncelle", None
    return None


@isleyici("web_guncelle")
def _web_guncelle_cevap(i, _):
    if not rag.web_listesi():
        yield m("web_yok")
        return
    s = rag.web_guncelle(0, i.durum)
    cevap = m("web_bakti", n=s["bakilan"])
    cevap += m("web_degisen", liste=", ".join(s["degisen"])) if s["degisen"] else m("web_degismedi")
    if s["hatali"]:
        cevap += m("web_hatali", liste=", ".join(b for b, _ in s["hatali"]))
    yield cevap


# ---------------------------------------------------------------- belge karşılaştırma
@yol("karsilastir", {"kira_sozlesmesi_2025 ile kira_sozlesmesi_2026 arasında ne değişti?": "karsilastir",
                     "eski kira sözleşmemle yenisini karşılaştır": "karsilastir",
                     "raporları karşılaştır": "karsilastir_sec",
                     "compare kira_sozlesmesi_2025 with kira_sozlesmesi_2026": "karsilastir",
                     "what changed between rapor_v1 and rapor_v2?": "karsilastir"}, niyetler=("karsilastir",))
def _karsilastir(i):
    """İki belge sürümünün farkları. "X ile Y farkı ne?" ancak dosya adı/kelimesi geçerse karşılaştırmadır."""
    if i.niyet:
        c = karsilastir.dosyalari_coz(i.metin, i.oturum.son_dosya)
        if c and "dosyalar" in c:
            return "karsilastir", tuple(c["dosyalar"])
        if c:
            return "karsilastir_sec", c["adaylar"]
        return "karsilastir_yok", None
    if i.mail_takvim:
        return None
    kn = karsilastir.niyet(i.metin)
    if kn == "zayif" and not (_ACIK_DOSYA.search(i.k) or karsilastir.dosya_adi_gibi(i.metin)):
        return None                                  # "python ve java farkı": dosya sorusu değil
    if not kn:
        return None
    c = karsilastir.dosyalari_coz(i.metin, i.oturum.son_dosya, kesin=kn == "zayif")
    if c and "dosyalar" in c:
        return "karsilastir", tuple(c["dosyalar"])
    if c and (kn == "guclu" or _ACIK_DOSYA.search(i.k)):
        return "karsilastir_sec", c["adaylar"]
    if kn == "guclu" and _ACIK_DOSYA.search(i.k):
        return "karsilastir_yok", None
    return None


@isleyici("karsilastir")
def _karsilastir_cevap(i, dosyalar):
    yield from karsilastir.karsilastir_akis(*dosyalar, durum=i.durum)
    _son_kaynagi_hatirla(i, dosyalar[1])


@isleyici("karsilastir_sec")
def _karsilastir_sec(i, adaylar):
    i.oturum.beklet("karsilastirma", adaylar)
    yield karsilastir.aday_metni(adaylar)


@isleyici("karsilastir_yok")
def _karsilastir_yok(i, _):
    yield m("kars_yok")


# ---------------------------------------------------------------- son dosyalar
@yol("son_dosyalar", {"dün üzerinde çalıştığım dosya neydi?": "son_liste", "en son indirdiğim pdf'i aç": "son_ac",
                      "bu hafta düzenlediğim excel'ler": "son_liste",
                      "what was I working on yesterday?": "son_liste", "files I edited last week": "son_liste",
                      "open the last pdf I downloaded": "son_ac"}, niyetler=("son_dosyalar",))
def _son_dosyalar(i):
    """Zamana göre son çalışılan/açılan dosyalar."""
    sn = son_dosyalar.niyet(i.metin, i.mail_takvim)
    if i.niyet and not sn:
        sn = {"tur": "ac" if dosya_bulucu._AC.search(i.metin.lower()) else "liste"}
    return ("son_" + sn["tur"], son_dosyalar.listele(i.metin)) if sn else None


@isleyici("son_liste", "son_ac")
def _son_dosyalar_cevap(i, sonuc):
    yield son_dosyalar.cevap(i.metin, i.ad.removeprefix("son_"), sonuc)
    _son_kaynagi_hatirla(i, sonuc["dosyalar"][0]["yol"] if sonuc["dosyalar"] else None)


# ---------------------------------------------------------------- dosya bulucu
@yol("dosya", {"kira sözleşmem nerede?": "dosya_bul", "bütçe tablomu aç": "dosya_ac",
               "Ayşe nerede çalışıyor?": "ajan", "yarınki toplantı nerede?": "ajan",
               "where is my budget spreadsheet?": "dosya_bul", "open my budget spreadsheet": "dosya_ac",
               "where is my meeting tomorrow?": "ajan"}, niyetler=("dosya_bul", "dosya_ac"))
def _dosya(i):
    """"X nerede?", "X'i aç". Açıkça dosya istendiyse her zaman; belirsizse adı güçlü eşleşen dosya varsa."""
    if i.niyet:
        return i.niyet, dosya_bulucu.bul(i.metin, icerik=True)
    dn = None if i.mail_takvim else dosya_bulucu.niyet(i.metin)
    if not dn:
        return None
    bulunan = dosya_bulucu.bul(i.metin, icerik=dn["acik"])
    if dn["acik"] or (bulunan and bulunan[0]["neden"] == "ad" and bulunan[0]["skor"] >= 0.85):
        return "dosya_" + dn["tur"], bulunan
    return None


@isleyici("dosya_bul", "dosya_ac")
def _dosya_cevap(i, bulunan):
    yield dosya_bulucu.cevap(i.metin, i.ad.removeprefix("dosya_"), bulunan)
    _son_kaynagi_hatirla(i, bulunan[0]["yol"] if bulunan else None)


# ---------------------------------------------------------------- web sayfası ekle / özetle
_URL = re.compile(r"https?://\S+")


@yol("web", {"https://ornek.com/sayfa bunu ekle": "web", "summarize https://example.com/a": "web"},
     kesin=lambda i: bool(_URL.search(i.metin)))
def _web(i):
    """Yapıştırılan link indirilir, belge gibi aranır; "özetle" denirse özetlenir."""
    url = _URL.search(i.metin)
    if url and not i.mail_takvim:
        return "web", (url.group(0), any(w in i.k for w in OZET_KELIMELERI))
    return None


@isleyici("web")
def _web_cevap(i, veri):
    url, ozet_mi = veri
    sonuc = rag.web_ekle(url, i.durum)
    if ozet_mi:
        i.oturum.son_yol = "ozet"
        cevap = ""
        for parca in rag.dosyayi_ozetle_akis(sonuc["dosya"], i.metin, i.durum):
            cevap += parca
            yield parca
        rag.gecmis_ekle(i.metin, cevap)
    else:
        yield m("web_eklendi", baslik=sonuc["baslik"], parca=sonuc["parca"])


# ---------------------------------------------------------------- belgeler (yerel RAG)
_ACIK_MAIL_TAKVIM = re.compile(r"mail|e-?posta|gelen kutu|takvim|ajanda|hatırlat|okundu|yıldız|çöp kutu|calendar|"
                               r"inbox|remind|schedule")
_KOMUT = re.compile(r"\b(iptal|ekle|sil|oluştur|kur|ayarla|değiştir|ertele|taşı|gönder|yanıtla|cancel|add|delete|"
                    r"create|move|reschedule|send|reply)\w*")


def belgeyle_ilgili_mi(sonuclar, soru=""):
    """Arama sonuçları soruyu "belge sorusu" saydırıyor mu? (degerlendirme/ ile ayarlandı)
    - anlamca yakın bir parça var (skor ≥ eşik), ya da
    - soru kelimelerinin çoğu bir parçada geçiyor ve anlam da makul düzeyde yakın.
    - ya da soruda geçen ayırt edici bir kelime (≥5 harf, ör. "Eskişehir") parçanın dosya adında geçiyor ve anlam
      makul düzeyde yakın.
    Yanlışlıkla belgeye gelen genel sorular Groq'a geri düşer, o yüzden sınır biraz cömert."""
    e = rag.BENZERLIK_ESIGI
    kelimeler = [w for w in dosya_bulucu._icerik_kelimeleri(soru) if len(w) >= 5]

    def adinda(s):
        ad = dosya_bulucu.katla(s.get("dosya") or "")
        return any(w[:6] in ad for w in kelimeler)
    return any(s["skor"] >= e or (s["kapsama"] >= 0.9 and s["skor"] >= e * 0.8)
               or (s["kapsama"] >= 0.5 and s["skor"] >= e * 0.9) or (s["skor"] >= e * 0.9 and adinda(s))
               for s in sonuclar)


@yol("belgeler", {"belgelerimde depozito ne kadar yazıyor?": "belge", "Bu hafta kaç etkinliğim var?": "ajan", "yarınki toplantımı iptal et": "ajan",
                  "okunmamış maillerim var mı": "ajan", "python ve java farkı": "ajan",
                  "makine öğrenmesi ile derin öğrenme arasındaki fark ne": "ajan",
                  "son değişiklikler neler": "ajan", "what's the deposit in my documents?": "belge",
                  "how many events do I have this week?": "ajan", "what's the difference between python and java": "ajan",
                  "what is LightGBM": "ajan"}, niyetler=("soru", "ozet"))
def _belgeler(i):
    """Belge sorusu ya da özet (yerel model). Mail/takvim sorusu ve belgelerde karşılığı olmayan soru Groq'a."""
    try:
        # Devam sorusu mu? Önceki tur belge sohbetiyse soruyu tek başına anlaşılır hale getir.
        # Yeniden yazılmış soru SADECE yerel aramada kullanılır; Groq'a hep kullanıcının kendi cümlesi gider.
        arama = i.metin
        if i.oturum.son_yol in ("belge", "ozet") and not i.mail_takvim and rag.gecmis_getir():
            arama = rag.bagimsiz_soru(i.metin)
        ka = rag._kucuk(arama)
        dosya = rag.dosya_bul(i.metin) or rag.dosya_bul(arama)   # dosya adı çeviride bozulabilir
        if dosya and (i.niyet == "ozet" or any(w in ka or w in i.k for w in OZET_KELIMELERI)):
            return "ozet", dosya
        if dosya or any(w in ka for w in BELGE_KELIMELERI):
            return "belge", (None, arama)
        if i.mail_takvim:
            return _randevu_belgede(i) or ("ajan", None)
        # Yerel arama, internete gitmez. Yeniden yazılmış soru tutmazsa kullanıcının kendi cümlesi de denenir.
        for sorgu in dict.fromkeys([arama, i.metin]):
            adaylar = rag.ara(sorgu, k=siralayici.ADAY)
            # Anlamca çok yakın bir parça var, ya da soru kelimelerinin neredeyse hepsi bir belgede geçiyor
            # (eşikler aramanın ilk 6 parçasına göre ayarlı; yeniden sıralama yalnızca belgeye giden soruda çalışır)
            if adaylar and belgeyle_ilgili_mi(adaylar[:6], sorgu):
                return "belge", (rag.yeniden_sirala(sorgu, adaylar), sorgu)     # sonuç dolu = arama puanıyla tahmin edildi
    except Exception:
        log.exception("Yerel arama başarısız; istek ajana gidiyor")   # ör. Ollama kapalı
    return None


def _randevu_belgede(i):
    """"dahiliye randevum ne zaman?": yalnızca "randevu" geçiyor, mail ya da takvim açıkça istenmemiş ve sorunun
    bütün kelimeleri bir belgede geçiyorsa cevap belgede. Komutlar ("iptal et") hep Groq'a."""
    yumusak = all(w in ("randevu", "appointment") for w in MAIL_TAKVIM_KELIMELERI if w in i.k)
    if yumusak and not _ACIK_MAIL_TAKVIM.search(i.k) and not _KOMUT.search(i.k):
        try:
            adaylar = rag.ara(i.metin, k=siralayici.ADAY)
        except Exception:
            log.exception("Yerel arama başarısız; istek ajana gidiyor")
            return None
        if any(s["kapsama"] >= 0.9 and s["skor"] >= rag.BENZERLIK_ESIGI for s in adaylar[:6]):
            return "belge", (rag.yeniden_sirala(i.metin, adaylar), i.metin)
    return None


@isleyici("ozet")
def _ozet(i, dosya):
    i.bildir(m("ozetleniyor"))
    cevap = ""
    for parca in rag.dosyayi_ozetle_akis(dosya, i.metin, i.durum):
        cevap += parca
        yield parca
    rag.gecmis_ekle(i.metin, cevap)
    _son_kaynagi_hatirla(i, dosya)


@isleyici("belge")
def _belge(i, veri):
    sonuclar, arama = veri
    i.bildir(m("belgelere_bakiyor"))
    # Belgeye sadece arama puanıyla geldiysek ve cevap belgelerde yoksa soru Groq'a düşer
    # ("D vitamini eksikliği neden olur?" gibi genel sorular). Groq'a yine sadece kullanıcının cümlesi gider.
    tahmini = sonuclar is not None
    if sonuclar is None:
        sonuclar = rag.ara_sirali(arama)
    cevap, tampon, akiyor = "", "", not tahmini
    for parca in rag.belgelerden_cevapla_akis(i.metin, sonuclar, rag.gecmis_getir()):
        cevap += parca
        if akiyor:
            yield parca
            continue
        tampon += parca                       # ret cümlesi kısa: ilk ~60 karakterde belli olur
        if len(tampon) >= 60 and not rag.ret_baslangici_mi(tampon):
            akiyor = True
            yield tampon
    if not akiyor:
        if rag.ret_mi(cevap):
            log.info("Belgelerde cevap yok; soru Groq'a gidiyor")
            i.oturum.son_yol = "ajan"
            yield m("belgede_yok_groq") + i.ajan(i.metin)
            return
        yield tampon
    rag.gecmis_ekle(i.metin, cevap)
    _son_kaynagi_hatirla(i)


# ---------------------------------------------------------------- Groq ajanı (mail, takvim, genel)
@isleyici("ajan")
def _ajan(i, _):
    yield i.ajan(i.metin)


# ================================================================ tablo
def tablo():
    """Yolların öncelik sırasıyla tablosu (README / hata ayıklama için)."""
    satirlar = []
    for n, y in enumerate(YOLLAR, 1):
        ornek = next(iter(y.ornekler), "")
        satirlar.append(f"{n:>2}. {y.ad:<17} {y.aciklama}" + (f"\n    ör. \"{ornek}\"" if ornek else ""))
    satirlar.append(f"{len(YOLLAR) + 1:>2}. {'ajan':<17} Hiçbiri eşleşmezse: Groq ajanı (mail, takvim, genel sorular).")
    return "\n".join(satirlar)


if __name__ == "__main__":
    print(tablo())
