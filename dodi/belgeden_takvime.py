"""
Belgeden takvime: "bu sınav programını takvimime ekle", "staj_yonetmeligi'ndeki tarihleri takvime aktar".

1. Belge YEREL modelle okunur, tarihli etkinlikler çıkarılır (belge içeriği Groq'a gitmez).
2. Modelin verdiği her tarih belgede gerçekten geçiyor mu diye kontrol edilir; geçmeyen (uydurulmuş olabilecek)
   ve bugünden önceki tarihler atlanır.
3. Kullanıcıya numaralı liste gösterilir; "hepsini ekle", "1 ve 3'ü ekle", "2 hariç hepsi" ya da "vazgeç".
4. Onaylananlar Google Takvim'e doğrudan eklenir; aynı gün aynı adla zaten varsa tekrar eklenmez.
   "bunları geri al" az önce eklenenlerin hepsini siler.
"""
import json
import os
import re
from datetime import date, datetime, time, timedelta

from dodi import rag, dil, gizli
from dodi.dil import m

AYLAR = ["ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik"]
AYLAR_EN = ["jan(?:uary)?", "feb(?:ruary)?", "mar(?:ch)?", "apr(?:il)?", "may", "june?", "july?", "aug(?:ust)?",
            "sept?(?:ember)?", "oct(?:ober)?", "nov(?:ember)?", "dec(?:ember)?"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
EN_FAZLA_ETKINLIK = 40
BOLUM = 12000                       # uzun belgeler bu boyda bölümlerle okunur
_HARF = str.maketrans("çğıöşüâîûÇĞİÖŞÜ", "cgiosuaiuCGIOSU")

SEMA = {
    "type": "object",
    "properties": {"etkinlikler": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "baslik": {"type": "string"},
            "tarih": {"type": "string", "description": "YYYY-MM-DD"},
            "bitis_tarihi": {"type": ["string", "null"], "description": "birden çok gün süren etkinlikte son gün"},
            "baslangic": {"type": ["string", "null"], "description": "HH:MM ya da null"},
            "bitis": {"type": ["string", "null"], "description": "HH:MM ya da null"},
            "yer": {"type": ["string", "null"]},
        },
        "required": ["baslik", "tarih", "baslangic", "bitis", "yer", "bitis_tarihi"]}}},
    "required": ["etkinlikler"],
}

TALIMAT = """Sen bir belgeden takvim etkinliği çıkaran asistansın. Sadece belgede AÇIKÇA tarihi yazan
etkinlikleri (sınav, teslim, toplantı, son başvuru, randevu, ödeme günü, tatil...) çıkar.
- Bugün: {bugun} ({gun}). Yılı yazmayan tarihler için bugünden SONRAKİ ilk uygun tarihi kullan.
- Tarih YYYY-MM-DD, saat HH:MM (24 saat). Saat yazmıyorsa baslangic ve bitis null.
- Birden çok gün süren bir dönemse (ör. "12-23 Ocak final haftası") tarih ilk gün, bitis_tarihi son gün.
- baslik kısa ve açıklayıcı olsun (ör. "Makine Öğrenmesi vizesi"); yer (derslik, adres) varsa yaz.
- Tarihsiz kuralları, süreleri ("40 iş günü") ve geçmişte kalmış olayları ALMA. Uydurma.
Hiç etkinlik yoksa boş liste döndür."""


def katla(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower().translate(_HARF)


# ---------------------------------------------------------------- komut
_TAKVIME = re.compile(r"takvim\w*\s+(ekle|aktar|işle|isle|kaydet|gir|koy|yaz)|"
                      r"(ekle|aktar|işle|kaydet)\w*\s+(.{0,40}\s)?takvim|\b(add|put|import)\b.*\b(to|in|into)\s+(my\s+)?calendar")
_ISARET = re.compile(r"\b(bu|şu|su)\s+(belge|dosya|pdf|program|çizelge|cizelge|liste|tablo|takvim|yönetmeli|"
                     r"yonetmeli|duyuru|mail|sayfa)|\b(belgedeki|dosyadaki|pdf'?teki|programdaki|listedeki|"
                     r"tablodaki|bunlar[ıi]|bunu|bundaki)\b|\b(this|that)\s+(document|file|pdf|schedule|list|"
                     r"table|page|email)|\b(in\s+it|from\s+it)\b")
_KOMUT_KELIMESI = re.compile(r"\b(takvim\w*|tarih\w*|etkinlik\w*|ekle\w*|aktar\w*|kaydet\w*|isle\w*|gir|koy|yaz|"
                             r"add|put|import|calendar|dates?|events?|deadlines?|exams?\b(?=.*calendar)|to|my|the|in|from|"
                             r"file|document|this|that|"
                             r"(dosya|belge|pdf|liste|tablo|cizelge)\w*|bu|su|icindeki|deki|daki|teki|taki)\b")
_BELGE_KELIMESI = re.compile(r"\b(belge|dosya|pdf|program|çizelge|liste|tablo|yönetmeli|duyuru|takvimi\b|"
                             r"document|file|schedule|syllabus|timetable)")
_GERI_AL = re.compile(r"\b(bunlar[ıi]|eklediklerini|son\s+eklenenleri|eklenenleri)\s+(geri\s+al|sil|kaldır)|"
                      r"\bundo\s+(those|that|them|it)\b|\b(remove|delete)\s+(the\s+)?(events\s+)?(you|i)\s+just\s+added")


def komut_mu(metin):
    return bool(_TAKVIME.search(metin.lower()))


def hedef_dosya(metin, son_dosya=None):
    """İstekte kastedilen belge: adı geçen dosya, "bu belge" ise son konuşulan belge. Bulunamazsa None."""
    yol = rag.dosya_bul(metin)
    if yol:
        return yol
    k = metin.lower()
    if _ISARET.search(k) and son_dosya:
        return son_dosya
    if _BELGE_KELIMESI.search(k):
        from dodi import dosya_bulucu
        # Komut kelimeleri ("tarihleri", "takvimime", "ekle", "dosyasındaki") dosya adında aranmaz
        tarif = _KOMUT_KELIMESI.sub(" ", dosya_bulucu.katla(metin))
        bulunan = dosya_bulucu.bul(tarif, icerik=False, n=2)
        if bulunan and bulunan[0]["skor"] >= 0.85 and (len(bulunan) == 1 or bulunan[0]["skor"] - bulunan[1]["skor"] >= 0.1):
            return bulunan[0]["yol"]
    return None


def geri_al_mi(metin):
    return bool(_GERI_AL.search(metin.lower()))


# ---------------------------------------------------------------- çıkarma
def belge_metni(yol):
    uzanti = os.path.splitext(yol)[1].lower()
    if uzanti not in rag.OKUYUCULAR:
        raise ValueError(f"Bu dosya türünü okuyamıyorum: {uzanti or os.path.basename(yol)}")
    if gizli.gizli_dosya_mi(yol, rag.NOT_DIR):
        raise ValueError(f"{os.path.basename(yol)} gizli bilgi içeren bir dosya gibi görünüyor; okumuyorum.")
    return gizli.maskele("\n\n".join(m for m, _ in rag.OKUYUCULAR[uzanti](yol, None)))


def _model_cagir(metin, bugun):
    cevap = rag._ollama_istemci().chat(
        model=rag.LLM_MODEL, keep_alive=rag.KEEP_ALIVE, format=SEMA, **rag._dusunme_ayari(),
        options={"temperature": 0, "num_ctx": rag.BAGLAM, "num_predict": 2500},
        messages=[{"role": "system", "content": TALIMAT.format(bugun=bugun.isoformat(), gun=GUNLER[bugun.weekday()])},
                  {"role": "user", "content": f"BELGE:\n{metin}"}])
    try:
        return json.loads(cevap["message"]["content"]).get("etkinlikler", [])
    except (json.JSONDecodeError, AttributeError):
        return []


def tarih_belgede_mi(gun, metin):
    """Tarihin günü ve ayı belgede birlikte geçiyor mu? ("14 Ocak", "14.01", "14/1/2027", "12-23 Ocak",
    "January 14, 2027", "14th of January")"""
    k = katla(metin)
    g, a = gun.day, gun.month
    sayi = rf"(?<!\d)0?{g}(?!\d)"
    if re.search(rf"{sayi}\s*[./-]\s*0?{a}(?!\d)", k):
        return True
    ay_en, sira = AYLAR_EN[a - 1], r"(?:st|nd|rd|th)?"
    if (re.search(rf"\b{ay_en}\.?\s+(?:\d{{1,2}}{sira}\s*(?:-|–|to)\s*)?{sayi}", k)
            or re.search(rf"{sayi}{sira}\s+(?:of\s+)?{ay_en}\b", k)):
        return True
    ay = AYLAR[a - 1]
    return bool(re.search(rf"{sayi}\s*(['’]?\w{{0,4}}\s*)?(-\s*\d{{1,2}}\s+)?{ay}", k)
                or re.search(rf"\d{{1,2}}\s*-\s*{sayi}\s+{ay}", k))


def _gun_ay_degistir(gun):
    try:
        return date(gun.year, gun.day, gun.month) if gun.day <= 12 and gun.day != gun.month else None
    except ValueError:
        return None


def _saat(s):
    if not s:
        return None
    m = re.match(r"^\s*(\d{1,2})[:.](\d{2})", str(s))
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return time(int(m.group(1)), int(m.group(2)))


def _tarih(s):
    try:
        return datetime.strptime(str(s).strip()[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def cikar(yol, bugun=None, metin=None):
    """{"etkinlikler": [...], "atlanan_gecmis": n, "dogrulanamayan": [...]}"""
    bugun = bugun or date.today()
    metin = belge_metni(yol) if metin is None else metin
    if not metin.strip():
        return {"etkinlikler": [], "atlanan_gecmis": 0, "dogrulanamayan": []}
    ham = []
    for i in range(0, len(metin), BOLUM):
        ham += _model_cagir(metin[i:i + BOLUM], bugun)
    etkinlikler, gecmis, dogrulanamayan, gorulen = [], 0, [], set()
    for e in ham:
        baslik = str(e.get("baslik") or "").strip()[:120]
        gun = _tarih(e.get("tarih"))
        if not baslik or not gun:
            continue
        if not tarih_belgede_mi(gun, metin):
            ters = _gun_ay_degistir(gun)                 # model bazen günle ayı karıştırıyor: 1 Şubat → 02.01
            if ters and tarih_belgede_mi(ters, metin):
                gun = ters if ters >= bugun or ters.year > gun.year else ters.replace(year=ters.year + 1)
            else:
                dogrulanamayan.append(f"{baslik} ({gun:%d.%m.%Y})")
                continue
        son_gun = _tarih(e.get("bitis_tarihi"))
        son_gun = son_gun if son_gun and gun < son_gun <= gun + timedelta(days=60) else None
        if (son_gun or gun) < bugun:
            gecmis += 1
            continue
        bas, bit = _saat(e.get("baslangic")), _saat(e.get("bitis"))
        if bit and bas and bit <= bas:
            bit = None
        anahtar = (katla(baslik), gun, bas)
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        etkinlikler.append({"baslik": baslik, "tarih": gun, "bitis_tarihi": son_gun, "baslangic": None if son_gun else bas,
                            "bitis": None if son_gun else bit, "yer": (str(e.get("yer")).strip() or None) if e.get("yer") else None})
    etkinlikler.sort(key=lambda e: (e["tarih"], e["baslangic"] or time(0)))
    return {"etkinlikler": etkinlikler[:EN_FAZLA_ETKINLIK], "atlanan_gecmis": gecmis, "dogrulanamayan": dogrulanamayan}


# ---------------------------------------------------------------- gösterme ve onay
def zaman_yazisi(e):
    g, ay = e["tarih"], dil.ay_adi
    tum_gun = f" ({m('tum_gun')})"
    metin = f"{g.day} {ay(g.month)} {g.year} {dil.gun_adi(g.weekday())}"
    if e["bitis_tarihi"]:
        s = e["bitis_tarihi"]
        if (s.year, s.month) == (g.year, g.month):              # 11–22 Ocak 2027
            return f"{g.day}–{s.day} {ay(g.month)} {g.year}{tum_gun}"
        bas = f"{g.day} {ay(g.month)}" + ("" if s.year == g.year else f" {g.year}")
        return f"{bas} – {s.day} {ay(s.month)} {s.year}{tum_gun}"
    if e["baslangic"]:
        metin += f", {e['baslangic']:%H:%M}" + (f"–{e['bitis']:%H:%M}" if e["bitis"] else "")
    else:
        metin += tum_gun
    return metin


def liste_metni(sonuc, dosya_adi):
    etk = sonuc["etkinlikler"]
    ek = []
    if sonuc["atlanan_gecmis"]:
        ek.append(m("bt_gecmis_atladim", n=sonuc["atlanan_gecmis"]))
    if sonuc["dogrulanamayan"]:
        ek.append(m("bt_dogrulanamayan", liste=", ".join(sonuc["dogrulanamayan"])))
    if not etk:
        return m("bt_yok", ad=dosya_adi) + " ".join(ek)
    satirlar = [m("bt_buldum", ad=dosya_adi, n=len(etk))]
    for i, e in enumerate(etk, 1):
        satirlar.append(f"{i}. {e['baslik']}\n   {zaman_yazisi(e)}" + (f" · 📍 {e['yer']}" if e["yer"] else ""))
    if ek:
        satirlar.append("\n" + " ".join(ek))
    satirlar.append(m("bt_sor"))
    return "\n".join(satirlar)


_EVET = re.compile(r"^\s*(evet|ekle|hepsini|hepsi|tamam|olur|onayla|onaylıyorum|tabi|tabii|yes|ok|okay|sure|"
                   r"add\s+(them\s+)?all|add\s+them|all\s+of\s+them)\b")
_HAYIR = re.compile(r"\b(hayır|hayir|vazgeç|vazgec|iptal|ekleme|istemiyorum|gerek yok|no|cancel|never\s*mind|"
                    r"don'?t)\b")


def _sayilar(metin, n):
    secilen = set()
    for a, b in re.findall(r"(\d+)\s*(?:-|–|ile)\s*(\d+)", metin):
        secilen |= set(range(int(a), int(b) + 1))
    metin = re.sub(r"(\d+)\s*(?:-|–|ile)\s*(\d+)", " ", metin)
    secilen |= {int(x) for x in re.findall(r"(?<!\d)(\d{1,2})(?!\d)", metin)}
    return sorted(i for i in secilen if 1 <= i <= n)


def secim(metin, n):
    """Onay cevabını çözer: [eklenecek sıra numaraları] (1'den), [] = vazgeç, None = onay cevabı değil."""
    k = metin.lower().strip()
    if _HAYIR.search(k) and not re.search(r"\d", k):
        return []
    if re.search(r"hariç|haric|\bexcept\b|\bbut\s+not\b", k):
        dis = set(_sayilar(k, n))
        return [i for i in range(1, n + 1) if i not in dis]
    sayilar = _sayilar(k, n)
    if sayilar and (re.search(r"\bekle|\badd\b|\bonly\b|^\s*[\d\s,.ve'ü-]+\s*$|^\s*[\d\s,.and-]+\s*$|\bsadece|\byalnız", k)):
        return sayilar
    if _EVET.search(k) or re.search(r"\bhepsini\s+ekle|\btümünü\s+ekle", k):
        return list(range(1, n + 1))
    return None


def ekle(etkinlikler, sira_numaralari, dosya_adi, ekle_fn=None):
    """Seçilenleri takvime ekler. ({"eklenen": [(baslik, id)], "zaten_var": [...], "hata": [...]})"""
    if ekle_fn is None:
        from dodi.araclar import takvim
        ekle_fn = takvim.etkinlik_ekle
    sonuc = {"eklenen": [], "zaten_var": [], "hata": []}
    for i in sira_numaralari:
        e = etkinlikler[i - 1]
        try:
            kimlik = ekle_fn(e["baslik"], e["tarih"], e["baslangic"], e["bitis"], yer=e["yer"],
                             aciklama=f"Dodi: {dosya_adi} belgesinden eklendi.", bitis_tarihi=e["bitis_tarihi"])
        except Exception as hata:
            sonuc["hata"].append(f"{e['baslik']}: {hata}")
            continue
        (sonuc["eklenen"] if kimlik else sonuc["zaten_var"]).append((e["baslik"], kimlik))
    return sonuc


def ekleme_metni(sonuc):
    satirlar = []
    if sonuc["eklenen"]:
        satirlar.append(m("bt_eklendi", n=len(sonuc["eklenen"]), liste=", ".join(b for b, _ in sonuc["eklenen"])))
    if sonuc["zaten_var"]:
        satirlar.append(m("bt_zaten_var", liste=", ".join(b for b, _ in sonuc["zaten_var"])))
    if sonuc["hata"]:
        satirlar.append(m("bt_eklenemeyen", liste="; ".join(sonuc["hata"])))
    if sonuc["eklenen"]:
        satirlar.append(m("bt_geri_al_ipucu"))
    return "\n".join(satirlar) or m("bt_hic")
