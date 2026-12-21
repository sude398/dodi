"""
Dodi kurulumu: Windows, Linux ve macOS.

    Linux/macOS:  ./kur.sh            Windows:  kur.bat   (ikisi de bunu çalıştırır)

    --evet        hiçbir şey sormadan önerilen her şeyi yap (modelleri indir, kısayol oluştur)
    --kontrol     hiçbir şey kurma, sadece neyin hazır/eksik olduğunu göster
    --kaldir      kısayolları ve otomatik başlatmayı kaldır (belgeler, notlar, ayarlar silinmez)

Ne yapar (her adım tekrar çalıştırılabilir: hazır olanı atlar):
  1. .venv sanal ortamını kurar, paketleri yükler
  2. .env dosyasını oluşturur
  3. Ollama'yı denetler; yoksa nasıl kurulacağını söyler (Windows'ta winget ile kurmayı önerir)
  4. Eksik yerel modelleri indirir (soru sorar: ~7 GB)
  5. Masaüstü/menü kısayolu ve isteğe bağlı otomatik başlatma
  6. Sistem kontrolü raporu
Groq anahtarı, Google hesabı ve dil gibi ayarlar ilk açılışta Dodi'nin kendi kurulum penceresinde yapılır.
Yalnızca standart kütüphane kullanır.
"""
import argparse
import os
import shutil
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from dodi import saglik  # noqa: E402  (stdlib-only modül)

sys.stdout.reconfigure(line_buffering=True)        # pip/ollama çıktısıyla sıra karışmasın
IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
UYGULAMA_ADI = "Dodi"


# ---------------------------------------------------------------- yardımcılar
def baslik(metin):
    print(f"\n── {metin} " + "─" * max(0, 60 - len(metin)))


def sor(soru, varsayilan=True, evet=False):
    if evet:
        return True
    if not sys.stdin.isatty():
        return varsayilan
    ek = "[E/h]" if varsayilan else "[e/H]"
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
        print(f"  ✗ Python {sys.version_info[0]}.{sys.version_info[1]} eski; en az 3.10 gerekir (3.12 önerilir).")
        return False
    python = uygun_python()
    eksik = subprocess.run([python, "-c", "import tkinter, venv, ensurepip"], capture_output=True).returncode != 0
    if eksik:
        if sys.platform.startswith("linux"):
            print("  ✗ Tkinter ya da venv eksik. Şunu çalıştırıp kurulumu tekrarla:\n"
                  "    sudo apt install python3-tk python3-venv")
        else:
            print("  ✗ Bu Python'da tkinter/venv yok. python.org'dan Python 3.12 kur (\"tcl/tk\" seçili olsun).")
        return False
    print(f"  ✓ {python} ({sys.version.split()[0]})")
    return True


def sanal_ortam():
    vpy = saglik.venv_python(KOK)
    if not os.path.exists(vpy):
        print("  Sanal ortam oluşturuluyor (.venv)...")
        if not calistir([uygun_python(), "-m", "venv", os.path.join(KOK, ".venv")]):
            return False
    eksik = saglik.eksik_paketler(vpy)
    if eksik == []:
        print("  ✓ Paketler yüklü")
        return True
    print("  Paketler yükleniyor (ilk kurulumda birkaç dakika sürer)...")
    calistir([vpy, "-m", "pip", "install", "--upgrade", "pip", "-q"])
    if not calistir([vpy, "-m", "pip", "install", "-r", os.path.join(KOK, "requirements.txt")]):
        print("  ✗ Paketler yüklenemedi. İnternet bağlantısını kontrol edip kurulumu tekrar çalıştır.")
        return False
    eksik = saglik.eksik_paketler(vpy)
    if eksik:
        print("  ✗ Hâlâ eksik: " + ", ".join(eksik))
        return False
    print("  ✓ Paketler yüklendi")
    return True


# ---------------------------------------------------------------- 2. .env
def env_dosyasi():
    env, ornek = os.path.join(KOK, ".env"), os.path.join(KOK, ".env.example")
    if os.path.exists(env):
        print("  ✓ .env var")
        return
    shutil.copyfile(ornek, env)
    if not IS_WINDOWS:
        os.chmod(env, 0o600)
    print("  ✓ .env oluşturuldu (anahtarları ilk açılışta Dodi'nin kurulum penceresinden girebilirsin)")


# ---------------------------------------------------------------- 3-4. Ollama ve modeller
def ollama_kur(evet):
    if saglik.ollama_modelleri() is not None:
        print("  ✓ Ollama çalışıyor")
        return True
    if shutil.which("ollama"):
        print("  Ollama kurulu ama çalışmıyor; başlatılıyor...")
        bayrak = {"creationflags": 0x08000000} if IS_WINDOWS else {"start_new_session": True}
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **bayrak)
        import time
        for _ in range(20):
            time.sleep(0.5)
            if saglik.ollama_modelleri() is not None:
                print("  ✓ Ollama başladı")
                return True
        print("  ✗ Ollama başlamadı. Elle başlat: 'ollama serve' (Windows: Başlat menüsünden Ollama)")
        return False
    print("  Ollama kurulu değil. Belgeler, özet, ekran ve karşılaştırma bu yerel modelle çalışır.")
    if IS_WINDOWS and shutil.which("winget"):
        if sor("  Ollama winget ile kurulsun mu?", True, evet):
            if calistir(["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-source-agreements",
                         "--accept-package-agreements"]):
                print("  ✓ Ollama kuruldu. Başlat menüsünden bir kez aç, sonra kurulumu tekrar çalıştır.")
            return False
    elif IS_MAC:
        print("  Kur: https://ollama.com/download (ya da: brew install ollama)")
    elif IS_WINDOWS:
        print("  Kur: https://ollama.com/download")
    else:
        print("  Kur (yönetici parolası ister):  curl -fsSL https://ollama.com/install.sh | sh")
    print("  Ollama kurulunca bu kurulumu tekrar çalıştır; modelleri o indirir.")
    return False


def modelleri_indir(evet):
    yuklu = saglik.ollama_modelleri()
    if yuklu is None:
        return False
    eksik = [m for m in saglik.modeller() if not saglik.model_var_mi(m, yuklu)]
    if not eksik:
        print("  ✓ Modeller hazır: " + ", ".join(saglik.modeller()))
        return True
    print("  İndirilecek: " + ", ".join(eksik) + " (toplam ~7 GB; 8 GB ekran kartında rahat çalışır)")
    if not sor("  Şimdi indireyim mi?", True, evet):
        print("  Sonra: " + " ; ".join(f"ollama pull {m}" for m in eksik))
        return False
    return all(calistir(["ollama", "pull", m]) for m in eksik)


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
    return ("[Desktop Entry]\nType=Application\nName=Dodi\nGenericName=Kişisel asistan\n"
            "Comment=Türkçe/İngilizce masaüstü asistanı: belgeler, notlar, takvim, mail\n"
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
    otomatik = sor("  Dodi bilgisayar açılınca kendiliğinden başlasın mı?", False)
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
        print("  macOS'ta kısayol yok: ./dodi.sh ile başlat (Dock'a eklemek için Otomator'da uygulama yapabilirsin).")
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
    print("  Uygulamalar menüsünde \"Dodi\" olarak görünür.")


def kaldir():
    if IS_WINDOWS:
        k = _windows_klasorleri()
        yollar = [os.path.join(k[a], "Dodi.lnk") for a in ("menu", "masaustu", "baslangic")]
    else:
        yollar = list(_linux_yollari())
    for y in yollar:
        if os.path.exists(y):
            os.remove(y)
            print(f"  ✓ silindi: {y}")
    print("  Kısayollar kaldırıldı. Belgelerin, notların ve ayarların (dodi_data) yerinde duruyor.")


# ---------------------------------------------------------------- ana akış
def kontrol_raporu():
    baslik("Sistem kontrolü")
    k = saglik.kontroller(paketler=saglik.eksik_paketler())
    print(saglik.rapor(k))
    return k


def main(argv=None):
    a = argparse.ArgumentParser(description="Dodi kurulumu")
    a.add_argument("--evet", action="store_true", help="sormadan önerilen her şeyi yap")
    a.add_argument("--kontrol", action="store_true", help="sadece kontrol et, hiçbir şey kurma")
    a.add_argument("--kaldir", action="store_true", help="kısayolları kaldır")
    a.add_argument("--kisayolsuz", action="store_true", help="kısayol oluşturma")
    a = a.parse_args(argv)

    print(f"Dodi kurulumu · {KOK}")
    if a.kontrol:
        return 0 if saglik.hazir_mi(kontrol_raporu()) else 1
    if a.kaldir:
        baslik("Kısayollar kaldırılıyor")
        kaldir()
        return 0

    baslik("1/5 Python")
    if not python_denetle():
        return 1
    baslik("2/5 Paketler")
    if not sanal_ortam():
        return 1
    env_dosyasi()
    baslik("3/5 Ollama (yerel model)")
    if ollama_kur(a.evet):
        baslik("4/5 Yerel modeller")
        modelleri_indir(a.evet)
    if not a.kisayolsuz:
        baslik("5/5 Kısayol")
        kisayol(a.evet)

    k = kontrol_raporu()
    baslik("Bitti")
    baslat = r"Başlat menüsündeki Dodi ya da Dodi_Baslat.bat" if IS_WINDOWS else "menüdeki Dodi ya da ./dodi.sh"
    if saglik.hazir_mi(k):
        print(f"  Dodi hazır. Aç: {baslat}\n  İlk açılışta dil, Groq anahtarı ve Google hesabı için kısa bir kurulum "
              "penceresi çıkar.")
        return 0
    print("  Yukarıda ✗ olanları tamamlayıp kurulumu tekrar çalıştır. (! olanlar isteğe bağlı.)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
