"""
Dodi'nin sesi: konuşmayı yazıya çevirme (Whisper) ve cevabı seslendirme (Piper). İkisi de yerel çalışır.

- Kayıt: Linux'ta pw-record / arecord (PortAudio gerekmez), Windows'ta sounddevice.
- Yazıya çevirme: faster-whisper, işlemcide (int8); ekran kartı Ollama'ya kalsın.
  Model ilk kullanımda indirilir (small ≈ 480 MB). .env: DODI_WHISPER=base|small|medium
  Dil: ayar "otomatik"se konuşmanın dili algılanır (Türkçe ya da İngilizce), değilse ayardaki dil kullanılır.
- Seslendirme: Piper; metnin diline göre Türkçe (tr_TR-dfki-medium) ya da İngilizce (en_US-lessac-medium) ses.
  Her ses ≈ 60 MB, ilk kullanımda dodi_data/sesler'e indirilir. .env: DODI_SES=..., DODI_SES_EN=...
- Çalma: Linux'ta pw-play / aplay, Windows'ta winsound (Python ile gelir).
"""
import os
import re
import sys
import time
import wave
import shutil
import tempfile
import threading
import subprocess

import logging

from dodi import rag, dil

log = logging.getLogger(__name__)

IS_WINDOWS = sys.platform.startswith("win")
WHISPER_MODEL = os.getenv("DODI_WHISPER", "small")
SES_ADI = os.getenv("DODI_SES", "tr_TR-dfki-medium")              # Türkçe ses
SES_ADLARI = {"tr": SES_ADI, "en": os.getenv("DODI_SES_EN", "en_US-lessac-medium")}
ORNEKLEME = 16000          # Whisper 16 kHz mono ister
EN_UZUN_KAYIT = 60         # saniye

_whisper = None
_sesler = {}               # dil → PiperVoice
_yukleme_kilidi = threading.Lock()
_calan = None              # Linux'ta çalan pw-play süreci
_konusma_bitis = 0.0       # Windows'ta çalan sesin bitiş zamanı (süreç yok)
IPUCU = "Dodi, belgelerim, takvim, mail, hatırlat, not al, özetle."
IPUCLAR = {"tr": IPUCU, "en": "Dodi, my documents, calendar, email, remind me, take a note, summarize."}


# ---------------------------------------------------------------- kayıt
class Kaydedici:
    """baslat() ile kayda başlar, bitir() ile durdurup wav dosyasının yolunu döner."""

    def __init__(self):
        self.yol = None
        self._surec = None
        self._akis = None
        self._kareler = []
        self._baslangic = 0

    @staticmethod
    def linux_komutu(yol):
        if shutil.which("pw-record"):
            return ["pw-record", "--rate", str(ORNEKLEME), "--channels", "1", "--format", "s16", yol]
        if shutil.which("parecord"):
            return ["parecord", "--rate", str(ORNEKLEME), "--channels", "1", "--format", "s16le",
                    "--file-format=wav", yol]
        if shutil.which("arecord"):
            return ["arecord", "-q", "-f", "S16_LE", "-r", str(ORNEKLEME), "-c", "1", yol]
        return None

    def baslat(self):
        fd, self.yol = tempfile.mkstemp(prefix="dodi_kayit_", suffix=".wav")
        os.close(fd)
        self._baslangic = time.monotonic()
        if IS_WINDOWS:
            import sounddevice as sd
            self._kareler = []
            self._akis = sd.InputStream(samplerate=ORNEKLEME, channels=1, dtype="int16",
                                        callback=lambda veri, *_: self._kareler.append(veri.copy()))
            self._akis.start()
        else:
            komut = self.linux_komutu(self.yol)
            if not komut:
                raise RuntimeError("Ses kaydı için pw-record ya da arecord bulunamadı (sudo apt install pipewire-bin).")
            self._surec = subprocess.Popen(komut, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def sure(self):
        return time.monotonic() - self._baslangic

    def bitir(self):
        if IS_WINDOWS and self._akis:
            self._akis.stop(); self._akis.close()
            import numpy as np
            veri = np.concatenate(self._kareler) if self._kareler else np.zeros((0, 1), dtype="int16")
            with wave.open(self.yol, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(ORNEKLEME)
                w.writeframes(veri.tobytes())
        elif self._surec:
            self._surec.terminate()
            try:
                self._surec.wait(3)
            except subprocess.TimeoutExpired:
                self._surec.kill()
            if self._surec.returncode not in (0, -15, 1) and not os.path.getsize(self.yol):
                hata = self._surec.stderr.read().decode(errors="replace")[:200]
                raise RuntimeError(f"Kayıt başarısız: {hata}")
        return self.yol


# ---------------------------------------------------------------- yazıya çevirme
def _whisper_al():
    global _whisper
    with _yukleme_kilidi:
        if _whisper is None:
            from faster_whisper import WhisperModel
            _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8",
                                    cpu_threads=max(2, (os.cpu_count() or 4) // 2))
    return _whisper


def isit():
    """Modelleri arka planda yükler (ilk kullanımda indirir); ilk konuşma beklemesin."""
    try:
        _whisper_al()
        _ses_al("en" if dil.secili() == "en" else "tr")
    except Exception as e:
        log.warning("Ses modelleri yüklenemedi: %s", e)


def wav_oku(yol):
    """WAV'ı 16 kHz mono float32 diziye çevirir (faster-whisper'ın av bağımlılığına gerek kalmaz)."""
    import numpy as np
    with wave.open(yol, "rb") as w:
        kanal, genislik, hiz = w.getnchannels(), w.getsampwidth(), w.getframerate()
        ham = w.readframes(w.getnframes())
    if genislik != 2:
        raise ValueError("Sadece 16 bit WAV destekleniyor.")
    veri = np.frombuffer(ham, dtype="<i2").astype(np.float32) / 32768.0
    if kanal > 1:
        veri = veri.reshape(-1, kanal).mean(axis=1)
    if hiz != ORNEKLEME and len(veri):
        hedef = int(len(veri) * ORNEKLEME / hiz)
        veri = np.interp(np.linspace(0, len(veri) - 1, hedef), np.arange(len(veri)), veri).astype(np.float32)
    return veri


def gurultu_mu(wav_yolu):
    """Kayıt baştan sona tam ölçekli gürültüyse (yanlış ya da arızalı mikrofon girişi) True."""
    import numpy as np
    veri = wav_oku(wav_yolu)
    return len(veri) > ORNEKLEME // 2 and float(np.abs(veri).mean()) > 0.3


def konusma_dili(veri, model=None):
    """Kaydın dili: ayar sabitse o; otomatikse Whisper'ın algıladığı (yalnızca Türkçe ya da İngilizce)."""
    secili = dil.secili()
    if secili in dil.DILLER:
        return secili
    try:
        _, _, olasiliklar = (model or _whisper_al()).detect_language(veri, vad_filter=True)
    except Exception as e:
        log.warning("Dil algılanamadı (%s); Türkçe varsayıldı", e)
        return "tr"
    p = dict(olasiliklar)
    if max(p.get("en", 0), p.get("tr", 0)) < 0.05:     # ikisi de değil (gürültü, başka dil): konuşmanın dili
        return dil.su_an()
    return "en" if p.get("en", 0) > p.get("tr", 0) else "tr"


def yaziya_cevir(wav_yolu, dil_kodu=None):
    """Kaydı yazıya çevirir. Konuşma yoksa boş metin döner. dil_kodu verilmezse algılanır."""
    veri = wav_oku(wav_yolu)
    d = dil_kodu or konusma_dili(veri)
    segmentler, _ = _whisper_al().transcribe(
        veri, language=d, beam_size=5, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        initial_prompt=IPUCLAR[d])
    return " ".join(s.text.strip() for s in segmentler).strip()


# ---------------------------------------------------------------- seslendirme
def _ses_dosyalari(dil_kodu="tr"):
    klasor = os.path.join(rag.DATA_DIR, "sesler")
    return klasor, os.path.join(klasor, SES_ADLARI[dil_kodu] + ".onnx")


def _ses_indir(dil_kodu="tr"):
    """Piper sesini Hugging Face'teki resmi rhasspy/piper-voices deposundan indirir."""
    import requests
    ad = SES_ADLARI[dil_kodu]
    klasor, onnx = _ses_dosyalari(dil_kodu)
    os.makedirs(klasor, exist_ok=True)
    bolge, isim, kalite = re.match(r"([a-z]{2}_[A-Z]{2})-(.+)-(\w+)$", ad).groups()
    taban = (f"https://huggingface.co/rhasspy/piper-voices/resolve/main/"
             f"{bolge.split('_')[0]}/{bolge}/{isim}/{kalite}/{ad}")
    for uzanti in (".onnx.json", ".onnx"):
        hedef = os.path.join(klasor, ad + uzanti)
        if os.path.exists(hedef):
            continue
        with requests.get(taban + uzanti, stream=True, timeout=60) as c:
            c.raise_for_status()
            with open(hedef + ".part", "wb") as f:
                for parca in c.iter_content(1 << 16):
                    f.write(parca)
        os.replace(hedef + ".part", hedef)
    return onnx


def _ses_al(dil_kodu="tr"):
    with _yukleme_kilidi:
        if dil_kodu not in _sesler:
            _, onnx = _ses_dosyalari(dil_kodu)
            if not (os.path.exists(onnx) and os.path.exists(onnx + ".json")):
                onnx = _ses_indir(dil_kodu)
            from piper import PiperVoice
            _sesler[dil_kodu] = PiperVoice.load(onnx)
    return _sesler[dil_kodu]


# Emoji ve simgeler (⏰ ↗ ✅ ☀️ 🗓 ...); "•" (U+2022) ve harfler dışarıda kalır
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u25A0-\u27BF\u2B00-\u2BFF"
                    "\uFE0F\u200D]")


def okunacak_metin(metin):
    """Cevabı sesli okumaya hazırlar: kaynak listesi, [1] atıfları, emoji ve markdown işaretleri atılır."""
    metin = re.split(r"\n\s*📚 ", metin)[0]
    metin = re.sub(r"\[\d+(?:,\s*\d+)*\]", "", metin)
    metin = re.sub(r"https?://\S+", "link" if dil.algila(metin) == "en" else "bağlantı", metin)
    metin = _EMOJI.sub("", metin)
    metin = re.sub(r"[*_`#>]+", "", metin)
    metin = re.sub(r"^\s*[-•]\s*", "", metin, flags=re.M)
    metin = re.sub(r"\n{2,}", ".\n", metin)
    return re.sub(r"[ \t]+", " ", metin).strip()


def seslendir_dosyaya(metin, yol, dil_kodu=None):
    """Metni WAV'a seslendirir; ses metnin diline göre seçilir (Türkçe metin Türkçe sesle)."""
    d = dil_kodu or dil.algila(metin, dil.su_an())
    with wave.open(yol, "wb") as w:
        _ses_al(d).synthesize_wav(metin, w)
    return yol


def sustur():
    """Çalan sesi durdurur."""
    global _calan, _konusma_bitis
    if IS_WINDOWS:
        import winsound
        winsound.PlaySound(None, winsound.SND_PURGE)
        _konusma_bitis = 0.0
    elif _calan and _calan.poll() is None:
        _calan.terminate()
    _calan = None


def konusuyor():
    """Dodi şu an sesli cevap çalıyor mu? ("Hey Dodi" kendi sesiyle uyanmasın.)"""
    if IS_WINDOWS:
        return time.monotonic() < _konusma_bitis
    return _calan is not None and _calan.poll() is None


def _sure(yol):
    try:
        with wave.open(yol, "rb") as w:
            return w.getnframes() / w.getframerate()
    except Exception:
        return 0.0


def cal(yol, bekle=False):
    """WAV dosyasını çalar. bekle=True ise bitene kadar döner (kısa sesler için)."""
    global _calan, _konusma_bitis
    if IS_WINDOWS:
        import winsound
        _konusma_bitis = time.monotonic() + _sure(yol) + 0.3
        winsound.PlaySound(yol, winsound.SND_FILENAME | (0 if bekle else winsound.SND_ASYNC))
        return
    calici = shutil.which("pw-play") or shutil.which("paplay") or shutil.which("aplay")
    if not calici:
        raise RuntimeError("Ses çalmak için pw-play ya da aplay bulunamadı.")
    surec = subprocess.Popen([calici, yol], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if bekle:
        surec.wait(10)
    else:
        _calan = surec


def oku(metin):
    """Metni seslendirip çalar (arka planda çağrılmalı). Önceki okumayı keser."""
    metin = okunacak_metin(metin)
    if not metin:
        return
    fd, yol = tempfile.mkstemp(prefix="dodi_ses_", suffix=".wav")
    os.close(fd)
    seslendir_dosyaya(metin[:1500], yol)               # çok uzun cevaplarda sadece başı okunur
    sustur()
    cal(yol)
