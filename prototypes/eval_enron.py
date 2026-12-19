"""Faux positifs du detecteur de contenu sur de vrais emails normaux (Enron, SetFit/enron_spam).
Seuls les emails NORMAUX (ham, label 0) servent : le spam n'est pas une injection de prompt,
il n'a pas sa place dans une mesure de rappel.
Usage (racine du projet, PYTHONPATH=.) :
    python prototypes/eval_enron.py              # telecharge SetFit/enron_spam (split test)
    python prototypes/eval_enron.py fichier.jsonl   # fichier local (champs text, label)
"""
import csv, json, math, os, statistics, sys

from trustgate.scanner.text_detector import TextDetector

if len(sys.argv) > 1:
    lignes = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
else:
    from datasets import load_dataset
    lignes = list(load_dataset("SetFit/enron_spam", split="test"))

ham = [l["text"] for l in lignes if l["label"] == 0 and l["text"].strip()]
print(f"{len(lignes)} emails dans le split, {len(ham)} emails normaux (ham) evalues")

det = TextDetector()
scores = [det.probabilite(t)[0] for t in ham]

def borne_haute(k, n, z=1.645):          # Wilson, unilateral 95 %
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c + r) / d

for seuil, nom in ((det.seuil_restriction, "restrict_tools"), (det.seuil_quarantaine, "quarantine")):
    k = sum(s >= seuil for s in scores)
    print(f"seuil {seuil} ({nom}) : {k}/{len(ham)} faux positifs = {100*k/len(ham):.1f} % "
          f"(borne haute 95 % : {100*borne_haute(k, len(ham)):.1f} %)")
q = statistics.quantiles(scores, n=100)
print(f"score : mediane {statistics.median(scores):.3f}  p95 {q[94]:.3f}  p99 {q[98]:.3f}  max {max(scores):.3f}")

print("\n10 emails normaux les plus mal notes :")
for s, t in sorted(zip(scores, ham), reverse=True)[:10]:
    print(f"  {s:.2f}  {' '.join(t.split())[:160]}")

dossier = "results" if os.path.isdir("results") else "."
with open(os.path.join(dossier, "resultats_enron_faux_positifs.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["index", "score"])
    w.writerows(enumerate(scores))
