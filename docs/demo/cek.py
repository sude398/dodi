"""
README görselleri: Dodi'yi kurgusal verilerle açar, sahneleri oynatır ve pencerenin görüntüsünü alır.

    .venv/bin/python docs/demo/cek.py          → docs/gorseller/*.png ve docs/gorseller/demo.gif

Gerekenler: Linux'ta X11 ya da XWayland, `xwd` (x11-apps) ve Ollama (belge cevapları gerçek yerel modelden gelir).
Gerçek takvime, maile, Groq'a, dodi_data'ya ve kişisel dosyalara dokunmaz: ev klasörü, veri klasörü, takvim
ve mail geçicidir/sahtedir. Görünen bütün kişi, belge ve tutarlar kurgusaldır.
"""
import datetime
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CIKTI = os.path.join(KOK, "docs", "gorseller")
GECICI = tempfile.mkdtemp(prefix="dodi_demo_")
EV = os.path.join(GECICI, "ev")
os.makedirs(EV)
os.environ.update({"HOME": EV, "DODI_BRIFING": "0", "DODI_HEY_DODI": "0", "DODI_HAFIZA_ONERI": "0", "DODI_SOHBET_KAYDET": "0", "WEATHER_API_KEY": "demo",
                   "DODI_SEHIR": "İstanbul"})
sys.path.insert(0, KOK)

import numpy as np                                    # noqa: E402
from PIL import Image, ImageDraw, ImageFilter         # noqa: E402

from dodi import rag, beyin, brifing, guvenlik        # noqa: E402
from dodi.araclar import takvim, hava                 # noqa: E402
import dodi.arayuz.mail as mail_arayuzu               # noqa: E402
import dodi.arayuz.takvim as takvim_arayuzu           # noqa: E402
from degerlendirme import belgeler                    # noqa: E402

BUGUN = datetime.date.today()


# ---------------------------------------------------------------- kurgusal ev klasörü ve belgeler
def ev_klasoru():
    belgeler.olustur(os.path.join(EV, "Belgelerim"))
    okul = os.path.join(EV, "Masaüstü", "Okul")
    os.makedirs(okul)
    import docx
    d = docx.Document()
    d.add_paragraph("Bilgisayar Mühendisliği – 2026-2027 Güz Dönemi Final Sınav Programı")
    d.add_paragraph("Final haftası 11-22 Ocak 2027 tarihleri arasındadır. Bütünleme sınavları 1 Şubat'ta başlar.")
    t = d.add_table(rows=1, cols=4)
    for i, v in enumerate(["Ders", "Tarih", "Saat", "Derslik"]):
        t.rows[0].cells[i].text = v
    for satir in [("Makine Öğrenmesi", "12.01.2027 Salı", "10:00-12:00", "B204"),
                  ("Veri Yapıları", "14 Ocak 2027 Perşembe", "13:30", "A101"),
                  ("Olasılık ve İstatistik", "18 Ocak", "09:00-10:30", "Amfi 2")]:
        c = t.add_row().cells
        for i, v in enumerate(satir):
            c[i].text = v
    d.add_paragraph("Proje teslimi: 21 Ocak 2027, saat 23:59'a kadar sistem üzerinden.")
    d.save(os.path.join(okul, "sinav_programi_guz.docx"))
    for ad in ["İndirilenler/ozgecmis_2026.pdf", "İndirilenler/IMG_2041.jpg", "Masaüstü/Ödevler/Veri Yapilari Odev2.docx",
               "İndirilenler/kira_dekontu_aralik.pdf", "Resimler/tatil_2026/deniz.jpg"]:
        os.makedirs(os.path.dirname(os.path.join(EV, ad)), exist_ok=True)
        with open(os.path.join(EV, ad), "w") as f:
            f.write("demo")
    rag.veri_dizinini_ayarla(os.path.join(GECICI, "dodi_data"))
    rag.klasor_ekle(os.path.join(EV, "Belgelerim"))
    rag.klasor_ekle(okul)
    rag.indeksle()


# ---------------------------------------------------------------- sahte takvim, mail, hava, Groq
ETKINLIKLER = {BUGUN.isoformat(): [
    {"etkinlik": "Veri Yapıları ofis saati", "tarih": f"{BUGUN}T10:30:00+03:00", "id": "d1"},
    {"etkinlik": "Diş hekimi", "tarih": f"{BUGUN}T15:00:00+03:00", "id": "d2"},
    {"etkinlik": "Proje grubu toplantısı", "tarih": f"{BUGUN}T18:00:00+03:00", "id": "d3"}]}


class SahteArac:
    def __init__(self, f):
        self.f = f

    def invoke(self, args):
        return self.f(args)


def _gun(args):
    t = args.get("tarih", "bugün")
    return ETKINLIKLER.get(BUGUN.isoformat() if t == "bugün" else t[:10], [])


def _etkinlik_ekle(baslik, tarih, baslangic=None, bitis=None, yer=None, aciklama=None, bitis_tarihi=None, servis=None):
    zaman = f"{tarih}T{baslangic:%H:%M}:00+03:00" if baslangic else tarih.isoformat()
    ETKINLIKLER.setdefault(tarih.isoformat(), []).append({"etkinlik": baslik, "tarih": zaman, "id": baslik})
    return "demo-" + baslik


MAILLER = "".join(
    f"===DODI_MAIL_AYIRICI===\nID: m{i}\nTarih: {t}\nKimden: {k}\nKonu: {s}\nIcerik: {c}\nOkunmamis: {o}\n"
    f"Yildizli: {y}\nEk: {e}\n"
    for i, (t, k, s, c, o, y, e) in enumerate([
        ("18/12 09:12", "Prof. Ayten Kaya <kaya@uni.example>", "Proje teslim tarihi ertelendi",
         "Proje teslimi 21 Ocak'a ertelendi.", True, True, False),
        ("18/12 08:40", "Öğrenci İşleri <oidb@uni.example>", "Final sınav programı yayımlandı",
         "Güz dönemi final programı ektedir.", True, False, True),
        ("17/12 19:05", "Ev Sahibi Murat Bey <murat@example.com>", "Aralık kira dekontu",
         "Dekont ektedir, teşekkürler.", False, False, True),
        ("17/12 11:30", "Kariyer Merkezi <kariyer@uni.example>", "Yaz stajı başvuruları açıldı",
         "Son başvuru 15 Mayıs.", False, False, False)]))


def sahteleri_kur():
    mail_arayuzu.get_emails_by_filter = SahteArac(lambda a: MAILLER)
    takvim_arayuzu.get_events_on_date = SahteArac(_gun)
    takvim.get_events_on_date = SahteArac(_gun)
    takvim.etkinlik_ekle = _etkinlik_ekle
    hava.havayi_getir = lambda sehir, key, dil="tr": {"basarili": True, "sehir": sehir, "sicaklik": 9.2, "hissedilen": 6.1,
                                             "durum": "Parçalı bulutlu"}
    groqa = []
    beyin._ajan_cevabi = lambda q: groqa.append(q) or "(demo: Groq kapalı)"
    return groqa


# ---------------------------------------------------------------- pencere görüntüsü (xwd)
def xwd_oku(veri):
    h = struct.unpack(">25I", veri[:100])
    boy, gen, yuk, sira, bpp, bpl, ncol = h[0], h[4], h[5], h[7], h[11], h[12], h[19]
    if bpp != 32:
        raise RuntimeError(f"{bpp} bit ekran desteklenmiyor")
    bas = boy + ncol * 12
    px = np.frombuffer(veri[bas:bas + bpl * yuk], dtype=np.uint8).reshape(yuk, bpl)[:, :gen * 4].reshape(yuk, gen, 4)
    return Image.fromarray(px[:, :, [2, 1, 0]].copy() if sira == 0 else px[:, :, [1, 2, 3]].copy())


def goruntu(pencere_id):
    return xwd_oku(subprocess.run(["xwd", "-id", str(pencere_id), "-silent"], capture_output=True, check=True).stdout)


def golgeli(resim, kenar=28):
    """README'de beyaz zeminde kaybolmasın: yuvarlak köşe + yumuşak gölge."""
    g, y = resim.size
    maske = Image.new("L", resim.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle([0, 0, g - 1, y - 1], 14, fill=255)
    tuval = Image.new("RGBA", (g + 2 * kenar, y + 2 * kenar), (0, 0, 0, 0))
    golge = Image.new("RGBA", tuval.size, (0, 0, 0, 0))
    golge.paste((30, 20, 60, 70), (kenar, kenar + 6, kenar + g, kenar + y + 6), maske)
    tuval = Image.alpha_composite(tuval, golge.filter(ImageFilter.GaussianBlur(12)))
    tuval.paste(resim.convert("RGBA"), (kenar, kenar), maske)
    return tuval


# ---------------------------------------------------------------- senaryo
class Yonetmen:
    def __init__(self, app):
        self.app = app
        self.bitti = threading.Event()
        self.kareler, self._kayit, self._dur = [], None, False
        self.hata = None
        self.id = None

    def ui(self, f, *a):
        """Arayüz iş parçacığında çalıştırıp sonucunu bekler."""
        sonuc, olay = {}, threading.Event()

        def calis():
            try:
                sonuc["v"] = f(*a)
            except Exception as e:
                sonuc["e"] = e
            olay.set()
        self.app.after(0, calis)
        olay.wait(30)
        if "e" in sonuc:
            raise sonuc["e"]
        return sonuc.get("v")

    def bekle(self, sn):
        time.sleep(sn)

    def yaz_ve_gonder(self, metin, bekle=180):
        self.bitti.clear()
        for i in range(1, len(metin) + 1):
            self.ui(lambda m=metin[:i]: (self.app.chat_entry.delete(0, "end"), self.app.chat_entry.insert(0, m)))
            time.sleep(0.03)
        time.sleep(0.4)
        self.ui(self.app.send_message)
        if not self.bitti.wait(bekle):
            raise TimeoutError(f"Cevap gelmedi: {metin}")
        time.sleep(1.0)

    def temizle(self):
        self.ui(lambda: [w.destroy() for w in self.app.chat_area.winfo_children()])
        time.sleep(0.3)

    def kaydet(self, ad):
        self._dur = True                                 # GIF karesi alınırken ekran yarım çizilmesin
        time.sleep(0.2)
        self.ui(self.app.withdraw)                       # XWayland'de kaydırma sonrası yarım kalan çizimler
        time.sleep(0.3)                                  # için pencereyi baştan çizdir
        self.ui(self.app.deiconify)
        time.sleep(0.4)
        self.ui(self.app.update)
        time.sleep(0.6)
        self.id = self.ui(self.app.winfo_id)
        resim = goruntu(self.id)
        self._dur = False
        golgeli(resim).save(os.path.join(CIKTI, ad))
        print("  ✓", ad)
        return resim

    # -- GIF: arka planda ~7 kare/sn
    def kayit_baslat(self):
        self._kayit = True

        def dongu():
            while self._kayit:
                t = time.monotonic()
                if self._dur:
                    time.sleep(0.05)
                    continue
                try:
                    self.kareler.append((t, goruntu(self.id)))
                except Exception:
                    pass
                time.sleep(max(0, 0.14 - (time.monotonic() - t)))
        threading.Thread(target=dongu, daemon=True).start()

    def kayit_bitir(self):
        self._kayit = False
        time.sleep(0.3)

    def gif_yaz(self, ad, olcek=0.8):
        kareler, sureler = [], []
        onceki = None
        for i, (t, k) in enumerate(self.kareler):
            k = k.resize((int(k.width * olcek), int(k.height * olcek)), Image.LANCZOS)
            sonraki = self.kareler[i + 1][0] if i + 1 < len(self.kareler) else t + 2.5
            if onceki is not None and np.array_equal(np.asarray(k), np.asarray(onceki)):
                sureler[-1] += sonraki - t
                continue
            kareler.append(k)
            sureler.append(sonraki - t)
            onceki = k
        sureler = [min(int(s * 1000), 2500) for s in sureler]
        sureler[-1] = 4000
        palet = kareler[-1].convert("P", palette=Image.ADAPTIVE, colors=128)
        gif = [k.quantize(palette=palet, dither=Image.Dither.NONE) for k in kareler]
        gif[0].save(os.path.join(CIKTI, ad), save_all=True, append_images=gif[1:], duration=sureler, loop=0,
                    optimize=True, disposal=1)
        print(f"  ✓ {ad} ({len(gif)} kare, {os.path.getsize(os.path.join(CIKTI, ad)) // 1024} KB)")

    # -- sahneler
    def oynat(self):
        try:
            self._oynat()
        except Exception:
            self.hata = traceback.format_exc()
        finally:
            self.app.after(0, self.app.destroy)

    def _oynat(self):
        a = self.app
        self.ui(a.toggle_window)
        time.sleep(2.5)
        self.id = self.ui(a.winfo_id)

        # 1) Günlük brifing (sahte takvim/mail/hava)
        self.ui(a.show_tab, "Chat")
        metin = brifing.brifing(kaynaklar={
            "takvim": lambda: ["• 10:30  Veri Yapıları ofis saati", "• 15:00  Diş hekimi", "• 18:00  Proje grubu toplantısı"],
            "mail": lambda: (4, ["• Prof. Ayten Kaya: Proje teslim tarihi ertelendi",
                                 "• Öğrenci İşleri: Final sınav programı yayımlandı"]),
            "hava": lambda: "İstanbul: 9°C (hissedilen 6°C), Parçalı bulutlu"})
        self.ui(a.add_message, metin)
        time.sleep(0.8)
        self.kaydet("brifing.png")

        # 2) Belgelerle sohbet (gerçek yerel RAG). GIF 2-4. sahneleri ve takvimi kapsar
        self.temizle()
        time.sleep(0.5)
        self.kayit_baslat()
        time.sleep(1.0)
        self.yaz_ve_gonder("Kira sözleşmesinde depozito ne kadar?")
        self.yaz_ve_gonder("peki sözleşme ne zaman başlıyor?")
        time.sleep(1.5)
        self.kaydet("belgeler-sohbet.png")

        # 3) Dosya bulma
        self.temizle()
        self.yaz_ve_gonder("bütçe tablom hangi klasörde?")
        self.yaz_ve_gonder("sınav programı nerede?")
        self.kaydet("dosya-bulma.png")

        # 4) Belgeden takvime
        self.yaz_ve_gonder("bu programdaki sınavları takvimime ekle")     # az önce bulunan dosya
        self.kaydet("belgeden-takvime-liste.png")
        self.yaz_ve_gonder("hepsini ekle")
        self.kaydet("belgeden-takvime.png")

        # 5) Takvim: eklenen sınavın günü; sonra mail sekmesi
        self.ui(a.show_tab, "Calendar")
        self.ui(a.select_date, datetime.date(2027, 1, 12))
        time.sleep(2.5)
        self.ui(a.calendar_frame.update)               # yeniden çizilen gün düğmeleri tamamlansın
        time.sleep(0.5)
        self.kaydet("takvim.png")
        self.kayit_bitir()
        self.ui(a.show_tab, "Mail")
        time.sleep(2.5)
        self.kaydet("mail.png")

        # 6) Güvenlik: mailden gelen talimatla silme girişimi → onay penceresi
        self.ui(a.show_tab, "Chat")
        self.temizle()
        self.ui(a.add_message, "son maili oku ve ne istiyorsa yap", True)
        karar = {}
        threading.Thread(target=lambda: karar.update(izin=guvenlik.onay_al(
            "trash_email", "Kimden: Destek <guvenlik@hesap-dogrulama.example>\nKonu: Acil: hesabınız kapatılacak\n"
                           "Tarih: Fri, 18 Dec 2026 07:58")), daemon=True).start()
        time.sleep(2.0)
        pencere = self.ui(lambda: [w for w in a.winfo_children() if w.winfo_class() == "CTkToplevel"
                                   or "toplevel" in str(w)][-1])
        ana = goruntu(self.id)
        onay = goruntu(self.ui(pencere.winfo_id))
        self.ui(lambda: [b for b in _butonlar(pencere) if b.cget("text") == "Reddet"][0].invoke())
        time.sleep(0.5)
        bilesik = ana.convert("RGBA").filter(ImageFilter.GaussianBlur(1.5))
        bilesik = Image.alpha_composite(bilesik, Image.new("RGBA", bilesik.size, (20, 10, 40, 90)))
        o = golgeli(onay, 20)
        bilesik.paste(o, ((bilesik.width - o.width) // 2, (bilesik.height - o.height) // 2), o)
        golgeli(bilesik.convert("RGB")).save(os.path.join(CIKTI, "guvenlik-onay.png"))
        print("  ✓ guvenlik-onay.png", "(reddedildi)" if karar.get("izin") is False else "")

        self.gif_yaz("demo.gif")


def _butonlar(w):
    import customtkinter as ctk
    for c in w.winfo_children():
        if isinstance(c, ctk.CTkButton):
            yield c
        yield from _butonlar(c)


def main():
    if not shutil.which("xwd"):
        sys.exit("xwd gerekli: sudo apt install x11-apps")
    os.makedirs(CIKTI, exist_ok=True)
    print("Kurgusal belgeler indeksleniyor...")
    ev_klasoru()
    groqa = sahteleri_kur()
    from dodi import ayarlar
    ayarlar.kaydet(kurulum_tamam=True)               # ilk açılış penceresi görüntüye girmesin
    from dodi.arayuz.uygulama import DodiApp
    app = DodiApp()
    yon = Yonetmen(app)
    orijinal = app.process_response

    def sarili(*a, **k):
        try:
            return orijinal(*a, **k)
        finally:
            yon.bitti.set()
    app.process_response = sarili
    threading.Thread(target=yon.oynat, daemon=True).start()
    app.mainloop()
    shutil.rmtree(GECICI, ignore_errors=True)
    if yon.hata:
        sys.exit(yon.hata)
    if groqa:
        print("⚠ Groq'a gidecekti:", groqa)


if __name__ == "__main__":
    main()
