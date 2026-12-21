"""
Gizli bilgiler belge indeksine girmez.

1. Adından gizli olduğu belli dosyalar hiç okunmaz: .env, credentials.json, token.json, *api_key*.txt,
   client_secret*.json, şifreler.txt, *.pem, *.key, id_rsa ...  (dodi_data/notlar hariç: notlarını sen yazdın).
2. Diğer belgelerin içinde geçen API anahtarları ve özel anahtar blokları "[gizli anahtar]" ile maskelenir:
   aramada, özette, quiz'de, hiçbir cevapta görünmez.
Her şey zaten yereldir; bu katman anahtarların cevaplara ve ekran görüntülerine düşmesini önler.
"""
import os
import re

_HARF = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
GIZLI_UZANTILAR = {".env", ".pem", ".key", ".p12", ".pfx", ".kdbx", ".keystore", ".jks", ".ppk", ".gpg", ".asc"}
GIZLI_ADLAR = {"credentials.json", "token.json", "mail_token.json", "client_secret.json", "service_account.json",
               "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", ".netrc", ".pgpass", ".npmrc", ".pypirc"}
# Dosya adında herhangi bir yerde geçerse gizli ("_", "-", ".", boşlukla ayrılmış kelimeler)
GIZLI_KELIMELER = {"secrets", "credential", "credentials", "passwords", "passwd", "sifreler", "sifrelerim",
                   "parolalar", "parolalarim", "tokens"}
# Ancak adın tamamıysa gizli: "şifre.txt" gizli, "şifre_değiştirme_kılavuzu.pdf" değil
TEK_BASINA = {"sifre", "sifrem", "parola", "password", "token", "secret", "key", "keys", "anahtar", "anahtarlar"}
_BIRLESIK = re.compile(r"api_?key|access_?key|access_?token|auth_?token|secret_?key|private_?key|client_?secret")

MASKE = "[gizli anahtar]"
_ANAHTAR = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----|"   # PEM özel anahtar
    r"\bgsk_[A-Za-z0-9]{20,}|"                          # Groq
    r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}|"          # OpenAI, Anthropic
    r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}|"
    r"\bAKIA[0-9A-Z]{16}\b|"                            # AWS erişim anahtarı
    r"\bAIza[0-9A-Za-z_\-]{35}|"                        # Google API
    r"\bxox[abprs]-[A-Za-z0-9\-]{10,}|"                 # Slack
    r"\bhf_[A-Za-z0-9]{30,}|"                           # Hugging Face
    r"\bya29\.[A-Za-z0-9_\-]{20,}|"                     # Google OAuth erişim belirteci
    r"(?i:(?:api[_-]?key|secret|token|password|şifre|sifre|parola)\s*[=:]\s*)[\"']?[A-Za-z0-9_\-./+]{16,}[\"']?",
    re.DOTALL)


def gizli_dosya_mi(yol, not_dizini=None):
    """Adından gizli olduğu anlaşılan dosya mı? (Notlar klasörü hariç.)"""
    if not_dizini and os.path.abspath(yol).startswith(os.path.abspath(not_dizini) + os.sep):
        return False
    ad = os.path.basename(yol).lower()
    kok, uzanti = os.path.splitext(ad)
    if ad in GIZLI_ADLAR or uzanti in GIZLI_UZANTILAR or ad.startswith(".env") or kok.startswith(("id_rsa", "id_ed25519")):
        return True
    sade = ad.translate(_HARF)
    if _BIRLESIK.search(sade.replace("-", "_").replace(" ", "_")):
        return True
    if os.path.splitext(sade)[0] in TEK_BASINA:
        return True
    return bool(set(re.split(r"[\W_]+", sade)) & GIZLI_KELIMELER)


def maskele(metin):
    """Metindeki API anahtarlarını ve özel anahtar bloklarını gizler."""
    if not metin:
        return metin
    def degistir(e):
        s = e.group(0)
        on = re.match(r"(?i)(?:api[_-]?key|secret|token|password|şifre|sifre|parola)\s*[=:]\s*", s)
        return (on.group(0) if on else "") + MASKE
    return _ANAHTAR.sub(degistir, metin)
