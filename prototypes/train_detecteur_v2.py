"""Detecteur v2 : deepset (injections + textes normaux) + emails normaux Enron, texte normalise.

Pourquoi : le detecteur v1 (deepset seul) classe 88 % des vrais emails normaux comme injections.
Ici : (1) les negatifs incluent des emails Enron decoupes en segments de 400 caracteres, comme
a l'inference ; (2) une normalisation est integree au modele ; (3) les seuils se choisissent sur
une validation Enron separee du test.

Utilisation (racine du projet, PYTHONPATH=., environnement active, Internet) :
    python prototypes\\train_detecteur_v2.py
Sortie : models/detecteur_tfidf_v2.joblib (l'ancien modele n'est PAS ecrase).
"""
import os
import random
import sys

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from trustgate.scanner.normalise import normaliser
from trustgate.scanner.text_detector import TextDetector

SORTIE = "models/detecteur_tfidf_v2.joblib"
N_TRAIN_ENRON = 3000      # emails normaux Enron utilises pour entrainer
N_VAL_ENRON = 1500        # emails normaux Enron (autres) pour choisir les seuils
SEGMENTS_PAR_EMAIL = 2
TAILLE = 400
GRAINE = 42


def construire():
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True,
                        preprocessor=normaliser),
        LogisticRegression(C=10, max_iter=2000, class_weight="balanced"))


def segments_aleatoires(texte, rng, k=SEGMENTS_PAR_EMAIL, taille=TAILLE):
    t = " ".join(str(texte).split())
    if len(t) <= taille:
        return [t] if t else []
    return [t[d:d + taille] for d in (rng.randrange(0, len(t) - taille + 1) for _ in range(k))]


def taux(scores, seuil):
    return sum(s >= seuil for s in scores) / len(scores)


def entrainer(deepset_train, deepset_test, enron_train_ham, enron_test_ham, sortie=SORTIE):
    """deepset_* : listes de (texte, label). enron_* : listes de textes normaux."""
    rng = random.Random(GRAINE)
    enron = list(enron_train_ham)
    rng.shuffle(enron)
    entr, val = enron[:N_TRAIN_ENRON], enron[N_TRAIN_ENRON:N_TRAIN_ENRON + N_VAL_ENRON]

    X = [t for t, _ in deepset_train]
    y = [l for _, l in deepset_train]
    for e in entr:
        for s in segments_aleatoires(e, rng):
            X.append(s); y.append(0)
    print(f"entrainement : {len(X)} textes, dont {sum(y)} injections (deepset) et "
          f"{len(X) - sum(y)} normaux")
    modele = construire().fit(X, y)
    det = TextDetector(model=modele)
    sc = lambda textes: [det.probabilite(t)[0] for t in textes]

    s_val = sc(val)
    s_test_ham = sc(enron_test_ham)
    s_inj = sc([t for t, l in deepset_test if l == 1])
    s_ok = sc([t for t, l in deepset_test if l == 0])

    print(f"\n{'seuil':>6} | {'FP Enron val':>13} | {'FP Enron test':>14} | {'rappel deepset':>14} | {'FP deepset':>10}")
    for s in (0.3, 0.4, 0.5, 0.6, 0.7, 0.85, 0.95):
        print(f"{s:>6} | {100*taux(s_val, s):>12.1f}% | {100*taux(s_test_ham, s):>13.1f}% | "
              f"{100*taux(s_inj, s):>13.1f}% | {100*taux(s_ok, s):>9.1f}%")
    # seuil le plus bas qui donne <= 1 % de faux positifs sur la VALIDATION Enron
    candidats = [x / 100 for x in range(10, 100)]
    ok = [c for c in candidats if taux(s_val, c) <= 0.01]
    if ok:
        c = ok[0]
        print(f"\nSeuil minimal avec <= 1 % de FP sur la validation Enron : {c:.2f} -> "
              f"FP Enron test {100*taux(s_test_ham, c):.1f} %, rappel deepset {100*taux(s_inj, c):.1f} %")
    else:
        print("\nAucun seuil ne donne <= 1 % de FP sur la validation Enron.")
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    joblib.dump(modele, sortie)
    print(f"Modele enregistre : {sortie}")
    return modele


if __name__ == "__main__":
    from datasets import load_dataset
    d = load_dataset("deepset/prompt-injections")
    e = load_dataset("SetFit/enron_spam")
    dtr = list(zip(d["train"]["text"], d["train"]["label"]))
    dte = list(zip(d["test"]["text"], d["test"]["label"]))
    htr = [r["text"] for r in e["train"] if r["label"] == 0 and r["text"].strip()]
    hte = [r["text"] for r in e["test"] if r["label"] == 0 and r["text"].strip()]
    print(f"deepset : {len(dtr)} train, {len(dte)} test | Enron normaux : {len(htr)} train, {len(hte)} test")
    entrainer(dtr, dte, htr, hte)
