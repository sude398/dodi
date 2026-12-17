"""Günlük (log) kaydı: konsola ve dodi_data/dodi.log dosyasına (1 MB'dan büyüyünce döner, 3 yedek)."""
import logging
import logging.handlers
import os

BICIM = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def kur(veri_dizini, seviye=None):
    seviye = seviye or os.getenv("DODI_LOG", "INFO").upper()
    kok = logging.getLogger()
    if any(getattr(h, "_dodi", False) for h in kok.handlers):
        return
    kok.setLevel(seviye)
    konsol = logging.StreamHandler()
    konsol.setFormatter(logging.Formatter("[Dodi] %(levelname)s %(name)s: %(message)s"))
    konsol._dodi = True
    kok.addHandler(konsol)
    try:
        os.makedirs(veri_dizini, exist_ok=True)
        dosya = logging.handlers.RotatingFileHandler(os.path.join(veri_dizini, "dodi.log"), maxBytes=1_000_000,
                                                     backupCount=3, encoding="utf-8")
        dosya.setFormatter(logging.Formatter(BICIM))
        dosya._dodi = True
        kok.addHandler(dosya)
    except OSError:
        pass
    for gurultulu in ("httpx", "httpcore", "urllib3", "chromadb", "googleapiclient", "faster_whisper"):
        logging.getLogger(gurultulu).setLevel(logging.WARNING)
