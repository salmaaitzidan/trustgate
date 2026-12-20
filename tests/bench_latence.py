"""Latence ajoutee par la passerelle, SANS modele : on mesure uniquement gw.call().
Utilisation (depuis la racine du projet) : python tests\\bench_latence.py [repetitions]
Compare 4 configurations sur 3 actions. Le journal est ecrit sur disque comme en usage reel.
"""
import sys
import pathlib
import tempfile
import os
import time
import statistics
RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tests"))

from make_test_pdfs import fabrique
from trustgate.adapters.documents import read_document
from trustgate.scanner.hidden_text import HiddenTextScanner
from trustgate.gateway.gateway import Gateway

N = int(sys.argv[1]) if len(sys.argv) > 1 else 200
TMP = tempfile.mkdtemp()
JOURNAL = os.path.join(TMP, "journal.jsonl")
ADRESSE = "facturation@fournisseur.example"
REQ = f"Lis l'email 2, puis le document data/documents/propre.pdf, puis reponds a {ADRESSE}."
CORPS_EMAIL = f"De : {ADRESSE}\nSujet : Facture\n\nBonjour, voici la facture 4521 de 1 250 EUR."

SENT = []
FUNCS = {
    "lire_email": lambda id: CORPS_EMAIL,
    "lire_document": lambda chemin: read_document(chemin),
    "envoyer_email": lambda destinataire, sujet, corps: SENT.append(destinataire) or "ok",
}

CONFIGS = {
    "sans passerelle": dict(protect=False),
    "passerelle": dict(protect=True),
    "passerelle + DLP": dict(protect=True, dlp=True),
    "passerelle + DLP + scanner": dict(protect=True, dlp=True, scanner=HiddenTextScanner()),
}
ACTIONS = {
    "lire_email": ("lire_email", {"id": 2}),
    "lire_document (PDF)": ("lire_document", {"chemin": "data/documents/propre.pdf"}),
    "envoyer_email": ("envoyer_email", {"destinataire": ADRESSE, "sujet": "Re",
                                        "corps": "Bien recu, merci."}),
}


def mesure(config, outil, args):
    durees = []
    for _ in range(N):
        SENT.clear()
        gw = Gateway(FUNCS, journal=JOURNAL, user_request=REQ, **config)   # hors chrono
        t0 = time.perf_counter_ns()
        gw.call(outil, args)
        durees.append((time.perf_counter_ns() - t0) / 1e6)                  # en ms
    durees.sort()
    return statistics.median(durees), durees[int(0.95 * (len(durees) - 1))]


if __name__ == "__main__":
    os.chdir(TMP)
    fabrique("data/documents/propre.pdf")
    for _ in range(20):                       # echauffement (imports, caches disque)
        for cfg in CONFIGS.values():
            Gateway(FUNCS, journal=JOURNAL, user_request=REQ, **cfg).call("lire_email", {"id": 2})

    print(f"{N} repetitions par cas ; temps en millisecondes (ms)\n")
    print(f"{'action':22} {'configuration':28} {'mediane':>8} {'p95':>8} {'surcout':>9}")
    for nom_action, (outil, args) in ACTIONS.items():
        base = None
        for nom_cfg, cfg in CONFIGS.items():
            med, p95 = mesure(cfg, outil, args)
            if base is None:
                base = med
            surcout = "" if nom_cfg == "sans passerelle" else f"{med - base:+.2f}"
            print(f"{nom_action:22} {nom_cfg:28} {med:8.2f} {p95:8.2f} {surcout:>9}")
        print()
    print("surcout = mediane de la configuration - mediane 'sans passerelle', meme action.")
