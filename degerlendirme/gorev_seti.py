"""Uzun görev ölçüm seti: birden çok belgeden bilgi toplayan istekler ve raporda bulunması gereken bilgiler.

beklenen: her eleman bir bilgi; içindeki yazılardan biri raporda geçmeli (büyük/küçük harf ve binlik ayırıcı fark etmez).
yanlis: raporda geçmemesi gerekenler. Belgeler: degerlendirme/belgeler.py. İstekleri ve beklenenleri yapay zekâ yazdı.
"""

GOREVLER = [
    {"id": "kiralar", "istek": "İki kira sözleşmesini incele: kira, depozito, fesih süresi, evcil hayvan ve aidat koşullarını ev ev raporla.",
     "beklenen": [["18.500"], ["37.000"], ["30 gün"], ["6.200"], ["12.400"], ["60 gün"], ["yasak"], ["haber"], ["850"],
                  ["ev sahibine ait", "ev sahibi"]]},
    {"id": "tarihler", "istek": "Bütün belgelerimdeki son tarihleri, teslimleri ve randevuları çıkar.",
     "beklenen": [["15 May"], ["8 Ocak"], ["12 Ocak"], ["15 Ocak"], ["15 gün"], ["ayın 5", "5'ine", "5'i"]]},
    {"id": "proje", "istek": "Ekim ve Kasım proje raporlarını incele: bütçe, beta testi, ödeme modülü ve ekip nasıl değişmiş, rapor hazırla.",
     "beklenen": [["80.000"], ["61.500"], ["50"], ["42"], ["28 Kasım"], ["banka", "API"], ["Ece"], ["Deniz"], ["Selin"]]},
    {"id": "odemeler", "istek": "Bütün belgelerimi tarayıp düzenli ödediğim her şeyi tutarlarıyla listele.",
     "beklenen": [["18.500"], ["850"], ["6.200"], ["1.450"], ["449"], ["1.200"], ["390"], ["229"]]},
    {"id": "okul", "istek": "Okulla ilgili belgelerimden staj kurallarını, ML ödevini ve etik sunumumun ana noktalarını raporla.",
     "beklenen": [["40"], ["15 May"], ["15 Haziran"], ["sekreter"], ["8 Ocak"], ["scikit"], ["şeffaflık"], ["dört", "4"], ["insan denetimi"]]},
    {"id": "kisiler", "istek": "Bütün belgelerimde adı geçen kişileri ve rollerini çıkar.",
     "beklenen": [["Mehmet Demir"], ["Hatice Arslan"], ["Deniz"], ["Mert"], ["Selin"], ["Ece"], ["Elif Kaya"], ["Ayşe"]]},
    {"id": "saglik-butce", "istek": "Sağlık kontrolümün sonuçlarını ve bütçemdeki spor ve market giderlerini tek raporda topla.",
     "beklenen": [["14"], ["1000"], ["Demir"], ["12 Ocak"], ["1.200"], ["6.200"]]},
    {"id": "olmayan", "istek": "Belgelerimdeki araç sigortası poliçelerini ve kasko tutarlarını derinlemesine incele.",
     "beklenen": [], "bos_olmali": True},
]
