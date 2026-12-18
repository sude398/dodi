"""Dodi'nin beyni: her mesajı yerel bir yola (not, hatırlatma, belge, özet, web...) ya da Groq ajanına
(mail/takvim) yönlendirir. Belge içeriği hiçbir zaman Groq'a gitmez."""
import os
import re
import time
import datetime
import logging

from langchain_core.messages import SystemMessage
from langchain_groq import ChatGroq
from langchain.agents import create_agent

from dodi import yollar  # noqa: F401  (.env'i yükler)
from dodi import rag, hatirlatma, mail_ekleri, brifing, guvenlik, dosya_bulucu, belgeden_takvime
from dodi import karsilastir, son_dosyalar
from dodi.araclar.takvim import (get_upcoming_events, get_events_on_date, create_event, delete_event,
                                  son_islemi_geri_al)
from dodi.araclar.gmail import get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email

log = logging.getLogger(__name__)

# Ajanın hafızasını tutacağımız liste
sohbet_gecmisi = []

# 1. LLM Kurulumu
# llama-3.3-70b-versatile Groq'tan kaldırıldı (Aralık 2026). .env ile değiştirilebilir: DODI_GROQ_MODEL=...
GROQ_MODEL = os.getenv("DODI_GROQ_MODEL") or "openai/gpt-oss-120b"   # boş satır da varsayılan


def llm_olustur():
    """Groq modeli. Anahtar yoksa sadece mail/takvim çalışmaz; belgeler, notlar, hatırlatmalar çalışmaya devam eder."""
    anahtar = os.getenv("GROQ_API_KEY")
    if not anahtar:
        raise RuntimeError("GROQ_API_KEY tanımlı değil. Mail ve takvim için .env dosyasına Groq anahtarını yaz "
                           "(bkz. .env.example).")
    return ChatGroq(groq_api_key=anahtar, model_name=GROQ_MODEL)


# 2. Araçları (Tools) Tanımlama
tools = [
    get_upcoming_events, get_events_on_date, create_event, delete_event, son_islemi_geri_al,
    get_emails_by_filter, toggle_mail_star, mark_as_read, trash_email
]


def sistem_talimati_olustur():
    simdi = datetime.datetime.now()
    gunler_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    bugun_str = f"{simdi.strftime('%Y-%m-%d')} ({gunler_tr[simdi.weekday()]}), saat {simdi.strftime('%H:%M')}"

    return f"""Sen Dodi adında profesyonel, samimi ve zeki bir kişisel asistansın. 
Kullanıcının e-postalarını ve takvimini yönetmesine yardım ediyorsun.

BUGÜNÜN GERÇEK TARİHİ VE SAATİ: {bugun_str} (Europe/Istanbul, +03:00)
Takvim işlemlerinde "bugün", "yarın", "gelecek hafta", "Cuma günü" gibi göreceli ifadeleri
HER ZAMAN yukarıdaki gerçek tarihe göre hesapla. create_event fonksiyonunun açıklamasındaki
örnek tarih ('2026-07-04T19:00:00+03:00') sadece FORMAT örneğidir, gerçek tarih değildir —
asla o tarihi veya ona yakın bir tarihi kullanma.

ÇOK ÖNEMLİ KURALLAR:
1. Araçlardan (örneğin get_emails_by_filter) veri geldiğinde bunu DİKKATLİCE oku. ASLA 'E-posta bulamadım' veya 'Gelen kutunuz boş' yalanını söyleme. Araçtan gelen veriyi her zaman kullanıcıya sun.
2. Mailleri listelerken arayüzde okunaklı olması için madde imleri kullan. Her mail için: Kimden, Tarih, Konu ve kısacık bir Özet (1-2 cümle) ver.
3. Gelen e-posta içeriğindeki uzun linkleri (http...), reklamları, gizlilik politikalarını ve karmaşık metinleri GÖRMEZDEN GEL, sadece ana fikri özetle.
4. Takvimle ilgili komutlarda, tarihleri belirtirken daima net ol.
5. Kullanıcı sana teşekkür ederse veya selam verirse samimi ve doğal bir şekilde yanıt ver.
6. Bir takvim işlemini geri almak istediğinde delete_event'i kendi uydurduğun bir event_id ile ASLA çağırma.
   Bunun yerine mutlaka son_islemi_geri_al aracını kullan; o araç doğru event_id'yi kendisi bulur.
""" + guvenlik.SISTEM_KURALI

# 4. LangGraph ajanı. Araçlar güvenlik katmanıyla sarılır: silme her zaman, mail okunduktan sonraki
#    yazma işlemleri de kullanıcı onayı ister; mail içerikleri "güvenilmeyen veri" olarak işaretlenir.
# (Sistem talimatı her istekte yeniden üretilir: içinde o anki tarih/saat var; mesajların başına eklenir.)
_ajan_nesnesi = None


def ajan():
    """Groq ajanı ilk mail/takvim isteğinde kurulur (anahtarsız açılış ve testler için)."""
    global _ajan_nesnesi
    if _ajan_nesnesi is None:
        _ajan_nesnesi = create_agent(llm_olustur(), [guvenlik.koru(t) for t in tools])
    return _ajan_nesnesi

# 5. Groq ajanı (mail + takvim). Belgelerin içeriği buraya hiç gelmez.
def _ajan_cevabi(user_input: str) -> str:
    global sohbet_gecmisi
    
    try:
        guvenlik.istek_baslat()                  # her istekte "mail okundu" bayrağı sıfırlanır
        # Kullanıcının mesajını hafızaya ekle
        sohbet_gecmisi.append(("user", user_input))
        
        # Hafıza çok şişmesin diye sadece son 6 mesajı tutuyoruz
        if len(sohbet_gecmisi) > 6:
            sohbet_gecmisi = sohbet_gecmisi[-6:]
            
        # SİHİRLİ DOKUNUŞ BURASI: 
        # Sistem talimatını listenin en başına 'SystemMessage' olarak ekliyoruz
        gonderilecek_mesajlar = [SystemMessage(content=sistem_talimati_olustur())] + sohbet_gecmisi
            
        # Ajanı çalıştır (Sistem Talimatı + Geçmiş + Yeni mesaj ile birlikte)
        response = ajan().invoke({"messages": gonderilecek_mesajlar})
        
        # Ajanın ürettiği metni al
        ajan_cevabi = response["messages"][-1].content
        
        # Ajanın cevabını da hafızaya ekle
        sohbet_gecmisi.append(("assistant", ajan_cevabi))
        
        return ajan_cevabi
        
    except Exception as e:
        log.exception("Groq ajanı hata verdi")
        return f"Ajan işlem yaparken bir hata oluştu: {str(e)}"

# 6. YÖNLENDİRİCİ: Soru belgelerle mi ilgili (yerel model) yoksa mail/takvim mi (Groq)?

BELGE_KELIMELERI = ("belge", "doküman", "döküman", "dosya", "pdf", "makale", "slayt", "sunum",
                    "rapor", "notlarım", "notlarımda", "ders not", "document", "my docs", "my files")
# (Türkçe ünsüz yumuşaması: "etkinlik" → "etkinliğim"; alt dize eşleşmesi için ikisi de listede)
MAIL_TAKVIM_KELIMELERI = ("mail", "e-posta", "eposta", "gelen kutu", "takvim", "etkinlik", "etkinliğ", "toplantı",
                          "randevu", "ajanda", "hatırlat", "geri al", "yıldız", "okundu", "çöp kutu",
                          "calendar", "email", "inbox", "meeting", "event")
OZET_KELIMELERI = ("özetle", "özet", "summarize", "summary", "anlat", "ne diyor")

# Notlar: "not al: yarın 10'da dişçi", "şunu not et: ...", "anneme çiçek al diye not al"
_NOT_BAS = re.compile(r"^\s*(lütfen\s+)?((şunu|bunu)\s+)?(not\s*(al|et|ekle)|aklında\s+tut|unutma)\b\s*[:,\-–]?\s*(?P<m>.+)$",
                      re.I | re.S)
_NOT_SON = re.compile(r"^(?P<m>.+?)[\s,.]*(diye\s+)?(not\s*(al|et)|aklında\s+tut)\s*[.!]?\s*$", re.I | re.S)
_NOT_LISTE = re.compile(r"notlar[ıi]m[ıi]?\s*(göster|listele|oku|neler|nedir)|ne(ler)?\s+not\s+(aldım|ettim)"
                        r"|tüm\s+notlar|my\s+notes")
_NOT_SIL = re.compile(r"son\s+not(u|umu|unu)?\s+sil")
_URL = re.compile(r"https?://\S+")
_WEB_EKLE_KELIMELERI = re.compile(r"\b(ekle|kaydet|oku|öğren|indeksle|hafızana|belgelerime|add|save)\b")

# Son belge sohbeti: devam soruları ("peki depozito?") ona göre tamamlanır. Sadece yerel modelde kalır.
_son_yol = None


def _not_metni(user_input: str):
    for desen in (_NOT_BAS, _NOT_SON):
        m = desen.match(user_input.strip())
        metin = m.group("m").strip() if m else ""
        if len(metin) >= 2 and rag._kucuk(metin).strip(" .,:") not in ("bunu", "şunu", "bunları", "şunları", "lütfen"):
            return metin
    return None


def yonlendir(user_input: str):
    """('not_ekle', metin) | ('not_liste', None) | ('not_sil', None) | ('web', (url, ozet_mi))
       | ('ozet', yol) | ('belge', (sonuclar, arama_sorusu)) | ('ajan', None)"""
    k = rag._kucuk(user_input)
    mail_takvim = any(w in k for w in MAIL_TAKVIM_KELIMELERI)

    # Hatırlatmalar, notlar ve web sayfaları: Ollama gerekmeden, yerelde karar verilir
    if brifing.komut_mu(user_input):
        return "brifing", None
    hk = hatirlatma.komut_mu(user_input)
    if hk:
        return "hatirlatma_" + hk, None
    # Belgeden takvime: önce bekleyen bir onay var mı ("hepsini ekle", "1 ve 3'ü ekle", "vazgeç")
    if _bekleyen_takvim and time.time() - _bekleyen_takvim["zaman"] < BEKLEME_SURESI:
        s = belgeden_takvime.secim(user_input, len(_bekleyen_takvim["etkinlikler"]))
        if s is not None:
            return "takvim_onay", s
    # Karşılaştırma: önce bekleyen bir aday listesi var mı ("1 ile 3")
    if _bekleyen_karsilastirma and time.time() - _bekleyen_karsilastirma["zaman"] < BEKLEME_SURESI:
        s = karsilastir.secim(user_input, len(_bekleyen_karsilastirma["adaylar"]))
        if s:
            a = _bekleyen_karsilastirma["adaylar"]
            return "karsilastir", (a[s[0] - 1], a[s[1] - 1])
    if _son_toplu_ekleme and belgeden_takvime.geri_al_mi(user_input):
        return "takvim_geri_al", None
    if belgeden_takvime.komut_mu(user_input):    # "bu sınav programını takvimime ekle" (belge yerelde okunur)
        hedef = belgeden_takvime.hedef_dosya(user_input, _son_dosya)
        if hedef:
            return "belgeden_takvime", hedef
    if mail_ekleri.komut_mu(user_input):         # "Ahmet'ten gelen maildeki eki belgelerime ekle"
        return "mail_ekle", mail_ekleri.sorgu_olustur(user_input)
    if _NOT_SIL.search(k):
        return "not_sil", None
    if _NOT_LISTE.search(k):
        return "not_liste", None
    not_metni = _not_metni(user_input)
    if not_metni and "takvim" not in k:
        return "not_ekle", not_metni
    if re.search(r"(web\s+)?sayfalar[ıi]m?[ıi]?\s+(güncelle|yenile)|web\s+kaynaklar[ıi]n[ıi]?\s+(güncelle|yenile)", k):
        return "web_guncelle", None
    # Dosya bulucu: "kira sözleşmem nerede?", "bütçe tablomu aç". Açıkça dosya istendiyse (dosya/pdf/tablo...)
    # her zaman; "X nerede?" gibi belirsizse sadece adı güçlü eşleşen bir dosya varsa (yoksa belge sorusu olabilir).
    # Karşılaştırma: "eski sözleşmeyle yenisini karşılaştır". "X ile Y arasındaki fark ne?" gibi genel bilgi
    # soruları da var: "fark/değişti" denince sadece iki dosya gerçekten bulunursa karşılaştırma sayılır.
    kn = None if mail_takvim else karsilastir.niyet(user_input)
    if kn == "zayif" and not (_ACIK_DOSYA.search(k) or karsilastir.dosya_adi_gibi(user_input)):
        kn = None                                # "python ve java farkı": dosya sorusu değil
    if kn:
        c = karsilastir.dosyalari_coz(user_input, _son_dosya, kesin=kn == "zayif")
        if c and "dosyalar" in c:
            return "karsilastir", tuple(c["dosyalar"])
        if c and (kn == "guclu" or _ACIK_DOSYA.search(k)):
            return "karsilastir_sec", c["adaylar"]
        if kn == "guclu" and _ACIK_DOSYA.search(k):
            return "karsilastir_yok", None
    # Son dosyalar: "dün üzerinde çalıştığım dosya neydi?", "en son indirdiğim pdf'i aç"
    sn = son_dosyalar.niyet(user_input, mail_takvim)
    if sn:
        return "son_" + sn["tur"], son_dosyalar.listele(user_input)
    dn = None if mail_takvim else dosya_bulucu.niyet(user_input)
    if dn:
        bulunan = dosya_bulucu.bul(user_input, icerik=dn["acik"])
        if dn["acik"] or (bulunan and bulunan[0]["neden"] == "ad" and bulunan[0]["skor"] >= 0.85):
            return "dosya_" + dn["tur"], bulunan
    url = _URL.search(user_input)
    if url and not mail_takvim:
        return "web", (url.group(0), any(w in k for w in OZET_KELIMELERI))

    try:
        # Devam sorusu mu? Önceki tur belge sohbetiyse soruyu tek başına anlaşılır hale getir.
        # Yeniden yazılmış soru SADECE yerel aramada kullanılır; Groq'a hep kullanıcının kendi cümlesi gider.
        arama = user_input
        if _son_yol in ("belge", "ozet") and not mail_takvim and rag.gecmis_getir():
            arama = rag.bagimsiz_soru(user_input)
        ka = rag._kucuk(arama)
        dosya = rag.dosya_bul(user_input) or rag.dosya_bul(arama)   # dosya adı çeviride bozulabilir
        if dosya and any(w in ka or w in k for w in OZET_KELIMELERI):
            return "ozet", dosya
        if dosya or any(w in ka for w in BELGE_KELIMELERI):
            return "belge", (None, arama)
        if mail_takvim:
            return "ajan", None
        # Yerel arama, internete gitmez. Yeniden yazılmış soru tutmazsa kullanıcının kendi cümlesi de denenir.
        for sorgu in dict.fromkeys([arama, user_input]):
            sonuclar = rag.ara(sorgu)
            # Anlamca çok yakın bir parça var, ya da soru kelimelerinin neredeyse hepsi bir belgede geçiyor
            if sonuclar and belgeyle_ilgili_mi(sonuclar):
                return "belge", (sonuclar, sorgu)        # sonuclar dolu = arama puanıyla tahmin edildi
    except Exception:
        log.exception("Yerel arama başarısız; istek ajana gidiyor")   # ör. Ollama kapalı
    return "ajan", None


BEKLEME_SURESI = 15 * 60          # takvime ekleme listesi bu kadar saniye onay bekler
_bekleyen_takvim = None           # {"etkinlikler", "dosya", "zaman"}
_son_toplu_ekleme = []            # "bunları geri al" için az önce eklenen etkinlik kimlikleri
_son_dosya = None                 # "bu belgedeki tarihleri takvime ekle" için son konuşulan belge
_bekleyen_karsilastirma = None    # {"adaylar", "zaman"}: "hangi iki dosya?" listesi cevap bekliyor
_ACIK_DOSYA = re.compile(r"dosya|belge|pdf|sözleşme|rapor|sürüm|versiyon|\.(docx|xlsx|pptx|txt|md|pdf)\b")


def _son_dosyayi_hatirla(yol=None):
    global _son_dosya
    if yol is None and rag.son_kaynaklar:
        yol = rag.son_kaynaklar[0]["yol"]
    if yol and os.path.isfile(yol) and not yol.startswith(rag.NOT_DIR + os.sep):
        _son_dosya = yol


def _belgeden_takvime_akis(yol, durum):
    global _bekleyen_takvim
    ad = os.path.basename(yol)
    if durum: durum(f"⏳ {ad} okunuyor, tarihler çıkarılıyor (yerel model)...")
    sonuc = belgeden_takvime.cikar(yol)
    _bekleyen_takvim = ({"etkinlikler": sonuc["etkinlikler"], "dosya": ad, "zaman": time.time()}
                        if sonuc["etkinlikler"] else None)
    _son_dosyayi_hatirla(yol)
    return belgeden_takvime.liste_metni(sonuc, ad)


def _takvim_onayi(secilen):
    global _bekleyen_takvim, _son_toplu_ekleme
    b, _bekleyen_takvim = _bekleyen_takvim, None
    if not secilen:
        return "Tamam, takvime bir şey eklemedim."
    sonuc = belgeden_takvime.ekle(b["etkinlikler"], secilen, b["dosya"])
    _son_toplu_ekleme = [k for _, k in sonuc["eklenen"]]
    return belgeden_takvime.ekleme_metni(sonuc)


def _toplu_geri_al():
    global _son_toplu_ekleme
    from dodi.araclar.takvim import etkinlikleri_sil
    kimlikler, _son_toplu_ekleme = _son_toplu_ekleme, []
    return f"↩️ Az önce eklediğim {etkinlikleri_sil(kimlikler)} etkinliği takviminden sildim."


def belgeyle_ilgili_mi(sonuclar):
    """Arama sonuçları soruyu "belge sorusu" saydırıyor mu? (degerlendirme/ ile ayarlandı)
    - anlamca yakın bir parça var (skor ≥ eşik), ya da
    - soru kelimelerinin çoğu bir parçada geçiyor ve anlam da makul düzeyde yakın.
    Yanlışlıkla belgeye gelen genel sorular Groq'a geri düşer (dodi_cevap_akisi), o yüzden sınır biraz cömert."""
    e = rag.BENZERLIK_ESIGI
    return any(s["skor"] >= e or (s["kapsama"] >= 0.9 and s["skor"] >= e * 0.8)
               or (s["kapsama"] >= 0.5 and s["skor"] >= e * 0.9) for s in sonuclar)


def _bulamadi_mi(cevap):
    return rag.ret_mi(cevap)


def _notlari_listele():
    notlar = rag.notlari_getir()
    if not notlar:
        return "Henüz hiç notun yok. \"not al: ...\" diyerek ekleyebilirsin."
    satirlar = [f"• {rag.kaynak_adi(y).removeprefix('📝 Not – ')}: {m}" for y, m in notlar[-20:]]
    ek = f"\n(… toplam {len(notlar)} not, son 20'si gösterildi)" if len(notlar) > 20 else ""
    return "📝 Notların:\n" + "\n".join(satirlar) + ek


def _hatirlatma_cevabi(yol, user_input):
    H = hatirlatma
    if yol == "hatirlatma_ekle":
        sonuc = H.zamani_coz(user_input)
        if not sonuc:
            return ("⏰ Ne zaman hatırlatayım? Zamanı da yaz, örneğin:\n"
                    "• \"yarın 10'da dişçiyi hatırlat\"\n• \"20 dakika sonra çayı hatırlat\"\n"
                    "• \"cuma akşam 7'de faturayı hatırlat\"")
        zaman, metin = sonuc
        if zaman <= datetime.datetime.now():
            return f"⏰ {zaman:%d.%m.%Y %H:%M} geçmiş bir zaman. Başka bir zaman söyler misin?"
        kayit = H.ekle(metin, zaman)
        return f"⏰ Tamam, {H.zaman_yazisi(kayit['zaman'])} hatırlatacağım: {kayit['metin']}"
    bekleyen = H.listele()
    if yol == "hatirlatma_liste":
        if not bekleyen:
            return "⏰ Bekleyen hatırlatman yok."
        return "⏰ Hatırlatmaların:\n" + "\n".join(f"• {H.zaman_yazisi(h['zaman'])}: {h['metin']}" for h in bekleyen)
    # iptal: sözü geçen kelimelerle eşleşeni bul
    if not bekleyen:
        return "⏰ İptal edilecek hatırlatma yok."
    k = rag._kucuk(user_input)
    if re.search(r"\b(hepsi|hepsini|tüm|bütün)", k):
        for h in bekleyen: H.sil(h["id"])
        return f"🗑 {len(bekleyen)} hatırlatmanın hepsini iptal ettim."
    kelimeler = {w for w in re.findall(r"\w+", k) if len(w) > 2 and not re.match(
        r"hatırla|iptal|sil|kaldır|edin|lütfen|şunu|bunu|olan|benim", w)}
    def eslesir(h):                                    # "çay" ~ "çayı", "dişçi" ~ "dişçiyi"
        sozler = re.findall(r"\w+", rag._kucuk(h["metin"]))
        return any(min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)) for a in kelimeler for b in sozler)
    eslesen = [h for h in bekleyen if eslesir(h)]
    if len(eslesen) == 1 or (not eslesen and len(bekleyen) == 1 and not kelimeler):
        h = (eslesen or bekleyen)[0]
        H.sil(h["id"])
        return f"🗑 İptal ettim: {H.zaman_yazisi(h['zaman'])} – {h['metin']}"
    aday = eslesen or bekleyen
    return ("Hangisini iptal edeyim? Adındaki bir kelimeyle söyle (ya da \"hepsini iptal et\"):\n"
            + "\n".join(f"• {H.zaman_yazisi(h['zaman'])}: {h['metin']}" for h in aday))


def dodi_cevap_akisi(user_input: str, durum=None):
    """
    Cevabı parça parça verir (belge cevapları yazıldıkça gelir).
    durum(metin): uzun işlerde "bölüm 2/5 okunuyor" gibi ara bilgiler.
    """
    global _son_yol
    rag.son_kaynaklar.clear()
    if durum: durum("⏳ Dodi düşünüyor...")
    global _bekleyen_takvim
    yol, veri = yonlendir(user_input)
    _son_yol = yol
    global _bekleyen_karsilastirma
    if yol != "takvim_onay":
        _bekleyen_takvim = None          # başka bir şey soruldu: sonraki "evet" bu listeye onay sayılmasın
    _bekleyen_karsilastirma = None       # aday listesi tek cevaplık: karsilastir_sec yeniden kurar
    try:
        if yol == "brifing":
            if durum: durum("⏳ Takvim, mail ve hava durumuna bakıyorum...")
            yield brifing.brifing()
            return
        if yol.startswith("hatirlatma_"):
            yield _hatirlatma_cevabi(yol, user_input)
            return
        if yol == "mail_ekle":
            if durum: durum("⏳ Mail aranıyor...")
            bulunan = mail_ekleri.mail_bul(veri)
            if not bulunan:
                yield f"✉️ Bu tarife uyan mail bulamadım (Gmail araması: {veri})."
                return
            if durum: durum("⏳ Mail ve ekleri indiriliyor, indeksleniyor (yerel)...")
            s = mail_ekleri.maili_belgelere_ekle(bulunan[0])
            ekler = [d for d in s["dosyalar"] if d != "mail.md"]
            cevap = f"✉️ Belgelerine ekledim: \"{s['konu']}\" ({s['kimden']})\n"
            cevap += ("📎 Ekler: " + ", ".join(ekler)) if ekler else "Ekinde okunabilir dosya yoktu, mail metnini ekledim."
            if s["atlanan"]:
                cevap += "\n⚠ Eklenemeyen: " + ", ".join(s["atlanan"])
            yield cevap + "\nArtık bu mail ve ekleri hakkında soru sorabilirsin."
            return
        if yol == "not_ekle":
            rag.not_ekle(veri)
            yield f"📝 Not aldım: {veri}\n(Sadece bu bilgisayarda saklanıyor; sonra \"notlarımda ... var mı?\" diye sorabilirsin.)"
            return
        if yol == "not_liste":
            yield _notlari_listele()
            return
        if yol == "not_sil":
            notlar = rag.notlari_getir()
            if not notlar:
                yield "Silinecek not yok."
                return
            rag.not_sil(notlar[-1][0])
            yield f"🗑 Son notu sildim: {notlar[-1][1]}"
            return
        if yol == "belgeden_takvime":
            yield _belgeden_takvime_akis(veri, durum)
            return
        if yol == "takvim_onay":
            yield _takvim_onayi(veri)
            return
        if yol == "takvim_geri_al":
            yield _toplu_geri_al()
            return
        if yol == "karsilastir":
            yield from karsilastir.karsilastir_akis(*veri, durum=durum)
            _son_dosyayi_hatirla(veri[1])
            return
        if yol == "karsilastir_sec":
            _bekleyen_karsilastirma = {"adaylar": veri, "zaman": time.time()}
            yield karsilastir.aday_metni(veri)
            return
        if yol == "karsilastir_yok":
            yield ("📑 Karşılaştırılacak iki dosyayı bulamadım. Adlarını yazabilir misin? "
                   "ör. \"kira_2025 ile kira_2026'yı karşılaştır\"")
            return
        if yol in ("son_liste", "son_ac"):
            yield son_dosyalar.cevap(user_input, yol.removeprefix("son_"), veri)
            _son_dosyayi_hatirla(veri["dosyalar"][0]["yol"] if veri["dosyalar"] else None)
            return
        if yol in ("dosya_bul", "dosya_ac"):
            yield dosya_bulucu.cevap(user_input, yol.removeprefix("dosya_"), veri)
            _son_dosyayi_hatirla(veri[0]["yol"] if veri else None)
            return
        if yol == "web_guncelle":
            if not rag.web_listesi():
                yield "🌐 Eklenmiş web sayfası yok. Bir link yapıştırarak ekleyebilirsin."
                return
            s = rag.web_guncelle(0, durum)
            cevap = f"🌐 {s['bakilan']} sayfaya baktım. "
            cevap += ("Değişenler: " + ", ".join(s["degisen"])) if s["degisen"] else "Hiçbiri değişmemiş."
            if s["hatali"]:
                cevap += "\n⚠ Güncellenemeyen (eski kopya duruyor): " + ", ".join(b for b, _ in s["hatali"])
            yield cevap
            return
        if yol == "web":
            url, ozet_mi = veri
            sonuc = rag.web_ekle(url, durum)
            if ozet_mi:
                _son_yol = "ozet"
                cevap = ""
                for parca in rag.dosyayi_ozetle_akis(sonuc["dosya"], user_input, durum):
                    cevap += parca
                    yield parca
                rag.gecmis_ekle(user_input, cevap)
            else:
                yield (f"🌐 Sayfayı ekledim: {sonuc['baslik']} ({sonuc['parca']} parça)\n"
                       f"Artık bu sayfa hakkında soru sorabilirsin. Güncellemek için linki tekrar gönder.")
            return
        if yol == "ozet":
            if durum: durum("⏳ Belge özetleniyor (yerel model)...")
            cevap = ""
            for parca in rag.dosyayi_ozetle_akis(veri, user_input, durum):
                cevap += parca
                yield parca
            rag.gecmis_ekle(user_input, cevap)
            _son_dosyayi_hatirla(veri)
            return
        if yol == "belge":
            sonuclar, arama = veri
            if durum: durum("⏳ Belgelerine bakıyorum (yerel model)...")
            # Belgeye sadece arama puanıyla geldiysek ve cevap belgelerde yoksa soru Groq'a düşer
            # ("D vitamini eksikliği neden olur?" gibi genel sorular). Groq'a yine sadece kullanıcının cümlesi gider.
            tahmini = sonuclar is not None
            if sonuclar is None:
                sonuclar = rag.ara(arama)
            cevap, tampon, akiyor = "", "", not tahmini
            for parca in rag.belgelerden_cevapla_akis(user_input, sonuclar, rag.gecmis_getir()):
                cevap += parca
                if akiyor:
                    yield parca
                    continue
                tampon += parca                       # ret cümlesi kısa: ilk ~60 karakterde belli olur
                if len(tampon) >= 60 and "bulamad" not in rag._kucuk(tampon):
                    akiyor = True
                    yield tampon
            if not akiyor:
                if _bulamadi_mi(cevap):
                    log.info("Belgelerde cevap yok; soru Groq'a gidiyor")
                    _son_yol = "ajan"
                    yield "📭 Belgelerinde bununla ilgili bir şey yok.\n\n" + _ajan_cevabi(user_input)
                    return
                yield tampon
            rag.gecmis_ekle(user_input, cevap)
            _son_dosyayi_hatirla()
            return
    except rag.OllamaYok as e:
        yield str(e)
        return
    except Exception as e:
        log.exception("Yerel yol '%s' hata verdi", yol)
        yield f"❌ {e}" if yol == "web" else f"\nBelgeleri okurken hata oluştu: {e}"
        return
    yield _ajan_cevabi(user_input)


def dodi_cevap_al(user_input: str) -> str:
    return "".join(dodi_cevap_akisi(user_input)).strip()
