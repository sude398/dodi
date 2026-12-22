"""
Niyet örnekleri: anlam katmanı (dodi/anlam.py) bir mesajı bu cümlelerle karşılaştırarak niyetini bulur.

Her niyete 12-25 cümle: Türkçe ve İngilizce, kısa ve uzun, resmi ve gündelik, Türkçe karaktersiz yazımlar da.
Bir niyet yanlış tanınıyorsa çözüm çoğu zaman buraya doğru cümleyi eklemektir (regex yazmak değil). Değişiklikten
sonra `python -m degerlendirme.niyet` ölçer; bu dosya değişince vektörler kendiliğinden yeniden hesaplanır.

Dosya adları ve konular örnekte bilerek çeşitli: model "kira" kelimesini değil, isteğin kalıbını öğrensin.
"soru" niyeti bilgi sorularıdır: cevabın belgelerde mi yoksa genel bilgide mi olduğuna niyet değil arama karar verir.
"""

NIYETLER = {
    "brifing": [
        "brifing", "günün özeti", "bugünün özetini ver", "güne başlarken neler var", "sabah brifingimi ver",
        "bugün beni neler bekliyor", "günlük özet", "gunun ozeti", "brifing ver", "bana bugünü özetle",
        "daily brief", "give me my daily briefing", "what's on for today", "morning briefing", "brief me",
        "summarize my day",
    ],
    "hafiza_ekle": [
        "hatırla: kahvemi sütsüz içerim", "hafızana ekle: doğum günüm 3 Mayıs", "bunu hatırla, vejetaryenim",
        "aklında olsun, kısa cevapları severim", "Dodi projesi için hatırla: arayüz CustomTkinter ile",
        "benim hakkımda şunu bil: İzmir'de yaşıyorum", "hafızana kaydet: köpeğimin adı Pamuk",
        "hatirla: annemin numarası bende kayıtlı değil", "unutma, bana hep resmi olmayan dille konuş",
        "remember: I prefer short answers", "remember that I'm allergic to peanuts",
        "save to your memory that my thesis is about RL", "keep in mind that I live in Ankara",
        "please remember I'm vegetarian",
    ],
    "hafiza_liste": [
        "hafızanda neler var?", "neler hatırlıyorsun?", "benim hakkımda ne biliyorsun", "hafızamı göster",
        "hakkımda neler kaydettin", "Dodi projesi hakkında neler hatırlıyorsun", "hafızandakileri listele",
        "hafizanda ne var", "beni ne kadar tanıyorsun", "what do you remember about me?", "show your memory",
        "list my memories", "what do you know about me", "what have you saved about me",
    ],
    "hafiza_unut": [
        "bunu unut", "hafızandan sil: kahve", "son hatırladığını unut", "onu unut", "kahve bilgisini hafızandan çıkar",
        "hakkımdaki şu bilgiyi sil: adresim", "unut: doğum günüm", "bunu hafizandan sil", "son eklediğini unut",
        "en son kaydettiğin bilgiyi hafızandan sil", "forget that",
        "forget: my address", "remove that from your memory", "delete the coffee fact from memory",
    ],
    "sohbet_ara": [
        "geçen hafta dişçi hakkında ne konuşmuştuk?", "kira konusunu daha önce konuşmuştuk",
        "sana dün tez hakkında ne sormuştum?", "geçmiş sohbetlerimizde staj geçiyor mu?",
        "daha önce bana tatil için ne önermiştin", "geçen ay seninle neler konuştuk",
        "önceki konuşmamızda python hakkında ne demiştin", "eski sohbetlerde araba lafı geçti mi",
        "dün ne hakkında konuşmuştuk", "konusmustuk ya hani su dizi meselesi", "sana geçen gün ne demiştim",
        "what did we talk about yesterday?", "did we discuss the lease?", "find our previous chat about taxes",
        "what did I ask you last week", "in our earlier conversation what did you say about python",
    ],
    "hatirlatma_ekle": [
        "yarın 10'da dişçiyi hatırlat", "akşam 7'de annemi aramamı hatırlat", "20 dakika sonra ilacımı hatırlat",
        "cuma günü faturayı ödemeyi bana hatırlat", "bana yarın sabah toplantıyı hatırlatır mısın",
        "1 saat sonra fırını kapatmamı hatırlat", "hatirlat bana 5te cay demlemeyi", "pazartesi 9da raporu hatırlat",
        "remind me tomorrow at 10 to call mom", "remind me in 20 minutes to take my pills",
        "set a reminder for friday to pay rent", "remind me at 6pm to water the plants",
    ],
    "hatirlatma_liste": [
        "hatırlatmalarımı göster", "hangi hatırlatmalarım var", "bekleyen hatırlatmalar neler",
        "kurduğum hatırlatmaları listele", "hatirlatmalarim", "bugün için hatırlatman var mı",
        "show my reminders", "what reminders do I have", "list my reminders", "any reminders pending?",
    ],
    "hatirlatma_iptal": [
        "dişçi hatırlatmasını iptal et", "çay hatırlatmasını sil", "tüm hatırlatmaları iptal et",
        "o hatırlatmayı kaldır", "hatirlatmayi iptal et", "yarınki hatırlatmayı sil artık gerek yok",
        "cancel the dentist reminder", "delete all my reminders", "remove the rent reminder",
        "never mind the reminder, cancel it",
    ],
    "quiz": [
        "ML hafta 6'dan bana 5 soru sor", "istatistik notlarımdan beni test et", "bu konudan bana quiz yap",
        "sınava hazırlanıyorum, ders notlarımdan soru sor", "biyoloji notlarımla beni sına",
        "lineer cebir dosyasından 3 soru hazırla ve sor", "bu belgeden bana sorular sor",
        "notlarimdan soru sor bana", "kendimi denemek istiyorum, ekonomi notlarından quiz",
        "quiz me on dreamer_v3", "ask me 3 questions about the lease", "test me on my statistics notes",
        "make a quiz from this document", "I want to practice, ask me questions from chapter 2",
    ],
    "genel_bakis": [
        "belgelerimi özetle", "hangi belgelerim var?", "belgelerimde neler var?", "dosyalarımın genel özetini çıkar",
        "elimdeki dokümanlara genel bir bakış", "tüm belgelerimi tek tek özetle", "belgelerim hakkında genel bilgi ver",
        "dokumanlarimi ozetle", "belgelerimden dikkat etmem gereken bir şey var mı",
        "what documents do I have?", "summarize my documents", "give me an overview of my files",
        "what's in my documents", "anything in my documents I should pay attention to",
    ],
    "oneri": [
        "sinav_programi dosyasına göre nasıl çalışmalıyım, ne önerirsin?",
        "kira sözleşmeme göre ev sahibi depozitoyu vermezse ne yapmalıyım", "bu belgedeki duruma göre ne önerirsin",
        "peki ne yapmalıyım?", "bunlar için ne önerirsin", "tahlil sonuçlarıma göre neye dikkat etmeliyim",
        "bütçe tabloma bakarak tasarruf için tavsiye ver", "bu sorunu nasıl çözebilirim, belgeye göre",
        "rapordaki eksikleri nasıl giderebilirim", "sozlesmeye gore ne yapmam lazim",
        "what should I do based on the sinav_programi file?", "any advice based on my lease?",
        "how can I fix the issues in the report", "given my blood test, what do you recommend",
        "so what should I do now?",
    ],
    "belgeden_takvime": [
        "sınav programı dosyasındaki tarihleri takvimime ekle", "bu belgedeki teslim tarihlerini takvime işle",
        "ders programını takvimime aktar", "bu PDF'teki toplantıları takvime ekle",
        "sözleşmedeki ödeme günlerini takvimime koy", "belgedeki tarihleri ajandama ekle",
        "takvime ekle bu dosyadaki sinavlari", "add the dates in the sinav programi file to my calendar",
        "put the deadlines from this document on my calendar", "import the exam schedule into my calendar",
    ],
    "mail_ekle": [
        "Ahmet'ten gelen maildeki eki belgelerime ekle", "son maildeki PDF'i belgelerime kaydet",
        "hocanın gönderdiği e-postanın ekini dokümanlarıma al", "faturayı içeren maili belgelere ekle",
        "maildeki dosyayi belgelerime ekle", "add the attachment from Ahmet's email to my documents",
        "save the pdf from my last email into my documents", "import the invoice email into my docs",
    ],
    "not_ekle": [
        "not al: dolap şifresi 4821", "anneme çiçek almayı not al", "şunu not et: otopark B2 katında",
        "bir not ekle, yarın kargo gelecek", "kombi servisinin numarası 0532 diye not al",
        "not et su sayfa numarasi 112", "aklında tut: kapı kodu 1907", "take a note: locker code 4821",
        "remember that the wifi password is 1234", "jot down that the meeting room is B3",
        "note: buy milk on the way home", "write this down, parking spot 42",
    ],
    "not_liste": [
        "notlarımı göster", "ne notlar almıştım", "tüm notlarımı listele", "aldığım notları oku",
        "notlarim neler", "kaydettiğim notlar", "show my notes", "what notes do I have", "read my notes",
        "list all my notes",
    ],
    "not_sil": [
        "son notumu sil", "en son aldığım notu sil", "son notu kaldır", "son notu sil", "az önceki notu sil",
        "delete my last note", "remove the last note", "erase the note I just took",
    ],
    "web_guncelle": [
        "web sayfalarımı güncelle", "eklediğim sayfaları yenile", "kaydettiğim web kaynaklarını güncelle",
        "web sayfalarimi yenile", "update my web pages", "refresh my saved pages", "re-download the web pages",
    ],
    "karsilastir": [
        "kira_sozlesmesi_2025 ile kira_sozlesmesi_2026 arasında ne değişti?",
        "eski kira sözleşmemle yenisini karşılaştır", "raporları karşılaştır", "rapor_v1 ile rapor_v2 farkı ne",
        "iki sürüm arasındaki farkları göster", "cv'min eski haliyle yenisini kıyasla",
        "tezin ilk taslağıyla son halini karşılaştır", "bu iki dosyayi karsilastir",
        "compare kira_sozlesmesi_2025 with kira_sozlesmesi_2026", "what changed between rapor_v1 and rapor_v2?",
        "diff the old and new versions of my resume", "compare these two contracts",
    ],
    "son_dosyalar": [
        "dün üzerinde çalıştığım dosya neydi?", "en son indirdiğim pdf'i aç", "bu hafta düzenlediğim excel'ler",
        "son açtığım belgeler neler", "geçen hafta hangi dosyalarla uğraştım", "bugün indirdiğim dosyalar",
        "en son kaydettigim word dosyasi", "what was I working on yesterday?", "files I edited last week",
        "open the last pdf I downloaded", "show my recent files", "which documents did I open today",
    ],
    "dosya_bul": [
        "where is the exam schedule?", "where did I save the course timetable?",
        "kira sözleşmem nerede?", "bütçe tablom hangi klasörde", "özgeçmiş dosyamı bul", "sınav programı nerede kayıtlı",
        "tez taslağımı bulabilir misin", "pasaport taramamın yeri neresi", "cv dosyam nerdeydi",
        "where is my budget spreadsheet?", "find my resume", "locate the passport scan",
        "which folder is my thesis draft in",
    ],
    "dosya_ac": [
        "bütçe tablomu aç", "kira sözleşmesini aç", "özgeçmişimi açar mısın", "sınav programını göster aç",
        "tez dosyamı aç", "cv'mi ac", "open my budget spreadsheet", "open the lease", "open my thesis draft",
        "launch my resume file",
    ],
    "ozet": [
        "kira sözleşmesini özetle", "bu raporu özetler misin", "sınav programı dosyası ne diyor",
        "tez taslağımın özetini çıkar", "ML hafta 6 notlarını kısaca anlat", "bu belgeyi özetle",
        "sozlesmeyi ozetle", "summarize the lease", "give me a summary of the report",
        "tl;dr of my thesis draft", "what does the exam schedule file say",
    ],
    "soru": [
        "belgelerimde depozito ne kadar yazıyor?", "kira sözleşmesinde depozito ne kadar",
        "doktor ne kadar D vitamini önerdi", "sınavım hangi gün", "staj başvurusunun son günü ne zaman",
        "faturadaki toplam tutar ne", "python ve java farkı", "makine öğrenmesi ile derin öğrenme arasındaki fark ne",
        "LightGBM nedir", "Türkiye'nin başkenti neresi", "fotosentez nasıl olur", "bana bir fıkra anlat",
        "nasılsın", "merhaba", "hafta sonu için film önerir misin", "yarın hava nasıl olacak",
        "what's the deposit in my documents?", "what is LightGBM", "how does photosynthesis work",
        "what's the difference between python and java", "tell me a joke", "how are you",
        "what did the doctor say about vitamin D", "when is my exam",
        # belgelere dair bilgi soruları: geçmiş zaman, "kim", "neden", "ne zamana kadar" eylem değildir
        "Ankara'daki dairenin aidatı ne kadardı", "toplantıda sunumu kim yapacak", "projenin teslim tarihi neydi",
        "faturayı hangi tarihe kadar ödemem gerekiyor", "hocanın verdiği ödevin konusu neydi",
        "garanti süresi kaç yıl", "sipariş neden iptal edilmiş", "sözleşmeyi kim imzalamış",
        "ders notlarına göre entropi ne demek", "wifi şifresi neydi", "geçen yılki kira ne kadardı",
        "what was the landlord's name", "who is responsible for the frontend", "why was the launch delayed",
        "by when do I need to submit the form",
    ],
    "ajan_mail": [
        "okunmamış maillerim var mı", "son gelen mailleri göster", "Ahmet'e toplantı ertelendi diye mail at",
        "hocadan mail gelmiş mi", "gelen kutumda önemli bir şey var mı", "son maili yanıtla, teşekkür ederim de",
        "faturayla ilgili maili bul", "mailleri okundu işaretle", "maillerime bak",
        "do I have unread emails", "send an email to Ahmet saying I'm late", "reply to the last email",
        "check my inbox", "find the email about the invoice",
    ],
    "ajan_takvim": [
        "Bu hafta kaç etkinliğim var?", "yarınki toplantımı iptal et", "yarın neler var takvimimde",
        "cuma 3'e dişçi randevusu ekle", "toplantıyı perşembeye ertele", "bu ay kaç toplantım var",
        "takvimimde boş günüm var mı", "yarın toplantı nerede", "pazartesi sabah 9'a etkinlik oluştur",
        "how many events do I have this week?", "where is my meeting tomorrow?", "cancel tomorrow's meeting",
        "add a dentist appointment on friday at 3", "what's on my calendar next week",
        "move the meeting to thursday",
    ],
}


# Kararsız kalındığında yerel model adaylar arasından seçer: her niyetin tek satırlık tanımı (İngilizce: modele).
TANIMLAR = {
    "brifing": "daily briefing: today's calendar, important mail, weather and reminders together",
    "hafiza_ekle": "store a personal fact or preference about the user in long-term memory",
    "hafiza_liste": "show what the assistant remembers about the user",
    "hafiza_unut": "delete something from the assistant's long-term memory about the user",
    "sohbet_ara": "search past conversations between the user and the assistant",
    "hatirlatma_ekle": "set a timed reminder (the assistant alerts the user at a time)",
    "hatirlatma_liste": "list pending reminders",
    "hatirlatma_iptal": "cancel or delete a reminder",
    "quiz": "quiz the user: ask study questions generated from their notes or a document",
    "genel_bakis": "overview of ALL the user's documents: list and summarize every document",
    "oneri": "give advice or next steps based on the user's own document or situation",
    "belgeden_takvime": "read dates from a document and add them to the calendar",
    "mail_ekle": "save an email's attachment into the user's documents",
    "not_ekle": "write down a quick note (text to keep, no time alert)",
    "not_liste": "show the user's saved notes",
    "not_sil": "delete the user's last note",
    "web_guncelle": "re-download the web pages the user saved",
    "karsilastir": "compare two documents or two versions of a document",
    "son_dosyalar": "recently opened, edited or downloaded files on the computer, by time",
    "dosya_bul": "find where a file is on the computer",
    "dosya_ac": "open a file on the computer",
    "ozet": "summarize ONE specific document",
    "soru": "a question to answer (from documents or general knowledge), chit-chat, or a general request",
    "ajan_mail": "read, search, send or reply to email",
    "ajan_takvim": "calendar events: list, add, move, cancel, or ask about meetings and appointments",
}
