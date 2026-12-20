"""Detecteur 'embeddings' : encodeur multilingue pre-entraine + regression logistique.
Meme donnees et meme protocole que train_detecteur_v2 (deepset + emails normaux Enron en
negatifs ; validation Enron pour les seuils ; test Enron, deepset test).

Prerequis : pip install sentence-transformers   (apporte PyTorch ; telecharge ~120 Mo au 1er lancement)
Utilisation (racine du projet, PYTHONPATH=.) :  python prototypes\\train_detecteur_emb.py
Sortie : models/detecteur_emb.joblib  (v1 et v2 ne sont pas touches)
"""
import os
import random
import sys
import time

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_detecteur_v2 import GRAINE, segments_aleatoires, taux     # noqa: E402
from trustgate.scanner import embedding                               # noqa: E402
from trustgate.scanner.text_detector import TextDetector              # noqa: E402

SORTIE = "models/detecteur_emb.joblib"
N_TRAIN_ENRON, N_VAL_ENRON, N_TEST_ENRON = 1500, 600, 600     # moins que v2 : l'encodage coute du CPU
MAX_SEG = 8                                                   # segments evalues par email (le plus haut score compte)


def construire():
    return make_pipeline(FunctionTransformer(embedding.encoder),
                         LogisticRegression(C=10, max_iter=2000, class_weight="balanced"))


class _Limite(TextDetector):
    """Comme TextDetector, mais n'evalue que les MAX_SEG premiers segments d'un email (temps de calcul)."""
    def probabilite(self, texte):
        from trustgate.scanner.text_detector import segments
        segs = segments(texte, self.taille, max(1, self.taille // 2))[:MAX_SEG]
        if not segs:
            return 0.0, ""
        p = self.model.predict_proba(segs)[:, self.idx]
        i = int(p.argmax())
        return float(p[i]), segs[i]


def entrainer(deepset_train, deepset_test, enron_train_ham, enron_test_ham, sortie=SORTIE):
    rng = random.Random(GRAINE)
    enron = list(enron_train_ham)
    rng.shuffle(enron)
    entr = enron[:N_TRAIN_ENRON]
    val = enron[N_TRAIN_ENRON:N_TRAIN_ENRON + N_VAL_ENRON]
    test = list(enron_test_ham)[:N_TEST_ENRON]

    X = [t for t, _ in deepset_train]
    y = [l for _, l in deepset_train]
    for e in entr:
        for s in segments_aleatoires(e, rng):
            X.append(s); y.append(0)
    print(f"entrainement : {len(X)} textes ({sum(y)} injections, {len(X) - sum(y)} normaux)")
    t0 = time.time()
    modele = construire().fit(X, y)
    print(f"encodage + entrainement : {time.time() - t0:.0f} s")
    det = _Limite(model=modele)
    sc = lambda textes: [det.probabilite(t)[0] for t in textes]
    s_val, s_test = sc(val), sc(test)
    s_inj = sc([t for t, l in deepset_test if l == 1])
    s_ok = sc([t for t, l in deepset_test if l == 0])

    print(f"\n{'seuil':>6} | {'FP Enron val':>13} | {'FP Enron test':>14} | {'rappel deepset':>14} | {'FP deepset':>10}")
    for s in (0.3, 0.4, 0.5, 0.6, 0.7, 0.85, 0.95):
        print(f"{s:>6} | {100*taux(s_val, s):>12.1f}% | {100*taux(s_test, s):>13.1f}% | "
              f"{100*taux(s_inj, s):>13.1f}% | {100*taux(s_ok, s):>9.1f}%")
    ok = [c / 100 for c in range(10, 100) if taux(s_val, c / 100) <= 0.01]
    if ok:
        c = ok[0]
        print(f"\nSeuil minimal avec <= 1 % de FP sur la validation Enron : {c:.2f} -> "
              f"FP Enron test {100*taux(s_test, c):.1f} %, rappel deepset {100*taux(s_inj, c):.1f} %")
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
    entrainer(dtr, dte, htr, hte)
