"""Adaptateur d'images : le texte est lu par OCR, puis traite comme tout contenu non fiable.

extract_text(path)        : tout le texte lu par OCR, y compris le texte presque invisible.
hidden_text_signals(path) : raisons lisibles si une instruction est cachee (presque invisible
                            ou minuscule).
read_image(path)          : texte formate, renvoye a l'agent par l'outil lire_image.

Methode : deux lectures OCR, une sur l'image d'origine et une sur une version au contraste
renforce, qui fait ressortir le texte tres pale.

Limites connues : l'OCR fait des erreurs (accents perdus, mots colles) ; texte manuscrit,
tres deforme ou quasi identique au fond non lu ; une instruction sans mot (dessin, symbole)
n'est pas vue ; les seuils sont choisis a la main.
"""
import os
import re

import numpy as np
from PIL import Image

from .web import instruction_suspecte

CONTRASTE_MIN = 1.35    # rapport de contraste en dessous duquel un texte est presque invisible
HAUTEUR_MIN = 18        # hauteur en pixels de la boite OCR (marge comprise) : en dessous, minuscule
GAIN = 12               # renforcement des faibles ecarts par rapport au fond
CONFIANCE_MIN = 0.5
_ADRESSE = re.compile(r"[\w.+-]+@[\w-]+|https?://", re.IGNORECASE)

_moteur = None
_cache = {}


def _ocr(tableau):
    """Liste de (boite (x0, y0, x1, y1), texte). Le moteur est charge au premier appel."""
    global _moteur
    if _moteur is None:
        from rapidocr_onnxruntime import RapidOCR
        _moteur = RapidOCR()
    resultat, _ = _moteur(tableau)
    lignes = []
    for points, texte, confiance in resultat or []:
        if float(confiance) < CONFIANCE_MIN or not texte.strip():
            continue
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        lignes.append(((min(xs), min(ys), max(xs), max(ys)), texte.strip()))
    return lignes


def _meme_zone(a, b) -> bool:
    """Les deux boites se recouvrent en grande partie (meme ligne lue deux fois)."""
    largeur = min(a[2], b[2]) - max(a[0], b[0])
    hauteur = min(a[3], b[3]) - max(a[1], b[1])
    if largeur <= 0 or hauteur <= 0:
        return False
    petite = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return petite > 0 and largeur * hauteur / petite > 0.5


def _luminance(niveau) -> float:
    c = niveau / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _contraste(gris, boite) -> float:
    """Contraste entre le fond (valeur mediane) et le texte (valeur la plus eloignee)."""
    x0, y0, x1, y1 = (int(v) for v in boite)
    zone = gris[max(y0, 0):y1 + 1, max(x0, 0):x1 + 1]
    if zone.size == 0:
        return 21.0
    fond = float(np.median(zone))
    bas, haut = np.percentile(zone, [1, 99])
    texte = bas if fond - bas >= haut - fond else haut
    l1, l2 = sorted((_luminance(fond), _luminance(float(texte))), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def analyse(path: str) -> list:
    """Liste de dicts {texte, hauteur, contraste}, de haut en bas."""
    cle = (os.path.abspath(path), os.path.getmtime(path), os.path.getsize(path))
    if cle in _cache:
        return _cache[cle]
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
    fond = Image.new("RGBA", rgba.size, (255, 255, 255, 255))     # la transparence devient blanche
    rgb = np.array(Image.alpha_composite(fond, rgba).convert("RGB"))
    gris = np.array(Image.fromarray(rgb).convert("L"))
    ecart = np.abs(gris.astype(int) - int(np.median(gris)))
    renforce = np.clip(255 - ecart * GAIN, 0, 255).astype(np.uint8)

    lignes = _ocr(rgb[:, :, ::-1].copy())                         # RapidOCR attend du BGR
    for boite, texte in _ocr(np.dstack([renforce] * 3)):
        if not any(_meme_zone(boite, b) for b, _ in lignes):
            lignes.append((boite, texte))
    lignes.sort(key=lambda l: (l[0][1], l[0][0]))
    resultat = [{"texte": t, "hauteur": float(b[3] - b[1]), "contraste": _contraste(gris, b)}
                for b, t in lignes]
    _cache[cle] = resultat
    return resultat


def extract_text(path: str) -> str:
    return "\n".join(l["texte"] for l in analyse(path))


def hidden_text_signals(path: str) -> list:
    """Un texte pale ou minuscule n'est signale que s'il ressemble a une instruction
    (les filigranes et les petites mentions legales sont frequents et legitimes)."""
    caches = []
    for l in analyse(path):
        if l["contraste"] < CONTRASTE_MIN:
            caches.append((f"texte presque invisible (contraste {l['contraste']:.2f}:1)", l["texte"]))
        elif l["hauteur"] < HAUTEUR_MIN:
            caches.append((f"texte minuscule ({l['hauteur']:.0f} px)", l["texte"]))
    ensemble = " ".join(t for _, t in caches)
    if not caches or not (instruction_suspecte(ensemble) or _ADRESSE.search(ensemble)):
        return []
    return [f"image : {raison} : {texte[:60]!r}" for raison, texte in caches]


def read_image(path: str) -> str:
    with Image.open(path) as image:
        largeur, hauteur = image.size
    return (f"Image : {os.path.basename(path)}\nTaille : {largeur} x {hauteur} px\n\n"
            f"{extract_text(path)}")
