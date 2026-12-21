"""
Cevaptaki kaynakları açar: PDF'i ilgili sayfada, web sayfasını tarayıcıda, diğer dosyaları varsayılan programla.
"""
import os
import re
import sys
import shutil
import subprocess
import webbrowser
from pathlib import Path

from dodi import rag

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"


def sayfa_no(konum):
    """'s.3', 's.3, OCR' -> 3; 'slayt 4' -> 4; yoksa None."""
    m = re.search(r"\b(?:s\.|slayt\s+)(\d+)", konum or "")
    return int(m.group(1)) if m else None


def _linux_varsayilan_pdf():
    try:
        return subprocess.run(["xdg-mime", "query", "default", "application/pdf"], capture_output=True,
                              text=True, timeout=3).stdout.strip().lower()
    except (OSError, subprocess.SubprocessError):
        return ""


def pdf_komutu(yol, sayfa):
    """Linux'ta PDF'i belirli sayfada açan komut (görüntüleyici destekliyorsa), yoksa None."""
    varsayilan = _linux_varsayilan_pdf()
    adaylar = [
        ("evince", ["evince", "-i", str(sayfa), yol]),
        ("papers", ["papers", "-i", str(sayfa), yol]),
        ("okular", ["okular", "-p", str(sayfa), yol]),
        ("atril", ["atril", "-i", str(sayfa), yol]),
        ("xreader", ["xreader", "-i", str(sayfa), yol]),
        ("zathura", ["zathura", "-P", str(sayfa), yol]),
    ]
    # Önce kullanıcının varsayılan görüntüleyicisi, sonra kurulu olan ilki
    adaylar.sort(key=lambda a: a[0] not in varsayilan)
    for ad, komut in adaylar:
        if shutil.which(ad):
            return komut
    return None


def _baslat(komut):
    """Programı arka planda başlatır (testlerde yerine sahtesi konur)."""
    subprocess.Popen(komut, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _sistemle_ac(hedef):
    if IS_WINDOWS:
        os.startfile(hedef)                                   # noqa: windows'a özel
    else:
        _baslat(["open" if IS_MAC else "xdg-open", hedef])


def klasoru_ac(yol):
    """Klasörü dosya yöneticisinde açar (yoksa önce oluşturur)."""
    os.makedirs(yol, exist_ok=True)
    _sistemle_ac(os.path.normpath(yol))


def klasorde_goster(yol):
    """Dosyanın klasörünü açar ve (mümkünse) dosyayı seçili gösterir."""
    yol = os.path.normpath(yol)
    if not os.path.exists(yol):
        raise FileNotFoundError(f"Dosya artık yok: {yol}")
    if IS_WINDOWS:
        _baslat(["explorer", f"/select,{yol}"])
    elif IS_MAC:
        _baslat(["open", "-R", yol])
    elif shutil.which("gdbus"):                       # GNOME/KDE/XFCE dosya yöneticileri bu D-Bus arayüzünü bilir
        _baslat(["gdbus", "call", "--session", "--dest", "org.freedesktop.FileManager1",
                 "--object-path", "/org/freedesktop/FileManager1",
                 "--method", "org.freedesktop.FileManager1.ShowItems", f"['{Path(yol).as_uri()}']", ""])
    else:
        _sistemle_ac(os.path.dirname(yol))
    return f"Klasör açıldı: {os.path.dirname(yol)}"


def ac(yol, konum=""):
    """
    Kaynağı açar. Sonuç: ne yapıldığını anlatan kısa metin.
    Notlar için 'not' döner (arayüz Notlar sekmesine geçer).
    """
    yol = os.path.normpath(yol)                     # "/" ve "\\" karışık gelse de (Windows) doğru eşleşsin
    if yol.startswith(rag.NOT_DIR + os.sep):
        return "not"
    if yol.startswith(rag.WEB_DIR + os.sep):
        w = rag._web_yoldan(yol)
        if w:
            webbrowser.open(w["url"])
            return f"Tarayıcıda açıldı: {w['url']}"
    if not os.path.exists(yol):
        raise FileNotFoundError(f"Dosya artık yok: {yol}")

    sayfa = sayfa_no(konum)
    if yol.lower().endswith(".pdf") and sayfa:
        if IS_WINDOWS or IS_MAC:
            # Tarayıcılar ve Edge PDF'i #page=N ile istenen sayfada açar
            webbrowser.open(Path(yol).resolve().as_uri() + f"#page={sayfa}")
            return f"{os.path.basename(yol)} {sayfa}. sayfada açıldı"
        komut = pdf_komutu(yol, sayfa)
        if komut:
            _baslat(komut)
            return f"{os.path.basename(yol)} {sayfa}. sayfada açıldı"
    _sistemle_ac(yol)
    return f"{os.path.basename(yol)} açıldı" + (f" (s.{sayfa} – bu program sayfaya atlayamıyor)" if sayfa else "")
