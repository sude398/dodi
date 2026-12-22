"""Arayüz çevirisi: her _("...") yazısının İngilizcesi var mı, yer tutucular iki dilde aynı mı?"""
import ast
import datetime
import glob
import os
import string

import pytest

from dodi.arayuz import ceviri

ARAYUZ = os.path.join(os.path.dirname(__file__), "..", "dodi", "arayuz")


def _cagrilar():
    for yol in sorted(glob.glob(os.path.join(ARAYUZ, "*.py"))):
        for n in ast.walk(ast.parse(open(yol, encoding="utf-8").read())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_":
                yield os.path.basename(yol), n


def _yer_tutucular(metin):
    return {ad for _, ad, _, _ in string.Formatter().parse(metin) if ad}


def test_her_cevirinin_ingilizcesi_var():
    eksik = []
    for dosya, n in _cagrilar():
        a = n.args[0] if n.args else None
        if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value not in ceviri.EN:
            eksik.append(f"{dosya}:{n.lineno} {a.value!r}")
    assert not eksik, "EN sözlüğünde yok:\n" + "\n".join(eksik)


def test_yer_tutucular_ayni():
    farkli = [tr for tr, en in ceviri.EN.items() if _yer_tutucular(tr) != _yer_tutucular(en)]
    assert not farkli, farkli


def test_cevrilmemis_turkce_yazi_kalmadi():
    """Arayüz dosyalarında Türkçe harfli, _() dışında kalmış görünür yazı olmasın (bilinen istisnalar hariç)."""
    istisna = {"Genel", "Otomatik", "Okunmamış", "Yıldızlı", "Tümü", "Diğer", "Türkçe",
               "Dil değişti. Dodi yeniden başlatılsın mı?", "Yeniden başlat",     # seçilen dilde yazılır
               "ı", "İ", "ş", "Ş", "ğ", "Ğ"}                                      # klavye düzeltmesi
    harf = set("çğıöşüÇĞİÖŞÜ")
    kalan = []
    for yol in sorted(glob.glob(os.path.join(ARAYUZ, "*.py"))):
        if yol.endswith(("ceviri.py", "tema.py")):
            continue
        agac = ast.parse(open(yol, encoding="utf-8").read())
        sarili, belge = set(), set()
        for n in ast.walk(agac):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_", "getattr"):
                sarili.update(id(a) for a in n.args)
            if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and n.body and \
                    isinstance(n.body[0], ast.Expr):
                belge.add(id(n.body[0].value))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and \
                    n.func.attr in ("debug", "info", "warning", "error", "exception"):
                for a in ast.walk(n):
                    belge.add(id(a))
            if isinstance(n, ast.Compare):            # mantık karşılaştırmaları ("bulunmuyor" in raw)
                for a in ast.walk(n):
                    belge.add(id(a))
        for n in ast.walk(agac):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in sarili | belge \
                    and harf & set(n.value) and n.value not in istisna and not n.value.startswith(("#", "<")):
                kalan.append(f"{os.path.basename(yol)}:{n.lineno} {n.value[:60]!r}")
    # Mail ayrıştırıcısı ve kategori anahtar kelimeleri bilerek Türkçe (araç çıktısını okur)
    kalan = [k for k in kalan if not k.startswith("mail.py")]
    kalan = [k for k in kalan if not k.startswith("sohbet.py") or "KARSILAMA" not in k and "Merhaba, ben dodi" not in k]
    assert not kalan, "\n".join(kalan)


@pytest.fixture
def ingilizce():
    eski = ceviri.dil()
    ceviri.ayarla("en")
    yield
    ceviri.ayarla(eski)


def test_ingilizce_yardimcilar(ingilizce):
    assert ceviri._("💬 Sohbet") == "💬 Chat"
    assert ceviri._("henüz çevirisi olmayan") == "henüz çevirisi olmayan"
    assert ceviri.tarih_yazisi(datetime.date(2026, 12, 21)) == "December 21, 2026"
    assert ceviri.gun_harfleri()[1] == "M"
    assert ceviri.grup_adi("Dün") == "Yesterday"
    assert ceviri.grup_adi("Kasım 2026") == "November 2026"
    assert ceviri.saglik_cevir("✗ Ollama: kurulu ama çalışmıyor") == "✗ Ollama: installed but not running"


def test_turkce_varsayilan(tmp_path, monkeypatch):
    from dodi import ayarlar
    monkeypatch.setattr(ceviri, "_dil", None)
    monkeypatch.setattr(ayarlar, "al", lambda k, v=None: v)
    assert ceviri.dil() == "tr"
    assert ceviri._("💬 Sohbet") == "💬 Sohbet"
    assert ceviri.tarih_yazisi(datetime.date(2026, 12, 21)) == "21 Aralık 2026"


def test_onay_penceresi_ingilizce(monkeypatch):
    """Başlık ve etiketler çevrilir; mailin kendi metnine dokunulmaz."""
    from dodi import guvenlik
    assert set(guvenlik.ISLEM_ADLARI.values()) == set(ceviri.ONAY_ISLEM)
    monkeypatch.setattr(ceviri, "_dil", "en")
    baslik, ayrinti = ceviri.onay_cevir("Maili çöp kutusuna taşı", "Kimden: a@b.example\nKonu: Yeni Konu: Tarih: yarın\n\n"
                                        "(Neden soruyorum: geri alınamaz işlem)")
    assert baslik == "Move the mail to trash"
    assert ayrinti == "From: a@b.example\nSubject: Yeni Konu: Tarih: yarın\n\n(Why I'm asking: this can't be undone)"
