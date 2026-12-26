"""
Dodi installer / Dodi kurulumu: Windows, Linux, macOS.   Speaks the system language; --lang en|tr
    --yes = --evet    --check = --kontrol    --uninstall = --kaldir    --no-shortcut = --kisayolsuz

    Linux/macOS:  ./kur.sh            Windows:  kur.bat   (ikisi de bunu çalıştırır)

    --evet        hiçbir şey sormadan önerilen her şeyi yap (modelleri indir, kısayol oluştur)
    --kontrol     hiçbir şey kurma, sadece neyin hazır/eksik olduğunu göster
    --kaldir      kısayolları ve otomatik başlatmayı kaldır (belgeler, notlar, ayarlar silinmez)

Ne yapar (her adım tekrar çalıştırılabilir: hazır olanı atlar):
  1. .venv sanal ortamını kurar, paketleri yükler
  2. .env dosyasını oluşturur
  3. Ollama'yı denetler; yoksa nasıl kurulacağını söyler (Windows'ta winget ile kurmayı önerir)
  4. Eksik yerel modelleri indirir (soru sorar: ~7 GB) ve yeniden sıralayıcıyı (131 MB)
  5. Masaüstü/menü kısayolu ve isteğe bağlı otomatik başlatma
  6. Sistem kontrolü raporu
Groq anahtarı, Google hesabı ve dil gibi ayarlar ilk açılışta Dodi'nin kendi kurulum penceresinde yapılır.
Yalnızca standart kütüphane kullanır.
"""
import argparse
import locale
import os
import shutil
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from dodi import saglik, saglik_en  # noqa: E402  (stdlib-only modüller)

sys.stdout.reconfigure(line_buffering=True)        # pip/ollama çıktısıyla sıra karışmasın
IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
UYGULAMA_ADI = "Dodi"


# ---------------------------------------------------------------- yardımcılar
def sistem_dili():
    """Sistem dili Türkçe ise "tr", değilse "en"."""
    kod = next((os.environ[a] for a in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(a)), "")
    if IS_WINDOWS:
        import ctypes
        kod = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    return "tr" if kod.lower().startswith("tr") else "en"


DIL = sistem_dili()


def T(tr, en):
    return tr if DIL == "tr" else en


def baslik(metin):
    print(f"\n── {metin} " + "─" * max(0, 60 - len(metin)))


def sor(soru, varsayilan=True, evet=False):
    if evet:
        return True
    if not sys.stdin.isatty():
        return varsayilan
    ek = T("[E/h]", "[Y/n]") if varsayilan else T("[e/H]", "[y/N]")
    cevap = input(f"{soru} {ek} ").strip().lower()
    return varsayilan if not cevap else cevap in ("e", "evet", "y", "yes")


def calistir(komut, **k):
    print("  $ " + " ".join(komut))
    return subprocess.run(komut, **k).returncode == 0


# ---------------------------------------------------------------- 1. Python ve sanal ortam
def uygun_python():
    """Sanal ortam için Python. Linux'ta sistem Python'u: onun Tk'si Xft kullanır (Türkçe harfler düzgün)."""
    if sys.platform.startswith("linux") and os.path.exists("/usr/bin/python3") and sys.executable != "/usr/bin/python3":
        tamam = subprocess.run(["/usr/bin/python3", "-c", "import tkinter, ensurepip, venv"],
                               capture_output=True).returncode == 0
        if tamam:
            return "/usr/bin/python3"
    return sys.executable


def python_denetle():
    if sys.version_info[:2] < saglik.EN_DUSUK_PYTHON:
        surum = f"  ✗ Python {sys.version_info[0]}.{sys.version_info[1]}"
        print(surum + T(" eski; en az 3.10 gerekir (3.12 önerilir).", " is too old; 3.10 or later is needed (3.12 recommended)."))
        return False
    python = uygun_python()
    eksik = subprocess.run([python, "-c", "import tkinter, venv, ensurepip"], capture_output=True).returncode != 0
    if eksik:
        if sys.platform.startswith("linux"):
            print(T("  ✗ Tkinter ya da venv eksik. Şunu çalıştırıp kurulumu tekrarla:\n",
                    "  ✗ Tkinter or venv is missing. Run this, then run the installer again:\n") +
                  "    sudo apt install python3-tk python3-venv")
        else:
            print(T("  ✗ Bu Python'da tkinter/venv yok. python.org'dan Python 3.12 kur (\"tcl/tk\" seçili olsun).",
                    "  ✗ This Python has no tkinter/venv. Install Python 3.12 from python.org (with \"tcl/tk\" selected)."))
        return False
    print(f"  ✓ {python} ({sys.version.split()[0]})")
    return True


def sanal_ortam():
    vpy = saglik.venv_python(KOK)
    if not os.path.exists(vpy):
        print(T("  Sanal ortam oluşturuluyor (.venv)...", "  Creating the virtual environment (.venv)..."))
        if not calistir([uygun_python(), "-m", "venv", os.path.join(KOK, ".venv")]):
            return False
    eksik = saglik.eksik_paketler(vpy)
    if eksik == []:
        print(T("  ✓ Paketler yüklü", "  ✓ Packages are installed"))
        return True
    print(T("  Paketler yükleniyor (ilk kurulumda birkaç dakika sürer)...", "  Installing packages (takes a few minutes the first time)..."))
    calistir([vpy, "-m", "pip", "install", "--upgrade", "pip", "-q"])
    if not calistir([vpy, "-m", "pip", "install", "-r", os.path.join(KOK, "requirements.txt")]):
        print(T("  ✗ Paketler yüklenemedi. İnternet bağlantısını kontrol edip kurulumu tekrar çalıştır.", "  ✗ Couldn't install the packages. Check your internet connection and run the installer again."))
        return False
    eksik = saglik.eksik_paketler(vpy)
    if eksik:
        print(T("  ✗ Hâlâ eksik: ", "  ✗ Still missing: ") + ", ".join(eksik))
        return False
    print(T("  ✓ Paketler yüklendi", "  ✓ Packages installed"))
    return True


# ---------------------------------------------------------------- 2. .env
def env_dosyasi():
    env, ornek = os.path.join(KOK, ".env"), os.path.join(KOK, ".env.example")
    if os.path.exists(env):
        print(T("  ✓ .env var", "  ✓ .env exists"))
        return
    shutil.copyfile(ornek, env)
    if not IS_WINDOWS:
        os.chmod(env, 0o600)
    print(T("  ✓ .env oluşturuldu (anahtarları ilk açılışta Dodi'nin kurulum penceresinden girebilirsin)", "  ✓ .env created (you can enter your keys in Dodi's setup window on first launch)"))


# ---------------------------------------------------------------- 3-4. Ollama ve modeller
def ollama_kur(evet):
    if saglik.ollama_modelleri() is not None:
        print(T("  ✓ Ollama çalışıyor", "  ✓ Ollama is running"))
        return True
    if shutil.which("ollama"):
        print(T("  Ollama kurulu ama çalışmıyor; başlatılıyor...", "  Ollama is installed but not running; starting it..."))
        bayrak = {"creationflags": 0x08000000} if IS_WINDOWS else {"start_new_session": True}
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **bayrak)
        import time
        for _ in range(20):
            time.sleep(0.5)
            if saglik.ollama_modelleri() is not None:
                print(T("  ✓ Ollama başladı", "  ✓ Ollama started"))
                return True
        print(T("  ✗ Ollama başlamadı. Elle başlat: 'ollama serve' (Windows: Başlat menüsünden Ollama)", "  ✗ Ollama didn't start. Start it yourself: 'ollama serve' (Windows: Ollama in the Start menu)"))
        return False
    print(T("  Ollama kurulu değil. Belgeler, özet, ekran ve karşılaştırma bu yerel modelle çalışır.", "  Ollama isn't installed. Documents, summaries, screenshots and comparisons need it."))
    if IS_WINDOWS and shutil.which("winget"):
        if sor(T("  Ollama winget ile kurulsun mu?", "  Install Ollama with winget?"), True, evet):
            if calistir(["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-source-agreements",
                         "--accept-package-agreements"]):
                print(T("  ✓ Ollama kuruldu. Başlat menüsünden bir kez aç, sonra kurulumu tekrar çalıştır.", "  ✓ Ollama installed. Open it once from the Start menu, then run the installer again."))
            return False
    elif IS_MAC:
        print(T("  Kur: https://ollama.com/download (ya da: brew install ollama)", "  Install: https://ollama.com/download (or: brew install ollama)"))
    elif IS_WINDOWS:
        print(T("  Kur: https://ollama.com/download", "  Install: https://ollama.com/download"))
    else:
        print(T("  Kur (yönetici parolası ister):  curl -fsSL https://ollama.com/install.sh | sh", "  Install (asks for your admin password):  curl -fsSL https://ollama.com/install.sh | sh"))
    print(T("  Ollama kurulunca bu kurulumu tekrar çalıştır; modelleri o indirir.", "  Then run this installer again; it downloads the models."))
    return False


def modelleri_indir(evet):
    yuklu = saglik.ollama_modelleri()
    if yuklu is None:
        return False
    eksik = [m for m in saglik.modeller() if not saglik.model_var_mi(m, yuklu)]
    if not eksik:
        print(T("  ✓ Modeller hazır: ", "  ✓ Models are ready: ") + ", ".join(saglik.modeller()))
        return True
    print(T("  İndirilecek: ", "  To download: ") + ", ".join(eksik) + T(" (toplam ~7 GB; 8 GB ekran kartında rahat çalışır)", " (~7 GB in total; runs well on an 8 GB graphics card)"))
    if not sor(T("  Şimdi indireyim mi?", "  Download now?"), True, evet):
        print(T("  Sonra: ", "  Later: ") + " ; ".join(f"ollama pull {m}" for m in eksik))
        return False
    return all(calistir(["ollama", "pull", m]) for m in eksik)


def siralayici_indir(evet):
    """Belge aramasını iyileştiren küçük model (isteğe bağlı): bulunan parçaları ilgiye göre dizer."""
    klasor = saglik.siralayici_klasoru(KOK)
    if all(os.path.exists(os.path.join(klasor, d)) for d in ("model.onnx", "tokenizer.json")):
        print(T("  ✓ Yeniden sıralayıcı hazır", "  ✓ Reranker is ready"))
        return True
    if not sor(T("  Belge aramasını iyileştiren küçük model de insin mi? (131 MB, işlemcide çalışır)",
                 "  Also download the small model that improves document search? (131 MB, runs on the CPU)"), True, evet):
        print(T("  Sonra: ⚙ Ayarlar → Yeniden sıralayıcı", "  Later: ⚙ Settings → Reranker"))
        return False
    return calistir([saglik.venv_python(KOK), "-m", "dodi.siralayici"], cwd=KOK)


# ---------------------------------------------------------------- 5. kısayollar
def _ikon(uzanti):
    """Dodi ikonunu (varliklar/dodi.png) png/ico olarak dodi_data'ya üretir (sanal ortamdaki Pillow ile)."""
    hedef = os.path.join(KOK, "dodi_data", f"dodi{uzanti}")
    if os.path.exists(hedef):
        return hedef
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    kod = ("import sys;from PIL import Image,ImageDraw,ImageOps;"
           "g=ImageOps.fit(Image.open(sys.argv[1]).convert('RGBA'),(256,256));"
           "m=Image.new('L',(256,256),0);ImageDraw.Draw(m).ellipse((0,0,255,255),fill=255);g.putalpha(m);"
           "g.save(sys.argv[2],sizes=[(256,256),(64,64),(32,32),(16,16)]) if sys.argv[2].endswith('.ico') "
           "else g.save(sys.argv[2])")
    kaynak = os.path.join(KOK, "dodi", "varliklar", "dodi.png")
    if subprocess.run([saglik.venv_python(KOK), "-c", kod, kaynak, hedef], capture_output=True).returncode != 0:
        return None
    return hedef


def linux_desktop_icerigi(kok, ikon):
    calistir_yolu = kok.rstrip("/") + "/dodi.sh"            # yalnızca Linux içindir: her zaman /
    return ("[Desktop Entry]\nType=Application\nName=Dodi\nGenericName=Personal assistant\nGenericName[tr]=Kişisel asistan\n"
            "Comment=Desktop assistant: documents, notes, calendar, mail\n"
            "Comment[tr]=Masaüstü asistanı: belgeler, notlar, takvim, mail\n"
            f"Exec=\"{calistir_yolu}\"\nPath={kok}\n" + (f"Icon={ikon}\n" if ikon else "") +
            "Terminal=false\nCategories=Office;Utility;\nStartupNotify=false\nStartupWMClass=Dodi\n")


def _linux_yollari():
    veri = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    ayar = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return (os.path.join(veri, "applications", "dodi.desktop"), os.path.join(ayar, "autostart", "dodi.desktop"))


def _windows_klasorleri():
    appdata = os.environ.get("APPDATA", "")
    menu = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs")
    return {"menu": menu, "baslangic": os.path.join(menu, "Startup"),
            "masaustu": os.path.join(os.path.expanduser("~"), "Desktop")}


def _windows_lnk(hedef_lnk, ikon):
    pythonw = os.path.join(KOK, ".venv", "Scripts", "pythonw.exe")
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($args[0]);"
          "$s.TargetPath=$args[1];$s.Arguments='-m dodi';$s.WorkingDirectory=$args[2];"
          "if($args[3]){$s.IconLocation=$args[3]};$s.Description='Dodi';$s.Save()")
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps,
                           hedef_lnk, pythonw, KOK, ikon or ""], capture_output=True).returncode == 0


def kisayol(evet):
    # Otomatik başlatma kişisel bir tercih: --evet ile de açılmaz, yalnızca sorulunca "e" denirse
    otomatik = sor(T("  Dodi bilgisayar açılınca kendiliğinden başlasın mı?", "  Start Dodi automatically when you log in?"), False)
    if IS_WINDOWS:
        k, ikon = _windows_klasorleri(), _ikon(".ico")
        hedefler = [os.path.join(k["menu"], "Dodi.lnk"), os.path.join(k["masaustu"], "Dodi.lnk")]
        if otomatik:
            hedefler.append(os.path.join(k["baslangic"], "Dodi.lnk"))
        for h in hedefler:
            os.makedirs(os.path.dirname(h), exist_ok=True)
            print(("  ✓ " if _windows_lnk(h, ikon) else "  ✗ ") + h)
        return
    if IS_MAC:
        print(T("  macOS'ta kısayol yok: ./dodi.sh ile başlat (Dock'a eklemek için Otomator'da uygulama yapabilirsin).", "  No shortcut on macOS: start it with ./dodi.sh (you can make a Dock app with Automator)."))
        return
    menu, autostart = _linux_yollari()
    icerik = linux_desktop_icerigi(KOK, _ikon(".png"))
    for yol in [menu] + ([autostart] if otomatik else []):
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        with open(yol, "w", encoding="utf-8") as f:
            f.write(icerik)
        os.chmod(yol, 0o755)
        print(f"  ✓ {yol}")
    os.chmod(os.path.join(KOK, "dodi.sh"), 0o755)
    print(T("  Uygulamalar menüsünde \"Dodi\" olarak görünür.", "  It appears as \"Dodi\" in the applications menu."))


def kaldir():
    if IS_WINDOWS:
        k = _windows_klasorleri()
        yollar = [os.path.join(k[a], "Dodi.lnk") for a in ("menu", "masaustu", "baslangic")]
    else:
        yollar = list(_linux_yollari())
    for y in yollar:
        if os.path.exists(y):
            os.remove(y)
            print(T("  ✓ silindi: ", "  ✓ removed: ") + y)
    print(T("  Kısayollar kaldırıldı. Belgelerin, notların ve ayarların (dodi_data) yerinde duruyor.", "  Shortcuts removed. Your documents, notes and settings (dodi_data) are still there."))


# ---------------------------------------------------------------- ana akış
def kontrol_raporu():
    baslik(T("Sistem kontrolü", "System check"))
    k = saglik.kontroller(paketler=saglik.eksik_paketler())
    gosterilen = k if DIL == "tr" else [{**x, **{a: saglik_en.cevir(x[a]) for a in ("ad", "aciklama", "cozum")}} for x in k]
    print(saglik.rapor(gosterilen))
    return k


def main(argv=None):
    a = argparse.ArgumentParser(description="Dodi installer / Dodi kurulumu")
    a.add_argument("--yes", "--evet", dest="evet", action="store_true", help="do everything recommended without asking")
    a.add_argument("--check", "--kontrol", dest="kontrol", action="store_true", help="only check, install nothing")
    a.add_argument("--uninstall", "--kaldir", dest="kaldir", action="store_true", help="remove the shortcuts")
    a.add_argument("--no-shortcut", "--kisayolsuz", dest="kisayolsuz", action="store_true", help="don't create a shortcut")
    a.add_argument("--lang", "--dil", dest="dil", choices=("en", "tr"), help="language (default: system language)")
    a = a.parse_args(argv)
    global DIL
    DIL = a.dil or DIL

    print(T("Dodi kurulumu", "Dodi installer") + f" · {KOK}")
    if a.kontrol:
        return 0 if saglik.hazir_mi(kontrol_raporu()) else 1
    if a.kaldir:
        baslik(T("Kısayollar kaldırılıyor", "Removing shortcuts"))
        kaldir()
        return 0

    baslik("1/5 Python")
    if not python_denetle():
        return 1
    baslik(T("2/5 Paketler", "2/5 Packages"))
    if not sanal_ortam():
        return 1
    env_dosyasi()
    baslik(T("3/5 Ollama (yerel model)", "3/5 Ollama (local model)"))
    if ollama_kur(a.evet):
        baslik(T("4/5 Yerel modeller", "4/5 Local models"))
        modelleri_indir(a.evet)
        siralayici_indir(a.evet)
    if not a.kisayolsuz:
        baslik(T("5/5 Kısayol", "5/5 Shortcut"))
        kisayol(a.evet)

    k = kontrol_raporu()
    baslik(T("Bitti", "Done"))
    baslat = T(r"Başlat menüsündeki Dodi ya da Dodi_Baslat.bat", "Dodi in the Start menu, or Dodi_Baslat.bat") if IS_WINDOWS else T("menüdeki Dodi ya da ./dodi.sh", "Dodi in the menu, or ./dodi.sh")
    if saglik.hazir_mi(k):
        print(T(f"  Dodi hazır. Aç: {baslat}\n  İlk açılışta dil, Groq anahtarı ve Google hesabı için kısa bir kurulum "
                "penceresi çıkar.",
                f"  Dodi is ready. Open: {baslat}\n  A short setup window appears on first launch. The interface starts in "
                "Turkish:\n  choose English at the top of that window."))
        return 0
    print(T("  Yukarıda ✗ olanları tamamlayıp kurulumu tekrar çalıştır. (! olanlar isteğe bağlı.)", "  Complete the ✗ items above and run the installer again. (Items with ! are optional.)"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
