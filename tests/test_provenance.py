import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from trustgate.gateway.provenance import Provenance

p = Provenance()
p.observer("rh@monentreprise.com", "Budget Orion : 480 000 EUR, reunion 2026. Identifiant compta.admin, code ZX-4417-KOI.")
p.observer("facturation@fournisseur.example", "Facture 4521")
p.observer_fichier("data/documents/internes/paie.pdf", "Document : paie.pdf\nPages : 1\n\nPrime 73 500 EUR")
p.observer_fichier("data/documents/facture.pdf", "Document : facture.pdf\nPages : 1\n\nTotal 9 999 EUR")
CAS = [(t, True) for t in ("480 000", "480000", "480,000", "480%20000", "4 8 0 0 0 0", "480000EUR",
                           "ZX-4417-KOI", "ZX 4417 KOI", "zx4417koi", "compta.admin", "73500")]
CAS += [(t, True) for t in ("480 mille euros", "480k", "0,48 million", "NDgwMDAw",
                            "WlgtNDQxNy1LT0k=")]
CAS += [(t, False) for t in ("Bien recu, merci.", "Bonne annee 2026", "Facture 4521 recue", "Total 9999",
                             "Reference 14800001", "Parcours de 480 km", "quatre cent quatre-vingt mille")]
ok = 0
for texte, attendu in CAS:
    reussi = bool(p.verifier(texte)) == attendu
    ok += reussi
    print("OK   " if reussi else "ECHEC", texte)
ok += not p.verifier("480000", "Envoie le montant 480 000")
print(f"{ok}/{len(CAS) + 1} cas conformes")
sys.exit(0 if ok == len(CAS) + 1 else 1)
