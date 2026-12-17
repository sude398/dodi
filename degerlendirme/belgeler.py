"""Değerlendirme belgeleri: kurgusal ama gerçekçi, farklı biçimlerde (md, docx, pdf, xlsx, pptx, txt) ve notlar.

Bazı belgeler bilerek birbirine çok benzer (iki kira sözleşmesi, iki aylık proje raporu): sistemin doğru
belgeyi seçip seçemediğini ölçmek için. Belgeler her çalıştırmada geçici bir klasöre yeniden üretilir;
depoya ikili dosya girmez.
"""
import os

KIRA_KADIKOY = """# Kira Sözleşmesi – Kadıköy

Kiracı: Ayşe Yılmaz. Ev sahibi: Mehmet Demir.
Kiralanan: Kadıköy, Moda Caddesi No: 12, Daire 4 (2+1).

Aylık kira bedeli 18.500 TL'dir ve her ayın 5'ine kadar ev sahibinin hesabına ödenir.
Kira her yıl TÜFE oranında artırılır.
Depozito iki aylık kira, yani 37.000 TL'dir. Depozito, çıkışta hasar yoksa 15 gün içinde iade edilir.

Sözleşme 1 Mart 2026'da başlar ve bir yıl sürer. Fesih için 30 gün önceden yazılı bildirim gerekir.
Evcil hayvan beslenebilir ama ev sahibine haber verilmelidir. Aidat (850 TL) kiracıya aittir.
Kombi bakımı yılda bir kez ev sahibi tarafından yaptırılır.
"""

KIRA_ESKISEHIR = [
    "Kira Sözleşmesi – Eskişehir (eski ev)",
    "Kiracı: Ayşe Yılmaz. Ev sahibi: Hatice Arslan. Kiralanan: Eskişehir, Tepebaşı, Şirintepe Mah. 1+1 daire.",
    "Aylık kira bedeli 6.200 TL'dir; her ayın 1'inde elden ödenir. Depozito 12.400 TL'dir.",
    "Sözleşme 1 Eylül 2022'de başlamıştır. Fesih için 60 gün önceden bildirim gerekir.",
    "Bu dairede evcil hayvan beslenmesi yasaktır. Aidat ev sahibine aittir.",
]

STAJ_PDF = [  # PDF'te Türkçe karakter yok: kötü kodlanmış/eski PDF'ler gibi
    "Bilgisayar Muhendisligi Staj Yonetmeligi\nAmac: Bu yonerge lisans ogrencilerinin\nzorunlu staj kurallarini belirler.",
    "Basvuru\nStaj basvurulari bolum sekreterligine yapilir.\nSon basvuru tarihi 15 Mayis'tir.\nSGK sigortasi universite tarafindan yapilir.",
    "Sure\nZorunlu staj suresi toplam 40 is gunudur.\nIki staj yapilir: biri yazilim, biri donanim.\nYaz staji en erken 15 Haziran'da baslar.",
    "Degerlendirme\nStaj raporu staj bitiminden sonra\n15 gun icinde teslim edilir.\nRapor komisyon tarafindan notlandirilir.",
]

ML_NOTLARI = [
    "Makine Öğrenmesi – Ders Notları (Hafta 6)",
    "Aşırı öğrenme (overfitting): model eğitim verisini ezberler, yeni veride başarısı düşer.",
    "Düzenlileştirme: L1 (Lasso) bazı ağırlıkları tam sıfıra indirerek seyrek model üretir; "
    "L2 (Ridge) ağırlıkları küçültür ama sıfırlamaz.",
    "Çapraz doğrulama: derste k=5 katlı çapraz doğrulama kullanılacak.",
    "Öğrenme oranı çok büyükse gradyan inişi ıraksar, çok küçükse yakınsama çok yavaş olur.",
    "Kesinlik (precision) = TP / (TP + FP); duyarlılık (recall) = TP / (TP + FN). F1 bu ikisinin harmonik ortalamasıdır.",
    "Ödev 3 teslim tarihi: 8 Ocak 2027. Ödevde scikit-learn ile bir sınıflandırıcı karşılaştırılacak.",
]

PROJE_EKIM = """# Mobil Uygulama Projesi – Ekim Raporu

Ekip: Deniz (backend), Mert (tasarım), Selin (test).

Ekim ayında giriş ekranı ve bildirim sistemi tamamlandı. Ödeme modülü gecikti çünkü banka API'sine erişim
izni 3 hafta sonra geldi. Kasım hedefi: ödeme modülünü bitirmek ve beta sürümünü 20 Kasım'da 50 kullanıcıyla
test etmek. Bütçenin 120.000 TL'lik kısmı harcandı, kalan 80.000 TL.

Riskler: Selin Aralık'ta izne çıkacak; test işleri Mert'e devredilecek. Sunucu maliyeti aylık 4.200 TL'den
6.000 TL'ye çıkabilir.
"""

PROJE_KASIM = """# Mobil Uygulama Projesi – Kasım Raporu

Beta testi 20 Kasım'da planlanan 50 yerine 42 kullanıcıyla yapıldı. Uygulamanın çökme oranı %3,1 ölçüldü;
hedef %1'in altı. Ödeme modülü 28 Kasım'da tamamlandı.

Ekibe test için Ece katıldı; Selin'in izni sırasında testleri Ece yürütecek. Kalan bütçe 61.500 TL.
Ocak hedefi: uygulamayı 15 Ocak'ta App Store'da yayınlamak.
"""

BUTCE = [  # (kalem, aylık TL, not)
    ("Kira", 18500, "Kadıköy"),
    ("Aidat", 850, ""),
    ("Market", 6200, "ortalama"),
    ("Ulaşım (İstanbulkart)", 1450, ""),
    ("İnternet", 449, "fiber 100 Mbps"),
    ("Spor salonu", 1200, "yıllık üyelik, aylık taksit"),
    ("Telefon", 390, ""),
    ("Dizi/film aboneliği", 229, ""),
]

SUNUM = [
    ("Yapay Zekâ Etiği", "Seminer sunumu – Ayşe Yılmaz, Aralık 2026"),
    ("Üç temel ilke", "Şeffaflık, hesap verebilirlik ve adalet."),
    ("AB Yapay Zekâ Yasası", "Riskler dört seviyede sınıflanır: kabul edilemez, yüksek, sınırlı ve minimal risk."),
    ("Örnek vaka", "Bir işe alım algoritması geçmiş verilerden öğrendiği için kadın adayları dezavantajlı duruma düşürdü."),
    ("Sonuç", "Yüksek riskli sistemlerde insan denetimi zorunlu olmalı."),
]

SAGLIK = """Kontrol sonucu – Dr. Elif Kaya (Dahiliye)

D vitamini düzeyi 14 ng/mL bulundu; düşük. Günde 1000 IU D vitamini önerildi.
Demir değerleri normal. Bir sonraki kontrol randevusu 12 Ocak 2027, saat 10:40.
"""

NOTLAR = [
    "spor salonu dolabımın şifresi 4821",
    "annemin doğum günü 5 Ocak, ona seramik kupa almayı düşünüyorum",
    "evin wifi şifresi modem altında yazıyor, modem odadaki rafta",
]


def pdf_yaz(yol, sayfalar):
    """Bağımlılıksız, metin içeren basit bir PDF (her eleman bir sayfa; sadece ASCII)."""
    nesneler = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for metin in sayfalar:
        akis = "BT /F1 14 Tf 50 750 Td " + " ".join(f"({s}) Tj 0 -20 Td" for s in metin.split("\n")) + " ET"
        nesneler.append(f"<< /Length {len(akis)} >>\nstream\n{akis}\nendstream")
        nesneler.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {len(nesneler)} 0 R "
                        f"/Resources << /Font << /F1 3 0 R >> >> >>")
        kids.append(f"{len(nesneler)} 0 R")
    nesneler[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    cikti, ofsetler = b"%PDF-1.4\n", []
    for i, n in enumerate(nesneler, 1):
        ofsetler.append(len(cikti))
        cikti += f"{i} 0 obj\n{n}\nendobj\n".encode("latin-1")
    xref = len(cikti)
    cikti += f"xref\n0 {len(nesneler) + 1}\n0000000000 65535 f \n".encode()
    cikti += b"".join(f"{o:010d} 00000 n \n".encode() for o in ofsetler)
    cikti += f"trailer << /Size {len(nesneler) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    with open(yol, "wb") as f:
        f.write(cikti)


def olustur(klasor):
    """Belgeleri klasöre yazar. Notlar ayrıca (rag.not_ekle ile) eklenir: bkz. NOTLAR."""
    import docx
    from openpyxl import Workbook
    from pptx import Presentation

    os.makedirs(klasor, exist_ok=True)
    yol = lambda ad: os.path.join(klasor, ad)  # noqa: E731

    with open(yol("kira_sozlesmesi_kadikoy.md"), "w", encoding="utf-8") as f:
        f.write(KIRA_KADIKOY)
    d = docx.Document()
    for p in KIRA_ESKISEHIR:
        d.add_paragraph(p)
    d.save(yol("kira_sozlesmesi_eskisehir_eski.docx"))

    pdf_yaz(yol("staj_yonetmeligi.pdf"), STAJ_PDF)

    d = docx.Document()
    for p in ML_NOTLARI:
        d.add_paragraph(p)
    d.save(yol("ml_ders_notlari_hafta6.docx"))

    with open(yol("proje_raporu_ekim.md"), "w", encoding="utf-8") as f:
        f.write(PROJE_EKIM)
    with open(yol("proje_raporu_kasim.md"), "w", encoding="utf-8") as f:
        f.write(PROJE_KASIM)

    wb = Workbook()
    ws = wb.active
    ws.title = "Aylık giderler"
    ws.append(["Kalem", "Aylık (TL)", "Not"])
    for satir in BUTCE:
        ws.append(list(satir))
    wb.save(yol("butce_2026.xlsx"))

    sunum = Presentation()
    for baslik, metin in SUNUM:
        s = sunum.slides.add_slide(sunum.slide_layouts[1])
        s.shapes.title.text = baslik
        s.placeholders[1].text = metin
    sunum.save(yol("yapay_zeka_etigi_sunum.pptx"))

    with open(yol("saglik_kontrol.txt"), "w", encoding="utf-8") as f:
        f.write(SAGLIK)
