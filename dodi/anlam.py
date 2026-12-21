"""
Anlam katmanı: mesajın NİYETİNİ kelimelerden değil anlamdan bulur (yerel, internete gitmez).

1. Mesaj bge-m3 ile vektöre çevrilir ve dodi/niyet_ornekleri.py'deki örnek cümlelerle karşılaştırılır. Her niyetin
   puanı en yakın iki örneğinin ortalamasıdır.
2. Birinci niyet açık farkla öndeyse karar budur (~30 ms).
3. Fark küçükse yerel model ilk dört aday ve "soru" arasından seçer (~0,2 sn).
4. Hiçbir niyet yeterince yakın değilse (çoğu bilgi sorusu böyledir) model çağrılmaz, karar "soru"dur.
5. Ollama kapalıysa ya da bir hata olursa karar None'dır.
"soru" ve None için niyetler.py eski kurallarla (belge araması dahil) devam eder: anlam katmanı yalnızca bir EYLEMDEN
emin olduğunda kuralları geçersiz kılar. Bilgi sorularında kurallar zaten iyi (degerlendirme/SONUC.md).

degerlendirme/niyet_seti.py ile ölçüldü (örneklerden bağımsız 87 cümle): kurallar %49, yalnız vektör %87,
vektör + model %95. Ölçüm: `python -m degerlendirme.niyet`.
"""
import hashlib
import json
import logging
import os
import threading
from dataclasses import dataclass

import numpy as np

from dodi import rag
from dodi.niyet_ornekleri import NIYETLER, TANIMLAR

log = logging.getLogger(__name__)

ACIK = os.getenv("DODI_ANLAM", "1") != "0"     # DODI_ANLAM=0: yalnızca eski kurallar
EN_YAKIN = 2               # niyet puanı = en yakın kaç örneğin ortalaması
FARK_ESIGI = 0.06          # birinci ile ikinci arasındaki fark bundan küçükse model karar verir
PUAN_ESIGI = 0.60          # birincinin puanı bundan düşükse de model karar verir
ALT_ESIK = 0.50            # birincinin puanı bundan da düşükse hiçbir niyete yakın değil: "soru" (model çağrılmaz)
ADAY_SAYISI = 4

_kilit = threading.Lock()
_vektorler = None          # (etiketler: np.array[str], matris: np.array[n, d])


@dataclass
class Karar:
    niyet: str
    puan: float
    fark: float
    kaynak: str            # "vektör" | "model"
    adaylar: list          # [(niyet, puan)] ilk ADAY_SAYISI


def _imza():
    veri = json.dumps([rag.EMBED_MODEL, NIYETLER], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(veri.encode("utf-8")).hexdigest()[:16]


def _onbellek_yolu():
    return os.path.join(rag.DATA_DIR, "niyet_vektorleri.npz")


def _normalle(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def hazirla():
    """Örnek vektörlerini yükler; örnekler ya da model değiştiyse yeniden hesaplar (~10 sn, bir kez)."""
    global _vektorler
    with _kilit:
        if _vektorler is not None:
            return _vektorler
        imza, yol = _imza(), _onbellek_yolu()
        try:
            with np.load(yol, allow_pickle=False) as f:
                if str(f["imza"]) == imza:
                    _vektorler = (f["etiketler"], f["matris"])
                    return _vektorler
        except (OSError, KeyError, ValueError):
            pass
        etiketler, cumleler = [], []
        for niyet, ornekler in NIYETLER.items():
            for c in ornekler:
                etiketler.append(niyet)
                cumleler.append(c)
        matris = _normalle(rag._gom(cumleler))
        etiketler = np.array(etiketler)
        try:
            os.makedirs(os.path.dirname(yol), exist_ok=True)
            np.savez(yol, imza=np.array(imza), etiketler=etiketler, matris=matris)
        except OSError:
            log.warning("Niyet vektörleri kaydedilemedi", exc_info=True)
        _vektorler = (etiketler, matris)
        return _vektorler


def sifirla():
    """Testler için: bellekteki vektörleri unut."""
    global _vektorler
    with _kilit:
        _vektorler = None


def sirala(metin):
    """[(niyet, puan)] en yüksekten başlayarak."""
    etiketler, matris = hazirla()
    benzerlik = matris @ _normalle(rag._gom([metin])[0])
    puanlar = {}
    for niyet in NIYETLER:
        s = np.sort(benzerlik[etiketler == niyet])[::-1][:EN_YAKIN]
        puanlar[niyet] = float(s.mean())
    return sorted(puanlar.items(), key=lambda kv: -kv[1])


_TALIMAT = ("Classify the user's message (Turkish or English) into exactly one intent. Pick by what the user wants "
            "done, not by shared words. A question whose answer is a fact (from documents or general knowledge) is "
            "'soru' even if it mentions advice, a file, notes, a date or the past. Choose another intent only if the user "
            "clearly asks for that action. Intents:\n")


def modele_sor(metin, adaylar):
    """Yerel model adaylardan birini seçer (JSON şemasıyla, yalnızca aday adları geçerli)."""
    sema = {"type": "object", "properties": {"niyet": {"type": "string", "enum": adaylar}}, "required": ["niyet"]}
    liste = "\n".join(f"- {a}: {TANIMLAR[a]}" for a in adaylar)
    cevap = rag._ollama_istemci().chat(
        model=rag.LLM_MODEL, keep_alive=rag.KEEP_ALIVE, format=sema, **rag._dusunme_ayari(),
        options={"temperature": 0, "num_predict": 30, "num_ctx": rag.BAGLAM},   # aynı bağlam: model yeniden yüklenmesin
        messages=[{"role": "system", "content": _TALIMAT + liste}, {"role": "user", "content": metin}])
    niyet = json.loads(cevap["message"]["content"])["niyet"]
    return niyet if niyet in adaylar else adaylar[0]


def karar(metin):
    """Karar ya da None (anlam katmanı kapalı/çalışmıyor: kurallar karar verir)."""
    if not ACIK or not metin.strip():
        return None
    try:
        sira = sirala(metin)
    except Exception:
        log.warning("Anlam katmanı çalışmadı; kurallar kullanılıyor", exc_info=True)
        return None
    (birinci, puan), (_, ikinci) = sira[0], sira[1]
    adaylar = sira[:ADAY_SAYISI]
    if puan - ikinci >= FARK_ESIGI and puan >= PUAN_ESIGI:
        k = Karar(birinci, puan, puan - ikinci, "vektör", adaylar)
    elif puan < ALT_ESIK:
        k = Karar("soru", dict(sira)["soru"], puan - ikinci, "eşik", adaylar)
    else:
        secenekler = [a for a, _ in adaylar] + ([] if any(a == "soru" for a, _ in adaylar) else ["soru"])
        try:
            secilen = modele_sor(metin, secenekler)
        except Exception:
            log.warning("Niyet için model cevap vermedi; vektörün birincisi alınıyor", exc_info=True)
            secilen = birinci
        k = Karar(secilen, dict(sira)[secilen], puan - ikinci, "model", adaylar)
    log.info("Niyet: %s (%s, puan %.2f, fark %.2f) adaylar: %s", k.niyet, k.kaynak, k.puan, k.fark,
             ", ".join(f"{a} {p:.2f}" for a, p in adaylar))
    return k


# ---------------------------------------------------------------- içerik çıkarma (not, hafıza)
_ICERIK_TALIMAT = {
    "not_ekle": "The user asks to save a note. Return only the text to be noted, exactly as written, without the "
                "request words (e.g. 'take a note', 'bir kenara yaz'). Empty string if there is nothing to note.",
    "hafiza_ekle": "The user asks the assistant to remember a fact about them. Return only that fact, exactly as "
                   "written, without the request words (e.g. 'remember', 'aklında tut'). Empty string if none.",
}


def icerik_cikar(metin, niyet):
    """"bunu bir kenara yaz, anahtar komşuda" → "anahtar komşuda". Kurallar metni ayıklayamadığında kullanılır.
    Model metinde olmayan bir şey yazarsa (ör. çeviri) None döner."""
    try:
        cevap = rag._ollama_istemci().chat(
            model=rag.LLM_MODEL, keep_alive=rag.KEEP_ALIVE, **rag._dusunme_ayari(),
            format={"type": "object", "properties": {"metin": {"type": "string"}}, "required": ["metin"]},
            options={"temperature": 0, "num_predict": 200, "num_ctx": rag.BAGLAM},
            messages=[{"role": "system", "content": _ICERIK_TALIMAT[niyet]}, {"role": "user", "content": metin}])
        cikan = json.loads(cevap["message"]["content"])["metin"].strip(" .,:;-–\"'")
    except Exception:
        log.warning("İçerik çıkarılamadı", exc_info=True)
        return None
    if len(cikan) < 2:
        return None
    kucuk = rag._kucuk(metin)
    kelimeler = [w for w in rag._kucuk(cikan).split() if len(w) >= 3]
    if kelimeler and sum(w in kucuk for w in kelimeler) / len(kelimeler) < 0.8:
        return None                                    # metinde geçmeyen kelimeler: uydurmuş
    return cikan
