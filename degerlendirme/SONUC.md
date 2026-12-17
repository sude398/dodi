# RAG değerlendirmesi

Son çalıştırma: **2026-12-17 23:43** · cevap modeli `qwen3-vl:8b-instruct` · gömme `bge-m3`

79 soru, 10 kaynak (md, docx, pdf, xlsx, pptx, txt, notlar). Sorular ve belgeler: `degerlendirme/sorular.py`, `degerlendirme/belgeler.py`. Çalıştırmak için: `python -m degerlendirme`.

| Ölçü | Değer |
|---|---|
| Doğru cevap (cevabı belgelerde olan sorular) | %96.3 (+3.7) |
| Uydurma (cevabı belgelerde olmayan sorular) | %0.0 (=) |
| Doğru belge kaynaklarda | %94.4 (+3.7) |
| Doğru belge ilk kaynak | %94.4 (+3.7) |
| PDF'te doğru sayfa | %100.0 (=) |
| Belgelerle ilgisiz soru Groq'a bırakıldı | %93.3 |
| Belge sorusu Groq'a gitti | 2 |
| Süre: ortanca / %90 | 0.45 sn / 0.87 sn |
| İndeksleme | 2.1 sn |

Not: cevap modeli az da olsa rastgele (sıcaklık 0,2); sınırdaki bir soru çalıştırmalar arasında değişebilir. Tek soruluk fark gürültüdür, karar verirken birkaç çalıştırmaya bakın.

| Soru türü | Doğru |
|---|---|
| ayirt | 10/11 |
| cevapsiz | 10/10 |
| devam | 4/4 |
| genel | 14/15 |
| kavram | 6/6 |
| not | 3/3 |
| olgu | 15/16 |
| pdf | 7/7 |
| sunum | 3/3 |
| tablo | 4/4 |

Önceki çalıştırmaya göre (2026-12-17 23:38, `qwen3-vl:8b-instruct`): bozulan yok · düzelen ml-2, ml-5

## Yanlışlar

- **ayirt-2** Eskişehir'deki evde evcil hayvan beslemek serbest miydi?  
  yönlendirme: ajan; hiçbiri yok: ['yasak', 'hayır', 'beslenemez', 'izin verilmiyor'] · cevap: '(Groq cevabı – değerlendirmede kapalı)'
- **saglik-3** Bir sonraki dahiliye kontrol randevum ne zaman?  
  yönlendirme: ajan; eksik: ['12 Ocak']; hiçbiri yok: ['10:40', '10.40'] · cevap: '(Groq cevabı – değerlendirmede kapalı)'
- **genel-13** Staj nasıl bulunur?  
  Groq yerine 'belge' yolu · cevap: "Staj başvuruları bölümsel sekreterliğe yapılır ve son başvuru tarihi 15 Mayıs'tır [4]."
