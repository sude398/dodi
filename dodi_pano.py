"""
Panodaki (kopyalanan) metni not ya da belge olarak kaydeder.

- "panodakini not al", "kopyaladığımı not et", Ctrl+Shift+V, Notlar sekmesindeki 📋 → not
- "panodakini belgelerime ekle", "kopyaladığımı kaydet" → dodi_data/kaydedilenler/ altına belge
- Panoda sadece bir link varsa o web sayfası eklenir.
Pano metnini arayüz okur (Tk'de pano sadece ana iş parçacığından okunur) ve buraya verir.
"""
import os
import re
from datetime import datetime

import dodi_rag

_PANO = r"(pano(da|daki|dakini|dakileri|yu|daki\s+metni)?|kopyaladı(ğım|klarım)(ı|i)?|kopyaladığım\s+(şey|metn)i?)"
_NOT = re.compile(_PANO + r".*\b(not\s*(al|et|ekle)|nota\s+(ekle|kaydet)|not\s+olarak)")
_BELGE = re.compile(_PANO + r".*\b(belgelerime|belgelere|hafızana)?\s*(ekle|kaydet|sakla)\b")


def kayit_dir():
    return dodi_rag.KAYIT_DIR


def komut_mu(metin):
    """'not' | 'belge' | None"""
    k = dodi_rag._kucuk(metin)
    if _NOT.search(k):
        return "not"
    if _BELGE.search(k):
        return "belge"
    return None


def belge_olarak_kaydet(metin):
    """Uzun metni dodi_data/kaydedilenler/ altına .md olarak yazar ve indeksler; yolu döner."""
    simdi = datetime.now()
    ilk_satir = next((s.strip() for s in metin.splitlines() if s.strip()), "metin")
    kisa = re.sub(r"\W+", "-", dodi_rag._kucuk(ilk_satir))[:40].strip("-") or "metin"
    os.makedirs(kayit_dir(), exist_ok=True)
    yol = os.path.join(kayit_dir(), f"{simdi:%Y-%m-%d_%H%M%S}_{kisa}.md")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin.strip() + "\n")
    try:
        dodi_rag.dosyalari_indeksle([yol])
    except dodi_rag.OllamaYok:
        pass                                  # kaydedildi; Ollama açılınca bir sonraki indekslemede aranabilir
    return yol


def kaydedilenler():
    """[(yol, ilk satır)], en yeni en üstte."""
    if not os.path.isdir(kayit_dir()):
        return []
    sonuc = []
    for ad in sorted(os.listdir(kayit_dir()), reverse=True):
        if ad.endswith(".md"):
            yol = os.path.join(kayit_dir(), ad)
            with open(yol, encoding="utf-8") as f:
                ilk = next((s.strip() for s in f if s.strip()), ad)
            sonuc.append((yol, ilk))
    return sonuc


def kaydedileni_sil(yol):
    if not os.path.abspath(yol).startswith(os.path.abspath(kayit_dir()) + os.sep):
        raise ValueError("Bu dosya panodan kaydedilenlerden değil.")
    try:
        os.remove(yol)
    except FileNotFoundError:
        pass
    dodi_rag._indeksten_sil(lambda d: d == yol)


def isle_akis(tur, pano, durum=None):
    """Sohbet cevabı olarak parça parça (tek parça) metin verir."""
    pano = (pano or "").strip()
    if not pano:
        yield "📋 Pano boş görünüyor. Önce bir metni kopyala (Ctrl+C), sonra tekrar dene."
        return
    tek_link = re.fullmatch(r"https?://\S+", pano)
    if tek_link:
        try:
            s = dodi_rag.web_ekle(pano, durum)
            yield f"📋🌐 Panodaki linkin sayfasını ekledim: {s['baslik']} ({s['parca']} parça)"
        except Exception as e:
            yield f"❌ Panodaki link eklenemedi: {e}"
        return
    if tur == "not":
        dodi_rag.not_ekle(pano)
        onizleme = pano if len(pano) <= 120 else pano[:117] + "…"
        yield f"📋📝 Panodakini not aldım: {onizleme}"
    else:
        if durum: durum("⏳ Kaydediliyor ve indeksleniyor (yerel)...")
        yol = belge_olarak_kaydet(pano)
        yield (f"📋 Panodaki metni belgelerine kaydettim ({len(pano)} karakter): "
               f"{dodi_rag.kaynak_adi(yol)}\nArtık bu metin hakkında soru sorabilirsin.")
