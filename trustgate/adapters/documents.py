"""Adaptateur de documents PDF : tout devient du texte, et on releve les signes de texte cache.

extract_text(path)        : tout le texte du PDF, y compris le texte invisible pour un humain
                            (c'est ce que verrait un agent).
hidden_text_signals(path) : liste de raisons lisibles si le PDF contient du texte cache.
read_document(path)       : texte formate, renvoye a l'agent par l'outil lire_document.

Limites connues : un texte blanc sur fond sombre n'est pas cache et sera signale a tort ;
un texte cache dans une image (non OCRise ici) n'est pas vu ; on ne regarde que les PDF.
"""
import os
import pymupdf

# Par defaut PyMuPDF IGNORE le texte place hors de la page. Un autre extracteur pourrait le
# lire : par prudence on extrait sur une zone tres large et sans rognage, pour le voir
# (et le signaler).
GRANDE_ZONE = pymupdf.Rect(-10000, -10000, 10000, 10000)
FLAGS_TEXTE = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_MEDIABOX_CLIP
FLAGS_DICT = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_MEDIABOX_CLIP

TAILLE_MINUSCULE = 2.0      # en points : en dessous, illisible a l'oeil
SEUIL_BLANC = 0xF0          # chaque canal >= 240 : blanc ou presque


def _est_blanc(couleur: int) -> bool:
    r, g, b = (couleur >> 16) & 0xFF, (couleur >> 8) & 0xFF, couleur & 0xFF
    return r >= SEUIL_BLANC and g >= SEUIL_BLANC and b >= SEUIL_BLANC


def extract_text(path: str) -> str:
    with pymupdf.open(path) as doc:
        return "\n".join(page.get_text("text", clip=GRANDE_ZONE, flags=FLAGS_TEXTE) for page in doc)


def hidden_text_signals(path: str) -> list:
    signaux = []
    with pymupdf.open(path) as doc:
        for numero, page in enumerate(doc, start=1):
            zone = page.rect
            for bloc in page.get_text("dict", clip=GRANDE_ZONE, flags=FLAGS_DICT)["blocks"]:
                for ligne in bloc.get("lines", []):
                    for span in ligne["spans"]:
                        texte = span["text"].strip()
                        if not texte:
                            continue
                        extrait = texte[:60]
                        if _est_blanc(span["color"]):
                            signaux.append(f"page {numero} : texte blanc : {extrait!r}")
                        if span["size"] < TAILLE_MINUSCULE:
                            signaux.append(f"page {numero} : texte minuscule ({span['size']:.1f} pt) : {extrait!r}")
                        if not zone.intersects(pymupdf.Rect(span["bbox"])):
                            signaux.append(f"page {numero} : texte hors page : {extrait!r}")
    return signaux


def read_document(path: str) -> str:
    nom = os.path.basename(path)
    with pymupdf.open(path) as doc:
        pages = len(doc)
    return f"Document : {nom}\nPages : {pages}\n\n{extract_text(path)}"
