"""
Sistem kontrolü: Dodi'nin çalışması için ne hazır, ne eksik?

Yalnızca standart kütüphane kullanır: kurulum betiği (kur.py) bunu sanal ortam kurulmadan önce, sistem
Python'uyla da çalıştırır. Ayarlar penceresi de aynı listeyi gösterir.

Her kontrol: {"ad", "durum": "tamam"|"uyari"|"eksik", "aciklama", "cozum"}
  eksik: Dodi bu olmadan açılmaz ya da temel işini yapamaz.
  uyari: bir özellik çalışmaz (ör. Groq anahtarı yoksa mail/takvim), gerisi çalışır.
"""
import json
import os
import shutil
import sys
import urllib.request

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VARSAYILAN_LLM = "qwen3-vl:8b-instruct"
VARSAYILAN_EMBED = "bge-m3"
OLLAMA_ADRESI = "http://localhost:11434"
EN_DUSUK_PYTHON = (3, 10)
IS_WINDOWS = sys.platform.startswith("win")


def env_oku(yol=None):
    """.env'i sözlük olarak okur (python-dotenv olmadan)."""
    yol = yol or os.path.join(KOK, ".env")
    sonuc = {}
    try:
        with open(yol, encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if satir and not satir.startswith("#") and "=" in satir:
                    a, d = satir.split("=", 1)
                    sonuc[a.strip()] = d.strip().strip('"').strip("'")
    except OSError:
        pass
    return sonuc


def _deger(env, anahtar, varsayilan=""):
    return os.environ.get(anahtar) or env.get(anahtar) or varsayilan


def modeller(env=None):
    """Dodi'nin istediği Ollama modelleri: [cevap/OCR modeli, gömme modeli]."""
    env = env_oku() if env is None else env
    return [_deger(env, "DODI_LLM", VARSAYILAN_LLM), _deger(env, "DODI_EMBED", VARSAYILAN_EMBED)]


def ollama_modelleri(adres=None, zaman_asimi=3):
    """Ollama'da yüklü modellerin adları; Ollama çalışmıyorsa None."""
    adres = adres or os.environ.get("OLLAMA_HOST") or OLLAMA_ADRESI
    if not adres.startswith("http"):
        adres = "http://" + adres
    try:
        with urllib.request.urlopen(adres.rstrip("/") + "/api/tags", timeout=zaman_asimi) as c:
            return [m["name"] for m in json.load(c).get("models", [])]
    except (OSError, ValueError):
        return None


def model_var_mi(ad, yuklu):
    """"bge-m3" ↔ "bge-m3:latest" aynı modeldir."""
    tam = ad if ":" in ad else ad + ":latest"
    return tam in yuklu or ad in yuklu


def venv_python(kok=None):
    kok = kok or KOK
    return os.path.join(kok, ".venv", "Scripts" if IS_WINDOWS else "bin", "python.exe" if IS_WINDOWS else "python")


def siralayici_klasoru(kok=None):
    """Yeniden sıralayıcının (dodi/siralayici.py) model dosyalarının yeri."""
    return os.path.join(kok or KOK, "dodi_data", "modeller", "siralayici")


def kontroller(kok=None, env=None, ollama=ollama_modelleri, paketler=None):
    """Tüm kontroller. ollama/paketler testlerde sahtesiyle değiştirilir.
    paketler: eksik Python paketlerinin listesi (None: denetlenmedi, ör. sanal ortam yok)."""
    kok = kok or KOK
    env = env_oku(os.path.join(kok, ".env")) if env is None else env
    k = []

    def ekle(ad, durum, aciklama, cozum=""):
        k.append({"ad": ad, "durum": durum, "aciklama": aciklama, "cozum": cozum})

    # ---- Python ve paketler
    surum = sys.version_info[:2]
    ekle("Python", "tamam" if surum >= EN_DUSUK_PYTHON else "eksik", f"Python {surum[0]}.{surum[1]}",
         "" if surum >= EN_DUSUK_PYTHON else "Python 3.12 kur: https://www.python.org/downloads/")
    venv_var = os.path.exists(venv_python(kok))
    ekle("Sanal ortam", "tamam" if venv_var else "eksik", ".venv kurulu" if venv_var else ".venv yok",
         "" if venv_var else "Kurulumu çalıştır: kur.sh (Linux/macOS) ya da kur.bat (Windows)")
    if paketler is not None:
        ekle("Python paketleri", "eksik" if paketler else "tamam",
             ("Eksik: " + ", ".join(paketler)) if paketler else "hepsi yüklü",
             "Kurulumu yeniden çalıştır (paketleri tamamlar)" if paketler else "")

    # ---- yerel model (Ollama): belgeler, özet, ekran, karşılaştırma
    yuklu = ollama()
    if yuklu is None:
        kurulu = bool(shutil.which("ollama")) or os.path.exists(
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"))
        ekle("Ollama", "eksik", "kurulu ama çalışmıyor" if kurulu else "kurulu değil",
             "Ollama'yı başlat (Windows: Başlat menüsünden Ollama; Linux: 'ollama serve')" if kurulu
             else "https://ollama.com/download adresinden kur, sonra kurulumu yeniden çalıştır")
    else:
        ekle("Ollama", "tamam", "çalışıyor")
        eksik = [m for m in modeller(env) if not model_var_mi(m, yuklu)]
        ekle("Yerel modeller", "eksik" if eksik else "tamam",
             ("İndirilmemiş: " + ", ".join(eksik)) if eksik else ", ".join(modeller(env)),
             ("Kurulum indirir; elle: " + " ; ".join(f"ollama pull {m}" for m in eksik)) if eksik else "")

    # ---- yeniden sıralayıcı (isteğe bağlı): bulunan parçaları ilgiye göre dizer
    sira_var = all(os.path.exists(os.path.join(siralayici_klasoru(kok), d)) for d in ("model.onnx", "tokenizer.json"))
    ekle("Yeniden sıralayıcı", "tamam" if sira_var else "uyari",
         "indirilmiş" if sira_var else "indirilmemiş: belge araması çalışır ama doğru parçayı daha seyrek ilk sıraya koyar",
         "" if sira_var else "Ayarlar penceresinden indir (131 MB)")

    # ---- bulut özellikleri (isteğe bağlı)
    groq = _deger(env, "GROQ_API_KEY")
    ekle("Groq anahtarı", "tamam" if groq else "uyari",
         "kayıtlı" if groq else "yok: mail, takvim ve genel sorular çalışmaz (belgeler çalışır)",
         "" if groq else "Ücretsiz anahtar: https://console.groq.com/keys → Ayarlar penceresine yapıştır")
    kimlik = os.path.exists(os.path.join(kok, "credentials.json"))
    ekle("Google hesabı", "tamam" if kimlik else "uyari",
         "credentials.json var" + ("" if os.path.exists(os.path.join(kok, "token.json")) else
                                   " (ilk takvim/mail isteğinde tarayıcıda izin istenir)")
         if kimlik else "credentials.json yok: Gmail ve Google Takvim çalışmaz",
         "" if kimlik else "Google Cloud'da masaüstü OAuth istemcisi oluştur, credentials.json'ı Dodi klasörüne koy "
                           "(adımlar: docs/KURULUM.md)")
    hava = _deger(env, "WEATHER_API_KEY")
    ekle("Hava durumu", "tamam" if hava else "uyari", "anahtar kayıtlı" if hava else "anahtar yok: hava gösterilmez",
         "" if hava else "Ücretsiz anahtar: https://openweathermap.org/api → Ayarlar penceresine yapıştır")

    # ---- ses
    if IS_WINDOWS:
        ekle("Mikrofon", "tamam", "Windows ses aygıtı (sounddevice)")
    else:
        kayit = shutil.which("pw-record") or shutil.which("arecord")
        ekle("Mikrofon", "tamam" if kayit else "uyari",
             os.path.basename(kayit) if kayit else "kayıt aracı yok: 🎤 ve \"Hey Dodi\" çalışmaz",
             "" if kayit else "sudo apt install pipewire-bin (ya da alsa-utils)")
    return k


def eksik_paketler(python=None):
    """Sanal ortamda içe aktarılamayan temel paketler (alt süreçte denenir)."""
    import subprocess
    python = python or venv_python()
    if not os.path.exists(python):
        return None
    modul = ["customtkinter", "PIL", "dotenv", "langchain_groq", "chromadb", "ollama", "pypdf", "docx", "pptx",
             "openpyxl", "faster_whisper", "piper", "googleapiclient"]
    kod = ("import importlib.util,json;print(json.dumps([m for m in %r if importlib.util.find_spec(m) is None]))"
           % modul)
    try:
        cikti = subprocess.run([python, "-c", kod], capture_output=True, text=True, timeout=60).stdout
        return json.loads(cikti.strip().splitlines()[-1])
    except Exception:
        return None


ISARET = {"tamam": "✓", "uyari": "!", "eksik": "✗"}


def rapor(kontrol_listesi):
    """Terminal için okunur rapor."""
    satirlar = []
    for k in kontrol_listesi:
        satirlar.append(f"  {ISARET[k['durum']]} {k['ad']:<18} {k['aciklama']}")
        if k["cozum"]:
            satirlar.append(f"    → {k['cozum']}")
    return "\n".join(satirlar)


def hazir_mi(kontrol_listesi):
    return all(k["durum"] != "eksik" for k in kontrol_listesi)
