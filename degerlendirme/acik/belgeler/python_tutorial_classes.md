Sınıflar

Sınıflar, verileri ve işlevleri bir arada tutan bir araçtır. Yeni bir sınıf oluşturulurken, objeye ait yeni örnekler (instances) oluşturulur. Sınıf örnekleri, durumlarını korumak için onlara iliştirilmiş niteliklere sahip olabilir. Sınıfların durumunu modifiye etmek için ise metotlar kullanılabilir.

Diğer programlama dilleriyle karşılaştırıldığında, Python'un sınıf mekanizması olabildiğince az yeni sözdizimi ve semantik içeren sınıflar ekler.  C++ ve Modula-3'te bulunan sınıf mekanizmalarının bir karışımıdır.  Python sınıfları Nesne Yönelimli Programlama'nın tüm standart özelliklerini sağlar: sınıf devralma mekanizması birden çok temel sınıfa izin verir, türetilmiş bir sınıf temel sınıfının veya sınıflarının herhangi bir metodunu geçersiz kılabilir ve bir metot aynı ada sahip bir temel sınıfın metodunu çağırabilir.  Nesneler farklı miktar ve türlerde veri içerebilir.  Modüller için olduğu gibi, sınıflar da Python'un dinamik doğasına uygundur: çalışma sırasında oluşturulurlar ve oluşturulduktan sonra da değiştirilebilirler.

C++ terminolojisinde, normalde sınıf üyeleri (veri üyeleri dahil) *public* (aşağıdakine bakın :ref:`tut-private`) ve tüm üye fonksiyonları *virtual*' dır.  Modula-3'te olduğu gibi, nesnenin üyelerine metotlarından ulaşmak için bir kısayol yoktur: metodun işlevi, çağrı tarafından örtülü olarak sağlanan objeyi temsil eden açık bir argümanla bildirilir.  Smalltalk'ta olduğu gibi, sınıfların kendileri de birer nesnedir.  Bu sayede metotlar yeniden isimlendirilebilir veya içe aktarılabilir.  C++ ve Modula-3'ün aksine, yerleşik türler kullanıcının üzerlerine yapacağı geliştirmeler için temel sınıflar olarak kullanılabilir.  Ayrıca, C++'ta olduğu gibi, özel sözdizimine sahip çoğu yerleşik işleç (aritmetik işleçler, alt simgeleme vb.) sınıf örnekleri için yeniden tanımlanabilir, geliştirilebilir.

(Sınıflara dair evrensel terimlerin yanı sıra, nadiren Smalltalk ve C++ terimlerini kullanacağım. Onun yerine Modula-3 terimlerini kullanacağım çünkü Python'un nesne yönelimli semantiğine C++'tan daha yakın, yine de ancak çok az okuyucunun bunları duymuş olacağını tahmin ediyorum.)

İsim ve Nesneler Hakkında Birkaç Şey

Nesnelerin bireyselliği vardır ve birden çok ad (birden çok kapsamda) aynı nesneye bağlanabilir.  Bu, diğer dillerde örtüşme (aliasing) olarak bilinir.  Bu genellikle Python'a ilk bakışta takdir edilmeyen bir özellik olsa da değiştirilemeyen veri türleriyle (sayılar, dizeler, diziler) uğraşırken rahatlıkla göz ardı edilebilir.  Ancak, örtüşmeler, listeler, sözlükler ve diğer türlerin çoğu gibi değişebilir nesneleri içeren Python kodunun semantiği üzerinde şaşırtıcı bir etkiye sahiptir. Diğer adlar bazı açılardan işaretçiler (pointers) gibi davrandığından, bu genellikle programın yararına kullanılır.  Örneğin, bir nesneyi geçirmek kolaydır çünkü uygulama tarafından geçirilen şey yalnızca bir işaretçidir; bir fonksiyon argüman olarak geçirilen bir nesneyi değiştirirse, çağıran bu değişikliği görür --- bu Pascal'daki iki farklı bağımsız değişken geçirme mekanizmasına olan gereksinimi ortadan kaldırır.

Python Etki Alanları ve Ad Alanları

Sınıflara başlamadan önce, size Python'un etki alanı kuralları hakkında bir şey söylemeliyim.  Sınıf tanımlarında ad alanlarının kullanımının bazı püf noktaları vardır ve neler olduğunu tam olarak anlamak için etki alanlarının ve isimlerin nasıl çalıştığını bilmeniz gerekir. Bu arada, bu konuda bilgi edinmek herhangi bir ileri düzey Python programcısı için yararlıdır.

Haydi birkaç tanımlama ile başlayalım.

*Ad alanları* (namespace), adlardan nesnelere eşlemedir.  Çoğu isim şu anda Python sözlükleri olarak uygulanmaktadır, ancak bu fark edilir çapta bir fark yaratmaz (performans hariç) ve gelecekte değişebilir.  Ad alanlarına örnek olarak şunlar verilebilir: yerleşik isimler (:func:`abs` ve yerleşik özel durum adları gibi fonksiyonları içerir); modüldeki global adlar; ve bir fonksiyon çağırmadaki yerel adlar.  Bir bakıma, bir nesnenin nitelik kümesi de bir ad alanı oluşturur.  İsimler hakkında bilinmesi gereken önemli şey, farklı ad alanlarındaki adlar arasında kesinlikle bir ilişki olmamasıdır; örneğin, iki farklı modülün her ikisi de karışıklık olmadan ``maximize`` fonksiyonunu tanımlayabilir --- modül kullanıcılarının modül adını örneklemesi gerekir.

Bu arada, *nitelik* sözcüğünü bir noktayı takip eden herhangi bir isim için kullanıyorum. Mesela,  ``z.real`` ifadesinde ``real``, ``z`` nesnesine ait bir niteliktir. Açıkçası, modüllerde isimlere yapılan referanslar nitelik referanslarıdır: ``modname.funcname`` ifadesinde ``modname`` bir modül nesnesi ve ``funcname`` onun bir niteliğidir. Bu durumda, modülün nitelikleri ve modüldeki global değişkenler arasında bir eşleşme olur: aynı ad alanını paylaşmaları! [#]_

Ad alanları farklı anlarda oluşturulur ve farklı yaşam sürelerine sahiptir.  Yerleşik adları içeren ad alanı, Python yorumlayıcısı başlatıldığında oluşturulur ve hiçbir zaman silinmez.  Modül tanımı okunduğunda modül için genel ad alanı oluşturulur; normalde, modül ad alanları da yorumlayıcı çıkıp bitene kadar sürer.  Bir komut dosyasından veya etkileşimli olarak okunan yorumlayıcının en üst düzey çağrısı tarafından yürütülen ifadeler :mod:`__main__` adlı bir modülün parçası olarak kabul edilir, bu nedenle kendi genel ad alanlarına sahiptirler.  (Yerleşik isimler aslında bir modülde de yaşar; buna :mod:`builtins`.)

Bir işlevin yerel ad alanı, bir fonksiyon çağrıldığında oluşturulur ve fonksiyon başa çıkamadığı bir hata veya istisna ile karşılaştığında silinir.  (Aslında, bir bakıma ad alanı unutulmaktadır diyebiliriz.)  Tabii ki, özyinelemeli çağrıların her birinin kendi yerel ad alanı vardır.

*scope*, bir ad alanının doğrudan erişilebilir olduğu Python programının metinsel bölgesidir.  Burada "Doğrudan erişilebilir", niteliksiz bir başvurunun hedeflediği ismi ad alanında bulmaya çalıştığı anlamına gelir.

Kapsamlar statik olarak belirlense de, dinamik olarak kullanılırlar. Yürütme sırasında herhangi bir zamanda, ad alanlarına doğrudan erişilebilen 3 veya 4 iç içe kapsam vardır:

en içte bulunan kapsam, ilk aranan olmakla birlikte yerel isimleri içerir

en yakın kapsayan kapsamdan başlayarak aranan kapsayan fonksiyonların kapsamları yerel olmayan, aynı zamanda genel olmayan adlar içerir

sondan bir önceki kapsam, geçerli modülün genel adlarını içerir

en dıştaki kapsam (en son aranan), yerleşik adlar içeren ad alanıdır

Bir ad global olarak bildirilirse, tüm başvurular ve atamalar doğrudan modülün genel adlarını içeren orta kapsama gider.  En iç kapsamın dışında bulunan değişkenleri yeniden bağlamak için :keyword:`nonlocal` ifadesi kullanılabilir; yerel olarak bildirilmezse de, bu değişkenler salt okunurdur (böyle bir değişken düzenlenirse, aynı adlı dış değişkeni değiştirmeden en iç kapsamda *yeni* bir yerel değişken oluşturur).

Genellikle, yerel kapsam (metinsel olarak) geçerli fonksiyonun yerel adlarına başvurur.  Dış fonksiyonlarda, yerel kapsam genel kapsamla aynı ad alanına başvurur: modülün ad alanı. Sınıf tanımları yerel kapsamda başka bir ad alanı yerleştirir.

Kapsamların metinsel olarak belirlendiğini fark etmek önemlidir: bir modülde tanımlanan bir işlevin genel kapsamı, işlevin nereden veya hangi diğer adla adlandırıldığından bağımsız olarak modülün ad alanıdır.  Öte yandan, gerçek ad araması dinamik olarak yapılır, çalışma zamanında --- ancak, dil tanımı statik ad çözümlemelerine doğru, "derleme" zamanında gelişir, bu nedenle dinamik ad çözümlemesini güvenmeyin!  (Aslında, yerel değişkenler zaten statik olarak belirlenir.)

Python'un özel bir cilvesi, eğer :keyword:`global` veya :keyword:`nonlocal` deyimi geçerli değilse -- isimlere yapılan atamaların her zaman en içteki kapsama girmesidir. Atamalar verileri kopyalamaz --- adları nesnelere bağlarlar.  Aynı şey silme için de geçerlidir: ``del x`` deyimi, ``x`` bağlamasını yerel kapsam tarafından başvurulan ad alanından kaldırır.  Aslında, yeni adlar tanıtan tüm işlemler yerel kapsamı kullanır: özellikle, :keyword:`import` ifadeleri ve işlev tanımları modül veya işlev adını yerel kapsamda bağlar.

:keyword:`global` deyimi, belirli değişkenlerin genel kapsamda yaşadığını ve orada geri alınması gerektiğini belirtmek için kullanılabilir; :keyword:`nonlocal` deyimi, belirli değişkenlerin bir çevreleme kapsamında yaşadığını ve orada geri alınması gerektiğini gösterir.

Kapsamlar ve Ad Alanları Örneği

Bu, farklı kapsamlara ve ad alanlarına başvurmayı ve :keyword:`global` ve :keyword:`nonlocal` değişken bağlamasını nasıl etkileyeceğini gösteren bir örnektir::

Örnek kodun çıktısı şudur:

Varsayılan atama olan *local* atamasının *scope_test*\\'in *spam* bağlamasını nasıl değiştirmediğini unutmayın.  :keyword:`nonlocal` ataması *scope_test*\\'in *spam* bağlamasını değiştirdi, hatta :keyword:`global` ataması modül düzeyindeki bağlamasını değiştirdi.

Ayrıca :keyword:`global` atamasından önce *spam* için herhangi bir bağlama olmadığını görebilirsiniz.

Sınıflara İlk Bakış

Sınıflar biraz yeni söz dizimi, üç yeni nesne türü ve bazı yeni semantiklere sahiptir.

Sınıf Tanımlama Söz Dizimi

Sınıf tanımlamasının en basit biçimi şöyledir:

Sınıf tanımlamaları, fonksiyon tanımlamaları (:keyword:`def` deyimleri) ile aynı şekilde, herhangi bir etkiye sahip olmadan önce yürütülmelidir.  (Bir sınıf tanımını :keyword:`if` ifadesinin bir dalına veya bir fonksiyonun içine yerleştirebilirsiniz.)

Uygulamada, bir sınıf tanımı içindeki ifadeler genellikle fonksiyon tanımlamaları olacaktır, ancak diğer ifadelere de izin verilir ve daha sonra bahsedeceğimiz üzere bazen yararlılardır. Bir sınıfın içindeki fonksiyon tanımları normalde, yöntemler için çağırma kuralları tarafından dikte edilen tuhaf bir bağımsız değişken listesi biçimine sahiptir --- bu daha sonra açıklanacak.

Sınıf tanımı girildiğinde, yeni bir ad alanı oluşturulur ve yerel kapsam olarak kullanılır --- böylece yerel değişkenlere yapılan tüm atamalar bu yeni ad alanına gider.  Özellikle, fonksiyon tanımlamaları yeni fonksiyonların adını buraya bağlar.

Sınıf Nesneleri

Sınıf nesneleri iki tür işlemi destekler: nitelik referansları ve örnekleme.

*Nitelik referansları*, Python'daki tüm nitelik referansları için kullanılan standart söz dizimi olan ``obj.name`` kullanır.  Geçerli nitelik adları, sınıf nesnesi oluşturulduğunda sınıfın ad alanında bulunan tüm adlardır.  Yani, sınıf tanımı şöyle görünüyorsa::

Sınıf *örnekleme* fonksiyon notasyonunu kullanır.  Sınıf nesnesinin, sınıfın yeni bir örneğini döndüren parametresiz bir fonksiyon olduğunu varsayın. Örneğin (yukarıdaki sınıfı varsayarsak)::

sınıfın yeni bir *örnek* öğesini oluşturur ve bu nesneyi ``x`` yerel değişkenine atar.

Örnek Nesneleri

Şimdi örnek nesnelerle ne yapabiliriz?  Örnek nesneleri tarafından anlaşılan tek işlemler nitelik başvurularıdır.  İki tür geçerli öznitelik adı vardır: veri nitelikleri ve metotları.

Örnek nesnesinin geçerli metot adları nesnenin sınıfına bağlıdır.  Fonksiyon nesneleri olan bir sınıfın tüm nitelikleri, örneklerinin karşılık gelen fonksiyonlarını tanımlar.  Bu nedenle, örneğimizde, ``x.f`` geçerli bir metot referansıdır, ne de olsa ``MyClass.f`` bir fonksiyondur ancak ``MyClass.i`` fonksiyon olmadığından ``x.i`` değildir.  Ancak ``x.f``, ``MyClass.f`` ile aynı şey değildir çünkü bir fonksiyon nesnesi değil, *metot nesnesi* 'dir.

Metot Nesneleri

Genellikle, bir metot bağlandıktan hemen sonra çağrılır::

daima ``hello world`` yazdırmaya devam edecek.

Aslında, cevabı tahmin etmiş olabilirsiniz: yöntemlerle ilgili özel şey, örnek nesnesinin fonksiyonun ilk argüman olarak geçirilmesidir.  Örneğimizde, ``x.f()`` çağrısı tam olarak ``MyClass.f(x)`` ile eş değerdir.  Genel olarak, *n* tane argümana sahip bir metodu çağırmak, ilk argümandan önce metodun örnek nesnesi eklenerek oluşturulan bir argüman listesiyle karşılık gelen fonksiyonu çağırmaya eş değerdir.

Sınıf ve Örnek Değişkenleri

Genel olarak, örnek değişkenleri o örneğe özgü veriler içindir ve sınıf değişkenleri sınıfın tüm örnekleri tarafından paylaşılan nitelikler ile metotlar içindir::

:ref:`tut-object` 'te anlatıldığı gibi, paylaşılan veriler listeler ve sözlükler gibi :term:`mutable` nesnelerini içeren şaşırtıcı etkilere sahip olabilir. Örneğin, aşağıdaki koddaki *tricks* listesi sınıf değişkeni olarak kullanılmamalıdır, çünkü yalnızca tek bir liste tüm *Dog* örnekleri tarafından paylaşılacaktır::

Doğru olan ise veriyi paylaşmak yerine bir örnek değişkeni kullanmaktır:

Rastgele Açıklamalar

Aynı nitelik adı hem bir örnekte hem de bir sınıfta oluşuyorsa, nitelik araması örneğe öncelik verir::

Veri niteliklerine metotların yanı sıra bir nesnenin sıradan kullanıcıları ("istemciler") tarafından başvurulabilir.  Başka bir deyişle, sınıflar saf soyut veri türlerini uygulamak için kullanılamaz.  Aslında, Python'daki hiçbir şey, veri gizlemeyi zorlamaz. Bu durum geleneksel kullanımından dolayı bu şekildedir.  (Öte yandan, C ile yazılan Python uygulamaları, uygulama ayrıntılarını tamamen gizleyebilir ve gerekirse bir nesneye erişimi kontrol edebilir; bu, C ile yazılmış Python uzantıları tarafından kullanılabilir.)

İstemciler veri niteliklerini dikkatle kullanmalıdır --- istemciler veri özniteliklerini damgalayarak yöntemler tarafından tutulan değişmezleri bozabilir.  İstemcilerin, metotların geçerliliğini etkilemeden bir örnek nesnesine kendi veri niteliklerini ekleyebileceğini unutmayın. Tabii ki burada da ad çakışmalarından kaçınılmalıdır, adlandırma kuralları ise kaçınmak için oldukça faydalı olabilir.

Yöntemlerin içinden veri niteliklerine (veya diğer metotlara!) başvurmak için kısa yol yoktur.  Bu aslında metotların okunabilirliğini arttırıyor, çünkü bir metoda bakarken yerel değişkenleri ve örnek değişkenlerini karıştırma ihtimali bırakmamış oluyoruz.

Genellikle, bir metodun ilk bağımsız değişkenine ``self`` denir.  Bu bir kullanım geleneğinden başka bir şey değildir, yani ``self`` adının Python için kesinlikle özel bir anlamı yoktur.  Bununla birlikte, kurala uymadığınızda kodunuzun diğer Python programcıları tarafından daha az okunabilir olabileceğini ve yazılabilecek potansiyel bir *sınıf tarayıcısı* programının bu kurala dayanıyor olabileceğini unutmayın.

Sınıf niteliği olan herhangi bir fonksiyon nesnesi, bu sınıfın örnekleri için bir metot tanımlar.  Fonksiyon tanımının metinsel olarak sınıf tanımına dahil olması gerekli değildir: sınıftaki yerel bir değişkene fonksiyon nesnesi atamak da uygundur.  Mesela::

Metotlar, ``self`` bağımsız değişkeninin metot niteliklerini kullanarak diğer metotları çağırabilir::

Metotlar, global adlara sıradan işlevler gibi başvuru yapabilir.  Bir metotla ilişkili genel kapsam, tanımını içeren modüldür.  (Bir sınıf hiçbir zaman genel kapsam olarak kullanılmaz.)  Global verileri bir metotta kullanmak için nadiren iyi bir nedenle karşılaşılsa da, genel kapsamın birçok meşru kullanımı vardır: bir kere, genel kapsamlıya içe aktarılan fonksiyon ve modüller, metotlar ve içinde tanımlanan fonksiyonlar ve sınıflar tarafından kullanılabilir.  Genellikle, metodu içeren sınıfın kendisi bu genel kapsamda tanımlanır ve sonraki bölümde bir yöntemin kendi sınıfına başvurmak istemesinin bazı iyi nedenlerini bulacağız.

Her değer bir nesnedir ve bu nedenle bir *sınıf* (*type* olarak da adlandırılır) bulundurur. ``object.__class__`` olarak depolanır.

Kalıtım

Tabii ki, bir dil özelliği kalıtımı desteklemeden "sınıf" adına layık olmaz.  Türetilmiş sınıf tanımının söz dizimi şöyle görünür::

Türetilmiş bir sınıf tanımının yürütülmesi, temel sınıfla aynı şekilde devam eder. Sınıf nesnesi inşa edildiğinde, temel sınıf hatırlanır.  Bu, nitelik başvurularını çözmek için kullanılır: istenen nitelik sınıfta bulunmazsa, arama temel sınıfa bakmaya devam eder.  Temel sınıfın kendisi başka bir sınıftan türetilmişse, bu kural özyinelemeli olarak uygulanır.

Türetilmiş sınıfların somutlaştırılmasında özel bir şey yoktur: ``DerivedClassName()`` sınıfın yeni bir örneğini oluşturur.  Metot başvuruları aşağıdaki gibi çözümlenir: ilgili sınıf niteliği aranır, gerekirse temel sınıflar zincirinin aşağısına inilir ve bu bir fonksiyon nesnesi veriyorsa metot başvurusu geçerlidir.

Türetilmiş sınıflar, temel sınıflarının metotlarını geçersiz kılabilir.  Metotlar aynı nesnenin diğer yöntemlerini çağırırken özel ayrıcalıkları olmadığından, aynı temel sınıfta tanımlanan başka bir metodu çağıran bir temel sınıfın metodu, onu geçersiz kılan türetilmiş bir sınıfın metodunu çağırabilir.  (C++ programcıları için: Python'daki tüm yöntemler etkili bir şekilde ``sanal``.)

Türetilmiş bir sınıfta geçersiz kılma yöntemi aslında yalnızca aynı adlı temel sınıf yöntemini değiştirmek yerine genişletmek isteyebilir. Temel sınıf metodunu doğrudan çağırmanın basit bir yolu vardır: sadece ``BaseClassName.methodname(self, arguments)`` çağırın.  Bu bazen müşteriler için de yararlıdır.  (Bunun yalnızca temel sınıfa genel kapsamda ``BaseClassName`` olarak erişilebiliyorsa çalıştığını unutmayın.)

Python'un kalıtımla çalışan iki yerleşik fonksiyonu vardır:

Bir örneğin türünü denetlemek için :func:`isinstance` kullanın: ``isinstance(obj, int)`` yalnızca ``obj.__class__`` :class:`int` veya :class:`int` sınıfından türetilmiş bir sınıfsa ``True`` olacaktır.

Sınıf kalıtımını denetlemek için :func:`issubclass` kullanın: ``issubclass(bool, int)`` ``True`` 'dur, çünkü :class:`bool` :class:`int` 'in bir alt sınıfıdır.  Ancak, ``issubclass(float, int)`` ``False`` olduğundan :class:`float`, :class:`int` alt sınıfı değildir.

Çoklu Kalıtım

Python, çoklu kalıtım biçimini de destekler.  Birden çok temel sınıf içeren bir sınıf tanımı şöyle görünür::

Aslında, durum bundan biraz daha karmaşıktır: yöntem çözümleme sırası, :func:`super` için işbirliği çağrılarını desteklemek için dinamik olarak değişir.  Bu yaklaşım, diğer bazı çoklu kalıtım dillerinde sonraki çağrı yöntemi olarak bilinir ve tekli kalıtım dillerinde bulunan süper çağrıdan daha güçlüdür.

Özel Değişkenler

Python'da bir nesnenin içinden erişilmesi dışında asla erişilemeyen "özel" örnek değişkenleri yoktur.  Ancak, çoğu Python kodu tarafından izlenen bir kural vardır: alt çizgi (örneğin ``_spam``) ile öneklenmiş bir ad API'nin genel olmayan bir parçası olarak kabul edilmelidir (bir fonksiyon, metot veya veri üyesi olsun).  Bir uygulama detayıdır ve önceden haber verilmeksizin değiştirilebilir.

Sınıf-özel üyeler için geçerli bir kullanım örneği olduğundan (yani alt sınıflar tarafından tanımlanan adlara sahip adların ad çakışmasını önlemek için), :dfn:`name mangling` adı verilen böyle bir mekanizma için sınırlı destek vardır.  ``__spam`` formunun herhangi bir tanımlayıcısı (en az iki satır altı, en fazla bir alt çizgi) metinsel olarak ``_classname__spam`` ile değiştirilir;  Bu mangling, bir sınıfın tanımı içinde gerçekleştiği sürece tanımlayıcının söz dizimsel konumuna bakılmaksızın yapılır.

Ad mangling, alt sınıfların sınıf içi metot çağrılarını kesmeden metotları geçersiz kılmasına izin vermek için yararlıdır.  Mesela::

Yukarıdaki örnek, ``MappingSubclass`` sırasıyla ``Mapping`` sınıfında ``_Mapping__update`` ve ``mappingSubclass`` sınıfında ``_MappingSubclass__update`` ile değiştirildiği için ``__update`` tanımlayıcısı tanıtsa bile çalışır.

Mangling kurallarının çoğunlukla kazaları önlemek için tasarlandığını unutmayın; özel olarak kabul edilen bir değişkene erişmek veya değiştirmek hala mümkündür.  Bu, hata ayıklayıcı gibi özel durumlarda bile yararlı olabilir.

``exec()`` veya ``eval()`` koduna geçirilen kodun çağırma sınıfının sınıf adını geçerli sınıf olarak görmediğine dikkat edin; bu, etkisi aynı şekilde birlikte bayt derlenmiş kodla sınırlı olan ``global`` deyiminin etkisine benzer.  Aynı kısıtlama ``getattr()``, ``setattr()`` ve ``delattr()`` ve doğrudan ``__dict__`` atıfta bulunurken de geçerlidir.

Oranlar ve Bitişler

Bazen, birkaç adlandırılmış veri öğesini bir araya getirerek Pascal *record* 'u veya C *struct* 'ına benzer bir veri türüne sahip olmak yararlıdır. Deyimsel yaklaşım, bu amaç için :mod:`dataclasses` kullanmaktır::

Yineleyiciler

Şimdiye kadar büyük olasılıkla çoğu kapsayıcı nesnenin bir :keyword:`for` deyimi kullanılarak döngüye alınabileceğini fark etmişsinizdir::

Bu erişim tarzı açık, özlü ve kullanışlıdır.  Yineleyicilerin kullanımı Python'u istila eder ve birleştirir.  Perde arkasında :keyword:`for` deyimi kapsayıcı nesne üzerinde :func:`iter` öğesini çağırır.  Fonksiyon, kapsayıcıdaki öğelere teker teker erişen :meth:`~iterator.__next__` metodunu tanımlayan bir yineleyici nesnesi döndürür.  Başka öğe olmadığında, :meth:`~iterator.__next__`, :keyword:`!for` döngüsünün sonlandırılacağını bildiren bir :exc:`StopIteration` hatası oluşturur.  :func:`next` yerleşik fonksiyonunu kullanarak :meth:`~iterator.__next__` yöntemini çağırabilirsiniz; Bu örnek, her şeyin nasıl çalıştığını gösterir::

Üreteçler

:term:`Üreteçler <generator>` yineleyiciler oluşturmak için basit ve güçlü bir araçtır.  Normal fonksiyonlar gibi yazılırlar, ancak veri döndürmek istediklerinde :keyword:`yield` deyimini kullanırlar.  Üzerinde her :func:`next` çağrıldığı zaman, üreteç kaldığı yerden devam eder (tüm veri değerlerini ve hangi deyimin en son yürütüldüğını hatırlar).  Bu örnek, üreteçlerin oluşturulmasının ne kadar da kolay olabileceğini gösterir::

Başka bir önemli özellik, yerel değişkenlerin ve yürütme durumunun çağrılar arasında otomatik olarak kaydedilmesidir.  Bu, fonksiyonun yazılmasını kolaylaştırdı ve ``self.index`` ve ``self.data`` gibi değişkenleri kullanmaya kıyasla çok daha net hale getirdi.

Otomatik metot oluşturma ve kaydetme programı durumuna ek olarak, üreteçler sonlandırıldığında otomatik olarak :exc:`StopIteration` 'ı yükseltirler. Birlikte, bu özellikler normal bir işlev yazmaktan daha fazla çaba harcamadan yinelemeler oluşturmayı kolaylaştırır.

Üreteç İfadeleri

Bazı basit üreteçler, listelere benzer bir söz dizimi kullanılarak ve köşeli ayraçlar yerine parantezlerle kısaca kodlanabilir. Bu ifadeler, üreteçlerin kapsayıcı bir fonksiyon tarafından hemen kullanıldığı durumlar için tasarlanmıştır.  Üreteç ifadeleri tam üreteç tanımlarından daha kompakt ancak daha az çok yönlüdür ve aynı özellikle liste anlamalarından daha bellek dostu olma eğilimindedir.

Örnekler::

Dipnotlar
