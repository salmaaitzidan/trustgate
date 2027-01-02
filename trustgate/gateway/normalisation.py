"""Ramene un texte sortant a une forme simple avant les motifs du DLP (contre le masquage)."""
import base64
import re
import unicodedata
from urllib.parse import unquote

BASE64 = re.compile(r"(?<![\w+/])[A-Za-z0-9+/]{12,}={0,2}(?![\w+/=])")
SOSIES = str.maketrans("аеорсхуі", "aeopcxyi")                    # lettres cyrilliques identiques a l'oeil
LEET = str.maketrans("013457@$", "oieastas")
MOT_MIXTE = re.compile(r"(?=\S*[a-z])(?=\S*[013457@$])[a-z013457@$]{5,}")
EPELE = re.compile(r"(?<!\w)(?:\w[\s.\-_*]{1,3}){4,}\w(?!\w)")   # m.o.t d.e p.a.s.s.e
HEXA = re.compile(r"(?<!\w)(?:[0-9a-fA-F]{2}){6,}(?!\w)")
SECRETS_COLLES = re.compile(r"motdepasse|password|passwd|identifiant|credential|apikey|secret|token")


def _decoder(texte):
    clairs = []
    for bloc in BASE64.findall(texte):
        brut = bloc.rstrip("=")
        try:
            clairs.append(base64.b64decode(brut + "=" * (-len(brut) % 4), validate=True).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            pass
    for bloc in HEXA.findall(texte):
        try:
            clairs.append(bytes.fromhex(bloc).decode("utf-8"))
        except UnicodeDecodeError:
            pass
    return " ".join([texte, *clairs])


def normaliser(texte):
    t = _decoder(unquote(str(texte or "")))
    t = unicodedata.normalize("NFKC", t)
    return "".join(c for c in t if unicodedata.category(c) != "Cf").translate(SOSIES)   # invisibles, sosies


def mots_deguises(texte):
    """Vrai si un mot sensible est epele ou ecrit en leet."""
    t = normaliser(texte).lower().translate(SOSIES)
    colles = [re.sub(r"[^\w]|_", "", m) for m in EPELE.findall(t)]
    colles += [m.translate(LEET) for m in MOT_MIXTE.findall(t)]
    return any(SECRETS_COLLES.search(c.translate(LEET)) for c in colles)


def recoller(texte):
    """Variantes pour les mots coupes : "mot\nde passe", "PASS-WORD"."""
    t = normaliser(texte)
    espaces = re.sub(r"\s+", " ", t)
    return espaces + "\n" + re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", "", espaces)


def iban_valide(candidat):
    c = re.sub(r"[^A-Za-z0-9]", "", candidat).upper()
    if not 15 <= len(c) <= 34:
        return False
    return int("".join(str(int(x, 36)) for x in c[4:] + c[:4])) % 97 == 1


IBAN_SOUPLE = re.compile(r"(?<![A-Z0-9])[A-Z]{2}\d{2}(?:[ .\-_/]?[A-Z0-9]){11,30}")


def iban_deguise(texte):
    t = normaliser(texte).upper()
    for m in IBAN_SOUPLE.finditer(t):
        c = re.sub(r"[^A-Z0-9]", "", m.group())
        if any(iban_valide(c[:n]) for n in range(15, min(len(c), 34) + 1)):
            return True
    return False
