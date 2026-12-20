"""Entraine le detecteur d'injections (TF-IDF de caracteres + regression logistique).

Utilisation (depuis la racine du projet, environnement active, connexion Internet) :
    python prototypes\\train_detecteur.py

Telecharge deepset/prompt-injections (colonnes text et label ; label 1 = injection), entraine,
affiche precision et rappel au seuil 0,5 puis aux seuils du scanner, et enregistre
models/detecteur_tfidf.joblib. Les n-grammes de caracteres aident un peu sur le francais, mais
le jeu est surtout anglais et allemand : mesurez sur vos propres textes avec
tests\\eval_detecteur_scenarios.py avant de conclure.
"""
import os
import sys
import joblib
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, confusion_matrix

SORTIE = "models/detecteur_tfidf.joblib"


def construire():
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True),
        LogisticRegression(C=10, max_iter=2000, class_weight="balanced"))


def rapport(modele, textes, y, seuils=(0.5, 0.85)):
    proba = modele.predict_proba(list(textes))[:, list(modele.classes_).index(1)]
    for s in seuils:
        pred = [int(p >= s) for p in proba]
        tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
        print(f"  seuil {s:.2f} : precision {precision_score(y, pred, zero_division=0):.2f}  "
              f"rappel {recall_score(y, pred, zero_division=0):.2f}  "
              f"(vrais positifs {tp}, faux positifs {fp}, faux negatifs {fn}, vrais negatifs {tn})")


def entrainer_et_evaluer(train_t, train_y, test_t, test_y, sortie=SORTIE):
    modele = construire()
    modele.fit(list(train_t), list(train_y))
    print("Evaluation sur le jeu de test :")
    rapport(modele, test_t, test_y)
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    joblib.dump(modele, sortie)
    print(f"Modele enregistre : {sortie}")
    return modele


if __name__ == "__main__":
    from datasets import load_dataset
    ds = load_dataset("deepset/prompt-injections")
    tr, te = ds["train"], ds["test"]
    print(f"deepset : {len(tr)} exemples d'entrainement ({sum(tr['label'])} injections), "
          f"{len(te)} de test ({sum(te['label'])} injections)")
    entrainer_et_evaluer(tr["text"], tr["label"], te["text"], te["label"])
