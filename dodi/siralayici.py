"""
Yeniden sıralayıcı (reranker): aramanın bulduğu 20 parçayı soruyla birlikte tek tek okuyup en ilgili 6'yı öne alır.

Arama (rag.ara) soruyu ve parçayı ayrı ayrı vektöre çevirir; bu model ikisini birlikte okuduğu için daha isabetlidir ama
yavaştır, o yüzden yalnızca adaylara bakar. Model: mMARCO MiniLM (Apache-2.0, 131 MB), işlemcide çalışır: ekran kartında
yer kaplamaz. Soru başına ~0,25 sn. Ölçüm: degerlendirme/ARAMA.md. İnternete yalnızca indirirken bağlanılır.

Model kurulumda ya da ⚙ Ayarlar'dan iner: `python -m dodi.siralayici`. İnmemişse, kapalıysa ya da hata verirse
aramanın kendi sırası kullanılır. DODI_SIRALAYICI=0 kapatır.
"""
import hashlib
import logging
import os
import threading
import urllib.request

from dodi import saglik, yollar  # noqa: F401  (yollar: .env yüklenir)

log = logging.getLogger(__name__)

MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
SURUM = "1427fd652930e4ba29e8149678df786c240d8825"
DOSYALAR = {   # yerel ad: (depodaki yol, sha256)
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b"),
    "tokenizer.json": ("tokenizer.json", "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626"),
}
KLASOR = saglik.siralayici_klasoru()
BOYUT_MB = 131
ADAY = 20                 # yeniden okunan parça
GRUP = 5                  # birlikte işlenen parça: boyları yakın olanlar, boşuna dolgu hesaplanmasın
EN_FAZLA_TOKEN = 512
KORUNAN = 2               # aramanın ilk 2 parçası hep modele gider: sıralayıcı düz yazıyla eğitildi, Excel satırlarını tanımıyor
ACIK = os.getenv("DODI_SIRALAYICI", "1") != "0"

_kilit = threading.Lock()
_model = None             # (oturum, tokenizer, girdi adları)


def indirildi_mi():
    return all(os.path.exists(os.path.join(KLASOR, ad)) for ad in DOSYALAR)


def acik_mi():
    from dodi import ayarlar
    return ACIK and indirildi_mi() and ayarlar.al("siralayici", True) is not False


def indir(ilerleme=None):
    """Eksik dosyaları indirir; sha256 tutmazsa dosya kullanılmaz. ilerleme(yüzde)."""
    os.makedirs(KLASOR, exist_ok=True)
    inen = 0
    for ad, (uzak, ozet) in DOSYALAR.items():
        hedef = os.path.join(KLASOR, ad)
        if os.path.exists(hedef):
            inen += os.path.getsize(hedef)
            continue
        gecici, h = hedef + ".tmp", hashlib.sha256()
        with urllib.request.urlopen(f"https://huggingface.co/{MODEL}/resolve/{SURUM}/{uzak}", timeout=60) as c, \
                open(gecici, "wb") as f:
            while parca := c.read(1 << 20):
                f.write(parca)
                h.update(parca)
                inen += len(parca)
                if ilerleme:
                    ilerleme(min(99, round(100 * inen / (BOYUT_MB * 1e6 * 1.05))))
        if h.hexdigest() != ozet:
            os.remove(gecici)
            raise OSError(f"{ad}: indirilen dosya bozuk (sha256 tutmuyor)")
        os.replace(gecici, hedef)


def _yukle():
    global _model
    with _kilit:
        if _model is None:
            import onnxruntime as ort
            from tokenizers import Tokenizer
            ayar = ort.SessionOptions()
            ayar.intra_op_num_threads = max(1, min(6, (os.cpu_count() or 2) // 2))   # bilgisayar kullanılabilir kalsın
            oturum = ort.InferenceSession(os.path.join(KLASOR, "model.onnx"), ayar, providers=["CPUExecutionProvider"])
            tok = Tokenizer.from_file(os.path.join(KLASOR, "tokenizer.json"))
            tok.enable_truncation(EN_FAZLA_TOKEN, strategy="only_second")            # soru kesilmez, parça kesilir
            tok.enable_padding(pad_id=1, pad_token="<pad>")
            _model = (oturum, tok, {g.name for g in oturum.get_inputs()})
        return _model


def puanla(soru, metinler):
    """Her metnin soruyla ilgisi (yüksek = ilgili). Puanlar yalnızca aynı soru içinde karşılaştırılır."""
    import numpy as np
    oturum, tok, girdiler = _yukle()
    sira = sorted(range(len(metinler)), key=lambda i: len(metinler[i]))
    puanlar = [0.0] * len(metinler)
    for b in range(0, len(sira), GRUP):
        grup = sira[b:b + GRUP]
        kod = tok.encode_batch([(soru[:1000], metinler[i]) for i in grup])
        g = {"input_ids": np.array([k.ids for k in kod], dtype=np.int64),
             "attention_mask": np.array([k.attention_mask for k in kod], dtype=np.int64)}
        if "token_type_ids" in girdiler:
            g["token_type_ids"] = np.zeros_like(g["input_ids"])
        for i, p in zip(grup, oturum.run(None, g)[0].reshape(-1)):
            puanlar[i] = float(p)
    return puanlar


def sira(puanlar, k):
    """Puana göre parça numaraları; aramanın ilk KORUNAN parçası ilk k'nin dışına düştüyse k'nin sonuna alınır."""
    s = sorted(range(len(puanlar)), key=lambda i: -puanlar[i])
    dusen = [i for i in range(min(KORUNAN, len(s), k)) if i not in s[:k]]
    if not dusen:
        return s
    ilk = s[:k]
    while len(ilk) > k - len(dusen):                      # yer açılırken korunan parçalar çıkarılmaz
        ilk.remove(next(i for i in reversed(ilk) if i >= KORUNAN))
    return ilk + dusen + [i for i in s if i not in ilk and i not in dusen]


def sirala(soru, parcalar, k):
    """Parçaları ([{"metin", ...}]) ilgiye göre dizer; ilk k'si kullanılacak. Hata olursa sıra olduğu gibi kalır."""
    if len(parcalar) < 2:
        return parcalar
    try:
        puanlar = puanla(soru, [p["metin"] for p in parcalar])
    except Exception:
        log.warning("Yeniden sıralayıcı çalışmadı; aramanın sırası kullanılıyor", exc_info=True)
        return parcalar
    return [parcalar[i] for i in sira(puanlar, k)]


def isit():
    """Modeli önceden yükler (~1 sn): ilk belge sorusu beklemesin."""
    if acik_mi():
        try:
            _yukle()
        except Exception:
            log.warning("Yeniden sıralayıcı yüklenemedi", exc_info=True)


if __name__ == "__main__":
    indir(lambda y: print(f"\r  %{y}", end="", flush=True))
    print("\r  ✓ " + KLASOR)
