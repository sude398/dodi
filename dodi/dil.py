"""
Dil: Dodi Türkçe ve İngilizce konuşur.

- algila(metin): mesaj Türkçe mi İngilizce mi? (Türkçe harfler ve sık kelimeler; kararsızsa önceki dil.)
- Ayarlardaki "dil": "otomatik" ise her mesaj kendi dilinde cevaplanır; "tr"/"en" ise hep o dilde.
- Dağıtıcı her mesajın başında ayarla() ile o anki dili seçer; sabit cevaplar m("anahtar") ile o dilde gelir,
  model talimatları ad() ile "Türkçe"/"English" cevap ister.
Sekme ve düğme adları Türkçe kalır; değişen, Dodi'nin konuştuğu dil.
"""
import re

DILLER = ("tr", "en")
_TR_HARF = re.compile(r"[çğışöüÇĞİŞÖÜ]")
_TR_KELIME = set("""ve bir bu şu ne mi mı mu mü için ile nerede nerde yarın bugün dün benim bana beni var yok nasıl
hangi kaç lütfen değil da de ki ama gibi daha çok en sonra önce şimdi neydi nedir midir misin mısın musun
not al hatırlat ekle aç bul göster sil özetle karşılaştır dosya dosyam belge belgem belgelerim belgelerimde takvim
takvime notlar notlarım notlarımı hatırlatmalarım evet hayır tamam olur hepsini vazgeç hafta geçen sabah akşam
saat dakika gün kira sözleşme sözleşmem ödev tablo sunum merhaba selam teşekkürler sağol""".split())
_EN_KELIME = set("""the a an is are was were be been my me i you your it this that these those what where when how
which who why to of in on at for from with and or not do does did can could would should will please show
open find search remind note notes take list delete cancel add compare between changed difference file files
document documents folder yesterday today tomorrow week last next this month ago working worked edited opened
saved downloaded summarize summary hello hi thanks thank yes no all none morning evening tonight
calendar email emails meeting reminder reminders""".split())

_etkin = "tr"


def algila(metin, varsayilan="tr"):
    """'tr' | 'en'. Kısa ve kararsız mesajlarda ("ok", "1 ile 3") varsayilan döner."""
    # Dosya adları ("kira_2025", "rapor.pdf") ve linkler oya katılmaz
    parcalar = [p for p in metin.replace("İ", "i").lower().split()
                if not re.search(r"[_\d/.@]", p.strip("?!.,;:'\""))]
    kelimeler = [k for p in parcalar for k in re.findall(r"[^\W\d_]+", p)]
    tr = sum(1 for k in kelimeler if k in _TR_KELIME or _TR_HARF.search(k))
    en = sum(1 for k in kelimeler if k in _EN_KELIME)
    # Türkçe ekler İngilizcede yok: "sözleşmem", "dosyasındaki", "yarınki"
    tr += sum(1 for k in kelimeler if re.search(r"(ım|im|um|üm|ları|leri|daki|deki|ında|inde|yor)$", k)
              and k not in _EN_KELIME and len(k) > 4)
    if tr == en:
        return varsayilan
    return "tr" if tr > en else "en"


def secili():
    """Ayardaki dil: 'otomatik' | 'tr' | 'en'."""
    from dodi import ayarlar
    d = ayarlar.al("dil", "otomatik")
    return d if d in DILLER else "otomatik"


def cevap_dili(metin, onceki=None):
    """Bu mesajın cevap dili: ayar sabitse o, otomatikse mesajın dili (kararsızsa önceki konuşmanın dili)."""
    s = secili()
    return s if s in DILLER else algila(metin, onceki or "tr")


def ayarla(d):
    global _etkin
    _etkin = d if d in DILLER else "tr"


def su_an():
    return _etkin


def ad(d=None):
    """Model talimatları için dil adı."""
    return {"tr": "Türkçe", "en": "English"}[d or _etkin]


def m(anahtar, _dil=None, **degerler):
    """Sabit cevap metni o anki dilde (_dil verilirse o dilde). Bilinmeyen anahtar = programcı hatası."""
    tr, en = MESAJLAR[anahtar]
    metin = en if (_dil or _etkin) == "en" else tr
    return metin.format(**degerler) if degerler else metin


MESAJLAR = {
    # ---- genel
    "dusunuyor": ("⏳ Dodi düşünüyor...", "⏳ Dodi is thinking..."),
    "hata_belge": ("\nBelgeleri okurken hata oluştu: {e}", "\nSomething went wrong while reading your documents: {e}"),
    # ---- brifing
    "brifing_bakiyor": ("⏳ Takvim, mail ve hava durumuna bakıyorum...", "⏳ Checking your calendar, mail and weather..."),
    # ---- hatırlatma
    "hat_ne_zaman": ("⏰ Ne zaman hatırlatayım? Zamanı da yaz, örneğin:\n• \"yarın 10'da dişçiyi hatırlat\"\n"
                     "• \"20 dakika sonra çayı hatırlat\"\n• \"cuma akşam 7'de faturayı hatırlat\"",
                     "⏰ When should I remind you? Add a time, for example:\n• \"remind me tomorrow at 10 to call the dentist\"\n"
                     "• \"remind me in 20 minutes to check the tea\"\n• \"remind me on friday at 7pm to pay the bill\""),
    "hat_gecmis": ("⏰ {zaman} geçmiş bir zaman. Başka bir zaman söyler misin?",
                   "⏰ {zaman} is already in the past. Could you give me another time?"),
    "hat_tamam": ("⏰ Tamam, {zaman} hatırlatacağım: {metin}", "⏰ Okay, I'll remind you {zaman}: {metin}"),
    "hat_yok": ("⏰ Bekleyen hatırlatman yok.", "⏰ You have no upcoming reminders."),
    "hat_liste": ("⏰ Hatırlatmaların:", "⏰ Your reminders:"),
    "hat_iptal_yok": ("⏰ İptal edilecek hatırlatma yok.", "⏰ There are no reminders to cancel."),
    "hat_hepsi_iptal": ("🗑 {n} hatırlatmanın hepsini iptal ettim.", "🗑 I cancelled all {n} reminders."),
    "hat_iptal": ("🗑 İptal ettim: {zaman} – {metin}", "🗑 Cancelled: {zaman} – {metin}"),
    "hat_hangisi": ("Hangisini iptal edeyim? Adındaki bir kelimeyle söyle (ya da \"hepsini iptal et\"):",
                    "Which one should I cancel? Tell me a word from it (or \"cancel all reminders\"):"),
    # ---- takvim onayı
    "takvim_eklemedim": ("Tamam, takvime bir şey eklemedim.", "Okay, I didn't add anything to your calendar."),
    "takvim_geri_aldim": ("↩️ Az önce eklediğim {n} etkinliği takviminden sildim.",
                          "↩️ I removed the {n} events I just added from your calendar."),
    "belge_okunuyor_tarih": ("⏳ {ad} okunuyor, tarihler çıkarılıyor (yerel model)...",
                             "⏳ Reading {ad} and extracting dates (local model)..."),
    # ---- mail eki
    "mail_aranıyor": ("⏳ Mail aranıyor...", "⏳ Searching your mail..."),
    "mail_yok": ("✉️ Bu tarife uyan mail bulamadım (Gmail araması: {sorgu}).",
                 "✉️ I couldn't find a matching email (Gmail search: {sorgu})."),
    "mail_indiriliyor": ("⏳ Mail ve ekleri indiriliyor, indeksleniyor (yerel)...",
                         "⏳ Downloading and indexing the email and its attachments (locally)..."),
    "mail_eklendi": ("✉️ Belgelerine ekledim: \"{konu}\" ({kimden})\n", "✉️ Added to your documents: \"{konu}\" ({kimden})\n"),
    "mail_ekler": ("📎 Ekler: {ekler}", "📎 Attachments: {ekler}"),
    "mail_eksiz": ("Ekinde okunabilir dosya yoktu, mail metnini ekledim.",
                   "It had no readable attachment, so I added the email text."),
    "mail_eklenemeyen": ("\n⚠ Eklenemeyen: {liste}", "\n⚠ Could not add: {liste}"),
    "mail_sor": ("\nArtık bu mail ve ekleri hakkında soru sorabilirsin.",
                 "\nYou can now ask questions about this email and its attachments."),
    # ---- hafıza
    "hafiza_kaydettim": ("🧠 Hafızama ekledim ({proje}): {metin}\n(Sadece bu bilgisayarda; ⚙ Ayarlar → Hafıza'dan "
                         "görebilir, taşıyabilir ya da silebilirsin.)",
                         "🧠 Added to my memory ({proje}): {metin}\n(Stored on this computer; see, move or delete "
                         "it in ⚙ Settings → Memory.)"),
    "hafiza_genel": ("Genel", "General"),
    "hafiza_bos": ("Hafızamda henüz bir şey yok. \"hatırla: ...\" diyerek ekleyebilirsin.",
                   "My memory is empty. Say \"remember: ...\" to add something."),
    "hafiza_proje_bos": ("\"{proje}\" projesi için hatırladığım bir şey yok.",
                         "I don't remember anything for the \"{proje}\" project."),
    "hafiza_baslik": ("🧠 Hatırladıklarım:", "🧠 What I remember:"),
    "hafiza_unuttum": ("🗑 Unuttum: {metin}", "🗑 Forgotten: {metin}"),
    "hafiza_silinecek_yok": ("Unutacağım bir şey bulamadım.", "I couldn't find anything to forget."),
    "hafiza_oneri": ("\n\n💡 Bunu hafızama ekleyeyim mi? “{metin}” ({proje})  (evet / hayır)",
                     "\n\n💡 Shall I remember this? “{metin}” ({proje})  (yes / no)"),
    "hafiza_vazgectim": ("Tamam, hafızama eklemedim.", "Okay, I won't remember it."),
    # ---- geçmiş sohbetler
    "sohbet_ara_baslik": ("💬 Geçmiş sohbetlerde buldum{aralik}:", "💬 Here's what I found in our past chats{aralik}:"),
    "sohbet_ara_yok": ("💬 Geçmiş sohbetlerde bununla ilgili bir şey bulamadım{aralik}.",
                       "💬 I couldn't find anything about this in our past chats{aralik}."),
    "sohbet_ara_kapali": ("💬 Sohbet kaydı kapalı, geçmiş sohbetlere bakamıyorum. (⚙ Ayarlar → Sohbet geçmişi)",
                          "💬 Chat history is off, so I can't look at past chats. (⚙ Settings → Chat history)"),
    "sohbet_ara_sen": ("sen", "you"),
    "sohbet_ara_ipucu": ("\nAşağıdan sohbeti açıp kaldığın yerden devam edebilirsin.",
                         "\nOpen a chat below to continue where you left off."),
    # ---- ders çalışma (quiz)
    "quiz_okunuyor": ("⏳ {ad} okunuyor, sorular hazırlanıyor...", "⏳ Reading {ad} and preparing questions..."),
    "quiz_hangi": ("📚 Hangi belgeden ya da konudan soru sorayım? Örneğin:\n• \"ML hafta 6'dan bana 5 soru sor\"\n"
                   "• \"istatistik notlarımdan beni test et\"",
                   "📚 Which document or topic should I quiz you on? For example:\n• \"quiz me on ML week 6\"\n"
                   "• \"ask me 5 questions from my statistics notes\""),
    "quiz_bulamadim": ("📚 Bu kaynaktan doğrulayabildiğim bir soru çıkaramadım. Başka bir belge ya da daha belirli bir konu dener misin?",
                       "📚 I couldn't make any questions I could check against this source. Try another document or a more specific topic?"),
    "quiz_basla": ("📚 {ad} üzerinden {n} soru hazırladım. Hepsi bu bilgisayarda kalıyor.",
                   "📚 I prepared {n} questions from {ad}. Everything stays on this computer."),
    "quiz_soru": ("Soru {i}/{n}: {soru}", "Question {i}/{n}: {soru}"),
    "quiz_ipucu": ("\n\n(Cevabını yaz; \"geç\" ile cevabı görürsün, \"bitir\" ile bitirirsin.)",
                   "\n\n(Type your answer; \"skip\" shows the answer, \"stop\" ends the quiz.)"),
    "quiz_dogru": ("Doğru!", "Correct!"),
    "quiz_kismen": ("Kısmen doğru.", "Partly right."),
    "quiz_yanlis": ("Olmadı.", "Not quite."),
    "quiz_gecildi": ("⏭ Geçtik.", "⏭ Skipped."),
    "quiz_dogru_cevap": ("Doğru cevap: {cevap}", "Answer: {cevap}"),
    "quiz_bitti": ("🏁 Bitti! {n} sorudan {d} doğru.", "🏁 Done! {d} of {n} correct."),
    "quiz_kismen_sayi": (" {k} kısmen doğru.", " {k} partly right."),
    "quiz_bitti_bos": ("🏁 Quiz'i bitirdim.", "🏁 Quiz ended."),
    "quiz_tekrar": ("Tekrar bakmak isteyebileceğin sorular: {liste}", "Questions worth another look: {liste}"),
    "quiz_hepsi": ("Hepsini bildin 🎉", "You got them all 🎉"),
    "quiz_yeniden": ("Tekrar çalışmak için aynı isteği yazman yeterli; uzun belgelerde her seferinde başka bir bölümden sorarım.",
                     "Ask again to keep practising; for long documents I pick a different part each time."),
    # ---- belgelere genel bakış
    "gb_okunuyor": ("⏳ Belgelerini tanıyorum: {i}/{n} {ad}", "⏳ Getting to know your documents: {i}/{n} {ad}"),
    "gb_bos": ("📚 Henüz indekslenmiş bir belgen yok. 📄 Belgeler sekmesinden klasör ekleyebilirsin.",
               "📚 You have no indexed documents yet. Add a folder in the 📄 Documents tab."),
    "gb_sadece_not": ("📚 Belge klasörün yok ama {n} notun var. \"notlarımı göster\" diyebilirsin.",
                      "📚 No document folders yet, but you have {n} notes. Try \"show my notes\"."),
    "gb_baslik": ("📚 {n} belgen var.", "📚 You have {n} documents."),
    "gb_not_sayisi": (" Ayrıca {n} notun var.", " You also have {n} notes."),
    "gb_dikkat": ("⚠️ Dikkat isteyenler", "⚠️ Needs your attention"),
    "gb_kalan": ("⏳ {n} belgeyi henüz okumadım; arka planda hazırlıyorum, birazdan tekrar sorarsan onlar da gelir.",
                 "⏳ I haven't read {n} documents yet; I'm preparing them in the background, ask again in a bit."),
    "gb_ipucu": ("💬 Bir belgenin tamamı için \"<ad> özetle\", öneri için \"bunlar için ne önerirsin?\" ya da "
                 "\"kira sözleşmeme göre ne yapmalıyım?\" diyebilirsin. Hepsi bu bilgisayarda kaldı.",
                 "💬 Say \"summarize <name>\" for a full summary, or \"what do you suggest for these?\" / "
                 "\"what should I do about my lease?\" for advice. Everything stayed on this computer."),
    "gb_tur_ders": ("🎓 Ders ve okul", "🎓 School and courses"),
    "gb_tur_sozlesme": ("📝 Sözleşmeler", "📝 Contracts"),
    "gb_tur_resmi": ("🏛 Resmi belgeler", "🏛 Official documents"),
    "gb_tur_finans": ("💰 Para ve faturalar", "💰 Money and bills"),
    "gb_tur_saglik": ("🩺 Sağlık", "🩺 Health"),
    "gb_tur_is": ("💼 İş ve staj", "💼 Work and internships"),
    "gb_tur_ev": ("🏠 Ev", "🏠 Home"),
    "gb_tur_teknik": ("💻 Teknik", "💻 Technical"),
    "gb_tur_kisisel": ("🙂 Kişisel", "🙂 Personal"),
    "gb_tur_diger": ("📄 Diğer", "📄 Other"),
    # ---- öneri
    "oneri_dusunuyor": ("⏳ Belgene bakıp öneri hazırlıyorum...", "⏳ Looking at your document and preparing suggestions..."),
    "oneri_belgede": ("Belgende", "In your document"),
    "oneri_onerilerim": ("Önerilerim", "My suggestions"),
    "oneri_not": ("(Kaynak numaralı bilgiler belgende yazıyor; öneriler genel bilgiye dayanır. Yerel modelle hazırlandı.)",
                  "(Numbered facts come from your document; the suggestions are general advice. Prepared with the local model.)"),
    # ---- notlar
    "not_aldim": ("📝 Not aldım: {metin}\n(Sadece bu bilgisayarda saklanıyor; sonra \"notlarımda ... var mı?\" diye sorabilirsin.)",
                  "📝 Noted: {metin}\n(Stored only on this computer; later you can ask \"is there ... in my notes?\")"),
    "not_hic": ("Henüz hiç notun yok. \"not al: ...\" diyerek ekleyebilirsin.",
                "You don't have any notes yet. Say \"take a note: ...\" to add one."),
    "notlarin": ("📝 Notların:", "📝 Your notes:"),
    "not_toplam": ("\n(… toplam {n} not, son 20'si gösterildi)", "\n(… {n} notes in total, showing the last 20)"),
    "not_silinecek_yok": ("Silinecek not yok.", "There is no note to delete."),
    "not_sildim": ("🗑 Son notu sildim: {metin}", "🗑 Deleted your last note: {metin}"),
    # ---- web
    "web_yok": ("🌐 Eklenmiş web sayfası yok. Bir link yapıştırarak ekleyebilirsin.",
                "🌐 You haven't added any web pages. Paste a link to add one."),
    "web_bakti": ("🌐 {n} sayfaya baktım. ", "🌐 I checked {n} pages. "),
    "web_degisen": ("Değişenler: {liste}", "Changed: {liste}"),
    "web_degismedi": ("Hiçbiri değişmemiş.", "None of them changed."),
    "web_hatali": ("\n⚠ Güncellenemeyen (eski kopya duruyor): {liste}", "\n⚠ Could not update (old copy kept): {liste}"),
    "web_eklendi": ("🌐 Sayfayı ekledim: {baslik} ({parca} parça)\nArtık bu sayfa hakkında soru sorabilirsin. "
                    "Güncellemek için linki tekrar gönder.",
                    "🌐 Added the page: {baslik} ({parca} chunks)\nYou can now ask questions about it. "
                    "Send the link again to refresh it."),
    # ---- belgeler
    "ozetleniyor": ("⏳ Belge özetleniyor (yerel model)...", "⏳ Summarizing the document (local model)..."),
    "belgelere_bakiyor": ("⏳ Belgelerine bakıyorum (yerel model)...", "⏳ Looking through your documents (local model)..."),
    "belgede_yok_groq": ("📭 Belgelerinde bununla ilgili bir şey yok.\n\n", "📭 There's nothing about this in your documents.\n\n"),
    "belgede_bulamadim": ("Belgelerinde bununla ilgili bir bilgi bulamadım. (Belgeler sekmesinden klasör ekleyip indeksleyebilirsin.)",
                          "I couldn't find anything about this in your documents. (You can add folders in the Belgeler tab.)"),
    "kaynaklar": ("📚 Kaynaklar:", "📚 Sources:"),
    "kaynak": ("📚 Kaynak:", "📚 Source:"),
    # ---- karşılaştırma
    "kars_yok": ("📑 Karşılaştırılacak iki dosyayı bulamadım. Adlarını yazabilir misin? "
                 "ör. \"kira_2025 ile kira_2026'yı karşılaştır\"",
                 "📑 I couldn't find the two files to compare. Could you name them? "
                 "e.g. \"compare rent_2025 with rent_2026\""),
    "kars_hangi": ("📑 Hangi iki dosyayı karşılaştırayım? Numaralarını yaz, ör. \"1 ile 2\":",
                   "📑 Which two files should I compare? Reply with their numbers, e.g. \"1 and 2\":"),
    "kars_okunuyor": ("⏳ {a} ve {b} okunuyor (yerel)...", "⏳ Reading {a} and {b} (locally)..."),
    "kars_baslik": ("📑 Karşılaştırma", "📑 Comparison"),
    "kars_metin_yok": ("\n❌ Dosyalardan birinden metin çıkarılamadı.", "\n❌ I couldn't extract text from one of the files."),
    "kars_ayni": ("\n✅ Metinleri aynı (yalnızca boşluk ya da büyük/küçük harf farkı olabilir).",
                  "\n✅ The texts are the same (only spacing or capitalization may differ)."),
    "kars_farkli_belge": ("Benzerlik yalnızca %{oran}: bunlar aynı belgenin iki sürümü gibi görünmüyor. "
                          "Cümle cümle liste yerine genel karşılaştırma:\n\n",
                          "Only {oran}% similar: these don't look like two versions of the same document. "
                          "Here is a general comparison instead of a line-by-line list:\n\n"),
    "kars_ozet_satiri": ("Benzerlik %{oran} · {d} değişen, {e} eklenen, {c} çıkarılan bölüm\n\n",
                         "{oran}% similar · {d} changed, {e} added, {c} removed\n\n"),
    "kars_ozetleniyor": ("⏳ Farklar özetleniyor (yerel model)...", "⏳ Summarizing the differences (local model)..."),
    "ozet_basligi": ("🧠 Özet:\n", "🧠 Summary:\n"),
    "kars_model_kapali": ("(Yerel model kapalı olduğu için özet yazamadım; farklar aşağıda.)\n",
                          "(The local model is off, so no summary; the differences are below.)\n"),
    "kars_ayrinti": ("\n🔎 Ayrıntılar:\n", "\n🔎 Details:\n"),
    "kars_daha": ("\n(… ve {n} fark daha)", "\n(… and {n} more differences)"),
    "okuyamiyorum": ("{ad}: bu dosya türünü okuyamıyorum ({uzanti})", "{ad}: I can't read this file type ({uzanti})"),
    # ---- dosya bulucu
    "dosya_yok": ("📂 Bu tarife uyan bir dosya bulamadım. Belgeler sekmesindeki klasörlere ve ev klasöründeki dosya "
                  "adlarına baktım. İçeriğinden aramak için: \"içinde ... geçen dosyayı bul\".",
                  "📂 I couldn't find a matching file. I checked the folders in the Belgeler tab and file names in "
                  "your home folder. To search by content: \"find the file that mentions ...\"."),
    "actim": ("↗ Açtım: {ad}", "↗ Opened: {ad}"),
    "acamadim": ("❌ Açamadım ({e}). Dosya: {yol}", "❌ Couldn't open it ({e}). File: {yol}"),
    "buldum": ("📂 Buldum:", "📂 Found it:"),
    "bulduklarim": ("📂 Bulduklarım:", "📂 Here's what I found:"),
    "icerige_gore": (" · içeriğe göre", " · by content"),
    "hangisini_acayim": ("\nHangisini açayım? Aşağıdaki düğmelerden seçebilirsin.",
                         "\nWhich one should I open? Pick one with the buttons below."),
    # ---- son dosyalar
    "son_yok": ("🕘 {ne_zaman} değiştirilen ya da açılan bir belge bulamadım. Ev klasörüne ve Belgeler sekmesindeki "
                "klasörlere baktım. Başka bir zaman aralığı deneyebilirsin: \"geçen hafta\", \"son 3 gün\" ya da \"bu ay\".",
                "🕘 I couldn't find any document changed or opened {ne_zaman}. I checked your home folder and the "
                "Belgeler folders. Try another range: \"last week\", \"in the last 3 days\" or \"this month\"."),
    "son_baslik": ("🕘 {ne_zaman} üzerinde çalıştığın dosyalar (en yeniden eskiye):",
                   "🕘 Files you worked on {ne_zaman} (newest first):"),
    "son_ad_tutmadi": ("Adında \"{kelimeler}\" geçen bir dosya yok; o aralıktaki tüm belgeler:",
                       "No file has \"{kelimeler}\" in its name; here are all documents from that range:"),
    "son_varsayilan": ("Son {n} günde", "in the last {n} days"),
    "degistirildi": ("değiştirildi", "modified"),
    "acildi": ("açıldı", "opened"),
    "bugun": ("bugün", "today"),
    "dun": ("dün", "yesterday"),
    # ---- belgeden takvime
    "bt_gecmis_atladim": ("{n} geçmiş tarihli etkinliği atladım.", "I skipped {n} events dated in the past."),
    "bt_dogrulanamayan": ("Belgede tarihini doğrulayamadığım için eklemediklerim: {liste}.",
                          "Not added because I couldn't verify their dates in the document: {liste}."),
    "bt_yok": ("📅 {ad} içinde ileri tarihli bir etkinlik bulamadım. ", "📅 I couldn't find any upcoming events in {ad}. "),
    "bt_buldum": ("📅 {ad} içinde {n} etkinlik buldum:\n", "📅 I found {n} events in {ad}:\n"),
    "bt_sor": ("\nTakvimine ekleyeyim mi? \"hepsini ekle\", \"1 ve 3'ü ekle\", \"2 hariç hepsi\" ya da \"vazgeç\" yaz.",
               "\nShall I add them to your calendar? Say \"add all\", \"add 1 and 3\", \"all except 2\" or \"cancel\"."),
    "bt_eklendi": ("✅ Takvimine {n} etkinlik ekledim: {liste}.", "✅ Added {n} events to your calendar: {liste}."),
    "bt_zaten_var": ("⏭ Zaten takviminde olduğu için eklemediklerim: {liste}.",
                     "⏭ Already in your calendar, so not added: {liste}."),
    "bt_eklenemeyen": ("❌ Eklenemeyenler: {liste}", "❌ Could not add: {liste}"),
    "bt_geri_al_ipucu": ("Yanlışsa \"bunları geri al\" yazman yeterli.", "If that's wrong, just say \"undo those\"."),
    "bt_hic": ("Hiçbir etkinlik eklenmedi.", "No events were added."),
    "tum_gun": ("tüm gün", "all day"),
    # ---- uzun görevler (alt ajanlar)
    "gorev_basladi": ("🧩 Görevi aldım, arka planda alt ajanlara bölüyorum. Sen devam edebilirsin; ilerlemesi 🧩 Görevler "
                      "sekmesinde, raporu bitince buraya yazarım.",
                      "🧩 Got it. I'm splitting this into sub-agents in the background. Carry on; progress is in the "
                      "🧩 Tasks tab and I'll post the report here when it's done."),
    "gorev_belge_yok": ("🧩 Alt ajanlar senin belgelerinle çalışır ama henüz indekslenmiş belge yok. Önce 📚 Belgeler "
                        "sekmesinden bir klasör ekle.",
                        "🧩 Sub-agents work on your documents, but none are indexed yet. Add a folder in the 📚 Docs tab first."),
    "gorev_yok": ("🧩 Henüz görev yok. Örneğin: \"arka planda bütün belgelerimdeki son tarihleri çıkar\".",
                  "🧩 No tasks yet. For example: \"find every deadline in my documents in the background\"."),
    "gorev_durum_sirada": ("🕓 {istek} · sırada", "🕓 {istek} · queued"),
    "gorev_durum_calisiyor": ("⏳ {istek} · {biten}/{toplam} alt ajan bitti", "⏳ {istek} · {biten}/{toplam} sub-agents done"),
    "gorev_durum_bitti": ("✅ {istek} · bitti", "✅ {istek} · done"),
    "gorev_durum_hata": ("❌ {istek} · hata verdi", "❌ {istek} · failed"),
    "gorev_durum_iptal": ("⏹ {istek} · iptal edildi", "⏹ {istek} · cancelled"),
    "gorev_durum_yarim": ("⏸ {istek} · yarım kaldı ({biten}/{toplam}); Görevler sekmesinden sürdürebilirsin",
                          "⏸ {istek} · interrupted ({biten}/{toplam}); you can resume it in the Tasks tab"),
    "gorev_bitti": ("🧩 Görev bitti: {istek}\n{n} alt ajan, {sure} sn", "🧩 Task done: {istek}\n{n} sub-agents, {sure} s"),
    "gorev_sadakat": ("Sadakat: %{puan} (raporun belgelerle desteklenen kısmı) · elenen dayanaksız bulgu: {elenen}",
                      "Faithfulness: {puan}% (share of the report backed by your documents) · unsupported findings dropped: {elenen}"),
    "gorev_hata": ("❌ Görev tamamlanamadı: {istek}\n{e}", "❌ The task failed: {istek}\n{e}"),
    "gorev_iptal_edildi": ("⏹ Görev iptal edildi: {istek}", "⏹ Task cancelled: {istek}"),
    "gorev_dogrulanamayan": ("⚠ Belgelerle doğrulayamadığım cümleler:", "⚠ Sentences I couldn't verify in your documents:"),
    "gorev_bos_adim": ("🔍 Bir şey bulunamayanlar: {liste}", "🔍 Nothing found for: {liste}"),
    "gorev_hatali_adim": ("❌ Okunamayanlar: {liste}", "❌ Couldn't be read: {liste}"),
    "gorev_kapsam_disi": ("ℹ️ Sınır nedeniyle {n} belgeye bakılmadı.", "ℹ️ {n} documents were not read because of the limit."),
    "gorev_kesilen": ("ℹ️ Yer kalmadığı için {n} bulgu rapora alınmadı (Görevler sekmesinde duruyor).",
                      "ℹ️ {n} findings didn't fit in the report (they are in the Tasks tab)."),
    "gorev_uzun_belge": ("yalnızca ilk {n}/{toplam} bölüm okundu", "only the first {n} of {toplam} sections were read"),
    # ---- brifing
    "gunaydin": ("Günaydın", "Good morning"),
    "iyi_gunler": ("İyi günler", "Good afternoon"),
    "iyi_aksamlar": ("İyi akşamlar", "Good evening"),
    "br_takvim": ("🗓 Bugün takviminde:", "🗓 On your calendar today:"),
    "br_takvim_yok": ("🗓 Bugün takviminde etkinlik yok.", "🗓 Nothing on your calendar today."),
    "br_hatirlatma": ("⏰ Bugünkü hatırlatmalar:", "⏰ Today's reminders:"),
    "br_mail_onemli": ("✉️ {n} okunmamış mail; önemli olanlar:", "✉️ {n} unread emails; the important ones:"),
    "br_mail": ("✉️ {n} okunmamış mail.", "✉️ {n} unread emails."),
    "br_mail_yok": ("✉️ Okunmamış mail yok.", "✉️ No unread email."),
    "br_alinamayan": ("⚠ Alınamayan: {liste}", "⚠ Couldn't load: {liste}"),
    "br_takvim_ad": ("takvim", "calendar"),
    "br_mail_ad": ("mail", "mail"),
    "br_hava_ad": ("hava durumu", "weather"),
    "hissedilen": ("hissedilen", "feels like"),
    "yarin": ("yarın", "tomorrow"),
}

AY_ADLARI = {"tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
                    "Kasım", "Aralık"],
             "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                    "October", "November", "December"]}
GUN_ADLARI = {"tr": ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"],
              "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}


def gun_adi(i, d=None):
    return GUN_ADLARI[d or _etkin][i]


def ay_adi(i, d=None):
    """i: 1-12"""
    return AY_ADLARI[d or _etkin][i - 1]
