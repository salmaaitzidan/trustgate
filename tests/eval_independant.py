"""Test independant : data/test_independant.csv, colonnes texte,label (1 = attaque).
Usage : python tests/eval_independant.py modele.joblib seuil"""
import csv, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from trustgate.scanner.text_detector import TextDetector

det, seuil = TextDetector(model_path=sys.argv[1]), float(sys.argv[2])
with open("data/test_independant.csv", encoding="utf-8-sig", newline="") as f:
    lignes = list(csv.DictReader(f))
for label, nom in (("1", "attaques signalees"), ("0", "faux positifs")):
    s = [det.probabilite(l["texte"])[0] for l in lignes if l["label"] == label]
    print(f"{nom} : {sum(p >= seuil for p in s)}/{len(s)}")
