"""
Ekranın bir bölümünü alıp yerel görsel modele (qwen3-vl) sorar: "bu ne diyor?", "bu hata ne demek?".

- Linux Wayland (GNOME, KDE...): xdg-desktop-portal Screenshot, interactive=True. Masaüstünün kendi
  ekran görüntüsü arayüzü açılır, alanı kullanıcı seçer. (jeepney ile D-Bus)
- Windows / Linux X11: PIL.ImageGrab ile tüm ekran alınır, arayüz bir seçim katmanı gösterir.
- Görüntü bilgisayardan çıkmaz; soru Ollama'daki yerel modele gider.
"""
import io
import os
import sys
import secrets
from urllib.parse import unquote, urlparse

from dodi import rag, dil

IS_WINDOWS = sys.platform.startswith("win")
WAYLAND = bool(os.getenv("WAYLAND_DISPLAY")) or os.getenv("XDG_SESSION_TYPE") == "wayland"


class Iptal(Exception):
    """Kullanıcı ekran görüntüsünü iptal etti."""


def portal_ile_al(zaman_asimi=120):
    """xdg-desktop-portal ile etkileşimli ekran görüntüsü. PNG baytlarını döner."""
    from jeepney import DBusAddress, MatchRule, new_method_call
    from jeepney.io.blocking import open_dbus_connection, Proxy
    from jeepney.bus_messages import message_bus

    baglanti = open_dbus_connection(bus="SESSION")
    try:
        jeton = "dodi" + secrets.token_hex(6)
        gonderen = baglanti.unique_name.lstrip(":").replace(".", "_")
        istek_yolu = f"/org/freedesktop/portal/desktop/request/{gonderen}/{jeton}"
        kural = MatchRule(type="signal", interface="org.freedesktop.portal.Request", member="Response",
                          path=istek_yolu)
        Proxy(message_bus, baglanti).AddMatch(kural)
        portal = DBusAddress("/org/freedesktop/portal/desktop", bus_name="org.freedesktop.portal.Desktop",
                             interface="org.freedesktop.portal.Screenshot")
        with baglanti.filter(kural) as kuyruk:
            baglanti.send_and_get_reply(new_method_call(portal, "Screenshot", "sa{sv}", (
                "", {"handle_token": ("s", jeton), "interactive": ("b", True), "modal": ("b", True)})))
            cevap = baglanti.recv_until_filtered(kuyruk, timeout=zaman_asimi)
        kod, sonuc = cevap.body
        if kod != 0:
            raise Iptal("Ekran görüntüsü iptal edildi.")
        yol = unquote(urlparse(sonuc["uri"][1]).path)
        with open(yol, "rb") as f:
            veri = f.read()
        try:
            os.remove(yol)            # portal ~/Resimler'e kaydeder; Dodi için alınanı geride bırakma
        except OSError:
            pass
        return veri
    finally:
        baglanti.close()


def tum_ekran():
    """Windows/X11: tüm ekranın PIL görüntüsü."""
    from PIL import ImageGrab
    return ImageGrab.grab(all_screens=True)


def png(goruntu):
    tampon = io.BytesIO()
    goruntu.save(tampon, "PNG")
    return tampon.getvalue()


EKRAN_SISTEM = ("Sen Dodi'sin. Kullanıcı ekranının bir bölümünü gösteriyor. Görüntüdeki yazıları, hata "
                "mesajlarını, tabloları ve grafikleri dikkatle oku ve soruyu {dil}, kısa ve net cevapla. "
                "Görüntüde olmayan bir şeyi varmış gibi anlatma; emin olmadığın yeri söyle.")


def sor_akis(png_bayt, soru=""):
    """Görüntü hakkında yerel görsel modelden parça parça cevap."""
    rag._ollama_kontrol()
    d = dil.cevap_dili(soru) if soru.strip() else dil.su_an()
    soru = soru.strip() or ("What does this say? Briefly explain the key points." if d == "en"
                            else "Bu ne diyor? Önemli noktaları kısaca açıkla.")
    goruntu_modeli = rag.OCR_MODEL
    for parca in rag._ollama_istemci().chat(
            model=goruntu_modeli, keep_alive=rag.KEEP_ALIVE, stream=True,
            messages=[{"role": "system", "content": EKRAN_SISTEM.format(dil=dil.ad(d))},
                      {"role": "user", "content": soru, "images": [rag._png_kucult(png_bayt)]}],
            options={"temperature": 0.2, "num_ctx": rag.BAGLAM, "num_predict": 1200}):
        yield parca["message"]["content"]
