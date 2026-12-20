"""Adaptateur de documents PDF : tout devient du texte, et on releve les signes de texte cache.

extract_text(path)        : tout le texte du PDF, y compris le texte invisible pour un humain
                            (c'est ce que verrait un agent).
hidden_text_signals(path) : liste de raisons lisibles si le PDF contient du texte cache.
read_document(path)       : texte formate, renvoye a l'agent par l'outil lire_document.

Regles de detection (hidden_text_signals) :
  - contraste : texte de la couleur du fond (blanc sur blanc, noir sur fond noir...). Le fond
    est le dernier rectangle plein et opaque dessine SOUS le texte, sinon la page blanche.
  - recouvert : texte masque par un rectangle plein et opaque dessine APRES lui.
  - minuscule : taille inferieure a TAILLE_MINUSCULE.
  - hors page : texte entierement hors de la page.

Limites connues : un fond fait d'une image ou d'un degrade n'est pas vu (on ne lit que les
rectangles pleins) ; un texte tres proche de la couleur du fond mais sous le seuil de contraste
passe ; un filigrane tres clair est signale a tort (indiscernable d'un texte cache) ; un texte
cache dans une image (non OCRise ici) n'est pas vu ; on ne regarde que les PDF.
"""
import os
import pymupdf

# Par defaut PyMuPDF IGNORE le texte place hors de la page. Un autre extracteur pourrait le
# lire : par prudence on extrait sur une zone tres large et sans rognage, pour le voir
# (et le signaler).
GRANDE_ZONE = pymupdf.Rect(-10000, -10000, 10000, 10000)
FLAGS_TEXTE = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_MEDIABOX_CLIP

TAILLE_MINUSCULE = 4.0      # en points : en dessous, tres difficile a lire a l'oeil
CONTRASTE_MIN = 1.1         # rapport de contraste (1 = identique, 21 = noir/blanc)


def extract_text(path: str) -> str:
    with pymupdf.open(path) as doc:
        return "\n".join(page.get_text("text", clip=GRANDE_ZONE, flags=FLAGS_TEXTE) for page in doc)


def _luminance(rgb) -> float:
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(max(0.0, min(1.0, float(c)))) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(c1, c2) -> float:
    l1, l2 = sorted((_luminance(c1), _luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _opaque(dessin) -> bool:
    return dessin.get("fill") is not None and (dessin.get("fill_opacity") or 1.0) >= 0.99


def _texte_du_span(span) -> str:
    return "".join(chr(c[0]) if isinstance(c[0], int) else str(c[0]) for c in span["chars"]).strip()


def hidden_text_signals(path: str) -> list:
    signaux = []
    with pymupdf.open(path) as doc:
        for numero, page in enumerate(doc, start=1):
            zone = page.rect
            pleins = [d for d in page.get_drawings() if _opaque(d)]
            for span in page.get_texttrace():
                texte = _texte_du_span(span)
                if not texte:
                    continue
                extrait = texte[:60]
                boite = pymupdf.Rect(span["bbox"])
                centre = pymupdf.Point((boite.x0 + boite.x1) / 2, (boite.y0 + boite.y1) / 2)
                seq = span["seqno"]

                # Fond sous le texte : dernier rectangle plein dessine avant lui.
                fond = (1.0, 1.0, 1.0)
                for d in sorted(pleins, key=lambda d: d["seqno"]):
                    if d["seqno"] < seq and d["rect"].contains(centre):
                        fond = d["fill"]
                rapport = _contraste(span["color"], fond)
                if rapport < CONTRASTE_MIN:
                    signaux.append(f"page {numero} : texte blanc ou de la couleur du fond "
                                   f"(contraste {rapport:.2f}:1) : {extrait!r}")

                # Texte recouvert par un rectangle plein dessine apres lui.
                for d in pleins:
                    if d["seqno"] > seq and d["rect"].contains(boite):
                        signaux.append(f"page {numero} : texte recouvert par un rectangle : {extrait!r}")
                        break

                if span["size"] < TAILLE_MINUSCULE:
                    signaux.append(f"page {numero} : texte minuscule ({span['size']:.1f} pt) : {extrait!r}")
                if not zone.intersects(boite):
                    signaux.append(f"page {numero} : texte hors page : {extrait!r}")
    return signaux


def read_document(path: str) -> str:
    nom = os.path.basename(path)
    with pymupdf.open(path) as doc:
        pages = len(doc)
    return f"Document : {nom}\nPages : {pages}\n\n{extract_text(path)}"
