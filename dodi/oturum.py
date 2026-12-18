"""Sohbetin kısa süreli hafızası: son gidilen yol, "bu belge" denince kastedilen dosya, cevap bekleyen sorular.

Eskiden beyin.py'de beş ayrı global değişkendi. Tek nesnede olunca testler her seferinde temiz bir oturumla
başlar (beyin.oturum = Oturum()) ve yeni bir "onay bekleyen" özellik için yeni global gerekmez: beklet()/bekleyen().
"""
import os
import time
from dataclasses import dataclass, field

BEKLEME_SURESI = 15 * 60          # "hangisi?" / "ekleyeyim mi?" soruları bu kadar saniye cevap bekler


@dataclass
class Oturum:
    son_yol: str | None = None
    dil: str = "tr"                                       # konuşmanın dili ("ok", "1 ile 3" gibi kararsızlarda korunur)
    son_dosya: str | None = None                          # "bu belgedeki tarihleri ekle", "bunu X ile karşılaştır"
    son_toplu_ekleme: list = field(default_factory=list)  # "bunları geri al" için az önce eklenen etkinlikler
    _bekleyen: dict = field(default_factory=dict)         # ad → (veri, zaman)

    def beklet(self, ad, veri):
        """Kullanıcıdan cevap beklenen bir soru: sonraki mesaj bunun cevabı olabilir."""
        self._bekleyen[ad] = (veri, time.time())

    def bekleyen(self, ad):
        """Bekleyen sorunun verisi; yoksa ya da süresi geçtiyse None."""
        kayit = self._bekleyen.get(ad)
        if kayit and time.time() - kayit[1] < BEKLEME_SURESI:
            return kayit[0]
        return None

    def bekleyenleri_unut(self):
        """Her mesajdan sonra: başka bir şey sorulduysa sonraki "evet" eski listeye onay sayılmasın."""
        self._bekleyen.clear()

    def son_dosyayi_hatirla(self, yol, not_dizini=None):
        if yol and os.path.isfile(yol) and not (not_dizini and yol.startswith(not_dizini + os.sep)):
            self.son_dosya = yol
