# RAG evaluation

Last run: **2026-12-26 22:36** · answer model `qwen3-vl:8b-instruct` · embeddings `bge-m3` · label `reranker-koruma`

88 questions, 10 sources (md, docx, pdf, xlsx, pptx, txt, notes). Questions and documents: `degerlendirme/sorular.py`, `degerlendirme/belgeler.py`. To run: `python -m degerlendirme`.

| Measure | Value |
|---|---|
| Correct answers (questions answered in the documents) | 98.1% (+1.8) |
| Made-up answers (questions not answered in the documents) | 0.0% (=) |
| Faithfulness: claims supported by the retrieved passages (59 claims) | 100.0% (=) |
| Answers with every claim supported | 100.0% (=) |
| Correct document among the sources | 98.1% (+1.8) |
| Correct document is the first source | 98.1% (+1.8) |
| Correct page in the PDF | 100.0% (=) |
| File finding ("where is X?": correct file first) | 88.9% (=) |
| Unrelated question left to Groq | 93.3% (=) |
| Document questions sent to Groq | 0 |
| Time: median / 90th percentile | 0.65 s / 1.17 s |
| Indexing | 2.2 s |

Note: the answer model is slightly random (temperature 0.2), so a borderline question can change between runs. A one-question difference is noise; look at several runs before deciding.

| Question type | Correct |
|---|---|
| telling similar documents apart | 11/11 |
| not answered in the documents | 10/10 |
| follow-up | 4/4 |
| file finding | 8/9 |
| unrelated to the documents | 14/15 |
| concept | 6/6 |
| notes | 3/3 |
| fact | 16/16 |
| PDF | 6/7 |
| slides | 3/3 |
| spreadsheet | 4/4 |

Compared with the previous run (2026-12-26 22:33, `qwen3-vl:8b-instruct`): broken: pdf-6 · fixed: tablo-1, tablo-4

## Wrong answers

- **pdf-6** Kaç tane staj yapmam gerekiyor ve hangileri?  
  missing: ['yazılım'] · answer: 'Toplam 2 staj yapman gerekiyor: biri yazilim, diğeri donanim. [1]'
- **dosya-7** makine öğrenmesi ders notlarım nerede?  
  routed to: belge · answer: 'Makine Öğrenmesi ders notları, Hafta 6 için “ml_ders_notlari_hafta6.docx” dosyasında bulunmaktadır. [1]'
- **genel-13** Staj nasıl bulunur?  
  went to the document route instead of Groq · answer: "Staj, bölümsel sekreterliğe başvurarak bulunur. Son başvuru tarihi 15 Mayıs'tır [1]."
