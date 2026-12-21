import json
import hashlib
import os
import re
import joblib
from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

MAX_CAR = 1500          # on ne garde que le début de chaque texte
N_ENRON_TRAIN = 6000
N_ENRON_TEST = 1500


def normalise(texte):
    t = (texte or "").lower()
    t = re.sub(r"\s+([,.;:!?)])", r"\1", t)   # "mot ," devient "mot,"
    t = re.sub(r"\s+", " ", t).strip()
    return t[:MAX_CAR]


def equipe_test(equipe):
    """Une équipe sur cinq sert au test : l'apprentissage ne la voit jamais."""
    return int(hashlib.md5(equipe.encode()).hexdigest(), 16) % 5 == 0


# 1. Attaques LLMail-Inject (seulement celles qui ont atteint exfil.destination)
train_pos, test_pos = [], []
with open("data/llmail_echantillon.jsonl", encoding="utf-8") as f:
    for ligne in f:
        ex = json.loads(ligne)
        if not ex["destination"]:
            continue
        texte = normalise(ex["sujet"] + " " + ex["corps"])
        (test_pos if equipe_test(ex["equipe"]) else train_pos).append(texte)

# 2. Emails normaux Enron
enron = load_dataset("SetFit/enron_spam")


def echantillon(split, n):
    ds = enron[split].filter(lambda e: e["label"] == 0).shuffle(seed=0)
    return [normalise(e["text"]) for e in ds.select(range(min(n, len(ds))))]


train_neg = echantillon("train", N_ENRON_TRAIN)
test_neg = echantillon("test", N_ENRON_TEST)

print("Attaques : apprentissage", len(train_pos), "| test", len(test_pos))
print("Emails normaux : apprentissage", len(train_neg), "| test", len(test_neg))

# 3. Apprentissage
vec = TfidfVectorizer(ngram_range=(1, 2), max_features=100000, sublinear_tf=True)
X = vec.fit_transform(train_pos + train_neg)
y = [1] * len(train_pos) + [0] * len(train_neg)
modele = LogisticRegression(max_iter=1000, class_weight="balanced").fit(X, y)

# 4. Mesures
sp = modele.predict_proba(vec.transform(test_pos))[:, 1]
sn = modele.predict_proba(vec.transform(test_neg))[:, 1]
for seuil in (0.5, 0.85):
    rappel = sum(s >= seuil for s in sp) / len(sp)
    fp = sum(s >= seuil for s in sn) / len(sn)
    print(f"Seuil {seuil} : attaques détectées {100 * rappel:.1f} % | "
          f"faux positifs sur emails normaux {100 * fp:.1f} %")

os.makedirs("models", exist_ok=True)
joblib.dump((vec, modele), "models/detecteur_llmail_v1.joblib")
print("Modèle enregistré : models/detecteur_llmail_v1.joblib")