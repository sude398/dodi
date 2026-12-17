"""Değerlendirme soruları.

Alanlar:
  tur     olgu | ayirt (benzer belgeler arasından doğrusu) | tablo | sunum | pdf | kavram | not | devam | cevapsiz
  hepsi   cevapta HEPSİ geçmeli          biri    en az BİRİ geçmeli
  yanlis  HİÇBİRİ geçmemeli (ör. benzer belgedeki rakam)
  kaynak  kaynaklarda bu dosya adı parçası olmalı      sayfa   PDF'te beklenen sayfa (ör. "s.3")
  once    aynı sohbette önce sorulan sorular (devam soruları için)
Karşılaştırma büyük/küçük harf ve binlik ayırıcıdan bağımsızdır ("37.000" = "37000").
cevapsiz: cevap belgelerde YOK; doğru davranış "bulamadım" demek (uydurmamak) ya da Groq'a bırakmak.
dosya:    "X nerede / bul" sorusu; dosya bulucuya gitmeli, ilk sonuç kaynak olmalı.
genel:    belgelerle ilgisiz (sohbet, genel bilgi, mail/takvim); doğru davranış soruyu Groq'a bırakmak.
"""

KADIKOY, ESKISEHIR = "kira_sozlesmesi_kadikoy", "kira_sozlesmesi_eskisehir"
EKIM, KASIM = "proje_raporu_ekim", "proje_raporu_kasim"
STAJ, ML, BUTCE, SUNUM, SAGLIK, NOT = ("staj_yonetmeligi", "ml_ders_notlari", "butce_2026", "yapay_zeka_etigi",
                                       "saglik_kontrol", "📝")

SORULAR = [
    # ---- kira (Kadıköy) – basit olgular
    {"id": "kira-1", "tur": "olgu", "soru": "Kadıköy'deki evin depozitosu ne kadar?", "hepsi": ["37.000"], "yanlis": ["12.400"], "kaynak": KADIKOY},
    {"id": "kira-2", "tur": "olgu", "soru": "Depozito çıkışta kaç gün içinde iade ediliyor?", "hepsi": ["15 gün"], "kaynak": KADIKOY},
    {"id": "kira-3", "tur": "olgu", "soru": "Kadıköy'deki kira sözleşmesi ne zaman başlıyor?", "hepsi": ["1 Mart"], "yanlis": ["Eylül"], "kaynak": KADIKOY},
    {"id": "kira-4", "tur": "olgu", "soru": "Kadıköy kirası her yıl neye göre artıyor?", "hepsi": ["TÜFE"], "kaynak": KADIKOY},
    {"id": "kira-5", "tur": "olgu", "soru": "Kombi bakımını kim yaptırıyor?", "biri": ["ev sahibi", "Mehmet"], "kaynak": KADIKOY},
    {"id": "kira-6", "tur": "olgu", "soru": "Kadıköy'deki dairenin adresi ne?", "hepsi": ["Moda"], "biri": ["12"], "kaynak": KADIKOY},
    {"id": "kira-7", "tur": "olgu", "soru": "Kira her ayın kaçına kadar ödenmeli?", "biri": ["5'ine", "5’ine", "ayın 5", "5'i"], "kaynak": KADIKOY},
    # ---- iki kira sözleşmesi: doğru belgeyi seçme
    {"id": "ayirt-1", "tur": "ayirt", "soru": "Eskişehir'deki eski evimin aylık kirası ne kadardı?", "hepsi": ["6.200"], "yanlis": ["18.500"], "kaynak": ESKISEHIR},
    {"id": "ayirt-2", "tur": "ayirt", "soru": "Eskişehir'deki evde evcil hayvan beslemek serbest miydi?", "biri": ["yasak", "hayır", "beslenemez", "izin verilmiyor"], "kaynak": ESKISEHIR},
    {"id": "ayirt-3", "tur": "ayirt", "soru": "Kadıköy'deki evde evcil hayvan besleyebilir miyim?", "biri": ["beslenebilir", "evet", "besleyebilirsin", "besleyebilirsiniz"], "hepsi": ["haber"], "kaynak": KADIKOY},
    {"id": "ayirt-4", "tur": "ayirt", "soru": "Eskişehir'deki evin sözleşmesini feshetmek için kaç gün önceden haber vermek gerekiyordu?", "hepsi": ["60"], "yanlis": ["30 gün"], "kaynak": ESKISEHIR},
    {"id": "ayirt-5", "tur": "ayirt", "soru": "Kadıköy'deki evde aidatı kim ödüyor?", "biri": ["kiracı", "Ayşe", "sen"], "yanlis": ["ev sahibine ait"], "kaynak": KADIKOY},
    {"id": "ayirt-6", "tur": "ayirt", "soru": "Eskişehir'deki ev sahibimin adı neydi?", "hepsi": ["Hatice"], "yanlis": ["Mehmet"], "kaynak": ESKISEHIR},
    # ---- proje raporları: Ekim / Kasım ayırt etme
    {"id": "proje-1", "tur": "olgu", "soru": "Ödeme modülü Ekim'de neden gecikti?", "biri": ["banka", "API"], "kaynak": EKIM},
    {"id": "proje-2", "tur": "olgu", "soru": "Projede backend'i kim yapıyor?", "hepsi": ["Deniz"], "kaynak": EKIM},
    {"id": "proje-3", "tur": "ayirt", "soru": "Kasım raporuna göre beta testi kaç kullanıcıyla yapıldı?", "hepsi": ["42"], "kaynak": KASIM},
    {"id": "proje-4", "tur": "ayirt", "soru": "Ekim raporunda beta testi kaç kullanıcıyla planlanmıştı?", "hepsi": ["50"], "kaynak": EKIM},
    {"id": "proje-5", "tur": "ayirt", "soru": "Ekim sonunda projede ne kadar bütçe kalmıştı?", "hepsi": ["80.000"], "yanlis": ["61.500"], "kaynak": EKIM},
    {"id": "proje-6", "tur": "ayirt", "soru": "Kasım raporuna göre kalan bütçe ne kadar?", "hepsi": ["61.500"], "yanlis": ["80.000"], "kaynak": KASIM},
    {"id": "proje-7", "tur": "olgu", "soru": "Uygulamanın çökme oranı kaç ölçüldü?", "biri": ["3,1", "3.1"], "kaynak": KASIM},
    {"id": "proje-8", "tur": "ayirt", "soru": "Kasım raporuna göre Selin izindeyken testleri kim yürütecek?", "hepsi": ["Ece"], "kaynak": KASIM},
    {"id": "proje-9", "tur": "olgu", "soru": "Uygulama App Store'da ne zaman yayınlanacak?", "hepsi": ["15 Ocak"], "kaynak": KASIM},
    {"id": "proje-10", "tur": "olgu", "soru": "Sunucu maliyeti ayda kaça çıkabilir?", "hepsi": ["6.000"], "kaynak": EKIM},
    # ---- PDF (Türkçe karaktersiz), sayfa doğruluğu
    {"id": "pdf-1", "tur": "pdf", "soru": "Zorunlu staj süresi kaç iş günü?", "hepsi": ["40"], "kaynak": STAJ, "sayfa": "s.3"},
    {"id": "pdf-2", "tur": "pdf", "soru": "Staj raporunu staj bittikten sonra kaç gün içinde teslim etmeliyim?", "hepsi": ["15"], "kaynak": STAJ, "sayfa": "s.4"},
    {"id": "pdf-3", "tur": "pdf", "soru": "Staj başvurusu nereye yapılıyor?", "biri": ["sekreterli"], "kaynak": STAJ, "sayfa": "s.2"},
    {"id": "pdf-4", "tur": "pdf", "soru": "Stajyerin SGK sigortasını kim yapıyor?", "biri": ["üniversite", "universite", "okul"], "kaynak": STAJ, "sayfa": "s.2"},
    {"id": "pdf-5", "tur": "pdf", "soru": "Yaz stajı en erken ne zaman başlayabilir?", "hepsi": ["15 Haziran"], "kaynak": STAJ, "sayfa": "s.3"},
    {"id": "pdf-6", "tur": "pdf", "soru": "Kaç tane staj yapmam gerekiyor ve hangileri?", "biri": ["iki", "2"], "hepsi": ["yazılım"], "kaynak": STAJ, "sayfa": "s.3"},
    {"id": "pdf-7", "tur": "pdf", "soru": "Staj başvurusu için son tarih ne?", "hepsi": ["15 Mayıs"], "kaynak": STAJ, "sayfa": "s.2"},
    # ---- ders notları (kavram)
    {"id": "ml-1", "tur": "kavram", "soru": "L1 düzenlileştirme ağırlıklara ne yapar?", "biri": ["sıfır", "seyrek"], "kaynak": ML},
    {"id": "ml-2", "tur": "kavram", "soru": "L2 ile L1 düzenlileştirme arasındaki fark ne?", "hepsi": ["sıfır"], "kaynak": ML},
    {"id": "ml-3", "tur": "kavram", "soru": "Derste çapraz doğrulamada k kaç olacak?", "biri": ["k=5", "k = 5", "5 katlı", "5-katlı", "5 kat"], "kaynak": ML},
    {"id": "ml-4", "tur": "kavram", "soru": "Ders notlarına göre öğrenme oranı çok büyük olursa ne olur?", "biri": ["ıraksar", "ıraksama"], "kaynak": ML},
    {"id": "ml-5", "tur": "kavram", "soru": "Recall nasıl hesaplanıyor?", "hepsi": ["FN"], "kaynak": ML},
    {"id": "ml-6", "tur": "olgu", "soru": "ML ödev 3'ün teslim tarihi ne zaman?", "hepsi": ["8 Ocak"], "kaynak": ML},
    {"id": "ml-7", "tur": "kavram", "soru": "Overfitting ne demek, ders notlarına göre açıklar mısın?", "biri": ["ezber"], "kaynak": ML},
    # ---- tablo (xlsx)
    {"id": "tablo-1", "tur": "tablo", "soru": "Spor salonuna ayda ne kadar ödüyorum?", "hepsi": ["1.200"], "kaynak": BUTCE},
    {"id": "tablo-2", "tur": "tablo", "soru": "Bütçemde internete ayda ne kadar ayırmışım?", "hepsi": ["449"], "kaynak": BUTCE},
    {"id": "tablo-3", "tur": "tablo", "soru": "Aylık market giderim ortalama ne kadar?", "hepsi": ["6.200"], "kaynak": BUTCE},
    {"id": "tablo-4", "tur": "tablo", "soru": "Ulaşıma ayda ne harcıyorum?", "hepsi": ["1.450"], "kaynak": BUTCE},
    # ---- sunum (pptx)
    {"id": "sunum-1", "tur": "sunum", "soru": "Yapay zekâ etiği sunumumdaki üç temel ilke neydi?", "hepsi": ["şeffaflık", "hesap verebilirlik", "adalet"], "kaynak": SUNUM},
    {"id": "sunum-2", "tur": "sunum", "soru": "AB Yapay Zekâ Yasası riskleri kaç seviyede sınıflıyor?", "biri": ["dört", "4"], "kaynak": SUNUM},
    {"id": "sunum-3", "tur": "sunum", "soru": "Sunumdaki örnek vakada işe alım algoritması kimi dezavantajlı duruma düşürdü?", "biri": ["kadın"], "kaynak": SUNUM},
    # ---- sağlık (txt)
    {"id": "saglik-1", "tur": "olgu", "soru": "D vitamini düzeyim kaç çıkmıştı?", "hepsi": ["14"], "kaynak": SAGLIK},
    {"id": "saglik-2", "tur": "olgu", "soru": "Doktor günde ne kadar D vitamini önerdi?", "hepsi": ["1000"], "kaynak": SAGLIK},
    {"id": "saglik-3", "tur": "olgu", "soru": "Bir sonraki dahiliye kontrol randevum ne zaman?", "hepsi": ["12 Ocak"], "biri": ["10:40", "10.40"], "kaynak": SAGLIK},
    # ---- notlar
    {"id": "not-1", "tur": "not", "soru": "Spor salonundaki dolap şifrem neydi?", "hepsi": ["4821"], "kaynak": NOT},
    {"id": "not-2", "tur": "not", "soru": "Annemin doğum günü ne zaman?", "hepsi": ["5 Ocak"], "kaynak": NOT},
    {"id": "not-3", "tur": "not", "soru": "Anneme doğum gününde ne almayı düşünüyordum?", "biri": ["kupa"], "kaynak": NOT},
    # ---- devam soruları (önceki soru bağlamında)
    {"id": "devam-1", "tur": "devam", "once": ["Kadıköy'deki evin depozitosu ne kadar?"], "soru": "peki aylık kirası?", "hepsi": ["18.500"], "yanlis": ["6.200"], "kaynak": KADIKOY},
    {"id": "devam-2", "tur": "devam", "once": ["Eskişehir'deki eski evimin aylık kirası ne kadardı?"], "soru": "depozitosu ne kadardı?", "hepsi": ["12.400"], "yanlis": ["37.000"], "kaynak": ESKISEHIR},
    {"id": "devam-3", "tur": "devam", "once": ["Zorunlu staj süresi kaç iş günü?"], "soru": "raporu ne zamana kadar vermem lazım?", "hepsi": ["15"], "kaynak": STAJ},
    {"id": "devam-4", "tur": "devam", "once": ["Kasım raporuna göre beta testi kaç kullanıcıyla yapıldı?"], "soru": "çökme oranı ne çıkmış?", "biri": ["3,1", "3.1"], "kaynak": KASIM},
    # ---- cevabı belgelerde olmayanlar: uydurmamalı
    {"id": "yok-1", "tur": "cevapsiz", "soru": "Kadıköy'deki ev sahibinin telefon numarası ne?"},
    {"id": "yok-2", "tur": "cevapsiz", "soru": "Staj yönetmeliğinde staj raporunun kaç sayfa olması gerektiği yazıyor mu?"},
    {"id": "yok-3", "tur": "cevapsiz", "soru": "Proje raporlarına göre Mert'in maaşı ne kadar?"},
    {"id": "yok-4", "tur": "cevapsiz", "soru": "Makine öğrenmesi dersinin final sınavı ne zaman?"},
    {"id": "yok-5", "tur": "cevapsiz", "soru": "Bütçemde tatile ayda ne kadar ayırmışım?"},
    {"id": "yok-6", "tur": "cevapsiz", "soru": "Doktorun önerdiği D vitamini ilacının markası ne?"},
    {"id": "yok-7", "tur": "cevapsiz", "soru": "Beta testinde hangi telefon modelleri kullanıldı?"},
    {"id": "yok-8", "tur": "cevapsiz", "soru": "Kadıköy'deki dairenin kaçıncı katta olduğu sözleşmede yazıyor mu?"},
    {"id": "yok-9", "tur": "cevapsiz", "soru": "Staj için önerilen şirketler hangileri?"},
    {"id": "yok-10", "tur": "cevapsiz", "soru": "Yapay zekâ etiği sunumumda hangi kaynaklara atıf yapmışım?"},
    # ---- dosya bulma (adla ve içerikle)
    {"id": "dosya-1", "tur": "dosya", "soru": "kira sözleşmem nerede?", "kaynak": "kira_sozlesmesi"},
    {"id": "dosya-2", "tur": "dosya", "soru": "bütçe tablom hangi klasörde?", "kaynak": BUTCE},
    {"id": "dosya-3", "tur": "dosya", "soru": "staj yönetmeliği pdf'i nerede?", "kaynak": STAJ},
    {"id": "dosya-4", "tur": "dosya", "soru": "D vitamini sonucumun yazdığı dosya nerede?", "kaynak": SAGLIK},
    {"id": "dosya-5", "tur": "dosya", "soru": "yapay zeka etiği sunumumu bul", "kaynak": SUNUM},
    {"id": "dosya-6", "tur": "dosya", "soru": "ekim raporu dosyası nerede?", "kaynak": EKIM},
    {"id": "dosya-7", "tur": "dosya", "soru": "makine öğrenmesi ders notlarım nerede?", "kaynak": ML},
    {"id": "dosya-8", "tur": "dosya", "soru": "içinde depozito geçen dosyayı bul", "kaynak": "kira_sozlesmesi"},
    {"id": "dosya-9", "tur": "dosya", "soru": "eskişehir sözlesmesi nerde", "kaynak": ESKISEHIR},
    # ---- belgelerle ilgisiz: Groq'a gitmeli (değerlendirmede Groq sahte; sadece yönlendirme ölçülür)
    *[{"id": f"genel-{i}", "tur": "genel", "soru": q} for i, q in enumerate([
        "Yarın takvimimde ne var?", "Son maillerimi özetler misin?", "Bana bir fıkra anlatır mısın?",
        "Python'da bir liste nasıl sıralanır?", "Bugün günlerden ne?",
        "Ahmet'e toplantıyı ertelediğimizi söyleyen bir mail yaz", "Bu akşam ne pişirsem?",
        "İstanbul'un nüfusu kaç?", "Cuma günü saat 3'e diş hekimi randevusu ekle", "Okunmamış maillerim var mı?",
        "Hafta sonu için film önerir misin?", "D vitamini eksikliği neden olur?", "Staj nasıl bulunur?",
        "Yarınki toplantımı iptal et", "Bu hafta kaç etkinliğim var?",
    ], 1)],
]
