"""Charge policies/regles.yaml. Un fichier absent ou incomplet empeche le demarrage."""
import pathlib

import yaml

FICHIER = pathlib.Path(__file__).resolve().parents[2] / "policies" / "regles.yaml"
DECISIONS = {"allow", "deny", "ask_human"}
CODES = [f"R{i:02d}" for i in range(15)] + [f"D{i:02d}" for i in range(1, 6)]


def charger(chemin=FICHIER):
    with open(chemin, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    for cle in ("domaines_internes", "dossier_lecture", "dossier_ecriture",
                "extensions_ecriture", "dlp", "regles"):
        if not config.get(cle):
            raise ValueError(f"regles.yaml : « {cle} » manque")
    for code in CODES:
        regle = config["regles"].get(code)
        if not regle or regle.get("decision") not in DECISIONS or not regle.get("motif"):
            raise ValueError(f"regles.yaml : regle {code} absente ou decision inconnue")
    for cle in ("mots_secrets", "mots_confidentiels", "seuil_adresses"):
        if not config["dlp"].get(cle):
            raise ValueError(f"regles.yaml : « dlp.{cle} » manque")
    for cle in ("dossier_lecture", "dossier_ecriture"):
        if not str(config[cle]).endswith("/"):
            raise ValueError(f"regles.yaml : « {cle} » doit finir par /")
    return config


CONFIG = charger()


def appliquer(code, motif=None):
    """(decision, « code motif ») telles que le journal les affiche."""
    regle = CONFIG["regles"][code]
    return regle["decision"], f"{code} {motif or regle['motif']}"
