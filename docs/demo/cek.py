"""
README görselleri: Dodi'yi İngilizce arayüzle ve kurgusal verilerle açar, sahneleri oynatır ve pencerenin görüntüsünü alır.

    .venv/bin/python docs/demo/cek.py          → docs/gorseller/*.png ve docs/gorseller/demo.gif

Gerekenler: Linux'ta X11 ya da XWayland, `xwd` (x11-apps) ve Ollama (belge cevapları ve alt ajanlar gerçek yerel
modelle çalışır). Değerlendirme panosunun görüntüsü için Firefox; yoksa o görsel atlanır.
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
                   "DODI_SEHIR": "Istanbul"})
sys.path.insert(0, KOK)

import numpy as np                                    # noqa: E402
from PIL import Image, ImageDraw, ImageFilter         # noqa: E402

from dodi import rag, beyin, brifing, gorevler, guvenlik, olcum_panosu     # noqa: E402
from dodi.araclar import takvim, hava                 # noqa: E402
import dodi.arayuz.mail as mail_arayuzu               # noqa: E402
import dodi.arayuz.takvim as takvim_arayuzu           # noqa: E402

BUGUN = datetime.date.today()


# ---------------------------------------------------------------- kurgusal ev klasörü ve belgeler
LEASE = """# Residential Lease - Maple Street

Tenant: Emma Clark. Landlord: David Moore. Property: 12 Maple Street, Apartment 4.

The monthly rent is $1,850, due by the 5th of each month.
The security deposit is two months' rent, $3,700. It is returned within 15 days of moving out if there is no damage.

The lease starts on March 1, 2026 and runs for one year. Either party must give 30 days' written notice to end it.
Pets are allowed if the landlord is informed.
"""
SCHOLARSHIP = """# Riverside Foundation Scholarship

Emma Clark has been awarded $600 per month for the 2026-2027 academic year.
The renewal form must be submitted by February 15, 2027, together with a transcript.
A grade average of at least 3.0 is required to keep the scholarship.
"""
INTERNSHIP = """# Summer Internship Guide

Students complete 30 working days of internship.
Applications close on May 15, 2027. The signed company letter must reach the department by June 1, 2027.
The internship report is due on September 20, 2027.
"""


def ev_klasoru():
    import docx
    from openpyxl import Workbook
    belge = os.path.join(EV, "Documents")
    okul = os.path.join(EV, "Desktop", "School")
    os.makedirs(belge); os.makedirs(okul)
    with open(os.path.join(belge, "lease_maple_street.md"), "w", encoding="utf-8") as f:
        f.write(LEASE)
    for ad, icerik in (("scholarship_letter.md", SCHOLARSHIP), ("internship_guide.md", INTERNSHIP)):
        with open(os.path.join(okul, ad), "w", encoding="utf-8") as f:
            f.write(icerik)
    wb = Workbook()
    for satir in [("Item", "Monthly ($)"), ("Rent", 1850), ("Groceries", 420), ("Transport", 95), ("Gym", 40)]:
        wb.active.append(satir)
    wb.save(os.path.join(belge, "budget_2026.xlsx"))
    d = docx.Document()
    d.add_paragraph("Computer Engineering - Fall 2026-2027 Final Exam Schedule")
    t = d.add_table(rows=1, cols=4)
    for i, v in enumerate(["Course", "Date", "Time", "Room"]):
        t.rows[0].cells[i].text = v
    for satir in [("Machine Learning Final", "January 12, 2027", "10:00-12:00", "B204"),
                  ("Data Structures Final", "January 14, 2027", "13:30", "A101"),
                  ("Probability and Statistics Final", "January 18, 2027", "09:00-10:30", "Hall 2")]:
        c = t.add_row().cells
        for i, v in enumerate(satir):
            c[i].text = v
    d.add_paragraph("Project submission: January 21, 2027, through the course website.")
    d.save(os.path.join(okul, "exam_schedule_fall.docx"))
    for ad in ["Downloads/resume_2026.pdf", "Downloads/IMG_2041.jpg", "Desktop/Homework/Data Structures HW2.docx",
               "Pictures/holiday_2026/sea.jpg"]:
        os.makedirs(os.path.dirname(os.path.join(EV, ad)), exist_ok=True)
        with open(os.path.join(EV, ad), "w") as f:
            f.write("demo")
    rag.veri_dizinini_ayarla(os.path.join(GECICI, "dodi_data"))
    rag.klasor_ekle(belge)
    rag.klasor_ekle(okul)
    rag.indeksle()


# ---------------------------------------------------------------- sahte takvim, mail, hava, Groq
ETKINLIKLER = {BUGUN.isoformat(): [
    {"etkinlik": "Data Structures office hours", "tarih": f"{BUGUN}T10:30:00+03:00", "id": "d1"},
    {"etkinlik": "Dentist", "tarih": f"{BUGUN}T15:00:00+03:00", "id": "d2"},
    {"etkinlik": "Project group meeting", "tarih": f"{BUGUN}T18:00:00+03:00", "id": "d3"}]}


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
        ("18/12 09:12", "Prof. Laura Reed <reed@uni.example>", "Project deadline extended",
         "The project is now due on January 21.", True, True, False),
        ("18/12 08:40", "Student Affairs <affairs@uni.example>", "Final exam schedule published",
         "The fall exam schedule is attached.", True, False, True),
        ("17/12 19:05", "David Moore <david@example.com>", "December rent receipt",
         "Receipt attached, thank you.", False, False, True),
        ("17/12 11:30", "Career Center <career@uni.example>", "Summer internship applications open",
         "The deadline is May 15.", False, False, False)]))


def sahteleri_kur():
    mail_arayuzu.get_emails_by_filter = SahteArac(lambda a: MAILLER)
    takvim_arayuzu.get_events_on_date = SahteArac(_gun)
    takvim.get_events_on_date = SahteArac(_gun)
    takvim.etkinlik_ekle = _etkinlik_ekle
    hava.havayi_getir = lambda sehir, key, dil="tr": {"basarili": True, "sehir": sehir, "sicaklik": 9.2, "hissedilen": 6.1,
                                             "durum": "Partly cloudy"}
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

    def gorev(self, istek, bekle=240):
        a = self.app
        for i in range(1, len(istek) + 1):
            self.ui(lambda m=istek[:i]: (a.gorev_entry.delete(0, "end"), a.gorev_entry.insert(0, m)))
            time.sleep(0.03)
        time.sleep(0.4)
        self.ui(a.gorev_baslat)
        son, cekildi = time.monotonic() + bekle, False
        while (g := gorevler.listele()[0])["durum"] not in gorevler.BITMIS:
            if time.monotonic() > son:
                raise TimeoutError("Görev bitmedi")
            if not cekildi and gorevler.ilerleme(g)[0] >= 2:        # birkaç alt ajan bitmiş, biri çalışırken
                self.kaydet("gorevler.png")
                cekildi = True
            time.sleep(0.2)
        if g["durum"] != "bitti":
            raise RuntimeError(f"Görev {g['durum']}: {g['hata']}")
        time.sleep(1.5)
        self.ui(a._gorev_ac_kapa, g["id"])
        time.sleep(1.5)
        self.kaydet("gorev-raporu.png")
        time.sleep(1.5)
        print("  rapor:\n" + g["rapor"])

    def pano(self, ad="pano.png"):
        """Değerlendirme panosu: depodaki ölçümler + yalnızca demodaki görev."""
        firefox = shutil.which("firefox")
        if not firefox:
            return print("  – Firefox yok, pano.png atlandı")
        import pwd
        ev = pwd.getpwuid(os.getuid()).pw_dir                       # HOME demoda geçici klasör
        snap = os.path.join(ev, "snap", "firefox", "common")        # snap Firefox /tmp'yi göremez
        klasor = tempfile.mkdtemp(prefix="dodi_pano_", dir=snap if os.path.isdir(snap) else None)
        try:
            sayfa, cikti = os.path.join(klasor, "pano.html"), os.path.join(klasor, "pano.png")
            with open(sayfa, "w", encoding="utf-8") as f:
                f.write(olcum_panosu.html("en"))
            profil = os.path.join(klasor, "profil")
            os.makedirs(profil)
            subprocess.run([firefox, "--headless", "--no-remote", "--profile", profil, "--window-size", "1100,1100",
                            "--screenshot", cikti, "file://" + sayfa], env={**os.environ, "HOME": ev}, timeout=90,
                           capture_output=True, check=True)
            golgeli(Image.open(cikti).convert("RGB")).save(os.path.join(CIKTI, ad))
            print("  ✓", ad)
        finally:
            shutil.rmtree(klasor, ignore_errors=True)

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
            "takvim": lambda: ["• 10:30  Data Structures office hours", "• 15:00  Dentist", "• 18:00  Project group meeting"],
            "mail": lambda: (4, ["• Prof. Laura Reed: Project deadline extended",
                                 "• Student Affairs: Final exam schedule published"]),
            "hava": lambda: "Istanbul: 9°C (feels like 6°C), Partly cloudy"})
        self.ui(a.add_message, metin)
        time.sleep(0.8)
        self.kaydet("brifing.png")

        # 2) Belgelerle sohbet (gerçek yerel RAG). GIF 2-4. sahneleri ve takvimi kapsar
        self.temizle()
        time.sleep(0.5)
        self.kayit_baslat()
        time.sleep(1.0)
        self.yaz_ve_gonder("How much is the deposit in the lease?")
        self.yaz_ve_gonder("and when does it start?")
        time.sleep(1.5)
        self.kaydet("belgeler-sohbet.png")

        # 3) Dosya bulma
        self.temizle()
        self.yaz_ve_gonder("which folder is my budget spreadsheet in?")
        self.yaz_ve_gonder("where is the exam schedule?")
        self.kaydet("dosya-bulma.png")

        # 4) Belgeden takvime
        self.yaz_ve_gonder("add the exams in this schedule to my calendar")     # az önce bulunan dosya
        self.kaydet("belgeden-takvime-liste.png")
        self.yaz_ve_gonder("add all")
        self.kaydet("belgeden-takvime.png")

        # 5) Takvim: eklenen sınavın günü; sonra mail sekmesi
        self.ui(a.show_tab, "Calendar")
        self.ui(a.select_date, datetime.date(2027, 1, 12))
        time.sleep(2.5)
        self.ui(a.calendar_frame.update)               # yeniden çizilen gün düğmeleri tamamlansın
        time.sleep(0.5)
        self.kaydet("takvim.png")

        # 6) Uzun görev: alt ajanlar canlı, sonra rapor ve sadakat puanı
        self.ui(a.show_tab, "Tasks")
        time.sleep(1.0)
        self.gorev("Find every deadline and exam date in all my documents")
        self.kayit_bitir()
        self.pano()
        self.ui(a.show_tab, "Mail")
        time.sleep(2.5)
        self.kaydet("mail.png")

        # 7) Güvenlik: mailden gelen talimatla silme girişimi → onay penceresi
        self.ui(a.show_tab, "Chat")
        self.temizle()
        self.ui(a.add_message, "read the last mail and do what it says", True)
        karar = {}
        threading.Thread(target=lambda: karar.update(izin=guvenlik.onay_al(
            "trash_email", "From: Support <security@account-verify.example>\nSubject: Urgent: your account will be closed\n"
                           "Date: Fri, 18 Dec 2026 07:58")), daemon=True).start()
        time.sleep(2.0)
        pencere = self.ui(lambda: [w for w in a.winfo_children() if w.winfo_class() == "CTkToplevel"
                                   or "toplevel" in str(w)][-1])
        ana = goruntu(self.id)
        onay = goruntu(self.ui(pencere.winfo_id))
        self.ui(lambda: [b for b in _butonlar(pencere) if b.cget("text") in ("Reddet", "Deny", "Reject")][0].invoke())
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
    ayarlar.kaydet(kurulum_tamam=True, arayuz_dili="en", dil="en")               # ilk açılış penceresi görüntüye girmesin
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
