Hatalar ve Özel Durumlar

Şimdiye kadar hata mesajlarından fazla bahsedilmedi, ancak örnekleri denediyseniz muhtemelen bazılarını görmüşsünüzdür.  (En azından) iki ayırt edilebilir hata türü vardır: *söz dizimi hataları* (*syntax errors*) ve *özel durumlar* (*exceptions*).

Söz Dizimi Hataları

Ayrıştırma hataları olarak da bilinen söz dizimi hataları, Python öğrenirken belki de en sık karşılaşılan hatalardan biridir::

Özel Durumlar

Bir komut veya ifade söz dizimsel olarak doğru olsa bile, yürütülmeye çalışıldığında hataya neden olabilir. Yürütme sırasında algılanan hatalara *exceptions (özel durumlar)* denir ve bazıları programlar için kritik değildir: yakında Python programlarında bunların üstesinden gelmeyi öğreneceksiniz.  Ancak, çoğu özel durum programlar tarafından önlenemez ve burada gösterildiği gibi hata iletileriyle sonuçlanır::

Hata iletisinin son satırı hataya neyin sebep olduğu gösterir. Özel durumlar farklı türlerde gelir ve tür iletinin bir parçası olarak yazdırılır: örnekteki türler şunlardır :exc:`ZeroDivisionError`, :exc:`NameError` ve :exc:`TypeError`. Özel durum türü olarak yazdırılan dize, oluşan gömülü özel durumun adıdır. Bu, tüm gömülü özel durumlar için geçerlidir, ancak kullanıcı tanımlı özel durumlar için doğru olması gerekmez (yararlı bir kural olmasına rağmen). Standart özel durum adları gömülü tanımlayıcılardır (ayrılmış anahtar sözcükler değildir).

Satırın geri kalanı, özel durum türüne ve buna neyin neden olduğuna bağlı olarak ayrıntı gösterir.

Hata iletisinin önceki bölümü, özel durumun oluştuğu bağlamı yığın izleme geri dönüşü biçiminde gösterir. Genel olarak, kaynak satırları listeleyen bir yığın izleme listesi içerir; ancak, standart girişten okunan satırları görüntülemez.

:ref:`bltin-exceptions` yerleşik özel durumları ve anlamlarını listeler.

Özel Durumları İşleme

Seçili özel durumları işleyen programlar yazmak mümkündür. Geçerli bir tam sayı girilene kadar kullanıcıdan giriş isteyen, ancak kullanıcının programı kesmesine izin veren aşağıdaki örneğe bakın (:kbd:`Control-C` veya işletim sistemi ne destekliyorsa onu kullanarak); kullanıcı kaynaklı kesintilerin :exc:`KeyboardInterrupt` özel durumu ile gösterildiğini unutmayın. ::

:keyword:`try` ifadesi aşağıdaki gibi çalışır.

İlk olarak, *try yan tümcesi* (:keyword:`try` ve :keyword:`except` anahtar kelimeleri arasındaki ifadeler) yürütülür.

Özel durum oluşmazsa, *except yan tümcesi* atlanır ve :keyword:`try` ifadesinin yürütülmesi tamamlanır.

:keyword:`try` yan tümcesinin yürütülmesi sırasında bir özel durum oluşursa, yan tümcenin geri kalanı atlanır.  Daha sonra belirtilen :keyword:`except` türü ile karşılaşılırsa, *except yan tümcesi* yürütülür ve try/except bloğundan sonra yürütme devam eder.

:keyword:`try` ifadesi, farklı özel durumlar için işleyiciler belirtmek üzere birden fazla *except yan tümcesi* alabilir.  Maksimum bir tane işleyici yürütülür. İşleyiciler yalnızca karşılık gelen *try yan tümcesinde* oluşan özel durumları işler, aynı :keyword:`!try` ifadesinin diğer işleyicilerinde işlemez.  *except yan tümcesi* birden çok özel durumu parantezli demet olarak adlandırabilir, örneğin::

*except yan tümceleri* tersine çevrilmişse (ilk olarak ``except B`` ile) B, B, B şeklinde yazdırılacaktır --- ilk eşleşen *except yan tümcesi* tetiklenir.

Bir istisna oluştuğunda, istisnanın *argümanı* olarak da bilinen ilişkili bir değeri olabilir. Argümanın varlığı ve türü, istisna türüne bağlıdır.

:exc:`BaseException`, tüm istisnaların ortak temel sınıfıdır. Alt sınıflarından biri olan :exc:`Exception`, tüm önemli olmayan istisnaların temel sınıfıdır. :exc:`Exception` öğesinin alt sınıfları olmayan istisnalar genellikle işlenmez, çünkü bunlar programın sona ermesi gerektiğini belirtmek için kullanılır. Bunlar :meth:`sys.exit` tarafından oluşturulan :exc:`SystemExit` ve bir kullanıcı programı kesmek istediğinde ortaya çıkan :exc:`KeyboardInterrupt` içerir.

:exc:`Exception` (neredeyse) her şeyi yakalayan bir joker karakter (wildcard) olarak kullanılabilir. Ancak, işlemeyi amaçladığımız istisna türleri konusunda mümkün olduğunca spesifik olmak ve beklenmeyen istisnaların yayılmasına izin vermek iyi bir uygulamadır.

:exc:`Exception` işlemek için en yaygın model, istisnayı yazdırmak veya log'a kaydetmek ve ardından yeniden yükseltmektir (arayanın istisnayı da işlemesine izin verir)::

:keyword:`try` ... :keyword:`except` ifadesinin isteğe bağlı bir *else yan tümcesi* vardır, bu da mevcut olduğunda tüm *except yan tümcelerini* izlemelidir.  *try yan tümcesi* bir özel durum oluşturmazsa yürütülmesi gereken kod için yararlıdır. Mesela::

:keyword:`!else` yan tümcesinin kullanılması, :keyword:`try` yan tümcesine ek kod eklemekten daha iyidir çünkü yanlışlıkla :keyword:`!try` tarafından korunan kod tarafından oluşturulmamış bir istisnayı yakalamayı önler. ... :keyword:`!except` ifadesi.

İstisna işleyicileri, yalnızca *try yan tümcesinde* anında ortaya çıkan istisnaları değil, aynı zamanda *try yan tümcesinde* çağrılan (dolaylı olarak da olsa) işlevlerin içinde oluşan istisnaları da işler. Örneğin::

Hata Yükseltme

:keyword:`raise` ifadesi, programcının belirli bir istisnanın gerçekleşmesini zorlamasını sağlar. Örneğin::

:keyword:`raise` için tek argüman, ortaya çıkacak istisnayı belirtir. Bu, bir istisna örneği veya bir istisna sınıfı (:class:`BaseException` 'dan türetilen bir sınıf, örneğin :exc:`Exception` veya alt sınıflarından) olmalıdır.  Bir istisna sınıfı iletilirse, yapıcısını hiçbir argüman olmadan çağırarak dolaylı olarak başlatılır::

Bir istisnanın oluşturulup oluşturulmadığını belirlemeniz gerekiyorsa ancak onu işlemeyi düşünmüyorsanız, :keyword:`raise` ifadesinin daha basit bir biçimi, istisnayı yeniden oluşturmanıza olanak tanır::

İstisna Zincirleme

Bir :keyword:`except` bölümü içinde işlenmeyen bir istisna meydana gelirse, istisnanın kendisine eklenmiş olarak işlenmesi ve şu hata mesajına dahil edilmesi gerekir::

:keyword:`raise` ifadesi, bir istisnanın başka bir istisnanın doğrudan sonucu olduğunu belirtmek için isteğe bağlı :keyword:`from<raise>` yan tümcesine izin verir::

Bu, özel durumları dönüştürürken yararlı olabilir. Mesela::

Ayrıca, ``from None`` deyimi kullanılarak otomatik istisna zincirlemenin devre dışı bırakılmasına izin verir::

Zincirleme mekaniği hakkında daha fazla bilgi için bkz. :ref:`bltin-exceptions`.

Kullanıcı Tanımlı İstisnalar

Programlar yeni bir istisna sınıfı oluşturarak kendi özel durumlarını adlandırabilir (Python sınıfları hakkında daha fazla bilgi için bkz: :ref:`tut-classes` ).  Özel durumlar genellikle doğrudan veya dolaylı olarak :exc:`Exception` sınıfından türetilmelidir.

İstisna sınıfları, başka herhangi bir sınıfın yapabileceği her şeyi yapan tanımlanabilir, ancak genellikle basit tutulur ve çoğu zaman yalnızca istisna için işleyiciler tarafından hatayla ilgili bilgilerin çıkarılmasına izin veren bir dizi öznitelik sunar.

Çoğu özel durum, standart özel durumların adlandırışına benzer şekilde "Hata" ile biten adlarla tanımlanır.

Birçok standart modül, tanımladıkları işlevlerde oluşabilecek hataları raporlamak için kendi istisnalarını tanımlar.

Temizleme Eylemlerini Tanımlama

:keyword:`try` deyimi, her koşulda yürütülmesi gereken temizleme eylemlerini tanımlamayı amaçlayan başka bir opsiyonel yan tümceye sahiptir.  Mesela::

Bir :keyword:`finally` yan tümcesi varsa, :keyword:`!finally` yan tümcesi :keyword:`try` deyimi tamamlanmadan önceki son görev olarak yürütülür. :keyword:`!finally` yan tümcesi :keyword:`!try` deyiminin bir istisna oluşturup oluşturmadığından bağımsız çalışır. Aşağıdaki noktalarda, bir istisna oluştuğunda daha karmaşık durumlar anlatılmaktadır:

:keyword:`!try` yan tümcesinin yürütülmesi sırasında bir istisna oluşursa, istisna bir :keyword:`except` yan tümcesi tarafından işlenebilir. İstisna bir :keyword:`!except` yan tümcesi tarafından ele alınmıyorsa, istisna :keyword:`!finally` yan tümcesi yürütüldükten sonra yeniden oluşturulur.

Bir :keyword:`!except` veya :keyword:`!else` yan tümcesinin yürütülmesi sırasında bir istisna oluşabilir. Yine, istisna, :keyword:`!finally` yan tümcesi yürütüldükten sonra yeniden oluşturulur.

:keyword:`!finally` yan tümcesi bir :keyword:`break`, :keyword:`continue` veya :keyword:`return` deyimini yürütürse, istisnalar yeniden oluşturulmaz.

:keyword:`!try` ifadesi bir :keyword:`break`, :keyword:`continue` veya :keyword:`return` ifadesine ulaşırsa, :keyword:`!finally` yan tümcesi :keyword:`!break`, :keyword:`!continue` veya :keyword:`!return` ifadesinin yürütülmesinin hemen öncesinde yürütülür.

Bir :keyword:`!finally` yan tümcesi bir :keyword:`!return` ifadesini içeriyorsa, döndürülen değer, :keyword:`!finally` yan tümcesinin :keyword:`!return` ifadesindeki değer olacaktır, :keyword:`!try` yan tümcesinin :keyword:`!return` ifadesindeki değer değil.

Mesela::

Daha karmaşık bir örnek::

Gördüğünüz gibi, :keyword:`finally` yan tümcesi her durumda yürütülür.  İki dizeyi bölerek oluşturulan :exc:`TypeError`, :keyword:`except` yan tümcesi tarafından işlenmez ve bu nedenle :keyword:`!finally` yan tümcesi yürütüldikten sonra yeniden yükseltilir.

Gerçek dünyadaki uygulamalarda :keyword:`finally` yan tümcesi, kaynağın kullanımının başarılı olup olmadığına bakılmaksızın dış kaynakları (dosyalar veya ağ bağlantıları gibi) serbest bırakmak için yararlıdır.

Önceden Tanımlanmış Temizleme Eylemleri

Bazı nesneler, nesneyi kullanan işlemin başarılı veya başarısız olup olmadığına bakılmaksızın, nesne artık gerekli olmadığında gerçekleştirilecek standart temizleme eylemlerini tanımlar. Bir dosyayı açmaya ve içeriğini ekrana yazdırmaya çalışan aşağıdaki örneğe bakın. ::

Bu kodla ilgili sorun, kodun bu bölümünün yürütülmesi tamamlandıktan sonra dosyayı belirsiz bir süre açık bırakmasıdır. Bu basit komut dosyalarında bir sorun değildir, ancak daha büyük uygulamalar için bir sorun olabilir. :keyword:`with` ifadesi, dosyalar gibi nesnelerin her zaman hızlı ve doğru temizlenmesini sağlayacak şekilde kullanılmasına izin verir. ::

İfade çalıştırıldıktan sonra, satırlar işlenirken bir sorunla karşılaşılsa bile *f* dosyası her zaman kapatılır. Dosyalar gibi önceden tanımlanmış temizleme eylemleri sağlayan nesneler dokümantasyonlarında bunu gösterir.

Birden Fazla Alakasız İstisna Oluşturma ve İşleme

Meydana gelen birkaç istisnanın rapor edilmesinin gerekli olduğu durumlar vardır. Bu, genellikle birkaç görevin paralel olarak başarısız olabileceği eşzamanlılık çerçevelerinde geçerlidir, ancak ilk istisnayı yükseltmek yerine yürütmeye devam etmenin ve birden çok hata toplamanın istendiği başka kullanım durumları da vardır.

Yerleşik :exc:`ExceptionGroup`, birlikte oluşturulabilmeleri için istisna örneklerinin bir listesini sarar. Kendisi bir istisnadır, bu nedenle herhangi bir istisna gibi yakalanabilir. ::

``except`` yerine ``except*`` kullanarak, yalnızca gruptaki belirli bir türle eşleşen istisnaları seçerek işleyebiliriz. İç içe geçmiş bir istisna grubunu gösteren aşağıdaki örnekte, her bir ``except*`` yan tümcesi, diğer tüm istisnaların diğer yan tümcelere yayılmasına ve sonunda yeniden ortaya çıkmasına izin verirken, belirli bir türdeki grup istisnalarını çıkarır. ::

Bir istisna grubunda iç içe geçmiş istisnaların türler değil, örnekler olması gerektiğini unutmayın. Bunun nedeni, pratikte istisnaların tipik olarak, aşağıdaki kalıp boyunca program tarafından önceden oluşturulmuş ve yakalanmış olanlar olmasıdır::

İstisnaları Notlarla Zenginleştirme

Yükseltilmek üzere bir istisna oluşturulduğunda, genellikle meydana gelen hatayı açıklayan bilgilerle başlatılır. İstisna yakalandıktan sonra bilgi eklemenin yararlı olduğu durumlar vardır. Bu amaçla, istisnaların bir dizgiyi kabul eden ve onu istisnanın notlar listesine ekleyen ``add_note(note)`` metodu vardır. Standart geri işleme (traceback) oluşturma, tüm notları istisnadan sonra eklendikleri sırayla içerir. ::

Örneğin, istisnaları bir istisna grubuna toplarken, bireysel hatalar için bağlam bilgisi eklemek isteyebiliriz. Aşağıda, gruptaki her özel durum, bu hatanın ne zaman oluştuğunu gösteren bir nota sahiptir. ::
