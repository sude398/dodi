"""
Dodi'nin belge hafızası: tamamen yerel RAG.

- Gömme (embedding): Ollama + bge-m3 (çok dilli, Türkçe iyi)
- Vektör veritabanı: ChromaDB (dodi_data/vektor_db klasöründe)
- Cevaplama: Ollama'daki yerel model (varsayılan qwen3-vl:8b-instruct)

Belgelerin içeriği hiçbir zaman bilgisayardan çıkmaz.
Modeller .env ile değiştirilebilir:  DODI_LLM=...  DODI_EMBED=...
"""
import os
import json
import hashlib
import threading

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DATA_DIR = os.path.join(BASE_DIR, "dodi_data")          # her bilgisayara özel, git'e gitmez
KLASOR_DOSYASI = os.path.join(DATA_DIR, "belge_klasorleri.json")
DURUM_DOSYASI = os.path.join(DATA_DIR, "indeks_durumu.json")
DB_DIR = os.path.join(DATA_DIR, "vektor_db")

LLM_MODEL = os.getenv("DODI_LLM", "qwen3-vl:8b-instruct")
EMBED_MODEL = os.getenv("DODI_EMBED", "bge-m3")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

DESTEKLENEN = {".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md"}
ATLANAN_KLASORLER = {".git", ".venv", "venv", "node_modules", "__pycache__", ".cache", "dodi_data"}
MAX_DOSYA_MB = 50
PARCA_BOYU = 1000        # karakter
ORTUSME = 200            # parçalar arası örtüşme
BENZERLIK_ESIGI = 0.50   # bunun altındaki sonuçlar "alakasız" sayılır
OZET_TEK_SEFERDE = 20000 # bundan kısa belgeler tek seferde özetlenir

_kilit = threading.Lock()
_koleksiyon = None
_ollama = None


# ---------------------------------------------------------------- yardımcılar
class OllamaYok(Exception):
    pass


def _ollama_istemci():
    global _ollama
    if _ollama is None:
        import ollama
        _ollama = ollama.Client(host=OLLAMA_HOST)
    return _ollama


def _ollama_kontrol():
    try:
        _ollama_istemci().list()
    except Exception:
        raise OllamaYok(
            "Ollama çalışmıyor. https://ollama.com adresinden kur, sonra:\n"
            f"  ollama pull {EMBED_MODEL}\n  ollama pull {LLM_MODEL}"
        )


def _koleksiyon_al():
    global _koleksiyon
    if _koleksiyon is None:
        import chromadb
        from chromadb.config import Settings
        os.makedirs(DB_DIR, exist_ok=True)
        istemci = chromadb.PersistentClient(path=DB_DIR, settings=Settings(anonymized_telemetry=False))
        _koleksiyon = istemci.get_or_create_collection("belgeler", metadata={"hnsw:space": "cosine"})
    return _koleksiyon


def _json_oku(yol, varsayilan):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return varsayilan


def _json_yaz(yol, veri):
    os.makedirs(DATA_DIR, exist_ok=True)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    os.replace(gecici, yol)


def _kucuk(metin):
    """Türkçe uyumlu küçük harf (İ -> i, I -> ı)."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


# ---------------------------------------------------------------- klasör listesi
def klasorleri_getir():
    return _json_oku(KLASOR_DOSYASI, [])


def klasor_ekle(yol):
    yol = os.path.abspath(os.path.expanduser(yol))
    klasorler = klasorleri_getir()
    if yol not in klasorler:
        klasorler.append(yol)
        _json_yaz(KLASOR_DOSYASI, klasorler)
    return klasorler


def klasor_cikar(yol):
    klasorler = [k for k in klasorleri_getir() if k != yol]
    _json_yaz(KLASOR_DOSYASI, klasorler)
    # O klasördeki dosyaları indeksten de sil
    with _kilit:
        durum = _json_oku(DURUM_DOSYASI, {})
        silinecek = [d for d in durum if d == yol or d.startswith(yol + os.sep)]
        if silinecek:
            kol = _koleksiyon_al()
            for d in silinecek:
                kol.delete(where={"yol": d})
                durum.pop(d, None)
            _json_yaz(DURUM_DOSYASI, durum)
    return klasorler


def indeks_durumu():
    """{dosya_yolu: {"mtime", "boyut", "parca"}}"""
    return _json_oku(DURUM_DOSYASI, {})


# ---------------------------------------------------------------- metin çıkarma
def _metin_oku_txt(yol):
    for kodlama in ("utf-8", "cp1254", "latin-1"):   # cp1254 = Windows Türkçe
        try:
            with open(yol, "r", encoding=kodlama) as f:
                return [(f.read(), "")]
        except UnicodeDecodeError:
            continue
    return []


def _metin_oku_pdf(yol):
    from pypdf import PdfReader
    okuyucu = PdfReader(yol)
    return [(sayfa.extract_text() or "", f"s.{i}") for i, sayfa in enumerate(okuyucu.pages, 1)]


def _metin_oku_docx(yol):
    import docx
    belge = docx.Document(yol)
    satirlar = [p.text for p in belge.paragraphs]
    for tablo in belge.tables:
        for satir in tablo.rows:
            satirlar.append(" | ".join(h.text.strip() for h in satir.cells))
    return [("\n".join(satirlar), "")]


def _metin_oku_pptx(yol):
    from pptx import Presentation
    sunum = Presentation(yol)
    parcalar = []
    for i, slayt in enumerate(sunum.slides, 1):
        metinler = []
        for sekil in slayt.shapes:
            if sekil.has_text_frame:
                metinler.append(sekil.text_frame.text)
        if slayt.has_notes_slide:
            metinler.append(slayt.notes_slide.notes_text_frame.text)
        parcalar.append(("\n".join(metinler), f"slayt {i}"))
    return parcalar


def _metin_oku_xlsx(yol):
    from openpyxl import load_workbook
    kitap = load_workbook(yol, read_only=True, data_only=True)
    parcalar = []
    for sayfa in kitap.worksheets:
        satirlar = []
        for satir in sayfa.iter_rows(values_only=True):
            hucreler = [str(h) for h in satir if h is not None]
            if hucreler:
                satirlar.append(" | ".join(hucreler))
            if len(satirlar) >= 5000:
                break
        parcalar.append(("\n".join(satirlar), f"sayfa '{sayfa.title}'"))
    kitap.close()
    return parcalar


OKUYUCULAR = {
    ".pdf": _metin_oku_pdf, ".docx": _metin_oku_docx, ".pptx": _metin_oku_pptx,
    ".xlsx": _metin_oku_xlsx, ".txt": _metin_oku_txt, ".md": _metin_oku_txt,
}


def _parcala(metin):
    """Metni paragraf sınırlarına saygı göstererek ~PARCA_BOYU'luk, örtüşen parçalara böler."""
    metin = "\n".join(s.rstrip() for s in metin.splitlines())
    paragraflar = [p.strip() for p in metin.split("\n\n") if p.strip()]
    parcalar, mevcut = [], ""
    for p in paragraflar:
        while len(p) > PARCA_BOYU:                       # çok uzun paragrafı kes
            if mevcut:
                parcalar.append(mevcut); mevcut = ""
            parcalar.append(p[:PARCA_BOYU])
            p = p[PARCA_BOYU - ORTUSME:]
        if len(mevcut) + len(p) + 2 > PARCA_BOYU and mevcut:
            parcalar.append(mevcut)
            mevcut = mevcut[-ORTUSME:] + "\n\n" + p      # örtüşme
        else:
            mevcut = (mevcut + "\n\n" + p) if mevcut else p
    if mevcut.strip():
        parcalar.append(mevcut)
    return [p for p in parcalar if len(p.strip()) > 30]


def _gom(metinler):
    """Metinleri bge-m3 ile vektöre çevirir (32'lik gruplar halinde)."""
    vektorler = []
    for i in range(0, len(metinler), 32):
        cevap = _ollama_istemci().embed(model=EMBED_MODEL, input=metinler[i:i + 32])
        vektorler.extend(cevap["embeddings"])
    return vektorler


# ---------------------------------------------------------------- indeksleme
def _dosyalari_tara():
    bulunan = {}
    for klasor in klasorleri_getir():
        if not os.path.isdir(klasor):
            continue
        for kok, alt_klasorler, dosyalar in os.walk(klasor):
            alt_klasorler[:] = [a for a in alt_klasorler if a not in ATLANAN_KLASORLER and not a.startswith(".")]
            for ad in dosyalar:
                if ad.startswith("~$") or os.path.splitext(ad)[1].lower() not in DESTEKLENEN:
                    continue
                yol = os.path.join(kok, ad)
                try:
                    st = os.stat(yol)
                except OSError:
                    continue
                if st.st_size <= MAX_DOSYA_MB * 1024 * 1024:
                    bulunan[yol] = {"mtime": st.st_mtime, "boyut": st.st_size}
    return bulunan


def indeksle(ilerleme=None):
    """
    Klasörleri tarar; yeni/değişen dosyaları ekler, silinenleri çıkarır.
    ilerleme(sira, toplam, dosya_adi) her dosyada çağrılır.
    Sonuç: {"eklenen", "silinen", "degismeyen", "hatali": [(dosya, hata)], "parca"}
    """
    _ollama_kontrol()
    with _kilit:
        kol = _koleksiyon_al()
        durum = _json_oku(DURUM_DOSYASI, {})
        bulunan = _dosyalari_tara()
        sonuc = {"eklenen": 0, "silinen": 0, "degismeyen": 0, "hatali": [], "parca": 0}

        for yol in [d for d in durum if d not in bulunan]:          # silinmiş dosyalar
            kol.delete(where={"yol": yol}); durum.pop(yol); sonuc["silinen"] += 1

        yapilacak = [y for y, bilgi in bulunan.items()
                     if y not in durum or durum[y]["mtime"] != bilgi["mtime"] or durum[y]["boyut"] != bilgi["boyut"]]
        sonuc["degismeyen"] = len(bulunan) - len(yapilacak)

        for sira, yol in enumerate(yapilacak, 1):
            if ilerleme:
                ilerleme(sira, len(yapilacak), os.path.basename(yol))
            try:
                bolumler = OKUYUCULAR[os.path.splitext(yol)[1].lower()](yol)
                metinler, konumlar = [], []
                for metin, konum in bolumler:
                    for parca in _parcala(metin):
                        metinler.append(parca); konumlar.append(konum)
                kol.delete(where={"yol": yol})
                if metinler:
                    vektorler = _gom(metinler)
                    kimlik = hashlib.sha1(yol.encode("utf-8")).hexdigest()[:16]
                    kol.add(
                        ids=[f"{kimlik}_{i}" for i in range(len(metinler))],
                        embeddings=vektorler,
                        documents=metinler,
                        metadatas=[{"yol": yol, "dosya": os.path.basename(yol), "konum": k, "sira": i}
                                   for i, k in enumerate(konumlar)],
                    )
                durum[yol] = {**bulunan[yol], "parca": len(metinler)}
                sonuc["eklenen"] += 1
                if sira % 10 == 0:
                    _json_yaz(DURUM_DOSYASI, durum)               # ara kayıt
            except OllamaYok:
                raise
            except Exception as e:
                sonuc["hatali"].append((os.path.basename(yol), str(e)[:120]))

        _json_yaz(DURUM_DOSYASI, durum)
        sonuc["parca"] = kol.count()
        return sonuc


# ---------------------------------------------------------------- arama ve cevap
def ara(soru, k=6):
    """En alakalı parçaları döndürür: [{"metin", "dosya", "yol", "konum", "skor"}]"""
    if not indeks_durumu():
        return []
    kol = _koleksiyon_al()
    if kol.count() == 0:
        return []
    vektor = _gom([soru])[0]
    s = kol.query(query_embeddings=[vektor], n_results=min(k, kol.count()))
    return [{"metin": m, "dosya": md["dosya"], "yol": md["yol"], "konum": md.get("konum", ""), "skor": 1 - d}
            for m, md, d in zip(s["documents"][0], s["metadatas"][0], s["distances"][0])]


SISTEM_TALIMATI = """Sen Dodi'sin: kullanıcının kişisel belge asistanı.
SADECE aşağıda verilen belge parçalarındaki bilgileri kullan. Kendi genel bilgini KULLANMA.
Cevap belgelerde yoksa açıkça "Belgelerinde bununla ilgili bir bilgi bulamadım." de.
Kullandığın bilginin yanına kaynak numarasını [1], [2] şeklinde yaz.
Soru hangi dildeyse o dilde, kısa ve net cevap ver."""


def _sohbet(mesajlar, num_ctx=8192):
    cevap = _ollama_istemci().chat(model=LLM_MODEL, messages=mesajlar,
                                   options={"temperature": 0.2, "num_ctx": num_ctx})
    return cevap["message"]["content"].strip()


def _kaynak_listesi(sonuclar):
    goruldu, satirlar = set(), []
    for s in sonuclar:
        etiket = s["dosya"] + (f" ({s['konum']})" if s["konum"] else "")
        if etiket not in goruldu:
            goruldu.add(etiket); satirlar.append("• " + etiket)
    return "\n".join(satirlar)


def belgelerden_cevapla(soru, sonuclar=None):
    _ollama_kontrol()
    if sonuclar is None:
        sonuclar = ara(soru)
    sonuclar = [s for s in sonuclar if s["skor"] >= BENZERLIK_ESIGI * 0.8]
    if not sonuclar:
        return "Belgelerinde bununla ilgili bir bilgi bulamadım. (Belgeler sekmesinden klasör ekleyip indeksleyebilirsin.)"
    baglam = "\n\n".join(
        f"[{i}] ({s['dosya']}{', ' + s['konum'] if s['konum'] else ''})\n{s['metin']}"
        for i, s in enumerate(sonuclar, 1))
    cevap = _sohbet([
        {"role": "system", "content": SISTEM_TALIMATI},
        {"role": "user", "content": f"BELGE PARÇALARI:\n{baglam}\n\nSORU: {soru}"},
    ])
    return f"{cevap}\n\n📚 Kaynaklar:\n{_kaynak_listesi(sonuclar)}"


def dosya_bul(soru):
    """Soruda adı geçen indekslenmiş dosyayı bulur (ör. 'dreamer_v3.pdf'yi özetle -> dreamer_v3)."""
    soru_k = _kucuk(soru)
    en_iyi, en_uzun = None, 0
    for yol in indeks_durumu():
        ad = _kucuk(os.path.splitext(os.path.basename(yol))[0])
        adaylar = {ad, ad.replace("_", " "), ad.replace("-", " ")}
        for a in adaylar:
            if len(a) >= 3 and a in soru_k and len(a) > en_uzun:
                en_iyi, en_uzun = yol, len(a)
    return en_iyi


def dosyayi_ozetle(yol, istek="Bu belgeyi özetle."):
    """Tüm belgeyi özetler. Uzun belgelerde önce bölüm bölüm, sonra genel özet (map-reduce)."""
    _ollama_kontrol()
    kol = _koleksiyon_al()
    veri = kol.get(where={"yol": yol}, include=["documents", "metadatas"])
    parcalar = [m for _, m in sorted(zip([md["sira"] for md in veri["metadatas"]], veri["documents"]))]
    if not parcalar:
        return "Bu dosyadan metin çıkarılamadı (taranmış/görsel PDF olabilir)."
    ad = os.path.basename(yol)
    talimat = ("Sen Dodi'sin. Sadece verilen metne dayanarak, kullanıcının isteğine göre Türkçe özet yaz. "
               "Önemli noktaları madde madde ver (en fazla ~12 madde), aynı bilgiyi tekrar etme. "
               "Metinde olmayan bilgi ekleme. Sonda ek öneri veya soru sorma.")

    # Örtüşmeyi atıp metni birleştir
    tam_metin = parcalar[0] + "".join("\n" + p[ORTUSME:] for p in parcalar[1:])
    if len(tam_metin) <= OZET_TEK_SEFERDE:
        ozet = _sohbet([{"role": "system", "content": talimat},
                        {"role": "user", "content": f"BELGE: {ad}\n\n{tam_metin}\n\nİSTEK: {istek}"}], num_ctx=12288)
    else:
        bolum_ozetleri = []
        for i in range(0, len(tam_metin), OZET_TEK_SEFERDE):
            bolum = tam_metin[i:i + OZET_TEK_SEFERDE]
            bolum_ozetleri.append(_sohbet([
                {"role": "system", "content": talimat},
                {"role": "user", "content": f"BELGE: {ad} (bölüm {len(bolum_ozetleri) + 1})\n\n{bolum}\n\n"
                                            "Bu bölümün önemli noktalarını kısaca maddele."}], num_ctx=12288))
        ozet = _sohbet([
            {"role": "system", "content": talimat},
            {"role": "user", "content": f"BELGE: {ad}\nBölüm özetleri:\n\n" + "\n\n".join(bolum_ozetleri)
                                        + f"\n\nİSTEK: {istek}\nBunları tekrarsız, kısa ve düzenli tek bir özette birleştir."}])
    return f"{ozet}\n\n📚 Kaynak: {ad}"
