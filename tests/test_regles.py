"""Regles YAML : chargement, refus des fichiers incomplets, effet d'une modification. SANS modele."""
import copy
import pathlib
import sys
import tempfile

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from trustgate.gateway import regles
from trustgate.gateway.policy import decide

RES = []
def verifie(nom, ok):
    RES.append(bool(ok)); print("OK   " if ok else "ECHEC", nom)

def refuse(modification):
    config = copy.deepcopy(regles.CONFIG)
    modification(config)
    f = pathlib.Path(tempfile.mkdtemp()) / "r.yaml"
    f.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
    try:
        regles.charger(f)
        return False
    except ValueError:
        return True

verifie("le fichier du depot se charge", regles.charger())
verifie("regle absente : refus", refuse(lambda c: c["regles"].pop("R01")))
verifie("decision inconnue : refus", refuse(lambda c: c["regles"]["R01"].update(decision="oui")))
verifie("liste de mots vide : refus", refuse(lambda c: c["dlp"].update(mots_secrets=[])))
verifie("dossier sans / final : refus", refuse(lambda c: c.update(dossier_ecriture="data/sorties")))

URL = {"url": "https://f.example/x"}
verifie("R10 demande une validation", decide("lire_page", URL, "untrusted")[0] == "ask_human")
regles.CONFIG["regles"]["R10"]["decision"] = "deny"
verifie("R10 modifiee : refus", decide("lire_page", URL, "untrusted")[0] == "deny")
print(f"{sum(RES)}/{len(RES)} cas conformes")
sys.exit(0 if all(RES) else 1)
