Sanal Ortamlar ve Paketler

Tanıtım

Python uygulamaları genellikle standart kütüphanenin bir parçası olmayan paketleri ve modülleri kullanır.  Uygulama bazen kütüphanenin spesifik bir sürümüne ihtiyaç duyar, çünkü uygulama belirli bir hatanın düzeltilmiş olmasını veya uygulamanın kütüphanenin arabiriminin eski bir sürümü kullanılarak yazılmasını gerektirebilir.

Bu, bir Python yüklemesinin, her uygulamanın gereksinimlerini karşılamasının mümkün olmayabileceği anlamına gelir.  Bir A uygulaması belirli bir modülün 1.0 sürümüne, bir B uygulaması ise 2.0 sürümüne ihtiyaç duyuyorsa, sürümlerin farklı olmasından dolayı versiyon 1.0 veya 2.0'ı yüklemek A veya B uygulamasından birini çalışmaz hale getirecektir.

Bu sorunun çözümü, spesifik bir Python sürümü için Python yüklemesi ve bir dizi ek paket içeren bağımsız bir dizin ağacı olan :term:`virtual environment` (sanal ortam) oluşturmaktır.

Bu sayede farklı uygulamalar farklı sanal ortamlar kullanabilir. Çakışan gereksinimlerin önceki örneğini çözmek için, A uygulamasının sanal ortamında sürüm 1.0 yüklüyken, B uygulamasının sanal ortamında sürüm 2.0 yüklü olabilir. B uygulaması bir kitaplığın sürüm 3.0'a yükseltilmesini gerektiriyorsa, bu uygulama A'nın ortamını etkilemez.

Sanal Ortamlar Oluşturma

Sanal ortam oluşturmak için, yerleştirmek istediğiniz dizine karar verin ve :mod:`venv` modülünü dizin yolu ile bir komut dosyası olarak çalıştırın::

Bu, eğer yoksa ``tutorial-env`` dizinini oluşturur ve ayrıca Python derleyicisinin bir kopyasını ve çeşitli destekleyici dosyaları içeren dizinler oluşturur.

Sanal ortam için ortak bir dizin konumu ``.venv`` 'dir. Bu ad, dizini genellikle kabuğunuzda gizli tutar ve böylece dizinin neden var olduğunu açıklayan bir ad verirken aradan uzak tutar. Ayrıca, bazı araç çalıştırmanın desteklediği ``.env`` ortam değişkeni tanım dosyalarıyla çakışmayı önler.

Sanal bir ortam oluşturduktan sonra onu etkinleştirebilirsiniz.

Windows'da çalıştır::

Unix veya MacOS'ta çalıştır::

(Bu komut dosyası bash kabuğu için yazılmıştır.  Eğer :program:`csh` veya :program:`fish` kabuklarını kullanıyorsanız, bunun yerine ``activate.csh`` veya ``activate.fish`` komut dosyalarını kullanmanız gerekmektedir.)

Sanal ortamı etkinleştirmek, hangi sanal ortamı kullandığınızı göstermek için kabuğunuzun görünüşünü değiştirir ve ortamı değiştirerek ``python`` komutunun belirlediğiniz spesifik Python kurulumunu ve sürümünü çalıştırmasını sağlar. Mesela:

Bir sanal ortamı devre dışı bırakmak için şunu yazın::

terminalin içine.

Paketleri pip ile Yönetme

:program:`pip` adlı bir program kullanarak paketleri yükleyebilir, yükseltebilir ve kaldırabilirsiniz.  Varsayılan olarak ``pip``, `Python Paket Dizini <https://pypi.org>`_ 'nden paketler yükler.  Python Paket Dizini'ne web tarayıcınızdan giderek göz atabilirsiniz.

``pip`` bir dizi alt komut içerir: "install" (yükle), "uninstall" (kaldır), "freeze" (dondur), vb.  (``pip`` için eksiksiz dokümantasyon için :ref:`installing-index` rehberine bakın.)

Paketin adını belirterek paketin en son sürümünü yükleyebilirsiniz:

Paketin belirli bir sürümünü, paket adını ve ardından ``==`` ve sürüm numarasını vererek de yükleyebilirsiniz:

Bu komutu tekrar çalıştırırsanız, ``pip`` istenen sürümün kurulu olduğunu fark edecek ve hiçbir şey yapmayacaktır. Bu sürümü almak için farklı bir sürüm numarası sağlayabilir veya paketi en son sürüme yükseltmek için ``python -m pip install --upgrade`` komutunu çalıştırabilirsiniz:

``python -m pip uninstall`` ve ardından gelen bir veya daha fazla paket adı, paketleri sanal ortamdan kaldıracaktır.

``python -m pip show`` belirli bir paket hakkındaki bilgileri görüntüleyecektir:

``python -m pip list`` sanal ortamda yüklü olan tüm paketleri gösterecektir:

``python -m pip freeze`` yüklü paketlerin benzer bir listesini üretecektir, ancak çıktı ``python -m pip install``'ın beklediği biçimi kullanır. Genel bir kullanım bu listeyi bir ``requirements.txt`` dosyasına koymaktır:

``requirements.txt`` daha sonra sürüm denetimine kaydedilebilir ve bir uygulamanın parçası olarak gönderilebilir.  Kullanıcılar daha sonra gerekli tüm paketleri ``install -r`` ile yükleyebilir:
