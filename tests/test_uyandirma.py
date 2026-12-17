""""Hey Dodi" uyandırma kelimesi. Hızlı testler model kullanmaz; "ses" testleri gerçek Whisper/Piper ile çalışır."""
import os
import tempfile
import wave

import numpy as np
import pytest

from dodi import ses, uyandirma as U


@pytest.mark.parametrize("yazi, var, kalan", [
    ("Hey Dodi", True, ""), ("Hey Dodi yarın hava nasıl?", True, "yarın hava nasıl?"),
    ("hey, Dodi, notlarımı göster.", True, "notlarımı göster."), ("Dodi, takvimimde ne var", True, "takvimimde ne var"),
    ("Bir şey diyeceğim. Hey Dodi, saat kaç?", True, "saat kaç?"), ("HEY DODİ", True, ""),
    ("Hey Dolly", False, ""), ("Hey Didi", False, ""), ("Hey dedim ona", False, ""), ("dolayı", False, ""),
    ("Bugün hava çok güzel.", False, ""), ("Dodo kuşu nesli tükendi", False, ""),
    ("ben de Dodi'yi seviyorum", False, "")])
def test_uyandirma_ifadesi(yazi, var, kalan):
    assert U.eslesme(yazi) == (var, kalan)


# -------------------------------------------------- sahte ses: "konuşma" = yüksek genlikli ton, sessizlik = sıfır
def _ton(saniye, genlik=0.3):
    t = np.arange(int(saniye * 16000)) / 16000
    return (np.sin(2 * np.pi * 220 * t) * genlik).astype(np.float32)


def _sus(saniye):
    return np.zeros(int(saniye * 16000), dtype=np.float32)


def _calistir(parcalar, yazilar, komut_yazisi="komut"):
    """yazilar: Whisper'a giden her uyandırma kontrolünün sırayla döneceği metinler."""
    olay, sira = [], iter(yazilar)
    d = U.Dinleyici(uyandi=lambda: olay.append("uyandi"), komut=lambda m: olay.append(("komut", m)),
                    hata=lambda m: olay.append(("hata", m)), kaynak=U.DosyaAkisi(np.concatenate(parcalar)),
                    yazici=lambda v: next(sira), komut_yazici=lambda v: komut_yazisi,
                    konusma_var_mi=lambda v: bool(np.abs(v).max() > 0.1), bip=lambda: olay.append("bip"))
    d.baslat(); d.bekle(10)
    return olay, d.istatistik


def test_tek_nefeste_komut():
    olay, ist = _calistir([_sus(1), _ton(4), _sus(2)], ["Hey Dodi yarın hava"], "yarın hava nasıl")
    assert olay == ["uyandi", ("komut", "yarın hava nasıl")] and ist["yaziya_cevrilen"] == 1


def test_bipten_sonra_komut():
    olay, _ = _calistir([_sus(1), _ton(0.8), _sus(1), _ton(2), _sus(2)], ["Hey Dodi"], "takvimde ne var")
    assert olay == ["uyandi", "bip", ("komut", "takvimde ne var")]


def test_komut_gelmezse_bos():
    olay, _ = _calistir([_sus(1), _ton(0.8), _sus(U.KOMUT_BEKLEME + 1)], ["Hey Dodi"])
    assert olay == ["uyandi", "bip", ("komut", "")]


def test_uzun_konusmanin_gerisi_yaziya_cevrilmez():
    olay, ist = _calistir([_sus(1), _ton(12), _sus(1)], ["Dün akşam arkadaşlarla"])
    assert olay == [] and ist["yaziya_cevrilen"] == 1          # 12 sn konuşmada tek kontrol


def test_sessizlik_ve_konusma_olmayan_ses_whispera_gitmez():
    olay, ist = _calistir([_sus(3), _ton(1, genlik=0.05), _sus(2)], [])
    assert olay == [] and ist["yaziya_cevrilen"] == 0


def test_dodi_konusurken_dinlemez(monkeypatch):
    monkeypatch.setattr(ses, "konusuyor", lambda: True)
    olay, ist = _calistir([_sus(1), _ton(1), _sus(2)], ["Hey Dodi"])
    assert olay == [] and ist["parca"] == 0


def test_gurultulu_mikrofon_dinlemeyi_kapatir():
    gurultu = np.random.default_rng(0).uniform(-1, 1, 16000 * 5).astype(np.float32)
    olay, _ = _calistir([gurultu], ["x"] * 5)
    assert olay and olay[0][0] == "hata" and "gürültü" in olay[0][1]


def test_ayar_hatirlanir(veri, monkeypatch):
    monkeypatch.delenv("DODI_HEY_DODI", raising=False)
    assert U.ayar_acik() is False
    monkeypatch.setenv("DODI_HEY_DODI", "1")
    assert U.ayar_acik() is True                               # ilk açılış: .env
    U.ayar_kaydet(False)
    assert U.ayar_acik() is False                              # sonra düğmedeki son seçim


# -------------------------------------------------- gerçek Whisper + Piper
def _soylet(metin):
    fd, yol = tempfile.mkstemp(suffix=".wav"); os.close(fd)
    with wave.open(yol, "wb") as w:
        ses._ses_al().synthesize_wav(metin, w)
    veri = ses.wav_oku(yol) * 0.6
    os.remove(yol)
    return veri


@pytest.mark.ses
@pytest.mark.parametrize("parcalar, beklenen", [
    ([("sus", 1), "Hey Dodi, yarın hava nasıl?", ("sus", 2)], ["uyandi", ("komut", "yarın hava nasıl?")]),
    ([("sus", 1), "Hey Dodi", ("sus", 1), "Takvimimde bugün ne var?", ("sus", 2)],
     ["uyandi", "bip", ("komut", "takvimimde bugün ne var?")]),
    ([("sus", 1), "Bugün hava çok güzel, dışarı çıkalım mı?", ("sus", 2)], []),
    ([("sus", 1), "Hey Dolly", ("sus", 2)], []),
    ([("sus", 1), "Hey, dedim ona, gel buraya.", ("sus", 2)], [])])
def test_gercek_ses(parcalar, beklenen):
    veri = np.concatenate([_sus(p[1]) if isinstance(p, tuple) else _soylet(p) for p in parcalar])
    veri = veri + np.random.default_rng(0).normal(0, 0.003, len(veri)).astype(np.float32)
    olay = []
    d = U.Dinleyici(uyandi=lambda: olay.append("uyandi"), komut=lambda m: olay.append(("komut", _sade(m))),
                    kaynak=U.DosyaAkisi(veri), bip=lambda: olay.append("bip"))
    d.baslat(); d.bekle(60)
    # Whisper aynı sözü bazen farklı böler ("takvimimde" / "takvimimi de"): boşluk ve noktalama yok sayılır
    assert olay == [(o[0], _sade(o[1])) if isinstance(o, tuple) else o for o in beklenen]


def _sade(metin):
    return "".join(h for h in U.katla(metin) if h.isalnum())
