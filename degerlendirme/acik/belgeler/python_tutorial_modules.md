Modüller

Python yorumlayıcısından çıkıp tekrar girerseniz, yaptığınız tanımlar (fonksiyonlar  ve değişkenler) kaybolur. Bu nedenle, daha uzun bir program yazmak istiyorsanız, girdiyi yorumlayıcıya hazırlarken bir metin düzenleyicisi kullanmak ve o dosyayla girdi olarak çalıştırmak daha iyidir.  Bu bir *script* oluşturma olarak bilinir.  Programınız uzadıkça, daha kolay bakım için birkaç dosyaya bölmek isteyebilirsiniz.  Ayrıca, tanımını her programa kopyalamadan, birkaç programda yazdığınız kullanışlı bir fonksiyonu kullanmak isteyebilirsiniz.

Bunu desteklemek için Python, tanımları bir dosyaya koymanın ve bunları bir komut dosyasında veya yorumlayıcının etkileşimli bir örneğinde kullanmanın bir yolunu sağlar. Böyle bir dosyaya *module* denir; bir modülden alınan tanımlar diğer modüllere veya *main* modülüne (en üst düzeyde ve hesap makinesi modunda yürütülen bir komut dosyasında erişiminiz olan değişkenlerin derlenmesi) aktarılabilir.

Modül, Python tanımlarını ve ifadelerini içeren bir dosyadır.  Dosya adı, :file:`.py` son ekini içeren modül adıdır.  Bir modül içinde, modülün adı (dize olarak) ``__name__`` genel değişkeninin değeri olarak kullanılabilir.  Örneğin, geçerli dizinde aşağıdaki içeriklerle :file:`fibo.py` adlı bir dosya oluşturmak için en sevdiğiniz metin düzenleyicisini kullanın::

Şimdi Python yorumlayıcısına girin ve bu modülü aşağıdaki komutla içe aktarın::

Bu, ``fibo`` 'da tanımlanan işlevlerin adlarını doğrudan geçerli :term:`namespace` 'e  eklemez (daha fazla ayrıntı için bkz. :ref:`tut-scopes`); oraya sadece ``fibo`` modül adını ekler. Modül adını kullanarak şu işlevlere erişebilirsiniz:

Bir işlevi sık sık kullanmayı düşünüyorsanız, işlevi yerel bir ada atayabilirsiniz::

Modüller hakkında daha fazla

Bir modül, işlev tanımlarının yanı sıra çalıştırılabilir ifadeler de içerebilir. Bu ifadeler modülü başlatmayı amaçlamaktadır. Yalnızca bir import ifadesinde modül adıyla karşılaşıldığında *ilk* kez yürütülürler. [#]_ (Dosya komut dosyası olarak yürütülürse de çalıştırılırlar.)

Her modülün, modülde tanımlanan tüm işlevler tarafından genel ad alanı olarak kullanılan kendi özel ad alanı vardır. Böylece, bir modülün yazarı, bir kullanıcının genel değişkenleriyle yanlışlıkla çakışma endişesi duymadan, modüldeki genel değişkenleri kullanabilir. Öte yandan, ne yaptığınızı biliyorsanız, bir modülün global değişkenlerine, işlevlerine atıfta bulunmak için kullanılan ``modname.itemname`` notasyonuyla dokunabilirsiniz.

Modüller diğer modülleri içe aktarabilir. Tüm :keyword:`import` ifadelerinin bir modülün (veya bu konuda betiğin) başına yerleştirilmesi alışılmış bir durumdur ancak gerekli değildir. İçe aktarılan modül adları, bir modülün en üst düzeyine yerleştirilirse (herhangi bir işlev veya sınıfın dışında), modülün genel ad alanına eklenir.

:keyword:`import` ifadesinin, bir modülden adları doğrudan içe aktaran modülün ad alanına aktaran bir çeşidi vardır. Örneğin::

Bu, içe aktarmaların yerel ad alanında alındığı modül adını tanıtmaz(bu nedenle örnekte ``fibo`` tanımlanmamıştır).

Bir modülün tanımladığı tüm adları içe aktarmak için bir varyant bile vardır::

Bu, alt çizgiyle başlayanlar (``_``) dışındaki tüm isimleri alır. Çoğu durumda Python programcıları bu özelliği kullanmaz, çünkü yorumlayıcıya bilinmeyen bir ad kümesi ekler ve muhtemelen önceden tanımladığınız bazı şeyleri gizler.

Genel olarak, bir modülden veya paketten ``*`` içeri aktarma uygulamasının, genellikle okunamayan koda neden olduğundan hoş karşılanmadığına dikkat edin. Ancak, etkileşimli oturumlarda yazmayı kaydetmek için kullanmak sorun değildir.

Modül adının ardından :keyword:`!as` geliyorsa, :keyword:`!as` 'den sonraki ad doğrudan içe aktarılan modüle bağlanır.

Bu, modülün ``import fibo`` 'nun yapacağı şekilde etkin bir şekilde içe aktarılmasıdır, tek farkı ``fib`` olarak mevcut olmasıdır.

Benzer efektlere sahip :keyword:`from` kullanılırken de kullanılabilir::

Verimlilik nedeniyle, her modül yorumlayıcı oturumu başına yalnızca bir kez içe aktarılır.  Bu nedenle, modüllerinizi değiştirirseniz, yorumlayıcıyı yeniden başlatmanız gerekir - veya etkileşimli olarak test etmek istediğiniz tek bir modülse, :func:`importlib.reload`, örneğin ``importlib; importlib.reload(modulename)``.

Modülleri komut dosyası olarak yürütme

Bir Python modülünü :: ile çalıştırdığınızda::

modüldeki kod, içe aktardığınız gibi yürütülür, ancak ``__name__`` ``"__main__"`` olarak ayarlanır. Bu, modülünüzün sonuna bu kodu ekleyerek:

dosyayı bir komut dosyası ve içe aktarılabilir bir modül olarak kullanılabilir hale getirebilirsiniz, çünkü komut satırını ayrıştıran kod yalnızca modül "main" dosya olarak yürütülürse çalışır:

Modül içe aktarılırsa kod çalıştırılmaz::

Bu genellikle bir modüle uygun bir kullanıcı arabirimi sağlamak veya test amacıyla kullanılır (modülü komut dosyası olarak çalıştırmak bir test paketi yürütür).

Modül Arama Yolu

:mod:`!spam` adında bir modül içe aktarıldığında, yorumlayıcı ilk olarak bu ada sahip gömülü bir modül arar. Bu modül adları :data:`sys.builtin_module_names` içinde listelenir. Bulamazsa, :data:`sys.path` değişkeni tarafından verilen dizin listesinde :file:`spam.py` adlı bir dosya arar. :data:`sys.path` bu konumlardan başlatılır:

Girdi komut dosyasını içeren dizin (veya dosya belirtilmediğinde geçerli dizin).

:envvar:`PYTHONPATH` (kabuk değişkeni :envvar:`PATH` ile aynı sözdizimine sahip dizin adlarının listesi).

Kuruluma bağlı varsayılan (kural olarak, :mod:`site` modülü tarafından işlenen bir "site-packages" dizini dahil).

Daha fazla ayrıntı :ref:`sys-path-init` adresindedir.

Symlink'leri destekleyen dosya sistemlerinde, symlink izlendikten sonra girdi komut dosyasını içeren dizin hesaplanır. Başka bir deyişle, symlink içeren dizin modül arama yoluna **not** eklenir.

Başlatıldıktan sonra Python programları :data:`sys.path` değiştirebilir.  Çalıştırılmakta olan komut dosyasını içeren dizin, arama yolunun başına, standart kitaplık yolunun önüne yerleştirilir. Bu, kitaplık dizininde aynı ada sahip modüller yerine bu dizindeki komut dosyalarının yüklanacağı anlamına gelir. Değiştirme amaçlanmadığı sürece bu bir hatadır.  Daha fazla bilgi için :ref:`tut-standardmodules` bölümüne bakın.

"Derlenmiş" Python dosyaları

Modüllerin yüklenmesini hızlandırmak için Python, her modülün derlenmiş sürümünü ``__pycache__`` dizininde :file:`module.{version}.pyc` adı altında önbelleğe alır; burada sürüm, derlenen dosyanın biçimini kodlar; genellikle Python sürüm numarasını içerir. Örneğin, CPython 3.3 sürümünde spam.py'nin derlenmiş sürümü ``__pycache__/spam.cpython-33.pyc`` olarak önbelleğe alınacaktır. Bu adlandırma kuralı, farklı sürümlerden ve Python'un farklı sürümlerinden derlenmiş modüllerin bir arada var olmasına izin verir.

Python, eski olup olmadığını ve yeniden derlenmesi gerekip gerekmediğini görmek için kaynağın değişiklik tarihini derlenmiş sürümle karşılaştırır. Bu tamamen otomatik bir işlemdir. Ayrıca, derlenen modüller platformdan bağımsızdır, bu nedenle aynı kitaplık farklı mimarilere sahip sistemler arasında paylaşılabilir.

Python iki durumda önbelleği kontrol etmez. İlk olarak, doğrudan komut satırından yüklenen modülün sonucunu her zaman yeniden derler ve saklamaz. İkincisi, kaynak modül yoksa önbelleği kontrol etmez. Kaynak olmayan (yalnızca derlenmiş) bir dağıtımı desteklemek için, derlenen modül kaynak dizinde olmalı ve bir kaynak modül olmamalıdır.

Uzmanlar için bazı ipuçları:

Derlenmiş bir modülün boyutunu küçültmek için Python komutundaki :option:`-O` veya :option:`-OO` anahtarlarını kullanabilirsiniz. ``-O`` anahtarı, onaylama ifadelerini kaldırır, ``-OO`` anahtarı, hem assert ifadelerini hem de __doc__ dizelerini kaldırır. Bazı programlar bunların kullanılabilir olmasına güvenebileceğinden, bu seçeneği yalnızca ne yaptığınızı biliyorsanız kullanmalısınız. "Optimize edilmiş" modüller bir "opt-" etiketine sahiptir ve genellikle daha küçüktür. Gelecekteki sürümler, optimizasyonun etkilerini değiştirebilir.

Bir program ``.pyc`` dosyasından okunduğunda, ``.py`` dosyasından okunduğundan daha hızlı çalışmaz; ``.pyc`` dosyaları hakkında daha hızlı olan tek şey, yüklenme hızlarıdır.

:mod:`compileall` modülü, bir dizindeki tüm modüller için .pyc dosyaları oluşturabilir.

:pep:`3147` 'de, kararların bir akış şeması da dahil olmak üzere, bu süreç hakkında daha fazla ayrıntı bulunmaktadır.

Standart modüller

Python, ayrı bir belge olan Python Kütüphane Referansında (buradan itibaren "Kütüphane Referansı") açıklanan standart modüllerden oluşan bir kütüphaneyle birlikte gelir.  Bazı modüller yorumlayıcıda yerleşik olarak bulunur; bunlar dilin çekirdeğinin bir parçası olmayan ancak yine de verimlilik için veya sistem çağrıları gibi işletim sistemi ilkellerine erişim sağlamak için yerleşik olarak bulunan işlemlere erişim sağlar.  Bu tür modüllerin kümesi, altta yatan platforma da bağlı olan bir yapılandırma seçeneğidir.  Örneğin, :mod:`winreg` modülü yalnızca Windows sistemlerinde sağlanır. Belirli bir modül biraz ilgiyi hak ediyor: :mod:`sys`, her Python yorumlayıcısında yerleşik olarak bulunur.  ``sys.ps1`` ve ``sys.ps2`` değişkenleri birincil ve ikincil istemler olarak kullanılan dizeleri tanımlar::

Bu iki değişken yalnızca yorumlayıcı etkileşimli moddaysa tanımlanır.

``sys.path`` değişkeni, yorumlayıcının modüller için arama yolunu belirleyen bir dizeler listesidir. :envvar:`PYTHONPATH` ortam değişkeninden veya :envvar:`PYTHONPATH` ayarlanmamışsa yerleşik bir varsayılan değerden alınan varsayılan bir yola başlatılır. Standart liste işlemlerini kullanarak değiştirebilirsiniz::

:func:`dir` Fonksiyonu

Yerleşik fonksiyon :func:`dir`, bir modülün hangi adları tanımladığını bulmak için kullanılır. Sıralanmış bir dize listesi döndürür::

Argümanlar olmadan, :func:`dir`, şu anda tanımladığınız adları listeler::

Her tür adın listelendiğini unutmayın: değişkenler, modüller, fonksiyonlar vb.

:func:`dir` yerleşik fonksiyonlarun ve değişkenlerin adlarını listelemez. Bunların bir listesini istiyorsanız, standart modül :mod:`builtins` 'de tanımlanırlar::

Paketler

Paketler, Python'un modül isim alanını "noktalı modül isimleri" kullanarak yapılandırmanın bir yoludur.  Örneğin, :mod:`!A.B` modül adı, ``A`` adlı bir paketteki ``B`` adlı bir alt modülü belirtir.  Modül kullanımının farklı modüllerin yazarlarını birbirlerinin global değişken isimleri hakkında endişelenmekten kurtarması gibi, noktalı modül isimlerinin kullanımı da NumPy veya Pillow gibi çok modüllü paketlerin yazarlarını birbirlerinin modül isimleri hakkında endişelenmekten kurtarır.

Ses dosyalarının ve ses verilerinin tek tip işlenmesi için bir modül koleksiyonu ("paket") tasarlamak istediğinizi varsayalım. Birçok farklı ses dosyası biçimi vardır (genellikle uzantılarıyla tanınır, örneğin: :file:`.wav`, :file:`.aiff`, :file:`.au`) bu nedenle, çeşitli dosya biçimleri arasında dönüşüm için büyüyen bir modül koleksiyonu oluşturmanız ve sürdürmeniz gerekebilir. Ses verileri üzerinde gerçekleştirmek isteyebileceğiniz birçok farklı işlem de vardır (karıştırma, eko ekleme, ekolayzır işlevi uygulama, yapay bir stereo efekti oluşturma gibi) bu nedenle ek olarak, bu işlemleri gerçekleştirmek için hiç bitmeyen bir modül akışı yazıyor olacaksınız. İşte paketiniz için olası bir yapı (hiyerarşik bir dosya sistemi cinsinden ifade edilir):

Paketi içe aktarırken Python, paket alt dizinini arayan ``sys.path`` üzerindeki dizinleri arar.

:file:`__init__.py` dosyaları, Python'un dosyayı içeren dizinleri paket olarak ele almasını sağlamak için gereklidir (nispeten gelişmiş bir özellik olan :term:`namespace package` kullanılmadığı sürece). Bu, ``string`` gibi ortak bir ada sahip dizinlerin, modül arama yolunda daha sonra ortaya çıkan geçerli modülleri istemeden gizlemesini önler. En basit durumda, :file:`__init__.py` sadece boş bir dosya olabilir, ancak aynı zamanda paket için başlatma kodunu çalıştırabilir veya daha sonra açıklanacak olan ``__all__`` değişkenini ayarlayabilir.

Paketin kullanıcıları, paketin içindeki ayrı modülleri içe aktarabilir, örneğin::

Bu, :mod:`!sound.effects.echo` alt modülünü yükler.  Tam adı ile referans verilmelidir. ::

Alt modülü içe aktarmanın alternatif bir yolu::

Bu aynı zamanda :mod:`!echo` alt modülünü yükler ve paket öneki olmadan kullanılabilir hale getirir, böylece aşağıdaki gibi kullanılabilir::

Yine başka bir varyasyon, istenen işlevi veya değişkeni doğrudan içe aktarmaktır::

Yine, bu, :mod:`!echo` alt modülünü yükler, ancak bu, :func:`!echofilter` fonksiyonunu doğrudan kullanılabilir hale getirir::

``from package import item`` kullanırken, öğenin paketin bir alt modülü (veya alt paketi) veya pakette tanımlanmış bir fonksiyon, sınıf veya değişken gibi başka bir ad olabileceğini unutmayın. ``import`` ifadesi önce öğenin pakette tanımlanıp tanımlanmadığını test eder; değilse modül olduğunu varsayar ve yüklemeye çalışır. Onu bulamazsa, bir :exc:`ImportError` istisnası ortaya çıkar.

Aksine, ``import item.subitem.subsubitem`` gibi bir sözdizimi kullanırken, sonuncusu hariç her öğe bir paket olmalıdır; son öğe bir modül veya paket olabilir, ancak önceki öğede tanımlanan bir sınıf, fonksiyon veya değişken olamaz.

Bir Paketten \\* İçe Aktarma

Şimdi, kullanıcı ``from sound.effects import *`` yazdığında ne olur? İdeal olarak, bunun bir şekilde dosya sistemine gitmesi, pakette hangi alt modüllerin bulunduğunu bulması ve hepsini içe aktarması umulur. Bu uzun zaman alabilir ve alt modüllerin içe aktarılması, yalnızca alt modül açıkça içe aktarıldığında gerçekleşmesi gereken istenmeyen yan etkilere neden olabilir.

Tek çözüm, paket yazarının paketin açık bir dizinini sağlamasıdır. :keyword:`import` ifadesi aşağıdaki kuralı kullanır: eğer bir paketin :file:`__init__.py` kodu ``__all__`` adlı bir liste tanımlarsa, ``from package import *`` ile karşılaşıldığında alınması gereken modül adlarının listesi olarak alınır. Paketin yeni bir sürümü yayınlandığında bu listeyi güncel tutmak paket yazarının sorumluluğundadır. Paket yazarları, paketlerinden \\* içe aktarmak için bir kullanım görmezlerse, onu desteklememeye de karar verebilirler. Örneğin, :file:`sound/effects/__init__.py` dosyası şu kodu içerebilir::

Bu, ``from sound.effects import *`` ifadesinin :mod:`!sound.effects` paketinin üç adlandırılmış alt modülünü içe aktaracağı anlamına gelir.

Alt modüllerin yerel olarak tanımlanmış isimler tarafından gölgelenebileceğini unutmayın. Örneğin, :file:`sound/effects/__init__.py` dosyasına bir ``reverse`` fonksiyonu eklediyseniz, ``from sound.effects import *`` sadece iki alt modül olan ``echo`` ve ``surround``u içe aktarır, ancak *reverse`` alt modülünü içe aktarmaz, çünkü yerel olarak tanımlanmış ``reverse`` fonksiyonu tarafından gölgelenir::

Eğer ``__all__`` tanımlanmamışsa, ``from sound.effects import *`` ifadesi :mod:`!sound.effects` paketindeki tüm alt modülleri geçerli isim alanına import etmez; sadece :mod:`!sound.effects` paketinin import edildiğinden emin olur (muhtemelen :file:`__init__.py` içindeki herhangi bir başlatma kodunu çalıştırır) ve sonra pakette tanımlanan isimleri import eder.  Bu, :file:`__init__.py` tarafından tanımlanan (ve alt modülleri açıkça yüklenen) tüm isimleri içerir.  Ayrıca, önceki :keyword:`import` deyimleri tarafından açıkça yüklenmiş olan paketin tüm alt modüllerini de içerir.  Bu kodu göz önünde bulundurun::

Bu örnekte, :mod:`!echo` ve :mod:`!surround` modülleri, ``from...import`` deyimi çalıştırıldığında :mod:`!sound.effects` paketinde tanımlandıkları için geçerli ad alanında içe aktarılır.  (Bu aynı zamanda ``__all__`` tanımlandığında da çalışır).

Bazı modüller, ``import *`` kullandığınızda yalnızca belirli kalıpları takip eden adları dışa aktarmak üzere tasarlanmış olsa da, üretim kodunda yine de kötü uygulama olarak kabul edilir.

Unutmayın, ``from package import specific_submodule`` kullanmanın yanlış bir tarafı yok! Aslında, içe aktarma modülünün farklı paketlerden aynı ada sahip alt modülleri kullanması gerekmedikçe, önerilen gösterim budur.

Paket İçi Referanslar

Paketler alt paketler halinde yapılandırıldığında (örnekteki :mod:`!sound` paketinde olduğu gibi), kardeş paketlerin alt modüllerine başvurmak için mutlak içe aktarımları kullanabilirsiniz.  Örneğin, :mod:`!sound.filters.vocoder` modülünün :mod:`!sound.effects` paketindeki :mod:`!echo` modülünü kullanması gerekiyorsa, ``from sound.effects import echo`` kullanabilir.

Ayrıca, içe aktarma ifadesinin ``from module import name`` formuyla göreli içe aktarmaları(relative import) da yazabilirsiniz. Bu içe aktarmalar, göreli içe aktarmada(relative import) yer alan mevcut ve ana paketleri belirtmek için baştaki noktaları kullanır. Örneğin :mod:`!surround` modülünden şunları kullanabilirsiniz::

Göreceli içe aktarmaların geçerli modülün adını temel aldığını unutmayın.  Ana modülün adı her zaman  ``"__main__"`` olduğundan, bir Python uygulamasının ana modülü olarak kullanılması amaçlanan modüller her zaman mutlak içe aktarma kullanmalıdır.

Birden Çok Dizindeki Paketler

Bu özelliğe sıklıkla ihtiyaç duyulmasa da, bir pakette bulunan modül dizisini genişletmek için kullanılabilir.

Dipnotlar

Aslında işlev tanımları aynı zamanda 'çalıştırılan' 'ifadelerdir'; modül düzeyinde bir işlev tanımının çalıştırılması, işlev adını modülün genel ad alanına ekler.

modül

arama

dizin

sys

yerleşikler

__all__
