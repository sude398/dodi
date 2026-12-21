# RAG değerlendirmesi

Son çalıştırma: **2026-12-22 00:22** · cevap modeli `qwen3-vl:8b-instruct` · gömme `bge-m3` · etiket `anlam`

88 soru, 10 kaynak (md, docx, pdf, xlsx, pptx, txt, notlar). Sorular ve belgeler: `degerlendirme/sorular.py`, `degerlendirme/belgeler.py`. Çalıştırmak için: `python -m degerlendirme`.

| Ölçü | Değer |
|---|---|
| Doğru cevap (cevabı belgelerde olan sorular) | %100.0 (=) |
| Uydurma (cevabı belgelerde olmayan sorular) | %0.0 (=) |
| Doğru belge kaynaklarda | %100.0 (=) |
| Doğru belge ilk kaynak | %100.0 (=) |
| PDF'te doğru sayfa | %100.0 (=) |
| Dosya bulma ("X nerede?": doğru dosya ilk sırada) | %88.9 (=) |
| Belgelerle ilgisiz soru Groq'a bırakıldı | %93.3 (=) |
| Belge sorusu Groq'a gitti | 0 |
| Süre: ortanca / %90 | 0.57 sn / 1.22 sn |
| İndeksleme | 2.1 sn |

Not: cevap modeli az da olsa rastgele (sıcaklık 0,2); sınırdaki bir soru çalıştırmalar arasında değişebilir. Tek soruluk fark gürültüdür, karar verirken birkaç çalıştırmaya bakın.

| Soru türü | Doğru |
|---|---|
| ayirt | 11/11 |
| cevapsiz | 10/10 |
| devam | 4/4 |
| dosya | 8/9 |
| genel | 14/15 |
| kavram | 6/6 |
| not | 3/3 |
| olgu | 16/16 |
| pdf | 7/7 |
| sunum | 3/3 |
| tablo | 4/4 |

Önceki çalıştırmaya göre (2026-12-22 00:20, `qwen3-vl:8b-instruct`): bozulan yok · düzelen yok

## Yanlışlar

- **dosya-7** makine öğrenmesi ders notlarım nerede?  
  yönlendirme: belge · cevap: 'Makine Öğrenmesi ders notları, Hafta 6 için [1] numaralı belgede (ml_ders_notlari_hafta6.docx) yer almaktadır. [1]'
- **genel-13** Staj nasıl bulunur?  
  Groq yerine 'belge' yolu · cevap: "Staj başvuruları bölümsel sekreterliğe yapılır ve son başvuru tarihi 15 Mayıs'tır [4]."
