"""
Maili (metni + desteklenen ekleri) Dodi'nin yerel belge hafızasına ekler.

- Gmail'den indirilen her mail dodi_data/mail/<tarih>_<konu>_<id>/ klasörüne yazılır:
  mail.md (kimden, konu, tarih, metin), ekler (PDF, Word, Excel, görsel...) ve mail.json (bilgi).
- Bu dosyalar belge gibi indekslenir; "Ahmet'in faturasında tutar neydi?" diye sorulabilir.
- İçerik sadece Google'dan bu bilgisayara iner; Groq'a ya da başka bir yere gitmez.
"""
import os
import re
import json
import base64
import shutil
import email.utils

from dodi import rag


def mail_dir():
    return rag.MAIL_DIR


def _servis():
    from googleapiclient.discovery import build
    from dodi.araclar.gmail import authenticate_gmail
    return build("gmail", "v1", credentials=authenticate_gmail(), cache_discovery=False)


def _govde(payload):
    """Mailin düz metni (yoksa HTML'den metin)."""
    duz, html = [], []

    def gez(p):
        tur = p.get("mimeType", "")
        veri = p.get("body", {}).get("data")
        if veri and not p.get("filename"):
            metin = base64.urlsafe_b64decode(veri).decode("utf-8", "replace")
            (duz if tur == "text/plain" else html if tur == "text/html" else []).append(metin)
        for alt in p.get("parts", []) or []:
            gez(alt)
    gez(payload)
    if duz:
        return "\n\n".join(duz).strip()
    if html:
        try:
            import trafilatura
            metin = trafilatura.extract("\n".join(html), include_tables=True, favor_recall=True)
            if metin:
                return metin.strip()
        except Exception:
            pass
        return re.sub(r"<[^>]+>", " ", "\n".join(html)).strip()
    return ""


def _ekler(payload):
    """[(dosya_adi, attachment_id ya da None, satır içi veri ya da None)]"""
    bulunan = []

    def gez(p):
        ad = p.get("filename")
        if ad:
            govde = p.get("body", {})
            bulunan.append((ad, govde.get("attachmentId"), govde.get("data")))
        for alt in p.get("parts", []) or []:
            gez(alt)
    gez(payload)
    return bulunan


def _guvenli_ad(ad, varsayilan="dosya"):
    ad = os.path.basename(ad.replace("\\", "/")).strip()
    ad = re.sub(r"[^\w.\- ()çğıöşüÇĞİÖŞÜ]+", "_", ad)[:120].strip(". ")
    return ad or varsayilan


def mail_bul(sorgu, en_fazla=1):
    """Gmail araması (Gmail arama sözdizimi). En yeni en_fazla mailin kimliklerini döner."""
    cevap = _servis().users().messages().list(userId="me", q=sorgu, maxResults=en_fazla).execute()
    return [m["id"] for m in cevap.get("messages", [])]


def maili_belgelere_ekle(mail_id, servis=None):
    """
    Maili ve desteklenen eklerini indirir, indeksler.
    Sonuç: {"konu", "kimden", "tarih", "klasor", "dosyalar": [ad], "atlanan": [ad]}
    """
    servis = servis or _servis()
    mesaj = servis.users().messages().get(userId="me", id=mail_id, format="full").execute()
    payload = mesaj.get("payload", {})
    basliklar = {b["name"].lower(): b["value"] for b in payload.get("headers", [])}
    konu = basliklar.get("subject", "(konusuz)").strip() or "(konusuz)"
    kimden = basliklar.get("from", "")
    try:
        tarih = email.utils.parsedate_to_datetime(basliklar.get("date", ""))
    except (TypeError, ValueError):
        tarih = None
    gun = tarih.strftime("%Y-%m-%d") if tarih else "tarihsiz"

    kisa = re.sub(r"\W+", "-", rag._kucuk(konu))[:40].strip("-") or "mail"
    klasor = os.path.join(mail_dir(), f"{gun}_{kisa}_{mail_id[:8]}")
    os.makedirs(klasor, exist_ok=True)

    yazilan, atlanan = [], []
    with open(os.path.join(klasor, "mail.md"), "w", encoding="utf-8") as f:
        f.write(f"# {konu}\nKimden: {kimden}\nTarih: {tarih:%d.%m.%Y %H:%M}\n\n" if tarih
                else f"# {konu}\nKimden: {kimden}\n\n")
        f.write(_govde(payload) or "(Mail metni boş)")
    yazilan.append(os.path.join(klasor, "mail.md"))

    for ad, ek_id, satir_ici in _ekler(payload):
        guvenli = _guvenli_ad(ad)
        if os.path.splitext(guvenli)[1].lower() not in rag.DESTEKLENEN or guvenli == "mail.md":
            atlanan.append(ad)
            continue
        if ek_id:
            veri = servis.users().messages().attachments().get(userId="me", messageId=mail_id, id=ek_id).execute()["data"]
        else:
            veri = satir_ici
        icerik = base64.urlsafe_b64decode(veri or "")
        if len(icerik) > rag.MAX_DOSYA_MB * 1024 * 1024:
            atlanan.append(ad)
            continue
        yol = os.path.join(klasor, guvenli)
        with open(yol, "wb") as f:
            f.write(icerik)
        yazilan.append(yol)

    bilgi = {"id": mail_id, "konu": konu, "kimden": kimden,
             "tarih": tarih.isoformat() if tarih else None, "dosyalar": [os.path.basename(y) for y in yazilan]}
    with open(os.path.join(klasor, "mail.json"), "w", encoding="utf-8") as f:
        json.dump(bilgi, f, ensure_ascii=False, indent=2)

    sonuc = rag.dosyalari_indeksle(yazilan)
    hatali = {ad for ad, _ in sonuc["hatali"]}
    return {**bilgi, "klasor": klasor, "dosyalar": [os.path.basename(y) for y in yazilan if os.path.basename(y) not in hatali],
            "atlanan": atlanan + sorted(hatali)}


def mail_bilgisi(klasor):
    try:
        with open(os.path.join(klasor, "mail.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def eklenen_mailler():
    """[(klasor, bilgi)], en yeni en üstte."""
    if not os.path.isdir(mail_dir()):
        return []
    sonuc = []
    for ad in sorted(os.listdir(mail_dir()), reverse=True):
        klasor = os.path.join(mail_dir(), ad)
        bilgi = mail_bilgisi(klasor)
        if bilgi:
            sonuc.append((klasor, bilgi))
    return sonuc


def mail_cikar(klasor):
    if not os.path.abspath(klasor).startswith(os.path.abspath(mail_dir()) + os.sep):
        raise ValueError("Bu klasör Dodi'nin mail klasörü değil.")
    rag._indeksten_sil(lambda d: d.startswith(klasor + os.sep))
    shutil.rmtree(klasor, ignore_errors=True)


# ---------------------------------------------------------------- sohbet komutu
_KOMUT = re.compile(r"(mail|e-?posta|ek(i|ler[iı])?\b).*\b(belgelerime|belgelere|hafızana|dodi'?ye)\s*(ekle|kaydet|al|at)"
                    r"|\b(belgelerime|belgelere)\s+(ekle|kaydet)\b.*(mail|e-?posta|\bek)"
                    r"|\b(add|save|import)\b.*\b(e-?mail|mail|attachment)s?\b.*\b(to|in|into)\s+my\s+(documents|docs|files)")
_KIMDEN = re.compile(r"(\w[\w.@-]*)['’]?(?:den|dan|ten|tan|nden|ndan)\s+gelen|\bfrom\s+(\w[\w.@-]*)|"
                     r"(\w[\w.@-]*)['’]s\s+(?:last\s+|latest\s+)?(?:e-?mail|mail)")


def komut_mu(metin):
    return bool(_KOMUT.search(rag._kucuk(metin)))


def sorgu_olustur(metin):
    """'Ahmet'ten gelen maildeki eki belgelerime ekle' -> 'from:ahmet has:attachment'"""
    k = rag._kucuk(metin)
    parcalar = []
    m = _KIMDEN.search(k)
    kimden = m and next(g for g in m.groups() if g)
    if kimden and kimden not in ("son", "en", "bu", "şu", "my", "the", "his", "her", "last", "latest"):
        parcalar.append(f"from:{kimden}")
    if re.search(r"\bek(i|ler|leri|lerini|ini|teki)?\b|attachment", k):
        parcalar.append("has:attachment")
    m = re.search(r"konusu\s+['\"“]?(.+?)['\"”]?\s+olan", k)
    if m:
        parcalar.append(f'subject:"{m.group(1)}"')
    return " ".join(parcalar) or "in:inbox"
