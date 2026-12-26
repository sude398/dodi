"""Kullanıcı ayarları: dodi_data/ayarlar.json (her bilgisayara özel, git'e gitmez).

Anahtarlar:
  dil              "otomatik" | "tr" | "en"   (Dodi'nin konuşma dili; otomatik = her mesajın diline göre)
  hey_dodi         bool                       ("Hey Dodi" açılışta dinlesin mi)
  olcek            0.8–2.0                    (arayüz yakınlaştırması)
  siralayici       bool                       (belge aramasında yeniden sıralama; yoksa açık)
  kurulum_tamam    bool                       (ilk açılış penceresi gösterildi mi)
Gizli anahtarlar (GROQ_API_KEY ...) burada değil, .env'de durur: env_yaz().
"""
import json
import os
import threading

from dodi.yollar import KOK

VARSAYILAN = {"dil": "otomatik", "kurulum_tamam": False}    # hey_dodi yoksa .env DODI_HEY_DODI geçerli
_kilit = threading.Lock()


def _yol():
    from dodi import rag                       # testler rag.veri_dizinini_ayarla ile kendi klasörünü verir
    return os.path.join(rag.DATA_DIR, "ayarlar.json")


def hepsi():
    try:
        with open(_yol(), encoding="utf-8") as f:
            return {**VARSAYILAN, **json.load(f)}
    except (OSError, ValueError):
        return dict(VARSAYILAN)


def al(anahtar, varsayilan=None):
    deger = hepsi().get(anahtar)
    return varsayilan if deger is None else deger


def kaydet(**degerler):
    with _kilit:
        yol = _yol()
        try:
            with open(yol, encoding="utf-8") as f:
                mevcut = json.load(f)
        except (OSError, ValueError):
            mevcut = {}
        mevcut.update(degerler)
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        with open(yol + ".tmp", "w", encoding="utf-8") as f:
            json.dump(mevcut, f, ensure_ascii=False, indent=2)
        os.replace(yol + ".tmp", yol)


# ---------------------------------------------------------------- .env
ENV_YOLU = os.path.join(KOK, ".env")


def env_yaz(anahtar, deger, yol=None):
    """.env'de bir satırı yazar/günceller (diğer satırlar ve yorumlar korunur) ve bu oturuma da yükler."""
    yol = yol or ENV_YOLU
    try:
        with open(yol, encoding="utf-8") as f:
            satirlar = f.read().splitlines()
    except OSError:
        satirlar = []
    yeni, bulundu = f"{anahtar}={deger}", False
    for i, s in enumerate(satirlar):
        if s.split("=", 1)[0].strip() == anahtar:
            satirlar[i], bulundu = yeni, True
    if not bulundu:
        satirlar.append(yeni)
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(satirlar) + "\n")
    if os.name != "nt":
        os.chmod(yol, 0o600)
    os.environ[anahtar] = deger
