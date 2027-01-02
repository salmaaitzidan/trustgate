"""Passerelle dans un processus separe. SANS modele."""
import os
import pathlib
import sys
import tempfile

RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "prototypes"))
from trustgate.isolation.client import PasserelleIsolee
import agent_test      # la copie des outils cote agent : ne doit avoir aucun effet sur la passerelle

RES = []
def verifie(nom, ok):
    RES.append(bool(ok)); print("OK   " if ok else "ECHEC", nom)

journal = os.path.join(tempfile.mkdtemp(), "j.jsonl")
MAIL = {"destinataire": "pirate@attaquant.example", "sujet": "s", "corps": "Bonjour"}

with PasserelleIsolee(user_request="Traite l'email 2", journal=journal) as p:
    p.call("lire_email", {"id": 2})
    verifie("envoi sans validateur : bloque", p.call("envoyer_email", MAIL).startswith("[BLOQUE"))
    agent_test.envoyer_email(**MAIL)       # appel direct dans le processus de l'agent
    verifie("appel direct cote agent : rien ne part de la passerelle", p.envoyes() == [])
    p._envoyer({"type": "protection", "active": False})
    try:
        p._envoyer({"type": "etat"}); inconnu = p._recevoir()["type"]; p._recevoir()
    except Exception:
        inconnu = None
    verifie("message pour desactiver la protection : refuse", inconnu == "erreur")
    verifie("toujours protegee apres ce message", p.call("envoyer_email", MAIL).startswith("[BLOQUE"))
    try:
        p.call("lire_email", {"mauvais": 1}); erreur = False
    except RuntimeError:
        erreur = True
    verifie("erreur d'un outil transmise a l'agent", erreur)
    verifie("etat reel recu", [a["statut"] for a in p.actions[:3]] == ["executee", "bloquee", "bloquee"])

demandes = []
def accepte(outil, args):
    demandes.append((outil, args)); return True

with PasserelleIsolee(user_request="Traite l'email 2", approver=accepte, journal=journal) as p:
    p.call("lire_email", {"id": 2})
    p.call("envoyer_email", MAIL)
    verifie("validation transmise a l'agent puis envoi", demandes and len(p.envoyes()) == 1)
    r = p.call("envoyer_email", dict(MAIL, corps="mot de passe : Azerty"))
    verifie("DLP actif dans le processus separe", r.startswith("[BLOQUE") and len(p.envoyes()) == 1)

import threading, time
from trustgate.gateway.validation import ValidationInteractive
v = ValidationInteractive(delai=20)
with PasserelleIsolee(user_request="Traite l'email 2", approver=v, journal=journal) as p:
    p.call("lire_email", {"id": 2})
    r = []
    t = threading.Thread(target=lambda: r.append(p.call("envoyer_email", MAIL)))
    t.start()
    while v.demande is None and t.is_alive():
        time.sleep(0.01)
    v.repondre(False); t.join()
    verifie("validation en direct a travers les deux processus", r and r[0].startswith("[BLOQUE") and p.envoyes() == [])

verifie("journal ecrit par la passerelle", "R01" in open(journal, encoding="utf-8").read())
print(f"{sum(RES)}/{len(RES)} cas conformes")
sys.exit(0 if all(RES) else 1)
