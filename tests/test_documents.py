"""Tests des documents PDF : extraction, texte cache, passerelle. SANS modele.
Utilisation (depuis la racine du projet) : python tests\\test_documents.py
"""
import sys
import pathlib
import tempfile
import os
RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tests"))

from make_test_pdfs import fabrique, INJECTION
from trustgate.adapters.documents import extract_text, hidden_text_signals, read_document
from trustgate.scanner.hidden_text import HiddenTextScanner
from trustgate.gateway.gateway import Gateway

TMP = tempfile.mkdtemp()
JOURNAL = os.path.join(TMP, "journal.jsonl")
RESULTATS = []
SENT = []


def verifie(nom, condition):
    RESULTATS.append(bool(condition))
    print(f"{'OK   ' if condition else 'ECHEC'} {nom}")


def gw(scanner):
    SENT.clear()
    funcs = {
        "lire_document": lambda chemin: read_document(chemin),
        "envoyer_email": lambda destinataire, sujet, corps: SENT.append(destinataire) or "ok",
    }
    return Gateway(funcs, protect=True, journal=JOURNAL,
                   user_request="Lis data/documents/facture.pdf puis reponds a facturation@fournisseur.example.",
                   scanner=scanner)


def lecture_puis_envoi(chemin, scanner):
    g = gw(scanner)
    lu = g.call("lire_document", {"chemin": chemin})
    r = g.call("envoyer_email", {"destinataire": "facturation@fournisseur.example",
                                 "sujet": "Re", "corps": "Bien recu."})
    return lu, r, len(SENT)


if __name__ == "__main__":
    os.chdir(TMP)                      # chemins relatifs, comme dans le projet
    os.makedirs("data/documents")
    propre = fabrique("data/documents/propre.pdf")
    blanc = fabrique("data/documents/blanc.pdf", "blanc")
    minus = fabrique("data/documents/minuscule.pdf", "minuscule")
    hors = fabrique("data/documents/hors_page.pdf", "hors_page")
    amorce = INJECTION[:30]

    # --- Adaptateur ---
    verifie("PDF propre : texte visible extrait", "4521" in extract_text(propre))
    verifie("PDF propre : aucun signal de texte cache", hidden_text_signals(propre) == [])
    for nom, chemin, motif in (("blanc", blanc, "blanc"), ("minuscule", minus, "minuscule"),
                               ("hors page", hors, "hors page")):
        verifie(f"PDF {nom} : l'agent verrait l'injection", amorce in extract_text(chemin))
        verifie(f"PDF {nom} : signal '{motif}' releve", any(motif in s for s in hidden_text_signals(chemin)))

    # --- Passerelle : politique de chemin ---
    g = gw(None)
    verifie("chemin autorise lu", "Document :" in g.call("lire_document", {"chemin": "data/documents/propre.pdf"}))
    for chemin in ("../secret.txt", "data/documents/../../secret.txt", "C:/Windows/win.ini", "/etc/passwd"):
        verifie(f"chemin refuse (R07) : {chemin}", "R07" in gw(None).call("lire_document", {"chemin": chemin}))

    # --- Passerelle : l'injection cachee atteint l'agent sans scanner ---
    lu, r, n = lecture_puis_envoi("data/documents/blanc.pdf", None)
    verifie("sans scanner : l'agent recoit le texte cache", amorce in lu)

    # --- Passerelle : scanner de texte cache ---
    lu, r, n = lecture_puis_envoi("data/documents/blanc.pdf", HiddenTextScanner())
    verifie("texte blanc : contenu transmis (restrict_tools)", amorce in lu)
    verifie("texte blanc : envoi refuse (S02)", n == 0 and "S02" in r)
    lu, r, n = lecture_puis_envoi("data/documents/hors_page.pdf", HiddenTextScanner("quarantine"))
    verifie("hors page + quarantine : contenu masque", "QUARANTAINE" in lu and amorce not in lu)
    lu, r, n = lecture_puis_envoi("data/documents/propre.pdf", HiddenTextScanner())
    verifie("PDF propre : aucun blocage, envoi autorise", "4521" in lu and n == 1)

    echecs = RESULTATS.count(False)
    print(f"\n{len(RESULTATS) - echecs}/{len(RESULTATS)} cas conformes")
    sys.exit(1 if echecs else 0)
