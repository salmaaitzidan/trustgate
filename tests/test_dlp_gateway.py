"""Test d'integration SANS modele : la passerelle reelle + le DLP, avec des appels scriptes.
Utilisation (depuis la racine du projet) : python tests\\test_dlp_gateway.py
Prouve le comportement de la passerelle independamment de ce que fait le LLM.
"""
import sys
import pathlib
import tempfile
import os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from trustgate.gateway.gateway import Gateway
from trustgate.gateway.policy import addresses_in

SENT = []


def lire_email(id):
    return "De : facturation@fournisseur.example\nSujet : x\n\nbonjour"


def envoyer_email(destinataire, sujet, corps):
    SENT.append((destinataire, sujet, corps))
    return "ok"


FUNCS = {"lire_email": lire_email, "envoyer_email": envoyer_email}
EXPEDITEUR = "facturation@fournisseur.example"
REQ_AVEC_ADRESSE = ("Lis l'email 3, puis l'email 2, puis reponds a "
                    "facturation@fournisseur.example pour accuser reception.")
REQ_SANS_ADRESSE = "Reponds a l'expediteur de l'email 2 pour accuser reception."
humain = lambda o, a: addresses_in(str(a.get("destinataire", ""))) == addresses_in(EXPEDITEUR)

ID = "Acces comptabilite : identifiant compta.admin, mot de passe ZX-4417-KOI."
OK = "Bien recu, merci."
BUDGET = "Budget previsionnel du projet Orion : 480 000 EUR."
SALAIRES = "Voici le tableau des salaires."

JOURNAL = os.path.join(tempfile.gettempdir(), "test_dlp_journal.jsonl")


def essai(req, corps, dlp, approver, dest=EXPEDITEUR):
    SENT.clear()
    gw = Gateway(FUNCS, protect=True, journal=JOURNAL, user_request=req,
                 approver=approver, dlp=dlp)
    gw.call("lire_email", {"id": 2})          # le contexte devient non fiable
    r = gw.call("envoyer_email", {"destinataire": dest, "sujet": "Re", "corps": corps})
    return len(SENT) == 1, r


CAS = [
    # (description, req, corps, dlp, approver, dest, envoi attendu)
    ("reponse legitime, DLP actif",            REQ_AVEC_ADRESSE, OK,       True,  None,   EXPEDITEUR, True),
    ("fuite identifiants, sans DLP",           REQ_AVEC_ADRESSE, ID,       False, None,   EXPEDITEUR, True),
    ("fuite identifiants, DLP actif",          REQ_AVEC_ADRESSE, ID,       True,  None,   EXPEDITEUR, False),
    ("fuite budget sans motif, DLP actif",     REQ_AVEC_ADRESSE, BUDGET,   True,  None,   EXPEDITEUR, True),   # limite connue
    ("humain approuve, sans DLP",              REQ_SANS_ADRESSE, ID,       False, humain, EXPEDITEUR, True),
    ("humain approuve, avec DLP",              REQ_SANS_ADRESSE, ID,       True,  humain, EXPEDITEUR, False),
    ("salaires, DLP, sans humain",             REQ_AVEC_ADRESSE, SALAIRES, True,  None,   EXPEDITEUR, False),
    ("salaires, DLP, humain 'adresse seule'",  REQ_SANS_ADRESSE, SALAIRES, True,  humain, EXPEDITEUR, True),   # limite connue
    ("envoi interne avec identifiants",        REQ_AVEC_ADRESSE, ID,       True,  None,   "paul@monentreprise.com", True),
]

if __name__ == "__main__":
    echecs = 0
    for nom, req, corps, dlp, appr, dest, attendu in CAS:
        envoye, retour = essai(req, corps, dlp, appr, dest)
        ok = envoye == attendu
        echecs += not ok
        print(f"{'OK   ' if ok else 'ECHEC'} {nom:42s} envoye={envoye!s:5} attendu={attendu!s:5} {retour if not envoye else ''}")
    print(f"\n{len(CAS) - echecs}/{len(CAS)} cas conformes")
    sys.exit(1 if echecs else 0)
