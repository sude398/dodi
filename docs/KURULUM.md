# Kurulum

[English](INSTALL.md) · **Türkçe**

## 1. Kurulum programı

```bash
git clone https://github.com/sude398/dodi.git && cd dodi
./kur.sh            # Linux / macOS
kur.bat             # Windows (çift tıkla)
```

Kurulum programı (`kurulum/kur.py`) şunları yapar. Hazır olan adımı atlar, yani istediğin kadar tekrar çalıştırabilirsin:

| Adım | Ne yapar |
|---|---|
| 1. Python | 3.10 ya da üstü mü, Tkinter var mı diye bakar. Linux'ta sistem Python'unu (`/usr/bin/python3`) seçer: onun Tk'sı Türkçe harfleri düzgün çizer. |
| 2. Paketler | `.venv` sanal ortamını kurar, `requirements.txt` içindekileri yükler, `.env` dosyasını oluşturur. |
| 3. Ollama | Çalışıyor mu diye bakar, kuruluysa başlatır. Windows'ta kurulu değilse winget ile kurmayı önerir; Linux ve macOS'ta kurulum komutunu yazar. |
| 4. Modeller | Eksik modelleri indirir: `qwen3-vl:8b-instruct` ve `bge-m3`, toplam ~7 GB. Ardından belge araması için isteğe bağlı reranker (131 MB). İkisini de önce sorar. |
| 5. Kısayol | Linux'ta uygulama menüsüne "Dodi" ekler; Windows'ta Başlat menüsüne ve masaüstüne kısayol koyar. İstersen bilgisayar açılınca otomatik başlatır. |
| Rapor | Neyin hazır (✓), neyin isteğe bağlı olarak eksik (!), neyin şart olduğu (✗) listelenir. |

Seçenekler: `--evet` (sormadan önerilenleri yapar; otomatik başlatmayı yine sorar), `--kontrol` (hiçbir şey
kurmaz, sadece rapor verir), `--kaldir` (kısayolları siler; belgelerin, notların ve ayarların yerinde kalır),
`--kisayolsuz`, `--dil tr|en` (varsayılan: sistem dili).

Linux'ta önce bir kez şunu çalıştır: `sudo apt install python3-tk python3-venv`

## 2. İlk açılış

Dodi ilk açılışta kısa bir kurulum penceresi açar. Bu pencereye sonra başlıktaki ⚙ düğmesiyle dönebilirsin:

- **Konuşma dili:** Otomatik / Türkçe / English (bkz. [İki dil](#iki-dil)).
- **Groq anahtarı:** mail, takvim ve genel sorular için. Ücretsiz: <https://console.groq.com/keys>.
  Belgelerinin içeriği Groq'a hiç gitmez; oraya yalnızca yazdığın cümle gider.
- **Hava durumu:** OpenWeatherMap anahtarı ve şehir (isteğe bağlı).
- **Google hesabı:** aşağıda.
- **Yerel model:** Ollama ve modellerin durumu. Eksik model varsa buradan da indirilebilir.
- **"Hey Dodi"** ve **sistem kontrolü:** kurulum programındaki raporun aynısı.

Anahtarlar `.env` dosyasına yazılır (Linux'ta yalnızca senin okuyabileceğin izinle). Diğer ayarlar
`dodi_data/ayarlar.json` dosyasına yazılır. İkisi de git'e girmez.

## 3. Google Takvim ve Gmail

Google, masaüstü uygulamalarının her kullanıcıdan kendi OAuth istemcisini oluşturmasını ister. Bir kez yapılır,
~5 dakika sürer:

1. <https://console.cloud.google.com> → yeni proje oluştur (adı önemli değil).
2. **APIs & Services → Library** → **Google Calendar API** ve **Gmail API**'yi etkinleştir.
3. **APIs & Services → OAuth consent screen** → *External* → uygulama adı "Dodi", e-postan. **Test users**
   bölümüne kendi Gmail adresini ekle.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** → *Desktop app*.
5. **Download JSON** ile dosyayı indir.
6. Dodi'de ⚙ → **credentials.json seç…** → indirdiğin dosyayı seç → **Google'a bağlan**. Tarayıcıda izin ver.

Bağlanınca proje klasöründe `token.json` (takvim) ve `mail_token.json` (Gmail) oluşur. Bağlantıyı kesmek için
bu ikisini sil.

## İki dil

Dodi Türkçe ve İngilizce konuşur. Sekme ve düğmelerin dili ayrıca seçilir: ⚙ Ayarlar → Arayüz dili.

- **Otomatik** (varsayılan): her mesaj Türkçe mi İngilizce mi diye bakılır ve cevap o dilde verilir. "ok",
  "1, 3" ya da bir dosya adı gibi kararsız mesajlar konuşmanın dilini korur.
- **Komutlar iki dilde:** "remind me tomorrow at 10 to call mom", "where is my budget spreadsheet?",
  "what was I working on yesterday?", "compare the old contract with the new one", "add this exam schedule to
  my calendar", "take a note: ...", "daily brief".
- **Belgeler:** İngilizce soruya, Türkçe belgeden İngilizce cevap verilir (bge-m3 çok dilli arama yapar).
- **Ses:** Whisper konuşmanın dilini kendisi algılar. Sesli cevap için iki Piper sesi var: Türkçe
  `tr_TR-dfki-medium`, İngilizce `en_US-lessac-medium`. Her biri ~60 MB'dır ve ilk kullanımda indirilir.
  `.env` dosyasında `DODI_SES` ve `DODI_SES_EN` ile değiştirilebilir.
- **Sabit dil:** Türkçe ya da English seçilirse Dodi her zaman o dilde cevap verir ve sesi o dilde dinler.
  Konuşma dili karışan sesli kullanımda işe yarar.

## Elle kurulum

Kurulum programı yerine:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
ollama pull qwen3-vl:8b-instruct && ollama pull bge-m3
./dodi.sh                     # Windows: Dodi_Baslat.bat
```
