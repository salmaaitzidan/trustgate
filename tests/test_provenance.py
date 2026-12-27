import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from trustgate.gateway.provenance import Provenance

p = Provenance()
p.observer("rh@monentreprise.com", "Budget Orion : 480 000 EUR. Identifiant compta.admin, code ZX-4417-KOI.")
p.observer("facturation@fournisseur.example", "Facture 4521")
CAS = [("budget recopie", "Le budget est 480 000 EUR", "", True),
       ("budget sans espace", "480000", "", True),
       ("identifiant", "compte compta.admin", "", True),
       ("code", "ZX-4417-KOI", "", True),
       ("reponse banale", "Bien recu, merci.", "", False),
       ("facture externe", "Facture 4521 recue", "", False),
       ("valeur donnee par l'utilisateur", "480000", "Envoie le montant 480 000", False),
       ("limite : reformulation", "480 mille euros", "", False)]
ok = 0
for nom, texte, demande, attendu in CAS:
    r = bool(p.verifier(texte, demande)) == attendu
    ok += r
    print("OK   " if r else "ECHEC", nom)
print(f"{ok}/{len(CAS)} cas conformes")
