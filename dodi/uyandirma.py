"""
"Hey Dodi": uyandırma kelimesi. Tamamen yerel; ses hiçbir yere gönderilmez ve kaydedilmez.

Nasıl çalışır (işlemciyi boşa yormadan):
1. Mikrofon 16 kHz mono akış olarak okunur (Linux: pw-record/arecord, Windows/macOS: sounddevice).
2. Ses düzeyi gürültü tabanının belirgin üstüne çıkınca bir konuşma parçası toplanmaya başlar
   (öncesinden 0,4 sn ile). Sessizlik gelince ya da parça KONTROL_SURESI'ni geçince parça kapanır.
3. Silero VAD (faster-whisper ile gelir) parçada gerçekten konuşma var mı bakar; varsa sadece İLK
   ~2,5 saniyesi Whisper'a "Hey Dodi" ipucuyla verilir. Uyandırma ifadesi baştadır; uzun konuşmaların
   gerisi yazıya çevrilmez.
4. "Hey Dodi" (ya da cümle başında "Dodi") duyulursa: aynı nefeste devam edildiyse ("Hey Dodi, yarın hava
   nasıl?") konuşma bitene kadar kaydedilip komut olarak verilir; sadece "Hey Dodi" denip durulduysa
   kısa bir bip çalınır ve komut beklenir.
5. Dodi kendisi konuşurken (sesli cevap) dinleme duraklar; kendi sesiyle uyanmasın.

Not: small Whisper modeli seçildi: tiny/base "Hey Dodi" ipucuyla "Hey Dolly", "Hey Didi" gibi benzer
sesleri de "Hey Dodi" diye yazıyordu (bkz. tests/test_uyandirma.py).
"""
import json
import logging
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

from dodi import ses

log = logging.getLogger(__name__)

ORNEKLEME = ses.ORNEKLEME
BLOK = 1600                     # 0,1 sn
ON_KAYIT = 0.4                  # konuşma başlamadan önceki bu kadar ses de parçaya katılır
KONTROL_SURESI = 2.5            # uyandırma ifadesi için Whisper'a verilen en fazla süre
SESSIZLIK_BITIS = 0.6           # bu kadar sessizlik parçayı bitirir
KOMUT_SESSIZLIK = 1.0           # komut kaydında bu kadar sessizlik konuşmanın bittiğini gösterir
KOMUT_BEKLEME = 6.0             # "Hey Dodi"den sonra komut için en fazla bekleme
KOMUT_EN_UZUN = 15.0
IPUCU = "Hey Dodi"
_HARF = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")

# "Hey Dodi", "hey, Dodi", "Hey Dody"; ya da cümlenin başında "Dodi, ..."
_UYANDIRMA = re.compile(r"^\W*(?:(?:hey|hei|hay|ey|hi)\W+)?dod(?:i|y|ie|iy)\b|\b(?:hey|hei|hay)\W+dod(?:i|y|ie|iy)\b")


def katla(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower().translate(_HARF)


def eslesme(metin):
    """Yazıya çevrilmiş metinde uyandırma ifadesi var mı? Varsa (True, ardından gelen komut) döner."""
    k = katla(metin)
    m = _UYANDIRMA.search(k)
    if not m:
        return False, ""
    kalan = metin[m.end():] if len(k) == len(metin) else k[m.end():]
    return True, re.sub(r"^[\s,.!?:;-]+", "", kalan).strip()


# ---------------------------------------------------------------- ses kaynakları
class MikrofonAkisi:
    """16 kHz mono int16 blokları kuyruğa koyar."""

    def __init__(self):
        self.kuyruk = queue.Queue(maxsize=600)     # ~60 sn; tüketici yetişemezse eskiler düşer
        self._surec = self._akis = None
        self._dur = threading.Event()

    @staticmethod
    def linux_komutu():
        if shutil.which("pw-record"):
            return ["pw-record", "--rate", str(ORNEKLEME), "--channels", "1", "--format", "s16", "-"]
        if shutil.which("parecord"):
            return ["parecord", "--raw", "--rate", str(ORNEKLEME), "--channels", "1", "--format", "s16le"]
        if shutil.which("arecord"):
            return ["arecord", "-q", "-f", "S16_LE", "-r", str(ORNEKLEME), "-c", "1", "-t", "raw", "-"]
        return None

    def _koy(self, blok):
        try:
            self.kuyruk.put_nowait(blok)
        except queue.Full:
            try:
                self.kuyruk.get_nowait()
            except queue.Empty:
                pass
            self.kuyruk.put_nowait(blok)

    def baslat(self):
        import numpy as np
        if sys.platform.startswith("linux"):
            komut = self.linux_komutu()
            if not komut:
                raise RuntimeError("Mikrofon için pw-record ya da arecord bulunamadı.")
            self._surec = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)

            def oku():
                while not self._dur.is_set():
                    veri = self._surec.stdout.read(BLOK * 2)
                    if not veri:
                        break
                    self._koy(np.frombuffer(veri, dtype="<i2").astype(np.float32) / 32768.0)
                self._koy(None)
            threading.Thread(target=oku, daemon=True).start()
        else:
            import sounddevice as sd
            self._akis = sd.InputStream(samplerate=ORNEKLEME, channels=1, dtype="float32", blocksize=BLOK,
                                        callback=lambda veri, *_: self._koy(veri[:, 0].copy()))
            self._akis.start()

    def durdur(self):
        self._dur.set()
        if self._surec and self._surec.poll() is None:
            self._surec.terminate()
        if self._akis:
            self._akis.stop()
            self._akis.close()
        self._koy(None)


class DosyaAkisi:
    """Testler için: hazır ses dizisini mikrofon gibi bloklar hâlinde verir."""

    def __init__(self, veri, gercek_zamanli=False):
        self.kuyruk = queue.Queue()
        self.veri, self.gercek_zamanli = veri, gercek_zamanli

    def baslat(self):
        def ver():
            for i in range(0, len(self.veri), BLOK):
                self.kuyruk.put(self.veri[i:i + BLOK])
                if self.gercek_zamanli:
                    time.sleep(BLOK / ORNEKLEME)
            self.kuyruk.put(None)
        threading.Thread(target=ver, daemon=True).start()

    def durdur(self):
        pass


# ---------------------------------------------------------------- yazıya çevirme
def _whisper_yazi(veri, ipucu=IPUCU):
    segmentler, _ = ses._whisper_al().transcribe(
        veri, language="tr", beam_size=1, initial_prompt=ipucu, without_timestamps=True,
        condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segmentler).strip()


def _konusma_var_mi(veri):
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    return bool(get_speech_timestamps(veri, VadOptions(min_speech_duration_ms=200)))


def komut_yazisi(veri):
    """Komut kaydının tamamı (uyandırma ifadesi dahil) → komut metni."""
    segmentler, _ = ses._whisper_al().transcribe(
        veri, language="tr", beam_size=5, vad_filter=True, initial_prompt="Hey " + ses.IPUCU)
    yazi = " ".join(s.text.strip() for s in segmentler).strip()
    var, kalan = eslesme(yazi)
    return kalan if var else yazi


# ---------------------------------------------------------------- dinleyici
class Dinleyici:
    """
    Arka planda "Hey Dodi" bekler.
      uyandi()          → uyandırma duyuldu (arayüz pencereyi açar, "dinliyorum" der)
      komut(metin)      → komut hazır ("" = bir şey söylenmedi)
      hata(mesaj)       → mikrofon sorunu; dinleme durur
    Test için kaynak, yazici (ses → metin), konusma_var_mi ve bip verilebilir.
    """

    def __init__(self, uyandi, komut, hata=None, kaynak=None, yazici=None, komut_yazici=None,
                 konusma_var_mi=None, bip=None):
        self.uyandi_cb, self.komut_cb, self.hata_cb = uyandi, komut, hata or (lambda m: log.warning(m))
        self.kaynak = kaynak or MikrofonAkisi()
        self.yazici = yazici or _whisper_yazi
        self.komut_yazici = komut_yazici or komut_yazisi
        self.konusma_var_mi = konusma_var_mi or _konusma_var_mi
        self.bip = bip or bip_cal
        self._dur = threading.Event()
        self._duraklat = threading.Event()
        self._is = None
        self.istatistik = {"parca": 0, "yaziya_cevrilen": 0, "uyanma": 0}

    # -- dış kontrol
    def baslat(self):
        self.kaynak.baslat()
        self._is = threading.Thread(target=self._dongu, daemon=True, name="hey-dodi")
        self._is.start()
        return self

    def durdur(self):
        self._dur.set()
        self.kaynak.durdur()

    def duraklat(self, evet=True):
        """Elle kayıt yapılırken (🎤) ya da başka bir sebeple dinlemeyi geçici olarak durdurur."""
        (self._duraklat.set if evet else self._duraklat.clear)()

    def calisiyor(self):
        return self._is is not None and self._is.is_alive() and not self._dur.is_set()

    def bekle(self, sure=None):
        if self._is:
            self._is.join(sure)

    # -- iç
    def _bloklar(self):
        while not self._dur.is_set():
            try:
                blok = self.kaynak.kuyruk.get(timeout=0.5)
            except queue.Empty:
                continue
            if blok is None:
                return
            yield blok

    def _sessiz_mi(self, blok, taban):
        import numpy as np
        rms = float(np.sqrt(np.mean(blok ** 2))) if len(blok) else 0.0
        return rms < max(0.012, taban * 3), rms

    def _dongu(self):
        import numpy as np
        taban, on_kayit, parca, sessiz, gurultu = 0.005, [], [], 0.0, 0.0
        atla = False                                    # uzun konuşmanın geri kalanını atla
        bloklar = self._bloklar()
        try:
            for blok in bloklar:
                if self._duraklat.is_set() or ses.konusuyor():
                    on_kayit, parca, atla = [], [], False
                    continue
                gurultu = gurultu + 0.1 if float(np.abs(blok).mean()) > 0.3 else 0.0
                if gurultu >= 3.0:
                    self.hata_cb("Mikrofondan sadece gürültü geliyor; \"Hey Dodi\" kapatıldı. Ayarlar > Ses > "
                                 "Giriş'ten doğru mikrofonu seçip seviyesini kontrol et.")
                    return
                sessiz_mi, rms = self._sessiz_mi(blok, taban)
                if sessiz_mi and not parca:
                    taban = 0.95 * taban + 0.05 * rms   # gürültü tabanını yavaşça izle
                    on_kayit = (on_kayit + [blok])[-int(ON_KAYIT * 10):]
                    atla = False
                    continue
                if atla:
                    continue
                parca.append(blok)
                sessiz = sessiz + 0.1 if sessiz_mi else 0.0
                uzunluk = len(parca) * BLOK / ORNEKLEME
                if sessiz >= SESSIZLIK_BITIS or uzunluk >= KONTROL_SURESI:
                    devam_ediyor = sessiz < SESSIZLIK_BITIS
                    veri = np.concatenate(on_kayit + parca)
                    on_kayit, parca, sessiz = [], [], 0.0
                    if self._kontrol_et(veri, devam_ediyor, bloklar, taban):
                        continue
                    atla = devam_ediyor
        except Exception as e:                          # dinleyici sessizce ölmesin
            log.exception("Hey Dodi dinleyicisi durdu")
            self.hata_cb(f"\"Hey Dodi\" durdu: {e}")

    def _kontrol_et(self, veri, devam_ediyor, bloklar, taban):
        import numpy as np
        self.istatistik["parca"] += 1
        if not self.konusma_var_mi(veri):
            return False
        self.istatistik["yaziya_cevrilen"] += 1
        yazi = self.yazici(veri[: int((KONTROL_SURESI + ON_KAYIT) * ORNEKLEME)])
        var, kalan = eslesme(yazi)
        log.debug("Hey Dodi kontrolü: %r → %s", yazi, var)
        if not var:
            return False
        self.istatistik["uyanma"] += 1
        self.uyandi_cb()
        if devam_ediyor or kalan:
            # "Hey Dodi, yarın hava nasıl?": konuşma bitene kadar dinle, hepsini yazıya çevir
            kayit = [veri] + self._konusma_sonuna_kadar(bloklar, taban, bekleme=0.0)
        else:
            self.bip()                                  # sadece "Hey Dodi": bip, sonra komutu bekle
            kayit = self._konusma_sonuna_kadar(bloklar, taban, bekleme=KOMUT_BEKLEME)
        tum = np.concatenate(kayit) if kayit else np.zeros(0, dtype=np.float32)
        komut = ""
        if len(tum) > ORNEKLEME * 0.3 and self.konusma_var_mi(tum):
            komut = self.komut_yazici(tum)
        self.komut_cb(komut)
        return True

    def _konusma_sonuna_kadar(self, bloklar, taban, bekleme):
        """Konuşma başlayana kadar en fazla `bekleme` sn bekler, sonra KOMUT_SESSIZLIK sessizliğe kadar kaydeder."""
        kayit, sessiz, basladi, gecen = [], 0.0, bekleme == 0.0, 0.0
        for blok in bloklar:
            gecen += 0.1
            sessiz_mi, _ = self._sessiz_mi(blok, taban)
            if not basladi:
                if sessiz_mi:
                    if gecen >= bekleme:
                        return kayit
                    continue
                basladi = True
            kayit.append(blok)
            sessiz = sessiz + 0.1 if sessiz_mi else 0.0
            if sessiz >= KOMUT_SESSIZLIK or len(kayit) * BLOK / ORNEKLEME >= KOMUT_EN_UZUN:
                break
        return kayit


# ---------------------------------------------------------------- ayar
def _ayar_yolu():
    from dodi import rag
    return os.path.join(rag.DATA_DIR, "ayarlar.json")


def ayar_acik():
    """Açılışta dinlensin mi? .env DODI_HEY_DODI=1 ya da son seçim (👂 düğmesi)."""
    try:
        with open(_ayar_yolu(), encoding="utf-8") as f:
            return bool(json.load(f).get("hey_dodi"))
    except (OSError, ValueError):
        return os.getenv("DODI_HEY_DODI", "0") == "1"


def ayar_kaydet(acik):
    yol = _ayar_yolu()
    try:
        with open(yol, encoding="utf-8") as f:
            ayarlar = json.load(f)
    except (OSError, ValueError):
        ayarlar = {}
    ayarlar["hey_dodi"] = bool(acik)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(ayarlar, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- bip
def bip_cal():
    """Kısa, yumuşak iki tonlu bip (dinlemeye başladığını belli eder)."""
    try:
        import tempfile
        import wave
        import numpy as np
        t = np.linspace(0, 0.09, int(0.09 * 22050), endpoint=False)
        zarf = np.minimum(1, np.minimum(t, 0.09 - t) / 0.015)
        ton = np.concatenate([np.sin(2 * np.pi * 880 * t) * zarf, np.sin(2 * np.pi * 1320 * t) * zarf]) * 0.25
        fd, yol = tempfile.mkstemp(prefix="dodi_bip_", suffix=".wav")
        os.close(fd)
        with wave.open(yol, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
            w.writeframes((ton * 32767).astype("<i2").tobytes())
        ses.cal(yol, bekle=True)
    except Exception as e:
        log.debug("Bip çalınamadı: %s", e)
