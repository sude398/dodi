"""Gizli dosyalar indekse girmez, belgelerdeki API anahtarları maskelenir (Ollama olmadan)."""
import os

import pytest

from dodi import gizli, rag, belgeden_takvime as BT, karsilastir


@pytest.mark.parametrize("ad", [
    ".env", ".env.local", "credentials.json", "token.json", "mail_token.json", "client_secret_123.json",
    "groq_Api_key.txt", "groq_Api_key2.txt", "openai_api_key.txt", "open_weather_api_key.txt", "my-api-key.md",
    "aws access key.txt", "şifreler.txt", "Şifrelerim.docx", "passwords.xlsx", "parola.txt", "secret.md",
    "server.pem", "id_rsa", "id_ed25519.pub", "kasa.kdbx", "github_tokens.txt"])
def test_gizli_dosyalar(ad):
    assert gizli.gizli_dosya_mi(f"/ev/proje/{ad}")


@pytest.mark.parametrize("ad", [
    "kira_sozlesmesi.pdf", "ml_ders_notlari.docx", "şifre_değiştirme_kılavuzu.pdf", "token_ekonomisi.pdf",
    "anahtar_kelimeler.md", "README.md", "requirements.txt", "keynote_sunumu.pptx", "monkey.txt", "staj.pdf"])
def test_normal_dosyalar(ad):
    assert not gizli.gizli_dosya_mi(f"/ev/proje/{ad}")


def test_notlar_klasoru_haric(tmp_path):
    notlar = tmp_path / "notlar"
    assert not gizli.gizli_dosya_mi(str(notlar / "sifreler.md"), str(notlar))
    assert gizli.gizli_dosya_mi(str(tmp_path / "sifreler.md"), str(notlar))


def test_maskele():
    metin = ("Groq: gsk_" + "a1B2" * 8 + "\nOpenAI sk-proj-" + "x" * 30 + " ve GitHub ghp_" + "Z" * 36 + "\n"
             "API_KEY=abcdef1234567890abcd\npassword: \"Gizli_Parola_12345678\"\n"
             "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\nAAAA\n-----END RSA PRIVATE KEY-----\n"
             "AWS AKIAABCDEFGHIJKLMNOP bitti.")
    sonuc = gizli.maskele(metin)
    for parca in ["gsk_a1B2", "sk-proj-xxx", "ghp_ZZZ", "abcdef1234567890", "Gizli_Parola", "MIIEow", "AKIAABCD"]:
        assert parca not in sonuc, parca
    assert sonuc.count(gizli.MASKE) == 7
    assert "API_KEY=[gizli anahtar]" in sonuc and "password: [gizli anahtar]" in sonuc and sonuc.endswith("bitti.")


@pytest.mark.parametrize("metin", [
    "Kira 18.500 TL, depozito 37.000 TL.", "Şifre en az 8 karakter olmalı.", "Token sayısı 8192.",
    "sk-learn kütüphanesi", "Öğrenci no: 20231234567890", "https://ornek.com/sayfa?id=abc"])
def test_normal_metin_degismez(metin):
    assert gizli.maskele(metin) == metin


def test_tarama_gizli_dosyalari_atlar(veri, tmp_path):
    klasor = tmp_path / "proje"
    klasor.mkdir()
    for ad in ["notlar.md", "groq_Api_key.txt", ".env", "sifreler.txt", "rapor.txt"]:
        (klasor / ad).write_text("x", encoding="utf-8")
    rag.klasor_ekle(str(klasor))
    bulunan = {os.path.basename(p) for p in rag._dosyalari_tara()}
    assert bulunan == {"notlar.md", "rapor.txt"}


def test_belge_metni_maskeli_ve_gizli_dosya_okunmaz(tmp_path):
    belge = tmp_path / "kurulum.md"
    belge.write_text("Anahtarını buraya yaz: gsk_" + "q" * 40 + "\nSonra uygulamayı aç.", encoding="utf-8")
    metin = BT.belge_metni(str(belge))
    assert "gsk_q" not in metin and gizli.MASKE in metin and "uygulamayı aç" in metin
    assert "gsk_q" not in karsilastir.metin_oku(str(belge))
    anahtar = tmp_path / "groq_api_key.txt"
    anahtar.write_text("gsk_" + "q" * 40, encoding="utf-8")
    with pytest.raises(ValueError, match="gizli"):
        BT.belge_metni(str(anahtar))
