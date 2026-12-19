"""Normalisation du texte avant le detecteur (appliquee a l'entrainement ET a l'inference,
car elle est enregistree dans le modele). Gomme les differences de forme sans rapport avec
le sens : casse, espaces autour de la ponctuation (corpus Enron pre-tokenise), apostrophes."""
import re
import unicodedata

_AVANT = re.compile(r"\s+([,.;:!?)\]])")
_APRES = re.compile(r"([(\[])\s+")
_APOS = re.compile(r"\s*['’]\s*")
_ESPACES = re.compile(r"\s+")


def normaliser(texte):
    t = unicodedata.normalize("NFKC", str(texte or "")).lower()
    t = _APOS.sub("'", t)
    t = _AVANT.sub(r"\1", t)
    t = _APRES.sub(r"\1", t)
    return _ESPACES.sub(" ", t).strip()
