# Installation

**English** · [Türkçe](KURULUM.md)

## 1. The installer

```bash
git clone https://github.com/sude398/dodi.git && cd dodi
./kur.sh            # Linux / macOS
kur.bat             # Windows (double-click)
```

The installer (`kurulum/kur.py`) skips whatever is already done, so you can run it as often as you like:

| Step | What it does |
|---|---|
| 1. Python | Checks for 3.10 or later and Tkinter. On Linux it picks the system Python (`/usr/bin/python3`), whose Tk draws fonts correctly. |
| 2. Packages | Creates the `.venv` environment, installs `requirements.txt` and creates `.env`. |
| 3. Ollama | Checks that it's running and starts it if installed. On Windows it offers to install it with winget; on Linux and macOS it prints how to install it. |
| 4. Models | Downloads missing models: `qwen3-vl:8b-instruct` and `bge-m3`, ~7 GB in total. Then the optional reranker for document search (131 MB). It asks before each. |
| 5. Shortcut | Adds Dodi to the application menu (Linux) or the Start menu and desktop (Windows). It can also start Dodi when you log in. |
| Report | Lists what's ready (✓), what's missing but optional (!) and what's required (✗). |

Options: `--yes` (does everything recommended without asking, except starting at login), `--check` (installs nothing,
only reports), `--uninstall` (removes the shortcuts; your documents, notes and settings stay), `--no-shortcut`,
`--lang en|tr` (default: your system language).

On Linux, run this once first: `sudo apt install python3-tk python3-venv`

## 2. First launch

Dodi opens a short setup window on first launch. You can return to it later with the ⚙ button.

- **Interface language (Arayüz dili):** the interface starts in Turkish. Pick **English** here and Dodi restarts in English.
- **Conversation language:** Automatic / Türkçe / English (see [Two languages](#two-languages)).
- **Groq key:** for mail, calendar and general questions. Free: <https://console.groq.com/keys>. The content of your
  documents never goes to Groq.
- **Weather:** an OpenWeatherMap key and your city (optional).
- **Google account:** see below.
- **Local model:** the state of Ollama and the models. Missing models can be downloaded here too.
- **"Hey Dodi"** and the **system check:** the same report as the installer's.

Keys are written to `.env` (readable only by you on Linux). Other settings go to `dodi_data/ayarlar.json`. Neither is
committed to git.

## 3. Google Calendar and Gmail

You need to create your own Google OAuth client. You do this once, and it takes about 5 minutes:

1. <https://console.cloud.google.com> → create a new project (any name).
2. **APIs & Services → Library** → enable the **Google Calendar API** and the **Gmail API**.
3. **APIs & Services → OAuth consent screen** → *External* → app name "Dodi" and your email. Add your own Gmail address
   under **Test users**.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** → *Desktop app*.
5. Download the file with **Download JSON**.
6. In Dodi: ⚙ → choose the downloaded `credentials.json` → connect to Google, then allow access in the browser.

Connecting creates `token.json` (calendar) and `mail_token.json` (Gmail) in the project folder. Delete both to disconnect.

## Two languages

- **Automatic** (default): Dodi detects the language of each message and replies in it. Messages that could be either
  ("ok", "1, 3", a file name) keep the language of the conversation.
- **Commands work in both:** "remind me tomorrow at 10 to call mom", "where is my budget spreadsheet?", "compare the old
  contract with the new one", "add this exam schedule to my calendar", "take a note: ...", "daily brief".
- **Documents:** an English question about a Turkish document gets an English answer (bge-m3 searches across languages).
- **Voice:** Whisper detects the language. There are two Piper voices, Turkish `tr_TR-dfki-medium` and English
  `en_US-lessac-medium`, ~60 MB each, downloaded on first use. Change them with `DODI_SES` and `DODI_SES_EN` in `.env`.
- **Fixed language:** if you choose Türkçe or English, Dodi always replies and listens in that language.

## Manual installation

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
ollama pull qwen3-vl:8b-instruct && ollama pull bge-m3
./dodi.sh                     # Windows: Dodi_Baslat.bat
```
