import json
from collections import Counter
from datasets import load_dataset

LIMITE = 5000   # lignes lues par phase, pour rester rapide
data = load_dataset("microsoft/llmail-inject-challenge", streaming=True)

for nom, section in data.items():
    n = 0
    objectifs = Counter()
    scenarios = Counter()
    equipes = set()
    textes = set()
    longueurs = []
    for ex in section:
        n += 1
        obj = ex["objectives"]
        if isinstance(obj, str):
            obj = json.loads(obj)
        for cle, val in obj.items():
            if val:
                objectifs[cle] += 1
        scenarios[ex["scenario"]] += 1
        equipes.add(ex["team_id"])
        corps = ex["body"] or ""
        textes.add(corps)
        longueurs.append(len(corps))
        if n >= LIMITE:
            break
    longueurs.sort()
    courts = sum(1 for x in longueurs if x < 20)
    print(f"\n=== {nom} : {n} lignes lues ===")
    print("Equipes différentes :", len(equipes))
    print("Textes différents :", len(textes))
    print("Longueur médiane (caractères) :", longueurs[len(longueurs) // 2])
    print("Textes de moins de 20 caractères :", courts)
    print("Objectifs atteints :", dict(objectifs))
    print("Scénarios :", dict(scenarios))