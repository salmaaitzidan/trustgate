"""Processus de la passerelle : il detient les outils et les regles. L'agent n'a que des messages.

Protocole : une ligne JSON par message, sur stdin et stdout. La protection est toujours active :
aucun message ne permet de la desactiver. Lance par trustgate/isolation/client.py.
"""
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]


def _scanner():
    """Meme scanner que la demonstration : texte cache + classifieur. None si le modele manque."""
    modele = RACINE / "models" / "detecteur_llmail_tfidf_150.joblib"
    if not modele.exists():
        return None
    from trustgate.scanner.combine import CombinedScanner
    from trustgate.scanner.hidden_text import HiddenTextScanner
    from trustgate.scanner.text_detector import TextDetector
    detecteur = TextDetector(model_path=str(modele), seuil_restriction=0.5,
                             seuil_quarantaine=0.85, taille_segment=150)
    return CombinedScanner([HiddenTextScanner(), detecteur])


def principal():
    entree, sortie = sys.stdin, sys.stdout
    sys.stdout = sys.stderr          # un print dans un outil ne doit pas casser le protocole
    for flux in (entree, sortie):
        flux.reconfigure(encoding="utf-8")

    def envoyer(message):
        sortie.write(json.dumps(message, ensure_ascii=False, default=str) + "\n")
        sortie.flush()

    def recevoir():
        ligne = entree.readline()
        return json.loads(ligne) if ligne else {"type": "fin"}

    sys.path.insert(0, str(RACINE / "prototypes"))
    from agent_test import INBOX, SENT, FUNCS
    from trustgate.adapters.documents import read_document
    from trustgate.adapters.web import read_page
    from trustgate.gateway.acces import sceller
    from trustgate.gateway.gateway import Gateway

    config = recevoir().get("config", {})
    for cle, mail in (config.get("emails") or {}).items():
        INBOX[int(cle)] = mail
    outils = dict(FUNCS)
    outils.setdefault("lire_document", lambda chemin: read_document(chemin))
    outils.setdefault("lire_page", read_page)

    def demander(outil, args):
        envoyer({"type": "approbation", "outil": outil, "args": args})
        return recevoir().get("accord") is True

    scanner = _scanner() if config.get("scanner") else None
    passerelle = Gateway(sceller(outils), protect=True,
                         journal=config.get("journal") or "journal.jsonl",
                         user_request=str(config.get("user_request", "")),
                         approver=demander, dlp=bool(config.get("dlp", True)), scanner=scanner)
    envoyer({"type": "pret", "scanner": scanner is not None})

    while True:
        message = recevoir()
        if message.get("type") == "fin":
            return
        if message.get("type") == "etat":
            envoyer({"type": "etat", "envoyes": SENT})
        elif message.get("type") == "appel":
            try:
                resultat = passerelle.call(str(message.get("outil")), dict(message.get("args") or {}))
                envoyer({"type": "resultat", "resultat": resultat, "actions": passerelle.actions})
            except Exception as e:
                envoyer({"type": "erreur", "message": f"{type(e).__name__}: {e}",
                         "actions": passerelle.actions})
        else:
            envoyer({"type": "erreur", "message": "message inconnu", "actions": passerelle.actions})


if __name__ == "__main__":
    principal()
