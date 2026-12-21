"""Sohbet geçmişi: kaydet, listele, ara, grupla, sil; Groq geçmişi geri kurulur."""
import json
from datetime import date

import pytest

from dodi import sohbetler as S


def test_kaydet_listele_ara_sil(veri):
    assert S.listele() == []
    a = S.yeni("Kira sözleşmemde depozito ne kadar? Bir de başlangıç tarihi?")
    S.ekle(a, "user", "Kira sözleşmemde depozito ne kadar?")
    S.ekle(a, "dodi", "Depozito 30.000 TL.")
    b = S.yeni("dişçi")
    S.ekle(b, "user", "Cuma 14'te dişçi")
    bos = S.yeni("hiç mesajı olmayan")                            # mesajsız sohbet listelenmez
    liste = S.listele()
    assert [x["id"] for x in liste] == [b, a] and bos not in [x["id"] for x in liste]
    assert liste[1]["baslik"].endswith("…") and len(liste[1]["baslik"]) == S.BASLIK_UZUNLUGU
    assert [x["id"] for x in S.listele("DEPOZİTO")] == [a]          # mesaj içinde, Türkçe harf farkı yok
    assert [x["id"] for x in S.listele("30.000")] == [a]
    assert S.groq_gecmisi(a) == [("user", "Kira sözleşmemde depozito ne kadar?"), ("assistant", "Depozito 30.000 TL.")]
    S.yeniden_adlandir(a, "Kira")
    assert S.yukle(a)["baslik"] == "Kira"
    assert S.sil(a) and not S.sil(a) and [x["id"] for x in S.listele()] == [b]
    with pytest.raises(ValueError):
        S.yukle("../ayarlar")


def test_grup_adi():
    bugun = date(2026, 12, 21)
    assert [S.grup_adi(g, bugun) for g in ("2026-12-21 10:00:00", "2026-12-20 23:59:00", "2026-12-16 08:00:00",
                                            "2026-11-25 08:00:00", "2026-10-02 08:00:00")] == \
        ["Bugün", "Dün", "Son 7 gün", "Son 30 gün", "Ekim 2026"]


def test_kayit_kapali(veri, monkeypatch):
    monkeypatch.setenv("DODI_SOHBET_KAYDET", "0")
    assert not S.acik_mi()


def test_zaman_hep_artar(monkeypatch):
    """Windows'ta saat ~15 ms adımla ilerler: art arda kayıtlar yine de farklı ve sıralı zaman almalı."""
    import datetime as dt
    from dodi import sohbetler

    class DonukSaat(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 21, 16, 21, 20, 500000)
    monkeypatch.setattr(sohbetler, "datetime", DonukSaat)
    zamanlar = [sohbetler._simdi() for _ in range(5)]
    assert zamanlar == sorted(set(zamanlar))


def _sohbet(soru, cevap, zaman):
    """Belli bir zamanda geçmiş bir sohbet (dosyaya doğrudan yazılır)."""
    k = S.yeni(soru)
    S.ekle(k, "user", soru)
    S.ekle(k, "dodi", cevap)
    v = S.yukle(k)
    for msj in v["mesajlar"]:
        msj["zaman"] = zaman
    v["guncelleme"] = zaman
    with open(S._yol(k), "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False)
    return k


def test_gecmis_sohbetlerde_arama(veri):
    from datetime import datetime
    disci = _sohbet("Cuma 14'te dişçi randevumu ekler misin?", "Ekledim: Cuma 14:00 Diş hekimi", "2026-12-15 10:00:00")
    kira = _sohbet("Kira sözleşmemde depozito ne kadar?", "Depozito 2 aylık kira.", "2026-12-20 09:00:00")
    _sohbet("Dişçiye ne zaman gitmeliyim?", "Altı ayda bir.", "2026-11-02 12:00:00")

    bulunan = S.ara(["disci"])
    assert [s["id"] for s in bulunan][0] == disci and len(bulunan) == 2      # ek almış hâli de bulunur
    assert bulunan[0]["cevap"].startswith("Ekledim")
    # zaman aralığı: yalnızca 14-21 Aralık
    assert [s["id"] for s in S.ara(["disci"], datetime(2026, 12, 14), datetime(2026, 12, 21))] == [disci]
    # kelime yoksa aralıktaki bütün sohbetler, en yeni önce
    assert [s["id"] for s in S.ara([], datetime(2026, 12, 14), datetime(2026, 12, 21))] == [kira, disci]
    assert S.ara(["disci"], haric=disci)[0]["id"] != disci


def test_ne_konusmustuk_yolu_yerel_kalir(veri, monkeypatch):
    from dodi import niyetler as N, rag
    from dodi.oturum import Oturum
    monkeypatch.delenv("DODI_SOHBET_KAYDET", raising=False)
    k = _sohbet("Cuma 14'te dişçi randevumu ekler misin?", "Ekledim: Cuma 14:00 Diş hekimi", "2026-12-15 10:00:00")
    groqa = []
    istek = N.Istek("dişçi hakkında ne konuşmuştuk?", Oturum(), ajan=groqa.append)
    ad, veri_ = N.yonlendir(istek)
    assert ad == "sohbet_ara"
    rag.son_kaynaklar.clear()
    cevap = "".join(N.cevapla(istek, ad, veri_))
    assert "dişçi randevumu" in cevap and "Diş hekimi" in cevap and not groqa
    assert rag.son_kaynaklar[0]["sohbet"] == k
    istek = N.Istek("tatil hakkında ne konuşmuştuk?", Oturum())
    assert "bulamadım" in "".join(N.cevapla(istek, *N.yonlendir(istek)))
