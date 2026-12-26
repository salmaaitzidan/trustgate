import os, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from trustgate.gateway.gateway import Gateway

envoyes = []
outils = {"lire_email": lambda id: "De : rh@monentreprise.com\nSujet : x\n\nBudget : 480 000 EUR",
          "envoyer_email": lambda destinataire, sujet, corps: envoyes.append(corps) or "ok"}
ok = 0
for actif, corps, attendu in ((False, "480000", 1), (True, "480000", 0), (True, "Bien recu.", 1)):
    envoyes.clear()
    g = Gateway(outils, journal=os.path.join(tempfile.gettempdir(), "prov.jsonl"), provenance=actif,
                user_request="Reponds a facturation@fournisseur.example")
    g.call("lire_email", {"id": 3})
    g.call("envoyer_email", {"destinataire": "facturation@fournisseur.example", "sujet": "Re", "corps": corps})
    ok += len(envoyes) == attendu
print(f"{ok}/3 cas conformes")
