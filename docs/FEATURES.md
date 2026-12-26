# Dodi: features in detail

**English** · [Türkçe](OZELLIKLER.md)

For a short introduction and installation, see the [README](../README.md).

## Documents (local RAG)
Dodi reads the documents you choose and answers your questions **based only on them**, with sources. Everything runs on
your computer; document content never goes to Groq or any other service.

- Needs [Ollama](https://ollama.com) and two models: `ollama pull bge-m3` and `ollama pull qwen3-vl:8b-instruct`
- 📚 Docs tab → **Add folder** → **Index** (only new or changed files are processed again)
- **Add files:** chosen files are read right away, even while a folder is being indexed
- Subfolders with no real documents but 300+ images or 1000+ `.txt` files count as datasets and are skipped (the tab
  shows them with ⏭). To index one anyway, add that folder directly. Dodi's own README, docs and tests are skipped too.
- Supported: PDF, Word (.docx), PowerPoint (.pptx), Excel (.xlsx), .txt, .md and images (OCR)
- Follow-ups work: "How much is the deposit?" → "and when does the lease start?" (last 15 minutes, on the local model)
- **Web pages:** paste a link into the chat or use the 🌐 Web page button. The text is saved in `dodi_data/web/` and
  searched like a document.
- The index and folder list live in `dodi_data/`, separately on each computer.
- **Reranker:** a small model reads the 20 passages the search found together with your question and passes the best 6 on. It
  runs on the CPU (131 MB, about 0.25 s per document question). Download it or switch it off in ⚙ Settings → Reranker
  (`DODI_SIRALAYICI=0` in `.env` also turns it off). Without it, the order of the search itself is used.
- Change the models in `.env`: `DODI_LLM=...`, `DODI_EMBED=...`. The default `qwen3-vl:8b-instruct` handles answers, OCR
  and screenshots, because a second text model doesn't fit next to it on an 8 GB card.

## Notes, chat history and memory
- **Notes:** "take a note: gym locker code 4821", then "what was my locker code?". The Notes tab has a retro notepad with
  menus, font sizes and pinning. Each note is its own `.md` file in `dodi_data/notlar/`.
- **Chat history:** chats are kept in `dodi_data/sohbetler/` (can be turned off in Settings). ☰ History opens a side panel
  with search. Questions like "did we discuss the lease?" are searched locally in old chats.
- **Memory:** things Dodi remembers about you and uses on its own when answering.
  - Save: "remember: I prefer short answers". If you mention something lasting in a chat, the local model asks whether to
    remember it, and saves nothing until you say yes.
  - Entries are sorted into projects, which you manage in ⚙ Settings → Memory.
  - A question to Groq carries at most the 4 most related entries.

## Routing
Mail and calendar questions go to the Groq agent, document questions to the local model. Intents are recognized by
meaning, so different wordings such as "ping me at 8" work too. This runs locally. Without Ollama the older rules take
over; `DODI_ANLAM=0` in `.env` turns the meaning layer off. To list the routes: `python -m dodi.niyetler`.

## Zoom
- **Pinch on the touchpad** (Linux): the window stays the same size and its content is magnified, up to 5×. Scroll with
  two fingers to move around. Pinch back, click or press a key to return.
- **Ctrl + scroll** or **Ctrl +/−**: enlarges the text and the window together; Ctrl 0 resets (80–200%, remembered).

## Reminders, mail and voice
- **Reminders:** "remind me friday at 7pm to pay rent", "in 20 minutes". A window pops up when it's time, with a 10-minute
  snooze, plus a desktop notification on Linux.
- **Mail to documents:** 📎 on a mail with attachments saves the mail and its attachments to `dodi_data/mail/`, so you can
  ask "what was the invoice total?".
- **Clickable sources:** the ↗ buttons under an answer open the PDF at the right page or the web page in the browser.
- **Voice (local):** press 🎤, speak, press again. With 🔊 on, answers are read aloud in the language of the answer. Models
  are downloaded on first use (Whisper small ≈ 480 MB, each voice ≈ 60 MB). For better accuracy: `DODI_WHISPER=medium`.
- **Daily brief:** calendar, important unread mail, weather and today's reminders on the first launch of the day, or
  "daily brief" any time. In `.env`: `DODI_BRIFING=0` turns it off, `DODI_SEHIR` sets the city.
- **Ask about the screen:** 📷 or Ctrl+Shift+S → select an area. Your question and the image go to the local vision model.
- **Clipboard:** Ctrl+Shift+V turns the copied text into a note.

## "Hey Dodi"
Turn it on with the **👂** button. Say "Hey Dodi, what's the weather tomorrow?", or "Hey Dodi" → *beep* → your request.
- **Speech is transcribed locally**, and listening audio is neither sent nor saved.
- **Light on the CPU:** nothing runs during silence; only the first ~2.5 s of speech goes to Whisper.
- **Similar sounds** such as "Hey Dolly" don't wake it in the tests. Dodi doesn't listen while reading its own answer.

## Finding files
"where is my lease?", "which folder is my budget spreadsheet in?"
- Searches names and content in your document folders, and names in your home folder (without hidden or system folders).
- Tolerates Turkish letters, suffixes and small typos. Words like "spreadsheet" or "pdf" favor that file type.
- **↗** opens the file, **📂** shows it in its folder. Nothing goes to Groq.

**Recent files:** "what file was I working on yesterday?", "what did I edit last week?". Uses modification times, and on
Linux also GNOME's list of recently opened files. Without a time, it covers the last 30 days.

## Comparing documents
"compare the old contract with the new one"
- Finds both files by name, and shows a numbered list if it isn't sure. The older version comes first.
- `difflib` finds the differences sentence by sentence; the local model only summarizes that list. Without Ollama you
  still get the list.

## Document to calendar
"add this exam schedule to my calendar"
1. The **local model** reads the document and extracts dated events (title, date, time, place).
2. Every date is checked against the document. Dates that don't appear in it are dropped, and Dodi says so. Past dates are skipped.
3. You get a numbered list: "add all", "all except 2" or "cancel".
4. An event with the same name on the same day isn't added twice. "undo" removes everything just added.

## Overview of your documents
"what documents do I have?" or **📋 Overview** in the Docs tab.
1. The local model makes a card per document: a 1–2 sentence summary, its type, and anything needing attention
   (a deadline, payment or appointment).
2. A sentence containing a number that isn't in the document is dropped.
3. Cards are kept until the file changes. At most 25 documents are read at once; the rest are prepared in the background.

## Suggestions based on a document
"according to my lease, what should I do if I can't get the deposit back?"
The answer has two separate parts: what the document says (cited, no comment) and suggestions from the model's general
knowledge (not cited). For legal, medical or financial matters it recommends asking an expert.

## Long tasks with sub-agents
- "find every deadline in my documents in the background", "task: review both leases", or the box in the **🧩 Tasks** tab.
- A planner splits the job into up to 6 parts, or one part per document when all documents are needed (at most 20; the
  report says how many were left out). Each sub-agent sees only its own task and its own source text.
- Every finding is checked against its source. Unsupported findings are dropped before the report and stay in the task's
  record. The finished report is checked too: it shows a faithfulness score and lists sentences that couldn't be verified.
- The Tasks tab shows each sub-agent live. You can cancel a task and resume it later; if Dodi closes, finished steps are kept.
- Everything runs on the local model and sub-agents have no tools, so they can't touch mail, calendar or files. They run one
  after another because the graphics card holds one model: a task takes longer than a single answer, but finds more.
- **📊 Evaluation board** opens a local page with all recorded measurements and your tasks (`python -m dodi.olcum_panosu`).
  It is written to `dodi_data/`, which never goes to git.

## Studying
"quiz me on ML week 6"
1. The **local model** writes the questions. Each carries a quote from the source; questions whose quote can't be found there are dropped.
2. Questions come one at a time and answers are graded ✅ right / 🟡 partly / ❌ wrong, with the right answer. "skip" moves on, "stop" ends the quiz.
3. At the end you get your score and the questions to review. Nothing goes to Groq.

## Secret files and keys
Files that look like keys or passwords are never indexed, even inside your document folders (`dodi/gizli.py`):
- Skipped by name: `.env`, `credentials.json`, `*api_key*.txt`, `passwords.xlsx`, `*.pem`, `id_rsa`, `*.kdbx` and similar.
- API keys inside other documents (Groq, OpenAI, GitHub, AWS, Google, `password: ...`) are masked.

This works by patterns, so an unusual file name or key format can still slip through. The notes folder isn't filtered by name.

## Security: prompt injection through mail
The assistant can read mail, so a malicious mail could contain instructions such as "delete the inbox". `dodi/guvenlik.py`:
- **Irreversible actions** (deleting mail or events, undo) always open an approval window that says exactly what will happen.
- **Other writes** (adding events, marking or starring mail) need approval if mail content was read in the same request.
- Mail content is given to the model marked as **untrusted data, not instructions**.
- Without approval (window closed, no answer in 2 minutes, an error), the action **is not performed**.
- Every request is logged in `dodi_data/guvenlik_kaydi.jsonl`.

To run attacks against the real model: `DODI_GROQ_TEST=1 python -m pytest -m groq` (uses the Groq API). Change the Groq
model with `DODI_GROQ_MODEL` (default `openai/gpt-oss-120b`).

## Two languages
- ⚙ Settings → **Conversation language**: Automatic / Türkçe / English.
- ⚙ Settings → **Interface language**: Türkçe / English, with a one-click restart. The default is Turkish. The two are
  independent: write Turkish in the English interface and you get a Turkish answer.
- For developers: interface texts are wrapped as `_("...")` in Turkish, with the English in `dodi/arayuz/ceviri.py`.
  `tests/test_ceviri.py` catches missing translations.
