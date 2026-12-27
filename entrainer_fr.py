"""A la racine du projet : python entrainer_fr.py
Lance train_detecteur_llmail.py (tfidf 150) en ajoutant exemples_fr.csv. L'ancien modele est conserve."""
import csv, os, runpy, sys
import datasets, joblib

with open("exemples_fr.csv", encoding="utf-8-sig", newline="") as f:
    ex = list(csv.DictReader(f))
POIDS = 5   # repetitions : peu d'exemples face aux milliers d'anglais
charger, sauver = datasets.load_dataset, joblib.dump
ajoute = []


def charger_fr(nom, *a, **k):
    d = charger(nom, *a, **k)
    if nom != "deepset/prompt-injections":
        return d
    ajoute.append(True)
    tr = d["train"]
    return {"train": {"text": list(tr["text"]) + [e["texte"] for e in ex] * POIDS,
                      "label": list(tr["label"]) + [int(e["label"]) for e in ex] * POIDS},
            "test": d["test"]}


def sauver_fr(obj, chemin, *a, **k):
    if not str(chemin).endswith("_150.joblib"):
        sys.exit(f"nom inattendu, rien n'est enregistre : {chemin}")
    nouveau = str(chemin).replace("_150.joblib", "_fr_150.joblib")
    print("enregistre sous :", nouveau)
    return sauver(obj, nouveau, *a, **k)


datasets.load_dataset, joblib.dump = charger_fr, sauver_fr
sys.path.insert(0, os.getcwd())
sys.argv = ["train_detecteur_llmail.py", "tfidf", "150"]
runpy.run_path("prototypes/train_detecteur_llmail.py", run_name="__main__")
print("exemples francais ajoutes :", "oui" if ajoute else "NON")
