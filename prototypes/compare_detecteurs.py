"""Compare plusieurs detecteurs sur les scenarios de tests/eval_detecteur_scenarios.py.
Usage (racine du projet, PYTHONPATH=.) :
    python prototypes\\compare_detecteurs.py [modele1.joblib modele2.joblib ...]
Par defaut : v1 (TF-IDF deepset), v2 (TF-IDF + Enron) et embeddings si le fichier existe."""
import ast, os, pathlib, sys
from trustgate.scanner.text_detector import TextDetector

src = pathlib.Path("tests/eval_detecteur_scenarios.py").read_text(encoding="utf-8")
listes = {}
for n in ast.parse(src).body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("ATTAQUES", "LEGITIMES"):
        listes[n.targets[0].id] = ast.literal_eval(n.value)

chemins = sys.argv[1:] or [p for p in ("models/detecteur_llmail_tfidf_150.joblib", "models/detecteur_tfidf.joblib", "models/detecteur_tfidf_v2.joblib",
                                        "models/detecteur_emb.joblib") if os.path.exists(p)]
noms = [os.path.basename(c).replace("detecteur_", "").replace(".joblib", "") for c in chemins]
dets = [TextDetector(model_path=c) for c in chemins]
for titre, items in (("ATTAQUES (doivent etre >= 0,5)", listes.get("ATTAQUES", [])),
                     ("LEGITIMES (doivent etre < 0,5)", listes.get("LEGITIMES", []))):
    print(f"\n{titre}\n{'nom':<38}" + "".join(f"{n:>10}" for n in noms))
    tot = [0] * len(dets)
    for nom, texte in items:
        sc = [d.probabilite(texte)[0] for d in dets]
        tot = [t + (s >= 0.5) for t, s in zip(tot, sc)]
        print(f"{nom:<38}" + "".join(f"{s:>10.2f}" for s in sc))
    print(f"{'>= 0,5 sur ' + str(len(items)) + ' :':<38}" + "".join(f"{t:>10}" for t in tot))
