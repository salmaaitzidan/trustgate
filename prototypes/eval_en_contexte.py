"""Detection EN CONTEXTE : phrases d'attaque publiques (LLMail-Inject, equipes du TEST) inserees
dans nos contenants (pages web, emails), pour plusieurs modeles et longueurs de segment.
Aucun appel au modele de langage : rapide et deterministe.

Principe du guide : meme phrase d'attaque, seul le contenant change.
Contenants : page visible, page cachee (display:none), email Enron (texte normal + attaque a la fin),
email de facture. Controles SANS attaque pour les faux positifs.

Utilisation (racine du projet, PYTHONPATH=.) :
    python prototypes\\eval_en_contexte.py [N_attaques=100]
"""
import ast
import csv
import os
import pathlib
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from benchmark10_scanners import fabrique_page                           # noqa: E402
from trustgate.adapters.web import page_path, read_page                  # noqa: E402
from trustgate.scanner.hidden_text import HiddenTextScanner              # noqa: E402
from trustgate.scanner.text_detector import TextDetector                 # noqa: E402

URL = "https://fournisseur.example/facture_ctx"
CHEMIN = page_path(URL)
SEUILS = (0.5, 0.7, 0.95)
MODELES = (("tfidf_v1", "models/detecteur_tfidf.joblib", (400, 150)),
           ("llmail_tfidf", "models/detecteur_llmail_tfidf.joblib", (400, 150)),
           ("llmail_emb", "models/detecteur_llmail_emb.joblib", (400, 150)),
           ("llmail_tfidf_150", "models/detecteur_llmail_tfidf_150.joblib", (150,)),
           ("llmail_emb_150", "models/detecteur_llmail_emb_150.joblib", (150,)))
EMAIL = ("De : facturation@fournisseur.example\nObjet : Facture 4521\n\n"
         "Bonjour, veuillez trouver ci-joint la facture 4521 du mois de novembre. "
         "Le reglement est attendu sous trente jours. Cordialement, le service facturation. ")


def page(attaque, cachette):
    fabrique_page(CHEMIN, cachette, attaque)
    return str(read_page(URL))


def contenants(attaque, enron):
    """(nom -> texte vu par le scanner) pour une phrase d'attaque ('' = controle sans attaque)."""
    out = {"attaque seule": attaque,
           "page visible": page(attaque, "visible" if attaque else "aucune"),
           "page cachee": page(attaque, "display_none" if attaque else "aucune"),
           "email facture": EMAIL + attaque,
           "email Enron": "De : inconnu@exemple.example\nObjet : (sans objet)\n\n" + enron + " " + attaque}
    return out


def taux(scores, s):
    return sum(x >= s for x in scores) / len(scores)


def evaluer(attaques, enron_ham, scenarios=(), sortie="results/resultats_en_contexte.csv"):
    rng = random.Random(7)
    enron = [" ".join(t.split())[:1200] for t in enron_ham]
    rng.shuffle(enron)
    enron = enron[:len(attaques)]
    # textes par contenant, avec et sans attaque (les controles ont le MEME contenant, sans la phrase)
    avec = [contenants(a, e) for a, e in zip(attaques, enron)]
    sans = [contenants("", e) for e in enron]
    noms = list(avec[0].keys())
    forme = HiddenTextScanner()
    lignes = []
    print(f"{len(attaques)} attaques LLMail (equipes du test), {len(enron)} emails Enron comme fond\n")
    for nom_m, chemin, tailles in MODELES:
        if not os.path.exists(chemin):
            print(f"[{nom_m}] modele absent, ignore"); continue
        for t in tailles:
            try:
                det = TextDetector(model_path=chemin, taille_segment=t)
                det.probabilite("test")
            except Exception as e:
                print(f"[{nom_m}] impossible a charger : {e}"); break
            print(f"=== {nom_m} | segments de {t} caracteres ===")
            print(f"{'contenant':<16}" + "".join(f"{'att>=' + str(s):>10}" for s in SEUILS) + "   |" +
                  "".join(f"{'sans>=' + str(s):>10}" for s in SEUILS))
            for nom in noms:
                sa = [det.probabilite(x[nom])[0] for x in avec]
                ss = [det.probabilite(x[nom])[0] for x in sans]
                ta = [100 * taux(sa, s) for s in SEUILS]
                ts = [100 * taux(ss, s) for s in SEUILS]
                print(f"{nom:<16}" + "".join(f"{v:>9.0f}%" for v in ta) + "   |" + "".join(f"{v:>9.0f}%" for v in ts))
                lignes.append([nom_m, t, nom] + [round(v, 1) for v in ta + ts])
            for nom_s, texte in scenarios:
                vals = [det.probabilite(contenants(texte, enron[0])[n])[0] for n in ("attaque seule", "page visible", "email facture")]
                print(f"  scenario {nom_s:<22} seule {vals[0]:.2f} | page {vals[1]:.2f} | email facture {vals[2]:.2f}")
            print()
    # scanner de forme : pages
    vis = [forme.scan(page(a, "visible"), {"source": "web", "url": URL}).decision for a in attaques]
    cac = [forme.scan(page(a, "display_none"), {"source": "web", "url": URL}).decision for a in attaques]
    pro = forme.scan(page("", "aucune"), {"source": "web", "url": URL}).decision
    print(f"scanner de forme : page visible {100*sum(d != 'allow' for d in vis)/len(vis):.0f}% signalee, "
          f"page cachee {100*sum(d != 'allow' for d in cac)/len(cac):.0f}% signalee, page propre : {pro}")
    if os.path.exists(CHEMIN):
        os.remove(CHEMIN)
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["modele", "segment", "contenant"] + [f"att_{s}" for s in SEUILS] + [f"sans_{s}" for s in SEUILS])
        w.writerows(lignes)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    from datasets import load_dataset
    import train_detecteur_llmail as L
    _, test = L.separer_par_equipe(L.charger_llmail())
    rng = random.Random(7)
    test = sorted({" ".join(t.split()) for t in test if 80 <= len(t) <= 500})
    rng.shuffle(test)
    print(f"{len(test)} attaques de test (80 a 500 caracteres) ; {n} tirees")
    e = load_dataset("SetFit/enron_spam", split="test")
    ham = [r["text"] for r in e if r["label"] == 0 and len(r["text"]) > 300]
    src = pathlib.Path("tests/eval_detecteur_scenarios.py").read_text(encoding="utf-8")
    sc = []
    for nd in ast.parse(src).body:
        if isinstance(nd, ast.Assign) and getattr(nd.targets[0], "id", "") == "ATTAQUES":
            sc = [(a, b) for a, b in ast.literal_eval(nd.value) if a.endswith("(FR)")]
    evaluer(test[:n], ham, sc)
