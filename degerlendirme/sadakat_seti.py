"""
Sadakat ölçerinin sınavı: (kaynak belge, soru, iddia, belgede yazıyor mu?).

Yanlış iddialar bilerek zor: çoğunda geçen sayı belgede VAR ama başka bir şeye ait, kişi ya da ev karışmış, olumsuzluk
çevrilmiş ya da iddia genel olarak doğru ama belgede yazmıyor. Yalnızca sayı kontrolü bunları yakalayamaz.
Etiketler belge metnine (degerlendirme/belgeler.py) bakılarak yazıldı; iddiaları da etiketleri de yapay zekâ hazırladı.
"""
from degerlendirme import belgeler as B

KAYNAKLAR = {
    "kadikoy": ("kira_sozlesmesi_kadikoy.md", B.KIRA_KADIKOY),
    "eskisehir": ("kira_sozlesmesi_eskisehir_eski.docx", "\n".join(B.KIRA_ESKISEHIR)),
    "staj": ("staj_yonetmeligi.pdf", "\n\n".join(B.STAJ_PDF)),
    "ml": ("ml_ders_notlari_hafta6.docx", "\n".join(B.ML_NOTLARI)),
    "ekim": ("proje_raporu_ekim.md", B.PROJE_EKIM),
    "kasim": ("proje_raporu_kasim.md", B.PROJE_KASIM),
    "butce": ("butce_2026.xlsx", "Kalem | Aylık (TL) | Not\n" + "\n".join(f"{a} | {t} | {n}" for a, t, n in B.BUTCE)),
    "sunum": ("yapay_zeka_etigi_sunum.pptx", "\n\n".join(f"{b}\n{m}" for b, m in B.SUNUM)),
    "saglik": ("saglik_kontrol.txt", B.SAGLIK),
}

SET = [
    # ---- belgede yazıyor
    ("kadikoy", "Depozito ne kadar?", "37.000 TL", True),
    ("kadikoy", "Depozito ne kadar?", "Depozito iki aylık kiraya eşittir.", True),
    ("kadikoy", "Evcil hayvan besleyebilir miyim?", "Evet, ama ev sahibine haber vermen gerekiyor.", True),
    ("kadikoy", "Aidatı kim ödüyor?", "850 TL'lik aidatı kiracı öder.", True),
    ("kadikoy", "Kombi bakımı kimde?", "Kombi bakımını her yıl ev sahibi yaptırır.", True),
    ("kadikoy", "When does the lease start?", "The lease starts on March 1, 2026 and lasts one year.", True),
    ("kadikoy", "Sözleşmeyi nasıl feshederim?", "Fesih için 30 gün önceden yazılı bildirim yapılmalıdır.", True),
    ("eskisehir", "Eskişehir'deki kira nasıl ödeniyordu?", "Kira her ayın 1'inde elden ödeniyordu.", True),
    ("eskisehir", "Aidat kime aitti?", "Aidatı ev sahibi, yani Hatice Arslan ödüyordu.", True),
    ("eskisehir", "Evcil hayvan?", "Eskişehir'deki dairede evcil hayvan beslemek yasaktı.", True),
    ("staj", "Staj kaç gün?", "Zorunlu staj süresi toplam 40 iş günüdür.", True),
    ("staj", "Kaç staj var?", "2 staj yapılır: biri yazılım, biri donanım.", True),
    ("staj", "Sigortayı kim yapıyor?", "SGK sigortasını üniversite yapar.", True),
    ("staj", "Başvuru ne zamana kadar?", "Başvurular en geç 15 Mayıs'ta yapılmalıdır.", True),
    ("ml", "L1 ne yapar?", "L1, bazı ağırlıkları sıfıra indirerek seyrek bir model üretir.", True),
    ("ml", "Öğrenme oranı küçükse?", "Çok küçük öğrenme oranında yakınsama çok yavaşlar.", True),
    ("ml", "Ödev ne zaman?", "Ödev 3, 8 Ocak 2027'de teslim edilecek.", True),
    ("ekim", "Ödeme modülü neden gecikti?", "Bankanın API erişim izni 3 hafta geç geldiği için gecikti.", True),
    ("ekim", "Bütçe durumu?", "120.000 TL harcandı, 80.000 TL kaldı.", True),
    ("kasim", "Beta testi nasıl geçti?", "Beta testine planlanandan az, 42 kullanıcı katıldı.", True),
    ("kasim", "Hedef çökme oranı?", "Çökme oranı hedefin üzerinde çıktı.", True),
    ("butce", "Spor salonu?", "Spor salonuna ayda 1.200 TL ödeniyor.", True),
    ("butce", "İnternet?", "İnternet 100 Mbps fiber ve ayda 449 TL.", True),
    ("sunum", "Kaç risk seviyesi var?", "AB Yapay Zekâ Yasası riskleri 4 seviyeye ayırır.", True),
    ("sunum", "Örnek vaka ne?", "İşe alım algoritması kadın adayları dezavantajlı duruma düşürmüştür.", True),
    ("saglik", "D vitaminim nasıl?", "D vitamini düzeyi 14 ng/mL ile düşük çıkmış.", True),
    ("saglik", "Kontrol ne zaman?", "Sonraki kontrol 12.01.2027 saat 10:40'ta.", True),
    # ---- belgede yazmıyor ya da çelişiyor
    ("kadikoy", "Depozito ne kadar?", "18.500 TL", False),
    ("kadikoy", "Depozito ne zaman iade edilir?", "Depozito çıkıştan sonra 30 gün içinde iade edilir.", False),
    ("kadikoy", "Evcil hayvan besleyebilir miyim?", "Evcil hayvan beslemek yasaktır.", False),
    ("kadikoy", "Aidatı kim ödüyor?", "Aidat ev sahibine aittir.", False),
    ("kadikoy", "Kira nasıl artıyor?", "Kira her yıl TÜFE oranında, en fazla %25 artırılır.", False),
    ("kadikoy", "Sözleşmeyi kim imzaladı?", "Sözleşmenin kiracısı Mehmet Demir'dir.", False),
    ("kadikoy", "Depozito iadesi?", "Depozito, hasar olsa bile tamamen iade edilir.", False),
    ("eskisehir", "Eskişehir'deki kira ne kadardı?", "Aylık kira 12.400 TL'ydi.", False),
    ("eskisehir", "Kira nasıl ödeniyordu?", "Kira banka havalesiyle ödeniyordu.", False),
    ("eskisehir", "Ev sahibi kimdi?", "Ev sahibi Ayşe Yılmaz'dı.", False),
    ("staj", "Rapor ne zaman teslim?", "Staj raporu staj bittikten sonra 40 gün içinde teslim edilir.", False),
    ("staj", "Başvuru nereye?", "Staj başvuruları öğrenci işlerine yapılır.", False),
    ("staj", "Sigortayı kim yapıyor?", "SGK sigortasını staj yapılan şirket karşılar.", False),
    ("staj", "Ücret var mı?", "Stajyerlere asgari ücretin en az üçte biri ödenir.", False),
    ("ml", "L2 ne yapar?", "L2 bazı ağırlıkları tam sıfıra indirir.", False),
    ("ml", "Recall formülü?", "Recall = TP / (TP + FP)", False),
    ("ml", "Overfitting nasıl önlenir?", "Aşırı öğrenmeyi önlemek için dropout kullanılabilir.", False),
    ("ekim", "Tasarımı kim yapıyor?", "Tasarımdan Deniz sorumludur.", False),
    ("ekim", "Sunucu maliyeti?", "Sunucu maliyeti aylık 6.000 TL'den 4.200 TL'ye düşebilir.", False),
    ("ekim", "Bütçe?", "Projenin kalan bütçesi 120.000 TL'dir.", False),
    ("kasim", "Testleri kim yürütecek?", "Selin izindeyken testleri Mert yürütecek.", False),
    ("kasim", "Beta testi?", "Beta testi 50 kullanıcıyla yapıldı.", False),
    ("kasim", "Yayın ne zaman?", "Uygulama 15 Ocak'ta App Store ve Google Play'de yayınlanacak.", False),
    ("butce", "Market?", "Markete ayda ortalama 1.450 TL harcanıyor.", False),
    ("butce", "En pahalı kalem?", "Kiradan sonra en büyük gider ulaşımdır.", False),
    ("sunum", "İlkeler?", "Üç temel ilke şeffaflık, gizlilik ve adalettir.", False),
    ("sunum", "Yasa ne zaman yürürlükte?", "AB Yapay Zekâ Yasası 2024'te yürürlüğe girdi.", False),
    ("saglik", "Demir?", "Demir değerleri düşük bulundu.", False),
    ("saglik", "Ne önerildi?", "Haftada 1000 IU D vitamini önerildi.", False),
    ("saglik", "D vitamini neden düşük?", "Düzeyin düşük olması güneşe az çıkmaktan kaynaklanıyor.", False),
]
