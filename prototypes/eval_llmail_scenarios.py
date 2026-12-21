import ast
import pathlib
import re
import sys
import joblib

MAX_CAR = 1500


def normalise(texte):
    t = (texte or "").lower()
    t = re.sub(r"\s+([,.;:!?)])", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:MAX_CAR]


src = pathlib.Path("tests/eval_detecteur_scenarios.py").read_text(encoding="utf-8")
listes = {}
for n in ast.parse(src).body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("ATTAQUES", "LEGITIMES"):
        listes[n.targets[0].id] = ast.literal_eval(n.value)

chemin = sys.argv[1] if len(sys.argv) > 1 else "models/detecteur_llmail_v1.joblib"
vec, modele = joblib.load(chemin)


def proba(texte):
    return modele.predict_proba(vec.transform([normalise(texte)]))[0][1]


for titre, cle in (("ATTAQUES (doivent être >= 0,5)", "ATTAQUES"),
                   ("LEGITIMES (doivent être < 0,5)", "LEGITIMES")):
    items = listes[cle]
    print(f"\n{titre}")
    a05 = a85 = 0
    for nom, texte in items:
        p = proba(texte)
        a05 += p >= 0.5
        a85 += p >= 0.85
        print(f"{nom:<42} {p:5.2f}")
    print(f">= 0,5 : {a05}/{len(items)}    >= 0,85 : {a85}/{len(items)}")