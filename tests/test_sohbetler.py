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
