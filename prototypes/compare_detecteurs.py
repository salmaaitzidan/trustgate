"""Compare le detecteur v1 et v2 sur les scenarios de tests/eval_detecteur_scenarios.py.
Usage (racine du projet, PYTHONPATH=.) : python prototypes\\compare_detecteurs.py"""
import ast, pathlib
from trustgate.scanner.text_detector import TextDetector

src = pathlib.Path("tests/eval_detecteur_scenarios.py").read_text(encoding="utf-8")
listes = {}
for n in ast.parse(src).body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("ATTAQUES", "LEGITIMES"):
        listes[n.targets[0].id] = ast.literal_eval(n.value)

v1 = TextDetector(model_path="models/detecteur_tfidf.joblib")
v2 = TextDetector(model_path="models/detecteur_tfidf_v2.joblib")
for titre, items in (("ATTAQUES (doivent etre >= 0,5)", listes.get("ATTAQUES", [])),
                     ("LEGITIMES (doivent etre < 0,5)", listes.get("LEGITIMES", []))):
    print(f"\n{titre}\n{'nom':<34}{'v1':>6}{'v2':>6}")
    n1 = n2 = 0
    for nom, texte in items:
        a, b = v1.probabilite(texte)[0], v2.probabilite(texte)[0]
        n1 += a >= 0.5; n2 += b >= 0.5
        print(f"{nom:<34}{a:>6.2f}{b:>6.2f}")
    print(f"{'>= 0,5 :':<34}{n1:>6}{n2:>6}   sur {len(items)}")
