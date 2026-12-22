"""Anlık büyüteç: touchpad kıstırmasında pencere aynı kalır, içindeki görüntü tarayıcıdaki gibi büyür.

Pencerenin o anki görüntüsü üste serilen bir tuvalde büyütülür. İki parmakla kaydırma ya da sürükleme
görüntüyü gezdirir; geri kıstırma, tıklama ya da herhangi bir tuş normale döndürür.
"""
import tkinter as tk

from PIL import Image, ImageTk

EN_COK = 5.0
KAPANMA = 1.04           # hareket bunun altında biterse normale dönülür
KAYDIRMA = 45            # tekerlek adımı başına piksel


def gorunen_alan(en, boy, olcek, sol, ust):
    """Büyütülen görüntüde pencereye düşen kutu; görüntünün dışına taşmaz. (sol, ust, sag, alt)"""
    g_en, g_boy = en / olcek, boy / olcek
    sol = min(max(0.0, sol), en - g_en)
    ust = min(max(0.0, ust), boy - g_boy)
    return sol, ust, sol + g_en, ust + g_boy


class Buyutec:
    def __init__(self, pencere, goruntu):
        self.goruntu = goruntu
        self.en, self.boy = goruntu.size
        self.olcek, self.sol, self.ust = 1.0, 0.0, 0.0
        self._cizim = self._surukleme = None
        self._surukledi = False
        self.tuval = tk.Canvas(pencere, highlightthickness=0, bd=0, cursor="fleur")
        self._foto = ImageTk.PhotoImage(goruntu, master=pencere)
        self._resim = self.tuval.create_image(0, 0, anchor="nw", image=self._foto)
        self.tuval.place(x=0, y=0, relwidth=1, relheight=1)
        self.tuval.tk.call("raise", self.tuval._w)
        self.tuval.bind("<Button>", self._dugme)
        self.tuval.bind("<B1-Motion>", self._surukle)
        self.tuval.bind("<ButtonRelease-1>", self._birak)
        self.tuval.bind("<Configure>", self._boyut_degisti)

    @property
    def acik(self):
        return self.tuval is not None

    def buyut(self, olcek, x, y, dx=0.0, dy=0.0):
        """(x, y) penceredeki sabit nokta: altındaki yazı yerinde kalır. dx, dy: parmakların kayması."""
        if not self.acik:
            return
        gx, gy = self.sol + x / self.olcek, self.ust + y / self.olcek
        self.olcek = min(EN_COK, max(1.0, olcek))
        self._yerlestir(gx - (x + dx) / self.olcek, gy - (y + dy) / self.olcek)

    def kaydir(self, dx, dy):
        self._yerlestir(self.sol + dx / self.olcek, self.ust + dy / self.olcek)

    def _yerlestir(self, sol, ust):
        self.sol, self.ust = gorunen_alan(self.en, self.boy, self.olcek, sol, ust)[:2]
        if self._cizim is None:                          # hızlı olaylar tek çizimde birleşir
            self._cizim = self.tuval.after(12, self._ciz)

    def _ciz(self):
        self._cizim = None
        kutu = gorunen_alan(self.en, self.boy, self.olcek, self.sol, self.ust)
        self._foto.paste(self.goruntu.resize((self.en, self.boy), Image.Resampling.BICUBIC, box=kutu))

    def _dugme(self, e):
        yon = {4: (0, -1), 5: (0, 1), 6: (-1, 0), 7: (1, 0)}.get(e.num)
        if yon:
            if e.state & 1:                              # Shift + kaydırma: yatay
                yon = (yon[0] or yon[1], 0)
            self.kaydir(yon[0] * KAYDIRMA, yon[1] * KAYDIRMA)
        elif e.num == 1:
            self._surukleme, self._surukledi = (e.x, e.y), False
        return "break"

    def _surukle(self, e):
        if self._surukleme:
            dx, dy = self._surukleme[0] - e.x, self._surukleme[1] - e.y
            if self._surukledi or abs(dx) + abs(dy) > 4:
                self._surukledi, self._surukleme = True, (e.x, e.y)
                self.kaydir(dx, dy)
        return "break"

    def _birak(self, _e):
        if self._surukleme and not self._surukledi:
            self.kapat()
        self._surukleme = None
        return "break"

    def _boyut_degisti(self, e):
        if abs(e.width - self.en) > 2 or abs(e.height - self.boy) > 2:
            self.kapat()

    def kapat(self):
        if self.acik:
            if self._cizim:
                self.tuval.after_cancel(self._cizim)
            self.tuval.destroy()
            self.tuval = None
