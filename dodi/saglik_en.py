"""Sistem kontrolü (dodi/saglik.py) yazılarının İngilizcesi. Arayüz ve kurulum betiği ortak kullanır;
betik paketler yüklenmeden çalıştığı için burada yalnızca standart kütüphane olmalı."""

SAGLIK = [
    ("Sanal ortam", "Virtual environment"), (".venv kurulu", ".venv installed"), (".venv yok", "no .venv"),
    ("Kurulumu çalıştır: kur.sh (Linux/macOS) ya da kur.bat (Windows)",
     "Run the installer: kur.sh (Linux/macOS) or kur.bat (Windows)"),
    ("Python 3.12 kur: ", "Install Python 3.12: "),
    ("Python paketleri", "Python packages"), ("hepsi yüklü", "all installed"), ("Eksik: ", "Missing: "),
    ("Kurulumu yeniden çalıştır (paketleri tamamlar)", "Run the installer again (it completes the packages)"),
    ("kurulu ama çalışmıyor", "installed but not running"), ("kurulu değil", "not installed"),
    ("çalışıyor", "running"),
    ("Ollama'yı başlat (Windows: Başlat menüsünden Ollama; Linux: 'ollama serve')",
     "Start Ollama (Windows: Ollama from the Start menu; Linux: 'ollama serve')"),
    (" adresinden kur, sonra kurulumu yeniden çalıştır", ", install it, then run the installer again"),
    ("Yeniden sıralayıcı", "Reranker"), ("indirilmiş", "downloaded"),
    ("indirilmemiş: belge araması çalışır ama doğru parçayı daha seyrek ilk sıraya koyar",
     "not downloaded: document search works but puts the right passage first less often"),
    ("Ayarlar penceresinden indir (131 MB)", "Download it in Settings (131 MB)"),
    ("Yerel modeller", "Local models"), ("İndirilmemiş: ", "Not downloaded: "),
    ("Kurulum indirir; elle: ", "The installer downloads them; by hand: "),
    ("Groq anahtarı", "Groq key"),
    ("yok: mail, takvim ve genel sorular çalışmaz (belgeler çalışır)",
     "missing: mail, calendar and general questions won't work (documents will)"),
    ("Ücretsiz anahtar: ", "Free key: "), (" → Ayarlar penceresine yapıştır", " → paste it into Settings"),
    ("Google hesabı", "Google account"),
    ("credentials.json yok: Gmail ve Google Takvim çalışmaz", "no credentials.json: Gmail and Google Calendar won't work"),
    ("Google Cloud'da masaüstü OAuth istemcisi oluştur, credentials.json'ı Dodi klasörüne koy (adımlar: docs/KURULUM.md)",
     "Create a desktop OAuth client in Google Cloud and put credentials.json in the Dodi folder (steps: docs/INSTALL.md)"),
    ("credentials.json var", "credentials.json present"),
    (" (ilk takvim/mail isteğinde tarayıcıda izin istenir)", " (access is requested in the browser on the first calendar/mail request)"),
    ("Hava durumu", "Weather"), ("anahtar kayıtlı", "key saved"), ("anahtar yok: hava gösterilmez", "no key: weather isn't shown"),
    ("kayıtlı", "saved"),
    ("Mikrofon", "Microphone"), ("Windows ses aygıtı (sounddevice)", "Windows audio device (sounddevice)"),
    ("kayıt aracı yok: 🎤 ve \"Hey Dodi\" çalışmaz", "no recording tool: 🎤 and \"Hey Dodi\" won't work"),
    ("sudo apt install pipewire-bin (ya da alsa-utils)", "sudo apt install pipewire-bin (or alsa-utils)"),
]


def cevir(metin):
    """Satırı parça parça çevirir (uzun parçalar önce)."""
    for tr, en in sorted(SAGLIK, key=lambda x: -len(x[0])):
        metin = metin.replace(tr, en)
    return metin
