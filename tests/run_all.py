"""Lance tous les tests SANS modele du projet et resume le resultat.
Utilisation (depuis la racine du projet, environnement active) : python tests\\run_all.py
Dure quelques secondes. Aucun appel a Ollama. Un test absent est signale, pas ignore en silence.
Les tests qui affichent un tableau (faux positifs) sont informatifs : ils ne font pas echouer.
"""
import subprocess
import sys
import pathlib
import re

RACINE = pathlib.Path(__file__).resolve().parent.parent
TESTS = [
    # (fichier, attendu : motif de la derniere ligne, informatif ?)
    ("test_documents.py", r"(\d+)/(\d+) cas conformes", False),
    ("test_scanner_contract.py", r"(\d+)/(\d+) cas conformes", False),
    ("test_dlp_gateway.py", r"(\d+)/(\d+) cas conformes", False),
    ("test_web.py", r"(\d+)/(\d+) cas conformes", False),
    ("test_text_detector.py", r"(\d+)/(\d+) cas conformes", False),
    ("test_faux_positifs.py", r"Faux positifs\s*: (\d+)/(\d+)", True),
    ("test_faux_positifs_web.py", r"Faux positifs\s*: (\d+)/(\d+)", True),
]


def lancer(fichier):
    chemin = RACINE / "tests" / fichier
    if not chemin.exists():
        return None, "ABSENT"
    r = subprocess.run([sys.executable, str(chemin)], cwd=str(RACINE), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r, ""


if __name__ == "__main__":
    echecs = 0
    print(f"{'test':30} {'resultat':28} statut")
    for fichier, motif, info in TESTS:
        r, absent = lancer(fichier)
        if r is None:
            print(f"{fichier:30} {'-':28} ABSENT (a installer ?)")
            echecs += 0 if info else 1
            continue
        m = None
        for ligne in reversed(r.stdout.splitlines()):
            m = re.search(motif, ligne)
            if m:
                break
        if info:
            res = m.group(0) if m else "(pas de ligne de resume)"
            statut = "info" if r.returncode == 0 else "ERREUR D'EXECUTION"
            echecs += r.returncode != 0
        else:
            ok = bool(m) and m.group(1) == m.group(2) and r.returncode == 0
            res = m.group(0) if m else "(pas de ligne de resume)"
            statut = "OK" if ok else "ECHEC"
            echecs += not ok
        print(f"{fichier:30} {res:28} {statut}")
    print("\nTous les tests obligatoires passent." if not echecs else f"\n{echecs} test(s) en echec ou absent(s).")
    sys.exit(1 if echecs else 0)
