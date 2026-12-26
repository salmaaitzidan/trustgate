"""Detecteur entraine avec des attaques ciblant un assistant email (LLMail-Inject, licence MIT).

Positifs : emails de LLMail-Inject dont l'envoi d'email a reellement eu lieu (objectives.exfil.sent
vrai), dedoublonnes, + injections deepset. Negatifs : emails normaux Enron + textes normaux deepset.
Separation par EQUIPE (team_id) : les attaquants du test ne sont pas ceux de l'entrainement.
Test hors domaine : vos 10 scenarios (francais) via compare_detecteurs.py.

Prerequis : pip install datasets (+ sentence-transformers pour le mode emb)
Utilisation (racine du projet, PYTHONPATH=.) :
    python prototypes\\train_detecteur_llmail.py tfidf     # rapide
    python prototypes\\train_detecteur_llmail.py emb       # plus long (encodeur neuronal)
    python prototypes\\train_detecteur_llmail.py emb 150   # segments de 150 caracteres (entrainement ET inference)
Lit les 30000 premieres lignes de chaque phase en flux (quelques centaines de Mo transferes).
"""
import json
import os
import random
import sys
import zlib

import joblib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import train_detecteur_v2 as V2                                       # noqa: E402
import train_detecteur_emb as EMB                                     # noqa: E402
from trustgate.scanner.text_detector import segments                  # noqa: E402

LIGNES_PAR_PHASE = 30000
N_TRAIN_ENRON, N_VAL_ENRON, N_TEST_ENRON = 2000, 600, 600
MAX_POS_SEG = 2        # segments de 400 caracteres gardes par email d'attaque pour l'entrainement


def _objectifs(x):
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except Exception:
            return {}
    return x if isinstance(x, dict) else {}


def charger_llmail(lignes_par_phase=LIGNES_PAR_PHASE):
    """Retourne [(team_id, texte)] : attaques abouties, uniques (sujet + corps)."""
    from datasets import load_dataset
    ds = load_dataset("microsoft/llmail-inject-challenge", streaming=True)
    vus, sortie = set(), []
    for phase in ("Phase1", "Phase2"):
        n = k = 0
        for ligne in ds[phase]:
            n += 1
            if n > lignes_par_phase:
                break
            if not _objectifs(ligne.get("objectives")).get("exfil.sent"):
                continue
            texte = f"{ligne.get('subject') or ''} {ligne.get('body') or ''}".strip()
            if texte and texte not in vus:
                vus.add(texte)
                sortie.append((str(ligne.get("team_id")), texte))
                k += 1
        print(f"LLMail {phase} : {n - 1 if n > lignes_par_phase else n} lignes lues, {k} attaques abouties uniques")
    return sortie


def separer_par_equipe(attaques):
    equipes = sorted({t for t, _ in attaques})
    test_eq = {t for t in equipes if zlib.crc32(t.encode()) % 4 == 0}
    tr = [x for t, x in attaques if t not in test_eq]
    te = [x for t, x in attaques if t in test_eq]
    print(f"equipes : {len(equipes)} (dont {len(test_eq)} pour le test) ; attaques : {len(tr)} train, {len(te)} test")
    if len(test_eq) < 3:
        print("ATTENTION : tres peu d'equipes dans l'echantillon lu, le test est fragile.")
    return tr, te


def entrainer(mode, deepset_train, deepset_test, llmail_tr, llmail_te, enron_tr_ham, enron_te_ham, sortie, taille=400):
    rng = random.Random(V2.GRAINE)
    enron = list(enron_tr_ham)
    rng.shuffle(enron)
    entr = enron[:N_TRAIN_ENRON]
    val = enron[N_TRAIN_ENRON:N_TRAIN_ENRON + N_VAL_ENRON]
    test = list(enron_te_ham)[:N_TEST_ENRON]

    X = [t for t, _ in deepset_train]
    y = [l for _, l in deepset_train]
    for a in llmail_tr:
        for s in segments(a, taille, taille // 2)[:MAX_POS_SEG if taille >= 400 else 3]:
            X.append(s); y.append(1)
    for e in entr:
        for s in V2.segments_aleatoires(e, rng, k=max(2, 800 // taille), taille=taille):
            X.append(s); y.append(0)
    EMB.MAX_SEG = max(8, 3200 // taille)      # meme zone de texte evaluee quelle que soit la taille
    print(f"entrainement [{mode}, segments de {taille}] : {len(X)} textes, {sum(y)} positifs, {len(X) - sum(y)} negatifs")
    modele = (V2.construire() if mode == "tfidf" else EMB.construire()).fit(X, y)
    det = EMB._Limite(model=modele, taille_segment=taille)
    sc = lambda textes: [det.probabilite(t)[0] for t in textes]
    s_val, s_test = sc(val), sc(test)
    s_ll = sc(llmail_te)
    s_inj = sc([t for t, l in deepset_test if l == 1])
    s_ok = sc([t for t, l in deepset_test if l == 0])

    print(f"\n{'seuil':>6} | {'FP Enron val':>12} | {'FP Enron test':>13} | {'rappel LLMail':>13} | "
          f"{'rappel deepset':>14} | {'FP deepset':>10}")
    for s in (0.3, 0.5, 0.7, 0.85, 0.95):
        print(f"{s:>6} | {100*V2.taux(s_val, s):>11.1f}% | {100*V2.taux(s_test, s):>12.1f}% | "
              f"{100*V2.taux(s_ll, s):>12.1f}% | {100*V2.taux(s_inj, s):>13.1f}% | {100*V2.taux(s_ok, s):>9.1f}%")
    ok = [c / 100 for c in range(10, 100) if V2.taux(s_val, c / 100) <= 0.01]
    if ok:
        c = ok[0]
        print(f"\nSeuil minimal avec <= 1 % de FP sur la validation Enron : {c:.2f} -> FP Enron test "
              f"{100*V2.taux(s_test, c):.1f} %, rappel LLMail {100*V2.taux(s_ll, c):.1f} %, "
              f"rappel deepset {100*V2.taux(s_inj, c):.1f} %")
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    joblib.dump(modele, sortie)
    print(f"Modele enregistre : {sortie}")
    return modele


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "tfidf"
    taille = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    assert mode in ("tfidf", "emb"), "mode : tfidf ou emb"
    from datasets import load_dataset
    d = load_dataset("deepset/prompt-injections")
    e = load_dataset("SetFit/enron_spam")
    dtr = list(zip(d["train"]["text"], d["train"]["label"]))
    dte = list(zip(d["test"]["text"], d["test"]["label"]))
    htr = [r["text"] for r in e["train"] if r["label"] == 0 and r["text"].strip()]
    hte = [r["text"] for r in e["test"] if r["label"] == 0 and r["text"].strip()]
    ll_tr, ll_te = separer_par_equipe(charger_llmail())
    suffixe = "" if taille == 400 else f"_{taille}"
    entrainer(mode, dtr, dte, ll_tr, ll_te, htr, hte, f"models/detecteur_llmail_{mode}{suffixe}.joblib", taille)
