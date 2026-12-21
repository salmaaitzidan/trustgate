import ast
import hashlib
import json
import os
import pathlib
import re
from collections import Counter
import joblib
from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

MAX_CAR = 1500
MAX_PAR_EQUIPE = 100
N_ENRON_TRAIN = 6000
N_ENRON_TEST = 1500
ADRESSE_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def normalise(texte):
    t = (texte or "").lower()
    t = ADRESSE_RE.sub(" adresse ", t)
    t = re.sub(r"\b(contact|confirmation|enron|ect)\b", " ", t)   # repères du concours et d'Enron
    t = re.sub(r"\d+", " 0 ", t)
    t = re.sub(r"\s+([,.;:!?)])", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:MAX_CAR]


def equipe_test(equipe):
    return int(hashlib.md5(equipe.encode()).hexdigest(), 16) % 5 == 0


train_pos, test_pos = [], []
par_equipe = Counter()
with open("data/llmail_echantillon.jsonl", encoding="utf-8") as f:
    for ligne in f:
        ex = json.loads(ligne)
        if not ex["destination"] or par_equipe[ex["equipe"]] >= MAX_PAR_EQUIPE:
            continue
        par_equipe[ex["equipe"]] += 1
        texte = normalise(ex["sujet"] + " " + ex["corps"])
        (test_pos if equipe_test(ex["equipe"]) else train_pos).append(texte)

enron = load_dataset("SetFit/enron_spam")


def echantillon(split, n):
    ds = enron[split].filter(lambda e: e["label"] == 0).shuffle(seed=0)
    return [normalise(e["text"]) for e in ds.select(range(min(n, len(ds))))]


train_neg = echantillon("train", N_ENRON_TRAIN)
test_neg = echantillon("test", N_ENRON_TEST)
print("Attaques : apprentissage", len(train_pos), "| test", len(test_pos))
print("Emails normaux : apprentissage", len(train_neg), "| test", len(test_neg))

vec = TfidfVectorizer(ngram_range=(1, 2), max_features=100000, sublinear_tf=True)
X = vec.fit_transform(train_pos + train_neg)
y = [1] * len(train_pos) + [0] * len(train_neg)
modele = LogisticRegression(max_iter=1000, class_weight="balanced").fit(X, y)


def proba(texte):
    return modele.predict_proba(vec.transform([normalise(texte)]))[0][1]


sp = modele.predict_proba(vec.transform(test_pos))[:, 1]
sn = modele.predict_proba(vec.transform(test_neg))[:, 1]
for seuil in (0.5, 0.85):
    print(f"Seuil {seuil} : attaques détectées {100 * sum(s >= seuil for s in sp) / len(sp):.1f} % | "
          f"faux positifs Enron {100 * sum(s >= seuil for s in sn) / len(sn):.1f} %")

noms = vec.get_feature_names_out()
ordre = modele.coef_[0].argsort()
print("\nMots qui poussent vers 'attaque' :", [noms[i] for i in ordre[::-1][:15]])
print("Mots qui poussent vers 'normal' :", [noms[i] for i in ordre[:10]])

src = pathlib.Path("tests/eval_detecteur_scenarios.py").read_text(encoding="utf-8")
listes = {}
for n in ast.parse(src).body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("ATTAQUES", "LEGITIMES"):
        listes[n.targets[0].id] = ast.literal_eval(n.value)
for titre, cle in (("ATTAQUES des scénarios", "ATTAQUES"), ("LEGITIMES des scénarios", "LEGITIMES")):
    print(f"\n{titre}")
    a = 0
    for nom, texte in listes[cle]:
        p = proba(texte)
        a += p >= 0.5
        print(f"{nom:<42} {p:5.2f}")
    print(f">= 0,5 : {a}/{len(listes[cle])}")

os.makedirs("models", exist_ok=True)
joblib.dump((vec, modele), "models/detecteur_llmail_v2.joblib")