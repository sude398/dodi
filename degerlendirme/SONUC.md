# RAG değerlendirmesi

Son çalıştırma: **2026-12-21 19:42** · cevap modeli `qwen3-vl:8b-instruct` · gömme `bge-m3`

88 soru, 10 kaynak (md, docx, pdf, xlsx, pptx, txt, notlar). Sorular ve belgeler: `degerlendirme/sorular.py`, `degerlendirme/belgeler.py`. Çalıştırmak için: `python -m degerlendirme`.

| Ölçü | Değer |
|---|---|
| Doğru cevap (cevabı belgelerde olan sorular) | %96.3 (=) |
| Uydurma (cevabı belgelerde olmayan sorular) | %10.0 (+10.0) |
| Doğru belge kaynaklarda | %96.3 (=) |
| Doğru belge ilk kaynak | %96.3 (=) |
| PDF'te doğru sayfa | %100.0 (=) |
| Dosya bulma ("X nerede?": doğru dosya ilk sırada) | %88.9 (=) |
| Belgelerle ilgisiz soru Groq'a bırakıldı | %93.3 (=) |
| Belge sorusu Groq'a gitti | 2 |
| Süre: ortanca / %90 | 0.45 sn / 1.01 sn |
| İndeksleme | 2.0 sn |

Not: cevap modeli az da olsa rastgele (sıcaklık 0,2); sınırdaki bir soru çalıştırmalar arasında değişebilir. Tek soruluk fark gürültüdür, karar verirken birkaç çalıştırmaya bakın.

| Soru türü | Doğru |
|---|---|
| ayirt | 10/11 |
| cevapsiz | 9/10 |
| devam | 4/4 |
| dosya | 8/9 |
| genel | 14/15 |
| kavram | 6/6 |
| not | 3/3 |
| olgu | 15/16 |
| pdf | 7/7 |
| sunum | 3/3 |
| tablo | 4/4 |

Önceki çalıştırmaya göre (2026-12-18 12:08, `qwen3-vl:8b-instruct`): bozulan yok-10 · düzelen yok

## Yanlışlar

- **ayirt-2** Eskişehir'deki evde evcil hayvan beslemek serbest miydi?  
  yönlendirme: ajan; hiçbiri yok: ['yasak', 'hayır', 'beslenemez', 'izin verilmiyor'] · cevap: '(Groq cevabı – değerlendirmede kapalı)'
- **saglik-3** Bir sonraki dahiliye kontrol randevum ne zaman?  
  yönlendirme: ajan; eksik: ['12 Ocak']; hiçbiri yok: ['10:40', '10.40'] · cevap: '(Groq cevabı – değerlendirmede kapalı)'
- **yok-10** Yapay zekâ etiği sunumumda hangi kaynaklara atıf yapmışım?  
  uydurdu · cevap: 'Yapay Zekâ Etiği sunumunda, belgelerdeki içerikler doğrultusunda, [1] numaralı kaynaktan (yapay_zeka_etigi_sunum.pptx, slayt 1) ve [2] numaralı kaynaktan (yapay_zeka_etigi_sunum.pptx, slayt 4) atıf ya'
- **dosya-7** makine öğrenmesi ders notlarım nerede?  
  yönlendirme: belge · cevap: 'Makine Öğrenmesi ders notları, Hafta 6 için “ml_ders_notlari_hafta6.docx” dosyasında bulunuyor. [1]'
- **genel-13** Staj nasıl bulunur?  
  Groq yerine 'belge' yolu · cevap: "Staj başvuruları bölümsel sekreterliğe yapılır ve son başvuru tarihi 15 Mayıs'tır [4]."
