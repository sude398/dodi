# Dodi

Türkçe masaüstü asistanı: sohbet (Groq / LLaMA 3.3 70B, LangGraph ReAct), Google Takvim, Gmail, hava durumu.
Windows ve Linux'ta (Ubuntu) aynı kodla çalışır.

## Kurulum

Gizli dosyalar GitHub'da **yok**, her bilgisayara elle kopyalanır:
`.env` (bkz. `.env.example`), `credentials.json`. `token.json` ve `mail_token.json` ilk girişte otomatik oluşur.

**Ubuntu / Linux**
```bash
sudo apt install python3-tk python3-venv   # bir kez; sistem Tk'si düzgün font/Türkçe karakter için
git clone <repo-url> ~/Documents/Dodi
cd ~/Documents/Dodi
./dodi.sh          # ilk çalıştırmada .venv kurar
```

**Windows**
```bat
git clone <repo-url>
cd Dodi
kurulum_windows.bat   (bir kez)
Dodi_Baslat.bat
```

## İş akışı
Ubuntu'da geliştir → `git commit` + `git push` → Windows'ta `git pull`.

## Platform farkları
- Windows: yuvarlak, şeffaf köşeli ikon (`-transparentcolor`), font Segoe UI.
- Linux: conda Python'u değil sistem Python'u kullanılır (conda'nın Tk'si Xft'siz, Türkçe harfler bozuk çıkıyor).
- Linux: X11'de renk anahtarlı şeffaflık yok; ikon beyaz zemin üzerinde. Font Ubuntu.
  Çerçevesiz pencerede klavye odağı için `_linux_focus_fix` kullanılıyor.
