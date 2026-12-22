"""Yakınlaştırma, iki türlü:
- Touchpad'de iki parmakla kıstırma: pencere aynı kalır, görüntü anlık büyür (buyutec.py).
- Ctrl + kaydırma ve Ctrl +/−/0: yazılar, düğmeler ve pencere birlikte büyür; ölçek saklanır.

Tk kıstırma hareketini tanımaz: Linux'ta X sunucusundan (XInput 2.4) doğrudan dinlenir. Windows'ta
touchpad kıstırması Ctrl + tekerlek olarak gelir, yani ikinci türü çalıştırır.
"""
import ctypes
import ctypes.util
import logging
import sys
import time
import tkinter

import customtkinter as ctk
from PIL import Image

from dodi import ayarlar
from dodi.arayuz.buyutec import KAPANMA, Buyutec

log = logging.getLogger(__name__)

EN_AZ, EN_COK, ADIM = 0.8, 2.0, 0.05
EN_KUCUK_PENCERE = (400, 500)
UYGULAMA_GECIKMESI = 90      # ms: hareket sürerken her olayda değil, kısa duraklamada yeniden çizilir


def sinirla(olcek):
    """Ölçeği %80–200 arasına ve %5'lik adımlara oturtur; bozuk ayarda 1.0."""
    try:
        olcek = float(olcek)
    except (TypeError, ValueError):
        return 1.0
    if olcek != olcek:
        return 1.0
    return round(round(min(EN_COK, max(EN_AZ, olcek)) / ADIM) * ADIM, 2)


class YakinlastirmaMixin:
    olcek = 1.0

    def yakinlastirma_kur(self):
        self._hedef_olcek = self.olcek
        self._olcek_isi = self._baslik_isi = None
        self._kistirma = self._istenen_boy = self._buyutec = None
        self.bind("<Key>", lambda e: self.buyutec_kapat(), add="+")
        for olay, yon in (("<Control-Button-4>", 1), ("<Control-Button-5>", -1),
                          ("<Control-plus>", 2), ("<Control-equal>", 2), ("<Control-KP_Add>", 2),
                          ("<Control-minus>", -2), ("<Control-KP_Subtract>", -2)):
            self._olcek_bagla(olay, lambda e, y=yon: self.yakinlastir(self._hedef_olcek + y * ADIM))
        self._olcek_bagla("<Control-MouseWheel>", lambda e: self.yakinlastir(
            self._hedef_olcek + (ADIM if e.delta > 0 else -ADIM)))
        self._olcek_bagla("<Control-Key-0>", lambda e: self.yakinlastir(1.0))
        self.bind("<Configure>", self._boyut_geldi, add="+")
        kayitli = sinirla(ayarlar.al("olcek", 1.0))
        if kayitli != 1.0:
            self._hedef_olcek = kayitli
            self._olcegi_uygula()
        self.after(800, self._kistirma_kur)

    def _olcek_bagla(self, olay, islev):
        def calis(e):
            islev(e)
            return "break"
        self.bind_all(olay, calis)
        self.bind_class("Text", olay, calis)          # metin kutusu aynı anda kaymasın

    def pencere_boyu(self, en, boy):
        """Açılır pencerenin geometry boyutu: içindekiler ölçekle büyüdüğü için pencere de büyür, ekrana sığar."""
        return (f"{min(round(en * self.olcek), self.winfo_screenwidth())}x"
                f"{min(round(boy * self.olcek), self.winfo_screenheight() - 80)}")

    def _boyut_geldi(self, e):
        """İstenen boyut pencereye yansıdı: bundan sonra pencerenin gerçek boyutu esas alınır."""
        if e.widget is self and self._istenen_boy and abs(e.width - self._istenen_boy[0]) <= 4 \
                and abs(e.height - self._istenen_boy[1]) <= 4:
            self._istenen_boy = None

    def yakinlastir(self, olcek):
        """Yeni ölçeği hedefler; art arda gelen istekler tek çizimde birleşir."""
        yeni = sinirla(olcek)
        if yeni == self._hedef_olcek:
            return
        self._hedef_olcek = yeni
        self.title(f"Dodi AI · %{round(yeni * 100)}")
        for is_ in (self._olcek_isi, self._baslik_isi):
            if is_:
                self.after_cancel(is_)
        self._baslik_isi = self.after(1500, lambda: self.title("Dodi AI"))
        self._olcek_isi = self.after(UYGULAMA_GECIKMESI, self._olcegi_uygula)

    def _olcegi_uygula(self):
        self._olcek_isi = None
        oran = self._hedef_olcek / self.olcek
        if oran == 1:
            return
        normal = self.state() == "normal"
        en, boy = self.winfo_width(), self.winfo_height()
        if en <= 1:                                   # açılış: pencere henüz çizilmedi
            en, boy = self.window_width, self.window_height
        elif self._istenen_boy and time.monotonic() - self._istenen_boy[2] < 5:
            en, boy = self._istenen_boy[:2]           # önceki büyütme pencereye henüz yansımadı
        self.olcek = self._hedef_olcek
        ctk.set_widget_scaling(self.olcek)
        tkinter.Wm.maxsize(self, 100_000, 100_000)    # CTk ölçek değişince boyutu 1 sn kilitler; kilidi aç
        ekran_en, ekran_boy = self.winfo_screenwidth(), self.winfo_screenheight() - 80
        en_az = [min(int(b * self.olcek), e) for b, e in zip(EN_KUCUK_PENCERE, (ekran_en, ekran_boy))]
        self.minsize(*en_az)
        if normal:
            en = max(en_az[0], min(round(en * oran), ekran_en))
            boy = max(en_az[1], min(round(boy * oran), ekran_boy))
            x, y = self.winfo_x(), self.winfo_y()
            konum = ""
            if x + en > ekran_en or y + boy > ekran_boy:      # ekranın dışına taşmasın
                konum = f"+{max(0, min(x, ekran_en - en))}+{max(0, min(y, ekran_boy - boy))}"
            self.geometry(f"{en}x{boy}{konum}")
            self._istenen_boy = (en, boy, time.monotonic())
        ayarlar.kaydet(olcek=self.olcek)

    # ------------------------------------------------ touchpad kıstırma (Linux)
    def _kistirma_kur(self):
        if not sys.platform.startswith("linux"):
            return
        try:
            self._kistirma = KistirmaDinleyici(self.winfo_id())
            self.tk.createfilehandler(self._kistirma.fd, tkinter.READABLE, lambda *_: self._kistirma_oku())
        except Exception as e:
            self._kistirma = None
            log.info("Touchpad kıstırma kullanılamıyor (%s); Ctrl + kaydırma çalışır.", e)

    def _kistirma_oku(self):
        for asama, oran, x, y, dx, dy in self._kistirma.oku():
            acik = self._buyutec and self._buyutec.acik
            if asama == "basla":
                self._kistirma_tabani = self._buyutec.olcek if acik else 1.0
            elif asama == "surdur":
                if not acik:
                    if oran <= 1.01:                      # büyütme yokken küçültme: yapacak bir şey yok
                        continue
                    goruntu = self._kistirma.goruntu(self.winfo_width(), self.winfo_height())
                    if goruntu is None:
                        continue
                    self._buyutec = Buyutec(self, goruntu)
                self._buyutec.buyut(getattr(self, "_kistirma_tabani", 1.0) * oran, x, y, dx, dy)
            elif acik and self._buyutec.olcek < KAPANMA:
                self.buyutec_kapat()

    def buyutec_kapat(self):
        if self._buyutec:
            self._buyutec.kapat()
            self._buyutec = None

    def yakinlastirma_kapat(self):
        if self._kistirma:
            self.tk.deletefilehandler(self._kistirma.fd)
            self._kistirma.kapat()
            self._kistirma = None


# ---------------------------------------------------------------- XInput 2.4
class _Cerez(ctypes.Structure):                       # XGenericEventCookie
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("extension", ctypes.c_int), ("evtype", ctypes.c_int),
                ("cookie", ctypes.c_uint), ("data", ctypes.c_void_p)]


class _Olay(ctypes.Union):                            # XEvent
    _fields_ = [("type", ctypes.c_int), ("cerez", _Cerez), ("dolgu", ctypes.c_long * 24)]


class _Maske(ctypes.Structure):                       # XIEventMask
    _fields_ = [("deviceid", ctypes.c_int), ("mask_len", ctypes.c_int),
                ("mask", ctypes.POINTER(ctypes.c_ubyte))]


class _Goruntu(ctypes.Structure):                     # XImage (bits_per_pixel'e kadar)
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int),
                ("format", ctypes.c_int), ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int),
                ("bitmap_unit", ctypes.c_int), ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int),
                ("depth", ctypes.c_int), ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]


class _Kistirma(ctypes.Structure):                    # XIGesturePinchEvent (scale'e kadar)
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("extension", ctypes.c_int), ("evtype", ctypes.c_int),
                ("time", ctypes.c_ulong), ("deviceid", ctypes.c_int), ("sourceid", ctypes.c_int),
                ("detail", ctypes.c_int), ("root", ctypes.c_ulong), ("event", ctypes.c_ulong),
                ("child", ctypes.c_ulong)] + [(ad, ctypes.c_double) for ad in (
                    "root_x", "root_y", "event_x", "event_y", "delta_x", "delta_y",
                    "delta_unaccel_x", "delta_unaccel_y", "scale")]


_HATA_ISLEVI = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


class KistirmaDinleyici:
    """Bir pencerenin kıstırma olaylarını Tk'den ayrı bir X bağlantısıyla dinler."""
    ASAMALAR = {27: "basla", 28: "surdur", 29: "bitir"}
    GENERIC_EVENT = 35

    def __init__(self, pencere):
        self._d = None
        x = self._x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        xi = ctypes.CDLL(ctypes.util.find_library("Xi") or "libXi.so.6")
        P = ctypes.c_void_p
        x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = P, [ctypes.c_char_p]
        x.XSetErrorHandler.restype, x.XSetErrorHandler.argtypes = P, [P]
        x.XSync.argtypes = [P, ctypes.c_int]
        x.XGetEventData.argtypes = x.XFreeEventData.argtypes = [P, ctypes.POINTER(_Cerez)]
        x.XNextEvent.argtypes = [P, ctypes.POINTER(_Olay)]
        x.XQueryExtension.argtypes = [P, ctypes.c_char_p] + [ctypes.POINTER(ctypes.c_int)] * 3
        x.XGetImage.restype = ctypes.POINTER(_Goruntu)
        x.XGetImage.argtypes = [P, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                                ctypes.c_ulong, ctypes.c_int]
        x.XFree.argtypes = [P]
        self._pencere = pencere
        for f in (x.XPending, x.XConnectionNumber, x.XCloseDisplay):
            f.argtypes = [P]
        xi.XIQueryVersion.argtypes = [P] + [ctypes.POINTER(ctypes.c_int)] * 2
        xi.XISelectEvents.argtypes = [P, ctypes.c_ulong, ctypes.POINTER(_Maske), ctypes.c_int]

        self._d = x.XOpenDisplay(None)
        if not self._d:
            raise OSError("X display")
        try:
            kod, a, b = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
            if not x.XQueryExtension(self._d, b"XInputExtension", kod, a, b):
                raise OSError("XInput")
            self._kod = kod.value
            ana, alt = ctypes.c_int(2), ctypes.c_int(4)
            if xi.XIQueryVersion(self._d, ana, alt) or (ana.value, alt.value) < (2, 4):
                raise OSError(f"XInput {ana.value}.{alt.value} < 2.4")
            bitler = (ctypes.c_ubyte * 4)()
            for olay in self.ASAMALAR:
                bitler[olay >> 3] |= 1 << (olay & 7)
            maske = _Maske(1, 4, ctypes.cast(bitler, ctypes.POINTER(ctypes.c_ubyte)))     # 1 = XIAllMasterDevices
            if self._korumali(lambda: xi.XISelectEvents(self._d, pencere, maske, 1))[1]:
                raise OSError("XISelectEvents")
        except Exception:
            self.kapat()
            raise
        self.fd = x.XConnectionNumber(self._d)

    def _korumali(self, is_):
        """X'in varsayılan hata işlevi programı kapatır; burada hata yalnızca bildirilir. (sonuç, hata var mı)"""
        hatalar = []
        islev = _HATA_ISLEVI(lambda d, e: hatalar.append(1) or 0)
        eski = self._x.XSetErrorHandler(ctypes.cast(islev, ctypes.c_void_p))
        try:
            sonuc = is_()
            self._x.XSync(self._d, 0)
        finally:
            self._x.XSetErrorHandler(eski)
        return sonuc, bool(hatalar)

    def goruntu(self, en, boy):
        """Pencerenin o anki görüntüsü (PIL) ya da alınamazsa None."""
        g, _hata = self._korumali(lambda: self._x.XGetImage(self._d, self._pencere, 0, 0, en, boy,
                                                            0xFFFFFFFF, 2))       # tüm bitler, ZPixmap
        if not g:
            return None
        r = g.contents
        try:
            if r.bits_per_pixel != 32 or r.byte_order != 0:
                return None
            veri = ctypes.string_at(r.data, r.bytes_per_line * r.height)
            return Image.frombytes("RGB", (r.width, r.height), veri, "raw", "BGRX", r.bytes_per_line)
        finally:
            self._x.XFree(r.data)
            self._x.XFree(ctypes.cast(g, ctypes.c_void_p))

    def oku(self):
        """Bekleyen olaylar: [("basla" | "surdur" | "bitir", başlangıca göre oran, x, y, dx, dy)]"""
        sonuc = []
        while self._d and self._x.XPending(self._d):
            olay = _Olay()
            self._x.XNextEvent(self._d, olay)
            c = olay.cerez
            if olay.type != self.GENERIC_EVENT or c.extension != self._kod:
                continue
            if self._x.XGetEventData(self._d, c):
                if c.evtype in self.ASAMALAR:
                    veri = ctypes.cast(c.data, ctypes.POINTER(_Kistirma)).contents
                    sonuc.append((self.ASAMALAR[c.evtype], veri.scale, veri.event_x, veri.event_y,
                                  veri.delta_x, veri.delta_y))
                self._x.XFreeEventData(self._d, c)
        return sonuc

    def kapat(self):
        if self._d:
            self._x.XCloseDisplay(self._d)
            self._d = None
