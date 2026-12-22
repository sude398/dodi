# Soru yazma rehberi / How to add questions

Bu setteki ilk 304 soruyu bir yapay zekâ yazdı. Başka birinin yazdığı sorular, setin en büyük eksiğini kapatır.
*(The first 304 questions were written by an AI model. Questions written by another person are the most useful addition.)*

1. `belgeler/` klasöründen bir belge aç ve bir bölümünü oku. Hazır sorulara (`sorular.json`) **bakma**.
2. Metni kapat ve o bölümle ilgili, gerçekten merak edeceğin bir soru yaz. Kendi kelimelerini kullan.
3. Metne dön ve cevabın geçtiği yeri **aynen** kopyala (3-10 kelime, tek paragraftan).
4. `yeni_sorular.csv` adlı bir dosyaya şu sütunlarla ekle:

```
belge,soru,kanit,yazan,emin_misin
wikipedia_kahve.md,Kahve ağacı kaç yıl sonra meyve verir?,yaklaşık 3 yıl sonra meyve,AB,evet
```

- `yazan`: adın yerine kısa bir takma ad.
- `emin_misin`: cevap belgede iki yerde geçiyorsa ya da soru iki anlama geliyorsa `hayır` yaz. Bu sorular silinmez, belirsiz olarak raporlanır.
- Soru, belgenin adını bilmeyen birine de anlamlı gelmeli ("Bu kanunda..." yerine "Askeralma Kanunu'nda...").

İkinci bir kişi varsa: yalnızca `belge` ve `soru` sütunlarını verip kanıtı onun bulmasını iste. İkinizin farklı yer gösterdiği sorular belirsizdir.
