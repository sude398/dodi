"""
Niyet ölçüm seti: dodi/niyet_ornekleri.py'deki örneklerden BAĞIMSIZ yazılmış cümleler ve doğru niyetleri.

Bu cümleler örnek listesine kopyalanmaz: yoksa ölçüm ezber ölçer. Bir cümle yanlış tanınıyorsa örnek listesine
ona benzeyen ama aynı olmayan bir cümle eklenir. `python -m degerlendirme.niyet` çalıştırır.
"""

SET = [
    # brifing
    ("bugün ne var ne yok, özetle bakalım", "brifing"),
    ("sabah özetimi alabilir miyim", "brifing"),
    ("can I get today's rundown", "brifing"),
    # hafıza
    ("şunu aklında tut: sabahları çay içerim", "hafiza_ekle"),
    ("hatırla, en sevdiğim renk bordo", "hafiza_ekle"),
    ("remember I study computer engineering", "hafiza_ekle"),
    ("benim hakkımda neler biliyorsun bakalım", "hafiza_liste"),
    ("hafızanda benimle ilgili ne var", "hafiza_liste"),
    ("tell me what you remember", "hafiza_liste"),
    ("az önce hatırladığını sil", "hafiza_unut"),
    ("adresimi hafızandan çıkar", "hafiza_unut"),
    ("forget what I told you about my address", "hafiza_unut"),
    # geçmiş sohbet
    ("geçen gün seninle tez konusunu konuşmuştuk ne demiştin", "sohbet_ara"),
    ("daha once sana vize hakkinda sormustum", "sohbet_ara"),
    ("what did you tell me last time about interviews", "sohbet_ara"),
    ("eski sohbetlerimizde kiradan bahsetmiş miydik", "sohbet_ara"),
    # hatırlatma
    ("yarın öğlen 12'de veterineri hatırlat", "hatirlatma_ekle"),
    ("yarim saat sonra camasiri hatirlat", "hatirlatma_ekle"),
    ("ping me at 8 to submit the form", "hatirlatma_ekle"),
    ("kurulu hatırlatmalarım neler", "hatirlatma_liste"),
    ("do I have any reminders set", "hatirlatma_liste"),
    ("veteriner hatırlatmasını kaldır", "hatirlatma_iptal"),
    ("drop the laundry reminder", "hatirlatma_iptal"),
    # quiz
    ("kimya notlarımdan 4 soru sorar mısın", "quiz"),
    ("sinav icin beni bu dosyadan sina", "quiz"),
    ("ekonometri ders notundan mini bir test yapalım", "quiz"),
    ("quiz me with 5 questions from the biology notes", "quiz"),
    # uzun görevler
    ("arka planda sigorta evraklarımı incele, eksikleri raporla", "gorev_baslat"),
    ("bütün makalelerimi tarayıp yöntemlerini karşılaştıran ayrıntılı bir rapor çıkar", "gorev_baslat"),
    ("research all my meeting notes thoroughly and write me a report, take your time", "gorev_baslat"),
    ("işi parçalara bölüp tüm sözleşmelerimi araştır", "gorev_baslat"),
    ("başlattığım görev ne alemde", "gorev_durum"),
    ("are my background jobs finished", "gorev_durum"),
    # genel bakış
    ("elimde hangi dosyalar var genel olarak", "genel_bakis"),
    ("tüm dokümanlarıma göz at ve özetle", "genel_bakis"),
    ("belgelerimi bilip ozetleyebilir misin", "genel_bakis"),
    ("give me a rundown of all my documents", "genel_bakis"),
    # öneri
    ("sözleşmeye bakarak bana ne tavsiye edersin", "oneri"),
    ("tahlil sonucuma göre ne yapmam gerekiyor", "oneri"),
    ("bu durumda ne yapsam", "oneri"),
    ("based on my budget sheet, how can I save money", "oneri"),
    ("rapordaki sorunlara çözüm öner", "oneri"),
    # belgeden takvime
    ("ders programındaki sınavları takvimime işler misin", "belgeden_takvime"),
    ("bu pdf'teki tarihleri ajandaya geçir", "belgeden_takvime"),
    ("put the exam dates from the schedule file in my calendar", "belgeden_takvime"),
    # mail eki
    ("hocamın attığı maildeki ödevi belgelerime al", "mail_ekle"),
    ("save the attachment in Elif's email to my docs", "mail_ekle"),
    # notlar
    ("not alır mısın: market listesi süt yumurta", "not_ekle"),
    ("bunu bir kenara yaz: anahtar komşuda", "not_ekle"),
    ("make a note that the gym closes at 10", "not_ekle"),
    ("aldığım notlara bakalım", "not_liste"),
    ("display my notes", "not_liste"),
    ("en son yazdığım notu sil", "not_sil"),
    ("get rid of my last note", "not_sil"),
    # web
    ("kaydettiğim siteleri bir daha indir", "web_guncelle"),
    ("refresh the websites I added", "web_guncelle"),
    # karşılaştırma
    ("cv_eski ile cv_yeni arasındaki farklar", "karsilastir"),
    ("iki rapor sürümünü kıyasla", "karsilastir"),
    ("how is version 2 of the contract different from version 1", "karsilastir"),
    # son dosyalar
    ("dün akşam hangi dosyayı düzenliyordum", "son_dosyalar"),
    ("en son indirdiğim şey neydi", "son_dosyalar"),
    ("what did I download this morning", "son_dosyalar"),
    # dosya bul / aç
    ("vergi levhamı nereye kaydetmiştim", "dosya_bul"),
    ("transkript dosyam nerede", "dosya_bul"),
    ("where did I put the insurance policy", "dosya_bul"),
    ("transkriptimi aç", "dosya_ac"),
    ("kira sozlesmesini acar misin", "dosya_ac"),
    ("pull up the insurance policy file", "dosya_ac"),
    # özet
    ("sigorta poliçesinde neler yazıyor özetle", "ozet"),
    ("ML hafta 7 dosyasının kısa özeti", "ozet"),
    ("summarize the insurance policy for me", "ozet"),
    # bilgi soruları ve sohbet
    ("poliçede muafiyet ne kadar", "soru"),
    ("kira artışı yüzde kaç olacakmış", "soru"),
    ("doktorun önerdiği ilaç neydi", "soru"),
    ("hocanın önerdiği kitap hangisiydi", "soru"),
    ("transformer mimarisi nasıl çalışır", "soru"),
    ("İstanbul'un nüfusu kaç", "soru"),
    ("bana bir şiir yaz", "soru"),
    ("selam dodi", "soru"),
    ("bir dizi önerir misin", "soru"),
    ("bu akşam ne pişirsem", "soru"),
    ("what's the deductible on my policy", "soru"),
    ("explain gradient descent", "soru"),
    ("recommend a good book", "soru"),
    ("thanks!", "soru"),
    # belgelere dair bilgi soruları (geçmiş zaman, kim/neden/ne zamana kadar)
    ("sözleşmede kedi beslemek yasak mıydı", "soru"),
    ("ekipte tasarımı kim üstlendi", "soru"),
    ("kargo neden geç kaldı", "soru"),
    ("aidatı en geç ne zaman ödemeliyim", "soru"),
    ("Ali'nin telefon numarası neydi", "soru"),
    ("bayes teoremi notlarıma göre ne anlatıyor", "soru"),
    ("izmirdeki evin depozitosu kaçtı", "soru"),
    ("who wrote the final report", "soru"),
    ("what was the reason the budget was cut", "soru"),
    # mail ve takvim (Groq)
    ("yeni mail var mı", "ajan_mail"),
    ("Elif'e yarın gelemiyorum diye e-posta gönder", "ajan_mail"),
    ("any new emails from my professor", "ajan_mail"),
    ("perşembe günü takvimim dolu mu", "ajan_takvim"),
    ("cumartesi 11'e kahve buluşması koy takvime", "ajan_takvim"),
    ("sunum toplantısı nerede yapılacak", "ajan_takvim"),
    ("am I free on saturday afternoon", "ajan_takvim"),
    ("delete the event on monday", "ajan_takvim"),
]
