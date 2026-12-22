Veri Yapıları

Bu bölüm, daha önce öğrendiğiniz bazı şeyleri daha ayrıntılı olarak açıklamakta ve bazı yeni şeyler de eklemektedir.

Listeler Üzerine

Liste veri türünün bazı yöntemleri daha vardır.  Liste nesnelerinin tüm metotları şunlardır:

Verilen pozisyona bir öğe ekleyin.  İlk argüman, daha önce ekleyeceğiniz öğenin indeksidir, bu nedenle ``a.insert(0, x)`` listenin önüne ekler ve ``a.insert(len(a), x)`` komutu ``a.append(x)`` komutu ile eş değerdir.

Değeri *x*'e eşit olan ilk öğeyi listeden kaldırır.  Böyle bir öğe yoksa :exc:`ValueError` hatası ortaya çıkar.

Değeri *x*'e eşit olan ilk öğenin listedeki sıfır tabanlı indeksini döndürür. Böyle bir öğe yoksa :exc:`ValueError` hatası ortaya çıkar.

İsteğe bağlı *start* ve *end* argümanları dilim gösteriminde olduğu gibi yorumlanır ve aramayı listenin belirli bir alt dizisiyle sınırlamak için kullanılır.  Döndürülen dizin, *start* bağımsız değişkeni yerine tam dizinin başlangıcına göre hesaplanır.

Listede *x* öğesinin kaç kez göründüğünü döndürür.

Listenin öğelerini yerinde sıralayın (argümanlar sıralama özelleştirmesi için kullanılabilir, açıklamaları için bkz: :func:`sorted`).

Listenin öğelerini yerinde ters çevirir.

Liste yöntemlerinin çoğunu kullanan bir örnek::

Listeyi yalnızca değiştiren ``insert``, ``remove`` veya ``sort`` gibi yöntemlerin hiçbir dönüş değeri yazdırmadığını fark etmiş olabilirsiniz -- onlar varsayılan ``None`` değerini döndürürler. [#]_  Bu, Python'daki tüm değiştirilebilir veri yapıları için bir tasarım ilkesidir.

Listeleri Yığın Olarak Kullanma

Listeleri Kuyruk Olarak Kullanma

Bir listeyi, eklenen ilk elemanın alınan ilk eleman olduğu bir kuyruk olarak kullanmak da mümkündür ("ilk giren ilk çıkar"); ancak listeler bu amaç için verimli değildir.  Listenin sonundan ekleme ve çıkarma işlemleri hızlıyken, listenin başından ekleme veya çıkarma yapmak yavaştır (çünkü diğer tüm öğelerin bir adım kaydırılması gerekir).

Bir kuyruk uygulamak için, her iki uçtan da hızlı ekleme ve çıkarma yapmak üzere tasarlanmış :class:`collections.deque` kullanın.  Örneğin::

Liste Kavramaları

Liste kavramaları, listeler oluşturmak için kısa bir yol sağlar. Yaygın uygulamalar, her bir öğenin başka bir dizinin veya yinelenebilir öğenin her bir üyesine uygulanan bazı işlemlerin sonucu olduğu yeni listeler oluşturmak veya belirli bir koşulu karşılayan öğelerin bir alt dizisini oluşturmaktır.

Örneğin, aşağıdaki gibi bir kareler listesi oluşturmak istediğimizi varsayalım:

Bunun, ``x`` adında bir değişken yarattığına (veya üzerine yazdığına) ve bu değişkenin döngü tamamlandıktan sonra da var olduğuna dikkat edin.  Kareler listesini, şunu kullanarak herhangi bir yan etki olmadan hesaplayabiliriz:

veya aynı şekilde::

ki bu daha kısa ve okunaklıdır.

Bir liste kavrayışı, bir ifade içeren parantezlerden ve ardından bir :keyword:`!for` cümlesinden, ardından sıfır veya daha fazla :keyword:`!for` veya :keyword:`!if` cümlesinden oluşur.  Sonuç, ifadenin kendisini takip eden :keyword:`!for` ve :keyword:`!if` cümleleri bağlamında değerlendirilmesiyle elde edilen yeni bir liste olacaktır. Örneğin, listcomp, eşit değillerse iki listenin öğelerini birleştirir::

ve şuna eş değerdir::

Her iki kod parçacığında da :keyword:`for` ve :keyword:`if` ifadelerinin sıralamasının aynı olduğuna dikkat edin.

Eğer ifade bir veri grubu ise (örneğin önceki örnekteki ``(x, y)``), parantez içine alınmalıdır. ::

Liste kavramaları karmaşık ifadeler ve iç içe geçmiş fonksiyonlar içerebilir::

İç İçe Liste Kavramaları

Bir liste kavrayışındaki ilk ifade, başka bir liste kavrayışı da dahil olmak üzere rastgele herhangi bir ifade olabilir.

Uzunluğu 4 olan 3 listeden oluşan bir liste olarak uygulanan 3x4'lük bir matrisin aşağıdaki örneğini düşünün::

Aşağıdaki liste kavraması satır ve sütunların yerlerini değiştirir::

Önceki bölümde gördüğümüz gibi, iç liste kavrayışı, onu takip eden :keyword:`for` bağlamında değerlendirilir, bu nedenle bu örnek şuna eş değerdir::

ki bu da şununla aynıdır::

Gerçek dünyada, karmaşık akışlı ifadeler yerine yerleşik işlevleri tercih etmelisiniz. Bu kullanım durumu için :func:`zip` fonksiyonu harika bir iş çıkaracaktır::

Bu satırdaki yıldız işaretiyle ilgili ayrıntılar için :ref:`tut-unpacking-arguments` bölümüne bakın.

:keyword:`!del` ifadesi

:keyword:`del` değişkenlerin tamamını silmek için de kullanılabilir::

Bundan sonra ``a`` ismine referans vermek bir hatadır (en azından ona başka bir değer atanana kadar).  Daha sonra :keyword:`del` için başka kullanımlar bulacağız.

Veri Grupları ve Diziler

Listelerin ve dizelerin indeksleme ve dilimleme işlemleri gibi birçok ortak özelliğe sahip olduğunu gördük.  Bunlar *dizi* veri tiplerinin iki örneğidir (bkz. :ref:`typesseq`).  Python gelişen bir dil olduğu için başka dizi veri tipleri de eklenebilir.  Ayrıca başka bir standart dizi veri tipi daha vardır: *tuple*.

Bir veri grubu, virgülle ayrılmış bir dizi değerden oluşur, örneğin::

Gördüğünüz gibi, çıktıda veri grupları her zaman parantez içine alınır, böylece iç içe geçmiş veri grupları doğru şekilde yorumlanır; parantezli veya parantezsiz olarak girilebilirler, ancak genellikle parantezler gereklidir (eğer grup daha büyük bir ifadenin parçasıysa).  Bir veri grubunun öğelerine tek tek atama yapmak mümkün değildir, ancak listeler gibi değiştirilebilir nesneler içeren veri grupları oluşturmak mümkündür.

Veri grupları listelere benzer görünse de, genellikle farklı durumlarda ve farklı amaçlar için kullanılırlar. Veri grupları :term:`immutable` 'dır ve genellikle paket açma (bu bölümün ilerleyen kısımlarına bakınız) veya indeksleme (hatta :func:`namedtuples <collections.namedtuple>` durumunda öznitelik ile) yoluyla erişilen heterojen bir dizi eleman içerir. Listeler :term:`mutable` 'dır ve elemanları genellikle homojendir ve listenin üzerinde yinelenerek erişilir.

Özel bir sorun, 0 veya 1 öğe içeren veri gruplarının oluşturulmasıdır: söz diziminin bunlar ile başa çıkan bazı ekstra tuhaflıkları vardır.  Boş veri grupları boş bir parantez çifti ile oluşturulur; bir öğeli bir veri grubu, bir değeri virgülle takip ederek oluşturulur (tek bir değeri parantez içine almak yeterli değildir). Çirkin olsa da etkilidir.  Örneğin::

``t = 12345, 54321, ‘hello!’`` ifadesi bir *veri grubu paketleme* örneğidir: ``12345``, ``54321`` ve ``'hello!'`` değerleri bir veri grubu içinde bir araya getirilmiştir. Bu işlemin tersi de mümkündür::

Buna uygun bir şekilde *dizi açma (sequence unpacking)* denir ve sağ taraftaki herhangi bir dizi için çalışır.  Dizi açma, eşittir işaretinin sol tarafında dizideki eleman sayısı kadar değişken olmasını gerektirir.  Çoklu atamanın aslında tuple paketleme ve dizi açmanın bir kombinasyonu olduğunu unutmayın.

Kümeler

Python ayrıca *kümeler* için bir veri türü içerir.  Bir küme, yinelenen öğeleri olmayan sırasız bir koleksiyondur.  Temel kullanımları içerisinde üyelik testi ve yinelenen girdilerin elenmesi yer alır.  Küme nesneleri ayrıca birleşim, kesişim, fark ve simetrik fark gibi matematiksel işlemleri de destekler.

Küme oluşturmak için küme parantezleri veya :func:`set` fonksiyonu kullanılabilir.  Not: boş bir küme oluşturmak için ``{}`` değil ``set()`` kullanmanız gerekir, çünkü birincisi boş bir sözlük oluşturur, ki bu da bir sonraki bölümde tartışacağımız bir veri yapısıdır.

İşte kısa bir gösterim::

:ref:`liste kavramaları <tut-listcomps>` gibi küme kavramaları da desteklenmektedir::

Sözlükler

Bir sözlüğü *anahtar: değer* çiftleri olarak düşünmek en iyisidir. Bir sözlük içerisindeki her anahtarın benzersiz olması gerektiğini ise unutmayın. Bir çift parantez boş bir sözlük oluşturur: ``{}``. Anahtar:değer çiftlerinin virgülle ayrılmış bir listesini parantezler içine yerleştirmek sözlüğe ilk anahtar:değer çiftlerini ekler; sözlükler çıktıda da aynı bu şekilde görünürler.

Bir sözlük üzerindeki ana işlemler, bir değeri bir anahtarla depolamak ve anahtarı verilen değeri geri çıkarmaktır.  Ayrıca ``del`` ile bir anahtar:değer çiftini silmek de mümkündür. Zaten bir değeri kullanımda olan bir anahtar kullanarak saklarsanız, bu anahtarla ilişkili eski değer unutulur.  Var olmayan bir anahtar kullanarak değer çıkarmak bir hatadır.

Bir sözlük üzerinde ``list(d)`` işlemini gerçekleştirmek, sözlükte kullanılan tüm anahtarların bir listesini eklenme sırasına göre döndürür (başka bir düzenle sıralanmasını istiyorsanız, bunun yerine ``sorted(d)`` kullanın). Tek bir anahtarın sözlükte olup olmadığını kontrol etmek için :keyword:`in` anahtar sözcüğünü kullanın.

İşte sözlük kullanılan bir örnek::

:func:`dict` yapıcısı, doğrudan anahtar-değer dizilerinden sözlükler oluşturur::

Buna ek olarak, sözlük kavramaları rastgele anahtar ve değer ifadelerinden sözlükler oluşturmak için de kullanılabilir::

Anahtarlar basit dizgiler olduğunda, anahtar sözcük argümanlarını kullanarak çiftleri belirtmek bazen daha kolaydır::

Döngü Teknikleri

Bir dizi boyunca döngü yaparken, :func:`enumerate` fonksiyonu kullanılarak konum indeksi ve karşılık gelen değer aynı anda alınabilir. ::

Aynı anda iki veya daha fazla dizi üzerinde döngü yapmak için, girdiler :func:`zip` fonksiyonu ile eşleştirilebilir. ::

Bir dizi üzerinde ters yönde döngü yapmak için, önce diziyi ileri yönde belirtin ve ardından :func:`reversed` fonksiyonunu çağırın. ::

Bir dizi üzerinde sıralı olarak döngü yapmak için, listenin kaynağını değiştirmeksizin yeni bir sıralı liste döndüren :func:`sorted` fonksiyonunu kullanın. ::

Bir dizi üzerinde :func:`set` kullanmak yinelenen öğeleri ortadan kaldırır. Bir dizi üzerinde :func:`set` ile birlikte :func:`sorted` kullanımı, dizinin benzersiz öğeleri üzerinde sıralı olarak döngü oluşturmanın deyimsel bir yoludur. ::

Bazen bir liste üzerinde döngü yaparken değiştirmek cazip gelebilir; ancak bunun yerine yeni bir liste oluşturmak genellikle daha basit ve daha güvenlidir. ::

Koşullar Üzerine

``while`` ve ``if`` deyimlerinde kullanılan koşullar sadece karşılaştırma değil, herhangi bir operatör içerebilir.

Karşılaştırma operatörleri ``in`` ve ``not in`` bir değerin bir dizide olup olmadığını kontrol eder.  ``is`` ve ``is not`` operatörleri iki nesnenin gerçekten aynı nesne olup olmadığını karşılaştırır.  Tüm karşılaştırma operatörleri aynı önceliğe sahiptir, bu öncelik ise tüm sayısal operatörlerden daha düşüktür.

Karşılaştırmalar art arda zincirlenebilir.  Örneğin, ``a < b == c`` ifadesi ``a`` değerinin ``b`` değerinden küçük olup olmadığını test ederken aynı zamanda ``b`` değerinin ``c`` değerine eşit olup olmadığını test eder.

Karşılaştırmalar ``and`` ve ``or`` Boolean operatörleri kullanılarak birleştirilebilir ve bir karşılaştırmanın (veya başka bir Boolean ifadesinin) sonucu ``not`` ile olumsuzlanabilir.  Bunlar karşılaştırma operatörlerinden daha düşük önceliklere sahiptir; aralarında, ``not`` en yüksek önceliğe ve ``or`` en düşük önceliğe sahiptir, böylece ``A ve B değil veya C``, ``(A ve (B değil)) veya C`` ile eş değerdir. Her zaman olduğu gibi, istenen bileşimi ifade etmek için parantezler kullanılabilir.

Boolean operatörleri ``and`` ve ``or`` *kısa devre* operatörleri olarak adlandırılır: argümanları soldan sağa doğru değerlendirilir ve sonuç belirlenir belirlenmez değerlendirme durur.  Örneğin, ``A`` ve ``C`` doğru ancak ``B`` yanlış ise, ``A ve B ve C`` ``C`` ifadesini değerlendirmez.  Boolean olarak değil de genel bir değer olarak kullanıldığında, kısa devre işlecinin dönüş değeri son değerlendirilen bağımsız değişkendir.

Bir değişkene, bir karşılaştırmanın sonucunu veya başka bir Boolean ifadesini atamak mümkündür. Örneğin::

Python'da, C'den farklı olarak, ifadelerin içindeki atamanın :ref:`walrus operatörü <why-can-t-i-use-an-assignment-in-an-expression>` ``=`` ile açıkça yapılması gerektiğini unutmayın. Bu, C programlarında karşılaşılan yaygın bir sorunu önler: ``==`` yazmak isterken ``=`` yazmak.

Diziler ile Diğer Veri Tiplerinin Karşılaştırılması

Dizi nesneleri tipik olarak aynı dizi türüne sahip diğer nesnelerle karşılaştırılabilir. Karşılaştırmada *sözlüksel* sıralama kullanılır: önce ilk iki öğe karşılaştırılır ve farklılarsa bu karşılaştırmanın sonucunu belirler; eşitlerse, sonraki iki öğe karşılaştırılır ve her iki dizi de tükenene kadar böyle devam eder. Karşılaştırılacak iki öğenin kendileri de aynı türden diziler ise, sözlükbilimsel karşılaştırma özyinelemeli olarak gerçekleştirilir.  İki dizinin tüm öğeleri eşit çıkarsa, diziler eşit kabul edilir. Eğer dizilerden biri diğerinin alt dizisi ise, daha kısa olan dizi daha küçük (küçük) olandır.  Dizgiler için sözlükbilimsel sıralama, tek tek karakterleri sıralamak için Unicode kod noktası numarasını kullanır. Aynı türdeki diziler arasındaki karşılaştırmalara bazı örnekler::

Nesnelerin uygun karşılaştırma yöntemlerine sahip olması koşuluyla, farklı türlerdeki nesnelerin ``<`` veya ``>`` ile karşılaştırılabileceğini unutmayın.  Örneğin, karışık sayısal türler sayısal değerlerine göre karşılaştırılır, bu nedenle 0 eşittir 0.0, vb.  Bu türler uygun yöntemlere sahip değillerse, yorumlayıcı rastgele bir sıralama döndürmek yerine :exc:`TypeError` hatası verir.

Dipnotlar

Diğer diller, ``d->insert("a")->remove("b")->sort();`` gibi yöntem zincirlemesine izin veren değiştirilmiş nesneyi döndürebilir.
