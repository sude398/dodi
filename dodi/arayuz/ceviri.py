"""Arayüzün dili (Türkçe / English).

Kodda arayüz yazıları Türkçe yazılır ve _("...") ile sarılır; İngilizce karşılığı aşağıdaki EN sözlüğündedir.
Değişken içeren yazılar: _("{n} dosya").format(n=3). tests/test_ceviri.py arayüz dosyalarındaki her _("...")
yazısının EN'de karşılığı olduğunu ve {yer tutucuların} iki dilde aynı olduğunu denetler.

Arayüz dili konuşma dilinden ayrıdır: Dodi her mesaja o mesajın dilinde cevap verir (dodi/dil.py); bu ayar
sekmeleri, butonları, pencereleri belirler. Ayar dodi_data/ayarlar.json → "arayuz_dili"; değişince Dodi
yeniden başlatılır (açık pencereler eski dilde kurulmuştur).
"""
DILLER = ("tr", "en")
_dil = None


def dil():
    """Etkin arayüz dili. İlk çağrıda ayardan okunur; ayar yoksa Türkçe."""
    global _dil
    if _dil is None:
        from dodi import ayarlar
        d = ayarlar.al("arayuz_dili", "tr")
        _dil = d if d in DILLER else "tr"
    return _dil


def ayarla(d):
    """Testler ve ilk açılış için: bu süreçte arayüz dilini değiştirir (zaten kurulmuş pencereler değişmez)."""
    global _dil
    _dil = d if d in DILLER else "tr"


def _(metin):
    return EN.get(metin, metin) if dil() == "en" else metin


AYLAR = {"tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
                "Kasım", "Aralık"],
         "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                "November", "December"]}
# Takvim Pazar'dan başlar (calendar.Calendar(firstweekday=6))
GUN_HARFLERI = {"tr": ["P", "P", "S", "Ç", "P", "C", "C"], "en": ["S", "M", "T", "W", "T", "F", "S"]}


def ay_adi(ay):
    """1-12 → ay adı."""
    return AYLAR[dil()][ay - 1]


def gun_harfleri():
    return GUN_HARFLERI[dil()]


def tarih_yazisi(gun):
    """Takvim başlığı: '21 Aralık 2026' / 'December 21, 2026'."""
    return f"{ay_adi(gun.month)} {gun.day}, {gun.year}" if dil() == "en" else f"{gun.day} {ay_adi(gun.month)} {gun.year}"


def ay_yil(yil, ay):
    return f"{ay_adi(ay)} {yil}"


def grup_adi(grup):
    """sohbetler.grup_adi sonucu ('Bugün', 'Kasım 2026') → arayüz dilinde."""
    if dil() == "tr":
        return grup
    for i, ad in enumerate(AYLAR["tr"]):
        if grup.startswith(ad + " "):
            return AYLAR["en"][i] + grup[len(ad):]
    return _(grup)


EN = {
    # ---- ana pencere
    "Kişisel asistanın": "Your personal assistant",
    "⛅ Yükleniyor...": "⛅ Loading...",
    "💬 Sohbet": "💬 Chat", "🗓 Takvim": "🗓 Calendar", "📄 Notlar": "📄 Notes", "✉ Mail": "✉ Mail",
    "📚 Belgeler": "📚 Docs",
    "API anahtarı eksik": "API key missing",
    "Hava verisi çekilemedi": "Couldn't get the weather",
    # ---- sohbet
    "Merhaba, ben dodi 🐑 Takvimin, maillerin ya da belgelerin hakkında sorabilirsin.":
        "Hi, I'm dodi 🐑 Ask me about your calendar, your mail or your documents.",
    "☰  Geçmiş": "☰  History",
    "＋  Yeni sohbet": "＋  New chat",
    "📋 Panodakini not al": "📋 Save the clipboard as a note",
    "⏳ Kaydediyorum...": "⏳ Saving...",
    "⏳ Dodi düşünüyor...": "⏳ Dodi is thinking...",
    "\nHata: {e}": "\nError: {e}",
    "❌ Klasör açılamadı: {e}": "❌ Couldn't open the folder: {e}",
    "❌ Kaynak açılamadı: {e}": "❌ Couldn't open the source: {e}",
    "💬 Sohbetler": "💬 Chats",
    "🔍 Ara": "🔍 Search",
    "🔒 Bu bilgisayarda saklanır": "🔒 Stored on this computer",
    "Sohbet kaydı kapalı (⚙ Ayarlar).": "Chat history is off (⚙ Settings).",
    "Eşleşen sohbet yok.": "No matching chats.",
    "Henüz kayıtlı sohbet yok.": "No saved chats yet.",
    "sil?": "delete?",
    "❌ Bu sohbet artık yok.": "❌ This chat no longer exists.",
    "Bugün": "Today", "Dün": "Yesterday", "Son 7 gün": "Last 7 days", "Son 30 gün": "Last 30 days",
    "ör. cuma 14'te dişçi · kira sözleşmem nerede?": "e.g. dentist Friday at 2pm · where is my lease?",
    # ---- ses
    "❌ Mikrofon açılamadı: {e}": "❌ Couldn't open the microphone: {e}",
    "🎙 Dinliyorum... bitince tekrar bas": "🎙 Listening... press again when done",
    "⏳ Yazıya çevriliyor (yerel)...": "⏳ Transcribing (locally)...",
    "Mikrofondan sadece gürültü geliyor. Ayarlar > Ses > Giriş'ten doğru mikrofonu seçip seviyesini kontrol et.":
        "The microphone only picks up noise. In system Settings > Sound > Input, pick the right microphone and "
        "check its level.",
    "Ses yazıya çevrilemedi: {e}": "Couldn't transcribe the audio: {e}",
    "🎤 Bir şey duyamadım, tekrar dener misin?": "🎤 I didn't hear anything. Could you try again?",
    "❌ \"Hey Dodi\" başlatılamadı: {e}": "❌ Couldn't start \"Hey Dodi\": {e}",
    "👂 \"Hey Dodi\" açık. Mikrofon bu bilgisayarda dinleniyor; ses hiçbir yere gönderilmiyor, kaydedilmiyor. "
    "Kapatmak için 👂 düğmesine tekrar bas.":
        "👂 \"Hey Dodi\" is on. The microphone is listened to on this computer; audio is never sent anywhere or "
        "recorded. Press 👂 again to turn it off.",
    "👂 \"Hey Dodi\" kapalı.": "👂 \"Hey Dodi\" is off.",
    "🎙 Dinliyorum...": "🎙 Listening...",
    "👂 Seni duydum ama komutu anlayamadım. Tekrar \"Hey Dodi\" diyebilirsin.":
        "👂 I heard you but didn't catch the command. You can say \"Hey Dodi\" again.",
    # ---- ekran
    "Ekran görüntüsü alınamadı: {e}": "Couldn't take a screenshot: {e}",
    "Sormak istediğin alanı seç  ·  Esc: iptal": "Select the area you want to ask about  ·  Esc: cancel",
    "⏳ Görüntüye bakıyorum (yerel model)...": "⏳ Looking at the image (local model)...",
    "bu ne diyor?": "what does this say?",
    "Ekran görüntüsü: bu ne diyor?": "Screenshot: what does this say?",
    # ---- takvim
    "Seçili güne etkinlik yaz...": "Add an event to the selected day...",
    "⏳ Google Takvim güncelleniyor...": "⏳ Updating Google Calendar...",
    "Bağlantı hatası: {e}": "Connection error: {e}",
    "📅 {tarih} Programı": "📅 Schedule for {tarih}",
    "Bu tarihte bir etkinlik bulunmuyor.": "No events on this day.",
    "Tüm Gün": "All day",
    "İsimsiz": "Untitled",
    "Hata: {e}": "Error: {e}",
    "Silme hatası: {e}": "Couldn't delete: {e}",
    "Etkinliği Düzenle": "Edit event",
    "Etkinlik Adı:": "Event name:",
    "Başlangıç Saati (Örn: 09:00):": "Start time (e.g. 09:00):",
    "Bitiş Saati (Örn: 10:00):": "End time (e.g. 10:00):",
    "Düzenleme hatası: {e}": "Couldn't edit: {e}",
    "Değişiklikleri Kaydet": "Save changes",
    # ---- notlar
    "🔒 Notlar sadece bu bilgisayarda saklanır. Sohbette \"not al: ...\" de, sonra \"notlarımda ... var mı?\" "
    "diye sor.":
        "🔒 Notes are stored only on this computer. In chat say \"take a note: ...\", later ask \"is there ... in "
        "my notes?\".",
    "yeni_not.txt": "new_note.txt",
    "Dosya": "File", "Düzenle": "Edit", "Görünüm": "View",
    "Kaydet": "Save", "Panodan not al": "Note from clipboard", "Temizle": "Clear",
    "Geri al": "Undo", "Yinele": "Redo", "Kes": "Cut", "Kopyala": "Copy", "Yapıştır": "Paste",
    "Tümünü seç": "Select all", "Yazıyı büyüt": "Larger text", "Yazıyı küçült": "Smaller text",
    "Yazı alanını büyüt/küçült": "Resize the writing area",
    "📋 Panodan": "📋 Clipboard",
    "💾 Kaydet": "💾 Save",
    "Bir şey yaz… (Ctrl+S kaydeder)": "Write something… (Ctrl+S saves)",
    "{n} karakter · Ctrl+S kaydeder": "{n} characters · Ctrl+S saves",
    "Boş not kaydedilmez.": "An empty note isn't saved.",
    "✗ Kaydedilemedi: {e}": "✗ Couldn't save: {e}",
    "✓ Bilgisayara kaydedildi (📂)": "✓ Saved on this computer (📂)",
    "Notlar klasörünü aç": "Open notes folder",
    "Düzenleniyor · ✕ vazgeç": "Editing · ✕ cancel",
    "✓ Güncellendi.": "✓ Updated.", "✎ düzenle": "✎ edit", "📌 sabitle": "📌 pin", "çöz": "unpin", "📂 Klasör": "📂 Folder",
    "✗ Klasör açılamadı: {e}": "✗ Couldn't open the folder: {e}",
    "⏰ hatırlatmalar ({n})": "⏰ reminders ({n})",
    "Henüz not yok. Yukarıya yaz, 💾 Kaydet'e bas.": "No notes yet. Write above and press 💾 Save.",
    # ---- hatırlatma penceresi
    "⏰ Hatırlatma": "⏰ Reminder",
    "⏰ Kaçırılan hatırlatma": "⏰ Missed reminder",
    "Tamam": "OK",
    "10 dk ertele": "Snooze 10 min",
    # ---- onay
    "Dodi: onay gerekiyor": "Dodi: approval needed",
    "Dodi'nin asistanı bu işlemi yapmak istiyor:": "Dodi's assistant wants to do this:",
    "Reddet": "Deny",
    "İzin ver": "Allow",
    "Cevap vermezsen {n} sn sonra reddedilecek": "Denied automatically in {n} s if you don't answer",
    # ---- mail
    "📭 Mail bulunamadı.": "📭 No mail found.",
    "Bilinmiyor": "Unknown",
    "Konu Yok": "No subject",
    "İçerik bulunamadı": "No content",
    "📎 Belgelere eklendi: {konu}": "📎 Added to documents: {konu}",
    "❌ Mail belgelere eklenemedi: {e}": "❌ Couldn't add the mail to documents: {e}",
    "⏳ Mailler yükleniyor...": "⏳ Loading mail...",
    "📥 Gelen Kutusu": "📥 Inbox",
    "🔍  Maillerde ara...": "🔍  Search mail...",
    "Tümü": "All", "Okunmamış": "Unread", "Yıldızlı": "Starred",
    "Promosyon": "Promotions", "Finans": "Finance", "Güncelleme": "Updates", "Eğitim": "Education",
    "Diğer": "Other",
    "Mail Detayı": "Mail details",
    "Kimden:\n{kimden}": "From:\n{kimden}",
    "Konu:\n{konu}": "Subject:\n{konu}",
    "Yeni Mail Gönder": "Send a new mail",
    "Kime (E-posta):": "To (email):",
    "Konu:": "Subject:",
    "İçerik:": "Message:",
    "Gönderiliyor...": "Sending...",
    "Başarılı!": "Sent!",
    "Gönder": "Send",
    # ---- belgeler
    "📚 Belgelerim": "📚 My documents",
    "🔒 yerel: {model}": "🔒 local: {model}",
    "+  Klasör Ekle": "+  Add folder",
    "+  Dosya Ekle": "+  Add files",
    "📄 Tek eklenen dosyalar ({n})": "📄 Files added one by one ({n})",
    "\n⏭ Veri seti sayılıp atlandı: {liste}": "\n⏭ Skipped as a dataset: {liste}",
    "✅ {n} dosya eklendi.": "✅ {n} files added.",
    "Belgeler": "Documents",
    "Dodi hangi dosyaları okusun?": "Which files should Dodi read?",
    "🌐  Web Sayfası": "🌐  Web page",
    "🔄  İndeksle": "🔄  Index",
    "📋  Genel bakış": "📋  Overview",
    "belgelerimi özetle": "summarize my documents",
    "💬 Sohbette: \"dreamer_v3 özetle\", \"belgelerimde X ne diyor?\", \"not al: ...\", bir link yapıştır  ·  "
    "🔁 klasörler izleniyor":
        "💬 In chat: \"summarize dreamer_v3\", \"what do my docs say about X?\", \"take a note: ...\", paste a "
        "link  ·  🔁 folders are watched",
    "{dosya} dosya, {parca} parça indekste.": "{dosya} files, {parca} chunks indexed.",
    "Henüz indeks yok. Klasör ekleyip 'İndeksle'ye bas.": "Nothing indexed yet. Add a folder and press 'Index'.",
    "📋 Panodan kaydedilenler ({n})": "📋 Saved from clipboard ({n})",
    "✉️ Maillerden eklenenler ({n})": "✉️ Added from mail ({n})",
    "Klasör ya da web sayfası eklenmedi.": "No folders or web pages added.",
    "🌐 Web sayfaları": "🌐 Web pages",
    "\n   ⚠ son güncelleme başarısız: {hata}": "\n   ⚠ last update failed: {hata}",
    "• {baslik}  ({parca} parça, {tarih})\n   {url}{uyari}": "• {baslik}  ({parca} chunks, {tarih})\n   {url}{uyari}",
    "• {ad}  ({n} parça)": "• {ad}  ({n} chunks)",
    "\n… ve {n} dosya daha": "\n… and {n} more files",
    "Henüz indekslenmedi.": "Not indexed yet.",
    "⚠ Klasör bu bilgisayarda yok.": "⚠ This folder isn't on this computer.",
    "🌐 Web sayfaları güncellendi": "🌐 Web pages updated",
    "  ·  ⚠ {n} sayfaya ulaşılamadı": "  ·  ⚠ {n} pages couldn't be reached",
    "Dodi: web sayfası ekle": "Dodi: add a web page",
    "Web sayfasının adresi (https://...):": "Address of the web page (https://...):",
    "⏳ Ekleniyor...": "⏳ Adding...",
    "✅ Eklendi: {baslik} ({parca} parça)": "✅ Added: {baslik} ({parca} chunks)",
    "❌ Sayfa eklenemedi: {e}": "❌ Couldn't add the page: {e}",
    "Dodi hangi klasörü okusun?": "Which folder should Dodi read?",
    "⏳ İndeksleniyor...": "⏳ Indexing...",
    "✅ {eklenen} dosya eklendi/güncellendi, {silinen} silindi, {degismeyen} değişmedi. Toplam {parca} parça.":
        "✅ {eklenen} files added/updated, {silinen} removed, {degismeyen} unchanged. {parca} chunks in total.",
    "\n⚠ Okunamayan: {liste}": "\n⚠ Couldn't read: {liste}",
    "🔁 Otomatik: ": "🔁 Automatic: ",
    # ---- hafıza (ayarlar)
    "Otomatik": "Automatic",
    "Sohbette kalıcı bir bilgi geçince eklemeyi öner": "Offer to remember lasting facts mentioned in chat",
    "Yeni bilgi, ör. kahvemi sütsüz içerim": "New fact, e.g. I take my coffee black",
    "Ekle": "Add",
    "+ Proje": "+ Project",
    "Henüz bir şey hatırlamıyorum. Sohbette \"hatırla: ...\" de ya da yukarıdan ekle.":
        "I don't remember anything yet. Say \"remember: ...\" in chat or add something above.",
    "Bu projede kayıt yok.": "Nothing in this project.",
    "⏳ Ekleniyor…": "⏳ Adding…",
    "⏳ Projesi seçiliyor…": "⏳ Choosing its project…",
    "✓ {proje} projesine eklendi.": "✓ Added to {proje}.",
    "Yeni proje": "New project",
    "Proje adı:": "Project name:",
    "Projeyi adlandır": "Rename project",
    "\"{proje}\" için yeni ad:": "New name for \"{proje}\":",
    "\"{proje}\" kaldırıldı; kayıtları Genel'e taşındı.": "\"{proje}\" removed; its entries moved to General.",
    "Genel": "General",
    # ---- ayarlar
    "Dodi: hoş geldin": "Dodi: welcome",
    "Dodi: ayarlar": "Dodi: settings",
    "Dodi'ye hoş geldin 👋": "Welcome to Dodi 👋",
    "Birkaç ayar yeter. Hepsi isteğe bağlı: belgeler, notlar ve hatırlatmalar anahtarsız da çalışır. Sonra "
    "başlıktaki ⚙ ile değiştirebilirsin.":
        "A few settings are enough. All optional: documents, notes and reminders work without keys. You can "
        "change them later with ⚙ in the header.",
    "Arayüz dili": "Interface language",
    "Sekmeler, butonlar ve pencereler. Değişince Dodi yeniden başlar.":
        "Tabs, buttons and windows. Dodi restarts when it changes.",
    "Dil değişti. Dodi yeniden başlatılsın mı?": "Language changed. Restart Dodi now?",
    "Yeniden başlat": "Restart",
    "Konuşma dili": "Conversation language",
    "Otomatik: Dodi her mesaja o mesajın dilinde (Türkçe ya da İngilizce) cevap verir; sesli konuşmada da dili "
    "kendisi algılar.":
        "Automatic: Dodi answers each message in that message's language (Turkish or English), also when you "
        "speak.",
    "kayıtlı ✓ (değiştirmek için yaz)": "saved ✓ (type to change)",
    "al ↗": "get ↗",
    "Groq (mail, takvim, genel sorular)": "Groq (mail, calendar, general questions)",
    "Ücretsiz anahtar: console.groq.com → API Keys. Belgelerinin içeriği Groq'a hiç gitmez.":
        "Free key: console.groq.com → API Keys. The content of your documents never goes to Groq.",
    "API anahtarı": "API key",
    "Hava durumu (isteğe bağlı)": "Weather (optional)",
    "Şehir": "City", "İstanbul": "Istanbul",
    "Google hesabı (Gmail, Takvim)": "Google account (Gmail, Calendar)",
    "credentials.json seç…": "Choose credentials.json…",
    "Google'a bağlan": "Connect to Google",
    "nasıl? ↗": "how? ↗",
    "Yerel model (Ollama)": "Local model (Ollama)",
    "Belgeler, özet, karşılaştırma ve ekran soruları bu bilgisayarda çalışır.":
        "Documents, summaries, comparisons and screen questions run on this computer.",
    "denetleniyor…": "checking…",
    "Eksik modelleri indir": "Download missing models",
    "Açıkken mikrofon bu bilgisayarda dinlenir; ses hiçbir yere gönderilmez.":
        "When on, the microphone is listened to on this computer; audio is never sent anywhere.",
    "Açılışta dinlemeye başla": "Start listening at startup",
    "🧠 Hafıza": "🧠 Memory",
    "Dodi'nin senin hakkında hatırladıkları, projelere göre. Bu bilgisayarda saklanır; Groq'a giden sorulara "
    "yalnızca o soruyla ilgili birkaç kayıt eklenir.":
        "What Dodi remembers about you, by project. Stored on this computer; only a few entries related to a "
        "question are added when it goes to Groq.",
    "💬 Sohbet geçmişi": "💬 Chat history",
    "Sohbetler dodi_data/sohbetler/ içinde saklanır; Sohbet sekmesindeki ☰ Geçmiş panelinden açılır, aranır, "
    "silinir.":
        "Chats are stored in dodi_data/sohbetler/; open, search and delete them from ☰ History in the Chat tab.",
    "Sohbetleri bu bilgisayara kaydet": "Save chats on this computer",
    "Sistem kontrolü": "System check",
    "Yeniden denetle": "Check again",
    "Başla": "Start",
    "Kaydet ve kapat": "Save and close",
    "✗ credentials.json yok. Google Cloud'dan indirip seç (adımlar: \"nasıl?\").":
        "✗ No credentials.json. Download it from Google Cloud and choose it (steps: \"how?\").",
    "! credentials.json hazır. \"Google'a bağlan\" ile tarayıcıda izin ver.":
        "! credentials.json is ready. Use \"Connect to Google\" to grant access in the browser.",
    "✓ Bağlı (Gmail ve Takvim).": "✓ Connected (Gmail and Calendar).",
    "⏳ Tarayıcıda Google izin sayfası açılıyor…": "⏳ Opening Google's consent page in the browser…",
    "✗ Bağlanamadı: {e}": "✗ Couldn't connect: {e}",
    "Yerel modeller": "Local models",
    "✗ Ollama {aciklama}. {cozum}": "✗ Ollama {aciklama}. {cozum}",
    "✓ Hazır: {aciklama}": "✓ Ready: {aciklama}",
    "✗ İndirilemedi: {e}": "✗ Couldn't download: {e}",
}

# Sistem kontrolü (dodi/saglik.py) yazıları: arayüzde gösterilirken parça parça çevrilir; kurulum betiğinin
# terminal çıktısı Türkçe kalır.
SAGLIK = [
    ("Sanal ortam", "Virtual environment"), (".venv kurulu", ".venv installed"), (".venv yok", "no .venv"),
    ("Kurulumu çalıştır: kur.sh (Linux/macOS) ya da kur.bat (Windows)",
     "Run the installer: kur.sh (Linux/macOS) or kur.bat (Windows)"),
    ("Python 3.12 kur: ", "Install Python 3.12: "),
    ("Python paketleri", "Python packages"), ("hepsi yüklü", "all installed"), ("Eksik: ", "Missing: "),
    ("Kurulumu yeniden çalıştır (paketleri tamamlar)", "Run the installer again (it completes the packages)"),
    ("kurulu ama çalışmıyor", "installed but not running"), ("kurulu değil", "not installed"),
    ("çalışıyor", "running"),
    ("Ollama'yı başlat (Windows: Başlat menüsünden Ollama; Linux: 'ollama serve')",
     "Start Ollama (Windows: Ollama from the Start menu; Linux: 'ollama serve')"),
    (" adresinden kur, sonra kurulumu yeniden çalıştır", ", install it, then run the installer again"),
    ("Yerel modeller", "Local models"), ("İndirilmemiş: ", "Not downloaded: "),
    ("Kurulum indirir; elle: ", "The installer downloads them; by hand: "),
    ("Groq anahtarı", "Groq key"),
    ("yok: mail, takvim ve genel sorular çalışmaz (belgeler çalışır)",
     "missing: mail, calendar and general questions won't work (documents will)"),
    ("Ücretsiz anahtar: ", "Free key: "), (" → Ayarlar penceresine yapıştır", " → paste it into Settings"),
    ("Google hesabı", "Google account"),
    ("credentials.json yok: Gmail ve Google Takvim çalışmaz", "no credentials.json: Gmail and Google Calendar won't work"),
    ("Google Cloud'da masaüstü OAuth istemcisi oluştur, credentials.json'ı Dodi klasörüne koy (adımlar: docs/KURULUM.md)",
     "Create a desktop OAuth client in Google Cloud and put credentials.json in the Dodi folder (steps: docs/KURULUM.md)"),
    ("credentials.json var", "credentials.json present"),
    (" (ilk takvim/mail isteğinde tarayıcıda izin istenir)", " (access is requested in the browser on the first calendar/mail request)"),
    ("Hava durumu", "Weather"), ("anahtar kayıtlı", "key saved"), ("anahtar yok: hava gösterilmez", "no key: weather isn't shown"),
    ("kayıtlı", "saved"),
    ("Mikrofon", "Microphone"), ("Windows ses aygıtı (sounddevice)", "Windows audio device (sounddevice)"),
    ("kayıt aracı yok: 🎤 ve \"Hey Dodi\" çalışmaz", "no recording tool: 🎤 and \"Hey Dodi\" won't work"),
    ("sudo apt install pipewire-bin (ya da alsa-utils)", "sudo apt install pipewire-bin (or alsa-utils)"),
]


def saglik_cevir(metin):
    """Sistem kontrolü satırını arayüz dilinde verir (uzun parçalar önce değiştirilir)."""
    if dil() == "tr" or not metin:
        return metin
    for tr, en in sorted(SAGLIK, key=lambda x: -len(x[0])):
        metin = metin.replace(tr, en)
    return metin
