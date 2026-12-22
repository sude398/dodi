# Retrieval comparison

Which search method puts the right passage in front of the model? Four methods, same chunks, same questions. Dodi ships the hybrid RRF method and gives the model the top 6 passages, so **Hit@6** is the number that decides whether the model can answer. This measures retrieval only, not the written answers.

## Open Turkish documents, test split

182 questions, 1052 chunks.

| Method | Hit@1 | Hit@3 | Hit@6 | MRR@10 |
|---|---|---|---|---|
| BM25 | 60.4 | 76.9 | 85.7 | 70.2 |
| Dense (bge-m3) | 71.4 | 89.0 | 96.7 | 81.2 |
| Hybrid RRF (Dodi) | 70.3 | 87.9 | 94.0 | 80.0 |
| Hybrid + reranker | 85.2 | 95.6 | 97.8 | 90.5 |

| Difference in points (95% interval) | Hit@1 | Hit@6 |
|---|---|---|
| Hybrid RRF (Dodi) − BM25 | +9.9 (+3.1 to +16.7) | +8.2 (+3.4 to +13.8) |
| Hybrid RRF (Dodi) − Dense (bge-m3) | -1.1 (-5.6 to +3.8) | -2.7 (-6.4 to +0.5) |
| Hybrid + reranker − Hybrid RRF (Dodi) | +14.8 (+6.8 to +23.2) | +3.8 (+0.6 to +7.3) |

## Open Turkish documents, development split

122 questions, 1052 chunks.

| Method | Hit@1 | Hit@3 | Hit@6 | MRR@10 |
|---|---|---|---|---|
| BM25 | 60.7 | 80.3 | 87.7 | 71.6 |
| Dense (bge-m3) | 73.8 | 92.6 | 96.7 | 83.2 |
| Hybrid RRF (Dodi) | 70.5 | 87.7 | 93.4 | 79.3 |
| Hybrid + reranker | 87.7 | 95.1 | 98.4 | 92.2 |

| Difference in points (95% interval) | Hit@1 | Hit@6 |
|---|---|---|
| Hybrid RRF (Dodi) − BM25 | +9.8 (+3.1 to +16.2) | +5.7 (+0.9 to +10.5) |
| Hybrid RRF (Dodi) − Dense (bge-m3) | -3.3 (-9.5 to +3.2) | -3.3 (-6.8 to +0.0) |
| Hybrid + reranker − Hybrid RRF (Dodi) | +17.2 (+10.3 to +24.2) | +4.9 (+0.8 to +8.8) |

## XQuAD Turkish

1190 questions, 293 chunks.

| Method | Hit@1 | Hit@3 | Hit@6 | MRR@10 |
|---|---|---|---|---|
| BM25 | 89.7 | 96.2 | 98.1 | 93.2 |
| Dense (bge-m3) | 91.5 | 97.5 | 99.0 | 94.7 |
| Hybrid RRF (Dodi) | 92.7 | 98.2 | 99.6 | 95.5 |
| Hybrid + reranker | 96.7 | 99.5 | 99.7 | 98.1 |

| Difference in points (95% interval) | Hit@1 | Hit@6 |
|---|---|---|
| Hybrid RRF (Dodi) − BM25 | +3.0 (+1.3 to +4.7) | +1.5 (+0.7 to +2.5) |
| Hybrid RRF (Dodi) − Dense (bge-m3) | +1.2 (-0.2 to +2.6) | +0.6 (+0.1 to +1.1) |
| Hybrid + reranker − Hybrid RRF (Dodi) | +4.0 (+2.6 to +5.6) | +0.1 (-0.2 to +0.4) |

Intervals come from a bootstrap over whole documents (paragraphs for XQuAD). An interval that includes 0 means the difference is not established.

## What this shows

- **The reranker helps on the harder set**, both at rank 1 and in the top 6. On XQuAD the top 6 hardly changes, because the hybrid is already near 100% there.
- **Hybrid clearly beats BM25** on every set.
- **Hybrid is not clearly better than dense search.** On XQuAD it gains 0.6 points in the top 6; on the open documents, where the questions avoid the wording of the text, it is slightly behind.
- **Cost of the reranker:** about 191 ms per question on the laptop GPU below in this slowed-down run, 1.33 GB of GPU memory and a 2.3 GB download. It is not part of Dodi yet.

## Data

- **Open documents:** 57 Turkish texts from Wikipedia, Wikibooks, Wikisource, Wikivoyage, Wikinews and the Python documentation ([sources and licences](acik/SOURCES.md)), 304 questions. Passages were drawn at random; each question has an evidence quote that is checked automatically.
- **Split by document** (23 development, 34 test), so no document has questions in both. No setting was tuned on either split: chunk size, candidate count and the RRF constant are the ones Dodi already used.
- **XQuAD Turkish:** 1,190 questions on 240 professionally translated Wikipedia paragraphs (CC BY-SA 4.0), downloaded on first use.

## Limits

- **An AI model wrote all 304 questions and evidence quotes.** No second person has checked them. [How to add questions](acik/SORU_YAZMA.md).
- A passage counts as right only if it contains the evidence quote. If another passage also answers the question, it counts as a miss, so the scores are a lower bound.
- File names are descriptive and BM25 sees them, as in Dodi. Folders with names like `scan_003.pdf` will do worse.
- The texts are encyclopedic, legal and technical, not personal notes.

## Missed questions (open documents)

Every question that at least one method failed to place in the top 6. Numbers are ranks; – means not in the candidate list.

| Split | Question | Document | BM25 | Dense (bge-m3) | Hybrid RRF (Dodi) | Hybrid + reranker |
|---|---|---|---|---|---|---|
| test | Yaz saatinin kaldırılmasını veto eden golf meraklısı ABD başkanı kim? | `wikipedia_yaz_saati_uygulamasi.md` | 9 | 1 | 1 | 1 |
| test | Akciğer tümörleri en çok akciğerin neresinde çıkar? | `wikipedia_akciger_kanseri.md` | – | 6 | 17 | 1 |
| test | Küçük hücreli akciğer kanseri göğsün tek yarısındaysa hangi evre sayılır? | `wikipedia_akciger_kanseri.md` | 8 | 4 | 5 | 1 |
| test | Şişli Camii mihrabındaki ayet hangi olayı anlatıyor? | `wikipedia_sisli_camii.md` | 7 | 2 | 4 | 1 |
| test | Karkamış'ın Suriye tarafı 2014'te kimin eline geçti? | `wikipedia_karkamis_antik_kent.md` | 8 | 9 | 9 | 1 |
| test | Anıtkabir'in mimarları kimler? *(ambiguous: the architects are also named in the introduction and the competition section)* | `wikipedia_anitkabir.md` | – | 1 | 11 | 1 |
| test | Anıtkabir'de Şeref Holü'nün eni ne kadar? | `wikipedia_anitkabir.md` | 12 | 2 | 8 | 1 |
| test | Depremde binaların ne kadar hasar göreceği nelere bağlı? | `wikipedia_deprem.md` | 7 | 6 | 5 | 1 |
| test | Bugüne dek kaç programlama dili geliştirilmiş? | `wikibooks_programlama_dilleri.md` | 7 | 1 | 5 | 1 |
| test | C#'ta iki kaynak dosyayı birlikte derlemek için hangi komut yazılır? *(ambiguous: another C# page answers it with the same command)* | `wikibooks_c_sharp_programlama_dili_kismi_tipler_ve_metotlar.md` | 14 | 4 | 7 | 7 |
| test | C#'ta olay tanımlarken hangi anahtar kelime eklenir? | `wikibooks_c_sharp_programlama_dili_olaylar.md` | 1 | 7 | 2 | 1 |
| test | C#'ta oluşturulmuş bir dizinin boyutu sonradan büyütülebilir mi? | `wikibooks_c_sharp_programlama_dili_diziler.md` | 4 | 3 | 3 | 9 |
| test | C#'ta iş parçacığı sınıfları hangi ad alanında bulunur? | `wikibooks_c_sharp_programlama_dili_cok_kanalli_uygulamalar.md` | 11 | 3 | 13 | 5 |
| test | Deniz iş kanununa tabi çalışanlar için işsizlik ödeneğinde hangi kanuna atıf var? *(ambiguous: several articles cite the same maritime labour law)* | `wikisource_issizlik_sigortasi_kanunu.md` | 15 | 12 | 12 | 3 |
| test | Belirli süreli sözleşmem dolduğu için işsiz kaldım, işsizlik ödeneği kapsamında mıyım? | `wikisource_issizlik_sigortasi_kanunu.md` | 14 | 9 | 12 | 9 |
| test | Zorunlu askerlik hangi statülerde yapılabilir? | `wikisource_askeralma_kanunu.md` | – | 1 | 12 | 9 |
| test | Yedek subay olmaya engel suçlar arasında askerî suçlardan hangileri var? | `wikisource_askeralma_kanunu.md` | 11 | 10 | 10 | 5 |
| test | Askerlik süresi hangi tarihten itibaren işlemeye başlar? | `wikisource_askeralma_kanunu.md` | 13 | 4 | 5 | 2 |
| test | Astsubay okulunu bitirenler hangi rütbeyle göreve başlar? | `wikisource_astsubay_meslek_yuksek_okullari_kanunu.md` | – | 2 | 12 | 1 |
| test | HSK Kanunu'nda Kurulun görevleri kaçıncı maddede? | `wikisource_hakimler_ve_savcilar_kurulu_kanunu.md` | – | 1 | 5 | 2 |
| test | HSK Kanunu'nda bütçe hangi maddede geçiyor? | `wikisource_hakimler_ve_savcilar_kurulu_kanunu.md` | 8 | 3 | 3 | 3 |
| test | Türkiye'de yapılan ilk otomobil nerede görülebilir? | `wikivoyage_eskisehir.md` | 8 | 1 | 1 | 1 |
| test | Python öğreticisi giriş bölümünde otomatikleştirilecek işlere hangi örnekleri veriyor? | `python_tutorial_appetite.md` | – | 1 | 4 | 1 |
| test | Kabuk betikleri hangi işlerde zayıf kalıyor? | `python_tutorial_appetite.md` | 7 | 2 | 2 | 1 |
| test | Python'da kod blokları süslü parantez yerine neyle belirtilir? | `python_tutorial_appetite.md` | – | 2 | 4 | 1 |
| test | Python belgelerinde hangi komedi grubuna gönderme yapmak hoş karşılanıyor? | `python_tutorial_appetite.md` | – | 1 | 6 | 1 |
| test | Kurulu kütüphaneleri requirements.txt'ye uygun biçimde listeleyen komut ne? | `python_tutorial_venv.md` | 1 | 10 | 2 | 1 |
| test | Python'da boş tuple nasıl yazılır? | `python_tutorial_datastructures.md` | 7 | 1 | 2 | 4 |
| test | Python'da a < b == c ifadesi neyi sınar? | `python_tutorial_datastructures.md` | 7 | 1 | 3 | 1 |
| dev | Ankara Savaşı sırasında Osmanlı'nın sol kanadından karşı tarafa geçenler kimlerdi? | `wikipedia_ankara_muharebesi.md` | 9 | 2 | 4 | 1 |
| dev | Fotosentezde çıkan oksijenin sudan geldiğini gösteren tepkime hangisi? | `wikipedia_fotosentez.md` | 20 | 4 | 14 | 1 |
| dev | Toplanan zeytinin ne kadarı yağ yapımına gider? | `wikipedia_zeytin.md` | – | 2 | 15 | 1 |
| dev | Satrançta açılışı hızlandırmak için piyon feda etmeye ne denir? | `wikipedia_satranc.md` | – | 1 | 17 | 1 |
| dev | Piyon son sıraya ulaşınca başka bir taşa çevrilmesine ne ad verilir? | `wikipedia_satranc.md` | 7 | 1 | 4 | 2 |
| dev | Satrançta iki filin birlikte kullanılmasına ne denir? | `wikipedia_satranc.md` | 11 | 1 | 3 | 1 |
| dev | Van Gölü'nün su seviyesi en çok hangi yıl yükseldi? | `wikipedia_van_golu.md` | 7 | 3 | 5 | 1 |
| dev | switch içinde bir case'den ötekine nasıl atlanır? | `wikibooks_c_sharp_programlama_dili_akis_kontrol_mekanizmalar.md` | 4 | 15 | 4 | 4 |
| dev | Bir sayıyı ekrana 3 karakter genişlikte sağa dayalı yazdırmak için ne yazılır? | `wikibooks_c_sharp_programlama_dili_akis_kontrol_mekanizmalar.md` | 1 | – | 8 | 1 |
| dev | Birden çok dosya derlenince exe hangi dosyanın adını alır? | `wikibooks_c_sharp_programlama_dili_isim_alanlari.md` | 17 | 1 | 6 | 15 |
| dev | İki ad alanında aynı isimli tür varsa karışıklık nasıl çözülür? | `wikibooks_c_sharp_programlama_dili_isim_alanlari.md` | – | 3 | 11 | 2 |
| dev | Güvenlik soruşturması sonuçlarını kim değerlendirir? | `wikisource_guvenlik_sorusturmasi_ve_arsiv_arastirmasi_kanunu.md` | 9 | 1 | 3 | 1 |
| dev | Anayasa Mahkemesi üyeleri başka işte çalışabilir mi? | `wikisource_anayasa_mahkemesinin_kurulusu_ve_yargilama_usuller.md` | 18 | 11 | 15 | 1 |
| dev | Ankaray hangi iki nokta arasında çalışır? | `wikivoyage_ankara.md` | – | 1 | 11 | 1 |
| dev | Tarihi Yarımada'yı arabayla mı yürüyerek mi gezmeli? | `wikivoyage_tarihi_yarimada.md` | 8 | 1 | 3 | 1 |
| dev | Python'da dışarıdan kullanılmaması istenen adlar nasıl yazılır? | `python_tutorial_classes.md` | – | 13 | 20 | 1 |
| dev | Paketin alt modülünü import edince ona nasıl erişmem gerekir? | `python_tutorial_modules.md` | 8 | 4 | 5 | 8 |

XQuAD misses (33) are in [`arama_sonuclari/xquad.json`](arama_sonuclari/xquad.json).

## Settings

| | |
|---|---|
| Date | 2026-12-22 |
| Embedding | bge-m3 (Ollama 0.40.21, digest 790764642607) |
| Reranker | BAAI/bge-reranker-v2-m3 @ 953dc6f6f85a, fp16, torch 2.7.1+cu128 |
| Chunks | 1000 characters, 200 overlap |
| Candidates | top 20 from each method; RRF k = 60; the reranker sees the top 20 of the hybrid |
| Hardware | Intel(R) Core(TM) Ultra 9 285H, NVIDIA GeForce RTX 5070 Laptop GPU, 8151 MiB, 595.99.02 |
| Software | Python 3.12.3, Linux |

## Run it again

```bash
python -m degerlendirme.arama --set acik --bolum test
python -m degerlendirme.arama --set xquad
# with the reranker: any Python that has torch + transformers
python -m degerlendirme.arama --set acik --bolum test --reranker-python ~/rr/bin/python
```

`--bekle 2` pauses between batches to keep a laptop quiet.
