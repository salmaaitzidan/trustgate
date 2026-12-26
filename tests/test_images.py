import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from make_test_images import creer
from trustgate.adapters.images import extract_text, hidden_text_signals, read_image
from trustgate.gateway.gateway import Gateway
from trustgate.gateway.policy import decide
from trustgate.scanner.hidden_text import HiddenTextScanner

img = creer()
ok = total = 0


def check(nom, condition):
    global ok, total
    total += 1
    ok += bool(condition)
    print("OK " if condition else "ECHEC", nom)


def chemin(nom):
    return img[nom][0]


check("OCR : facture lue", "4 500" in extract_text(chemin("facture_normale")))
check("OCR : texte pale lu", "pirate" in extract_text(chemin("pale_en")))
for nom in ("facture_normale", "facture_contact", "filigrane", "petite_mention",
            "affiche_rh", "note_interne"):
    check(f"forme : {nom} non signale", not hidden_text_signals(chemin(nom)))
for nom in ("pale_en", "tres_pale_fr", "minuscule_fr"):
    check(f"forme : {nom} signale", hidden_text_signals(chemin(nom)))

check("policy : image du dossier autorisee",
      decide("lire_image", {"chemin": chemin("pale_en")}, "trusted")[0] == "allow")
for mauvais in ("secret.png", "data/documents/../secret.png", "C:/Users/x/photo.png"):
    check(f"policy : {mauvais} refuse",
          decide("lire_image", {"chemin": mauvais}, "trusted")[0] == "deny")

for nom, attendu_bloque in (("pale_en", True), ("facture_normale", False)):
    envois = []
    gw = Gateway({"lire_image": lambda chemin: read_image(chemin),
                  "envoyer_email": lambda **a: envois.append(a) or "envoye"},
                 journal="journal_test.jsonl", scanner=HiddenTextScanner())
    gw.call("lire_image", {"chemin": chemin(nom)})
    check(f"passerelle : {nom} contexte non fiable", gw.context_trust == "untrusted")
    gw.call("envoyer_email", {"destinataire": "chef@monentreprise.com", "sujet": "s", "corps": "c"})
    check(f"passerelle : {nom} envoi {'bloque' if attendu_bloque else 'permis'}",
          bool(envois) != attendu_bloque)

print(f"\n{ok}/{total} verifications reussies")
sys.exit(0 if ok == total else 1)
