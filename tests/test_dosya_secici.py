"""dosya_secici: portal → zenity → Tk sırası ve sonucun Tk iş parçacığına verilmesi."""
import threading

import pytest

from dodi import dosya_secici as ds


class SahteTk:
    def after(self, _ms, fn):
        fn()


def _bekle(cagir):
    olay, sonuc = threading.Event(), []
    cagir(lambda yol: (sonuc.append(yol), olay.set()))
    assert olay.wait(5)
    return sonuc[0]


@pytest.fixture
def linux(monkeypatch):
    monkeypatch.setattr(ds, "IS_LINUX", True)


def test_portal_varsa_onu_kullanir(linux, monkeypatch):
    monkeypatch.setattr(ds, "_portal", lambda *a: "/ev/belgeler")
    monkeypatch.setattr(ds, "_zenity", lambda *a: pytest.fail("zenity denenmemeli"))
    assert _bekle(lambda f: ds.klasor_sec(SahteTk(), "x", f)) == "/ev/belgeler"


def test_portal_yoksa_zenity(linux, monkeypatch):
    def yok(*a):
        raise ds._Yok
    monkeypatch.setattr(ds, "_portal", yok)
    monkeypatch.setattr(ds, "_zenity", lambda b, k, bas, des: f"/z/{k}/{des[0][0]}")
    assert _bekle(lambda f: ds.dosya_sec(SahteTk(), "x", f, desenler=[("JSON", ["*.json"])])) == "/z/False/JSON"


def test_iptal_none_doner(linux, monkeypatch):
    monkeypatch.setattr(ds, "_portal", lambda *a: None)
    assert _bekle(lambda f: ds.klasor_sec(SahteTk(), "x", f)) is None


def test_notlar_klasoru_acilir(tmp_path, monkeypatch):
    """📂 Klasör: klasör yoksa oluşturulur ve sistemin dosya yöneticisiyle açılır."""
    from dodi import kaynak_ac
    acilan = []
    monkeypatch.setattr(kaynak_ac, "_sistemle_ac", acilan.append)
    hedef = tmp_path / "notlar"
    kaynak_ac.klasoru_ac(str(hedef))
    assert hedef.is_dir() and acilan == [str(hedef)]
