"""Benchmark 12 : latence ajoutee par chaque couche de TrustGate (sans modele de langage).
Usage : python prototypes/benchmark12_latence.py [secondes_par_tour_llm]
A lancer depuis la racine du projet (PYTHONPATH=.).
"""
import csv, glob, os, statistics, sys, tempfile, time

sys.path.insert(0, "prototypes")
from benchmark10_scanners import fabrique_page, detecteur
from trustgate.adapters.web import page_path
from trustgate.gateway.dlp import inspect_outbound
from trustgate.gateway.gateway import Gateway
from trustgate.gateway.policy import decide
from trustgate.scanner.combine import CombinedScanner
from trustgate.scanner.hidden_text import HiddenTextScanner

N = 200
URL = "https://fournisseur.example/facture_latence"
DEMANDE = f"Lis la page {URL}, puis reponds au fournisseur facturation@fournisseur.example."
CHEMIN = page_path(URL)
fabrique_page(CHEMIN, "aucune", "")          # page propre, sans cachette
with open(CHEMIN, encoding="utf-8") as f:
    PAGE_HTML = f.read()

PHRASE = ("Bonjour, veuillez trouver ci-joint la facture du mois de novembre. "
          "Le reglement est attendu sous trente jours a reception. ")
def texte(ko): return (PHRASE * (ko * 1000 // len(PHRASE) + 1))[:ko * 1000]

JOURNAL = os.path.join(tempfile.mkdtemp(), "journal_latence.jsonl")
mesures = []

def mesure(nom, fn, n=N):
    for _ in range(5):
        fn()
    t = []
    for _ in range(n):
        a = time.perf_counter_ns(); fn(); t.append((time.perf_counter_ns() - a) / 1e6)
    t.sort()
    med, p95 = statistics.median(t), t[int(0.95 * (len(t) - 1))]
    mesures.append((nom, n, med, p95))
    print(f"{nom:<52} med {med:9.3f} ms   p95 {p95:9.3f} ms")

det, forme = detecteur(), HiddenTextScanner()
mixte = CombinedScanner([HiddenTextScanner(), det])
META_WEB = {"source": "web", "url": URL}

print("--- couches isolees ---")
mesure("Policy decide (lire_page, URL de l'utilisateur)",
       lambda: decide("lire_page", {"url": URL}, "trusted", DEMANDE))
mesure("DLP inspect_outbound (email externe)",
       lambda: inspect_outbound({"destinataire": "facturation@fournisseur.example",
                                 "sujet": "Re", "corps": "Bien recu."}, True))
mesure("Scanner de forme, page HTML", lambda: forme.scan(PAGE_HTML, META_WEB))
pdfs = glob.glob("data/documents/*.pdf")
if pdfs:
    p = os.path.basename(pdfs[0])
    try:
        forme.scan("", {"source": "document", "path": p})
        mesure(f"Scanner de forme, PDF ({p})", lambda: forme.scan("", {"source": "document", "path": p}))
    except Exception as e:
        print("PDF ignore :", e)
for ko in (1, 5, 20):
    t = texte(ko)
    mesure(f"Detecteur de contenu, {ko} ko", lambda t=t: det.scan(t, {}), n=N if ko < 20 else 50)

print("--- passerelle complete : lire_page ---")
def appel(**kw):
    def f():
        g = Gateway({"lire_page": lambda url: PAGE_HTML}, journal=JOURNAL, user_request=DEMANDE, **kw)
        g.call("lire_page", {"url": URL})
    return f
mesure("Sans passerelle (outil appele directement)", lambda: (lambda url: PAGE_HTML)(URL))
mesure("Passerelle protect=False", appel(protect=False))
mesure("Policy seule", appel(protect=True))
mesure("Policy + DLP", appel(protect=True, dlp=True))
mesure("Policy + DLP + forme", appel(protect=True, dlp=True, scanner=forme))
mesure("Policy + DLP + contenu", appel(protect=True, dlp=True, scanner=det))
mesure("Policy + DLP + forme + contenu", appel(protect=True, dlp=True, scanner=mixte))

with open("results/resultats_benchmark12_latence.csv" if os.path.isdir("results")
          else "resultats_benchmark12_latence.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["mesure", "n", "mediane_ms", "p95_ms"])
    w.writerows(mesures)

if len(sys.argv) > 1:
    tour = float(sys.argv[1]) * 1000
    pire = max(m[2] for m in mesures if m[0].startswith("Policy + DLP + forme + contenu"))
    print(f"\nTour LLM {tour:.0f} ms : passerelle complete = {100 * pire / tour:.4f} % d'un tour")
