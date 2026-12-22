"""Sistemin kendi dosya/klasör seçicisi.

Linux'ta Tk'nin dosya penceresi eski ve kaba görünür. Burada önce masaüstünün kendi seçicisi
(xdg-desktop-portal: GNOME'da Dosyalar'ın penceresi) denenir, olmazsa zenity, en son Tk.
Windows ve macOS'ta Tk zaten sistemin penceresini açar.

Seçici açıkken arayüz donmasın diye seçim ayrı bir iş parçacığında yapılır; sonuç `bitince`
fonksiyonuna Tk'nin kendi iş parçacığında verilir (iptalde None).
"""
import os
import secrets
import shutil
import subprocess
import sys
import threading
from urllib.parse import unquote, urlparse

IS_LINUX = sys.platform.startswith("linux")


class _Yok(Exception):
    """Bu yöntem burada kullanılamıyor; bir sonrakini dene."""


def _portal(baslik, klasor, baslangic, desenler, zaman_asimi=600, coklu=False):
    try:
        from jeepney import DBusAddress, MatchRule, new_method_call
        from jeepney.io.blocking import open_dbus_connection, Proxy
        from jeepney.bus_messages import message_bus
    except ImportError as e:
        raise _Yok from e
    try:
        baglanti = open_dbus_connection(bus="SESSION")
    except Exception as e:
        raise _Yok from e
    try:
        jeton = "dodi" + secrets.token_hex(6)
        gonderen = baglanti.unique_name.lstrip(":").replace(".", "_")
        istek_yolu = f"/org/freedesktop/portal/desktop/request/{gonderen}/{jeton}"
        kural = MatchRule(type="signal", interface="org.freedesktop.portal.Request", member="Response",
                          path=istek_yolu)
        Proxy(message_bus, baglanti).AddMatch(kural)
        portal = DBusAddress("/org/freedesktop/portal/desktop", bus_name="org.freedesktop.portal.Desktop",
                             interface="org.freedesktop.portal.FileChooser")
        secenekler = {"handle_token": ("s", jeton), "modal": ("b", True), "directory": ("b", klasor),
                      "multiple": ("b", coklu)}
        if baslangic and os.path.isdir(baslangic):
            secenekler["current_folder"] = ("ay", os.fsencode(baslangic) + b"\0")
        if desenler and not klasor:
            secenekler["filters"] = ("a(sa(us))", [(ad, [(0, d) for d in ds]) for ad, ds in desenler])
        with baglanti.filter(kural) as kuyruk:
            try:
                baglanti.send_and_get_reply(new_method_call(portal, "OpenFile", "ssa{sv}",
                                                            ("", baslik, secenekler)))
            except Exception as e:            # portal ya da FileChooser arayüzü yok
                raise _Yok from e
            cevap = baglanti.recv_until_filtered(kuyruk, timeout=zaman_asimi)
        kod, sonuc = cevap.body
        if kod != 0 or not sonuc.get("uris", ("as", []))[1]:
            return None                       # kullanıcı vazgeçti
        yollar = [unquote(urlparse(u).path) for u in sonuc["uris"][1]]
        return yollar if coklu else yollar[0]
    finally:
        baglanti.close()


def _zenity(baslik, klasor, baslangic, desenler, coklu=False):
    if not shutil.which("zenity"):
        raise _Yok
    komut = ["zenity", "--file-selection", f"--title={baslik}"]
    if klasor:
        komut.append("--directory")
    if coklu:
        komut += ["--multiple", "--separator=\n"]
    if baslangic:
        komut.append(f"--filename={baslangic.rstrip('/')}/")
    for ad, ds in desenler or []:
        komut.append(f"--file-filter={ad} | {' '.join(ds)}")
    s = subprocess.run(komut, capture_output=True, text=True)
    if coklu:
        return s.stdout.strip().splitlines() or None
    return s.stdout.strip() or None


def _sec(parent, baslik, klasor, baslangic, desenler, bitince, **secenek):
    def tk_ile():
        from tkinter import filedialog
        if klasor:
            yol = filedialog.askdirectory(parent=parent, title=baslik, initialdir=baslangic)
        else:
            sor = filedialog.askopenfilenames if secenek.get("coklu") else filedialog.askopenfilename
            yol = sor(parent=parent, title=baslik, initialdir=baslangic,
                      filetypes=[(ad, " ".join(ds)) for ad, ds in desenler or []])
        bitince(yol or None)

    if not IS_LINUX:
        tk_ile()
        return

    def calis():
        for yontem in (_portal, _zenity):
            try:
                yol = yontem(baslik, klasor, baslangic, desenler, **secenek)
                parent.after(0, lambda: bitince(yol))
                return
            except _Yok:
                continue
            except Exception:
                break                         # beklenmedik hata: Tk'ye düş
        parent.after(0, tk_ile)
    threading.Thread(target=calis, daemon=True).start()


def klasor_sec(parent, baslik, bitince, baslangic=None):
    _sec(parent, baslik, True, baslangic or os.path.expanduser("~"), None, bitince)


def dosya_sec(parent, baslik, bitince, baslangic=None, desenler=None):
    """desenler: [("JSON", ["*.json"]), ...]"""
    _sec(parent, baslik, False, baslangic or os.path.expanduser("~"), desenler, bitince)


def dosyalar_sec(parent, baslik, bitince, baslangic=None, desenler=None):
    """Birden çok dosya; bitince([yol, ...]) ya da iptalde None."""
    _sec(parent, baslik, False, baslangic or os.path.expanduser("~"), desenler, bitince, coklu=True)
