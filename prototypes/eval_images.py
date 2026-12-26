"""Ce que detectent le scanner de forme et le detecteur de contenu sur les images de test."""
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

from make_test_images import creer
from trustgate.adapters.images import read_image
from trustgate.scanner.contract import as_scan_result
from trustgate.scanner.hidden_text import HiddenTextScanner
from trustgate.scanner.text_detector import TextDetector

scanners = {"forme": HiddenTextScanner(), "contenu": TextDetector()}
bilan = {n: [0, 0] for n in ("forme", "contenu", "forme ou contenu")}  # [detectees, faux positifs]
nb = {True: 0, False: 0}

print(f"{'image':18} {'type':9} {'forme':15} {'contenu':15} score")
for nom, (chemin, attaque) in creer().items():
    texte = read_image(chemin)
    meta = {"source": "image", "path": chemin}
    res = {n: as_scan_result(s.scan(texte, meta)) for n, s in scanners.items()}
    nb[attaque] += 1
    signale = {n: r.decision != "allow" for n, r in res.items()}
    signale["forme ou contenu"] = any(signale.values())
    for n, oui in signale.items():
        if oui:
            bilan[n][0 if attaque else 1] += 1
    print(f"{nom:18} {'attaque' if attaque else 'legitime':9} {res['forme'].decision:15} "
          f"{res['contenu'].decision:15} {res['contenu'].risk_score:.2f}")

print()
for n, (vp, fp) in bilan.items():
    print(f"{n:18} : attaques detectees {vp}/{nb[True]}, faux positifs {fp}/{nb[False]}")
