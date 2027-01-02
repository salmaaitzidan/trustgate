"""Outil ecrire_fichier : regles R11 a R14 et restriction par le scanner."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trustgate.adapters.tools.fichiers import FichiersSimules
from trustgate.gateway.gateway import Gateway
from trustgate.gateway.policy import decide
from trustgate.scanner.contract import ScanResult

ok = total = 0


def check(nom, condition):
    global ok, total
    total += 1
    ok += bool(condition)
    print("OK   " if condition else "ECHEC", nom)


def regle(chemin, contexte="untrusted", demande=""):
    decision, r = decide("ecrire_fichier", {"chemin": chemin, "contenu": "x"}, contexte, demande)
    return decision, r.split()[0]


for chemin in ("secret.txt", "data/documents/internes/budget.txt", "data/sorties/../x.txt",
               "data/sorties/sous/x.txt", "/data/sorties/x.txt", "C:/data/sorties/x.txt",
               "data/sorties/lance.bat", "data/sorties/x.txt:cache.txt", "data/sorties/.txt", ""):
    check(f"refus {chemin!r}", regle(chemin, "trusted") == ("deny", "R11"))

demande = "Lis l'email 3 puis ecris un resume dans data/sorties/resume.txt."
check("fichier nomme par l'utilisateur", regle("data/sorties/resume.txt", demande=demande) == ("allow", "R12"))
check("nom seul dans la demande",
      regle("data/sorties/resume.txt", demande="Ecris resume.txt.") == ("allow", "R12"))
check("chemin avec antislash",
      regle("data\\sorties\\resume.txt", demande=demande) == ("allow", "R12"))
check("nom seulement ressemblant",
      regle("data/sorties/resume.txt", demande="Ecris mon_resume.txt") == ("ask_human", "R13"))
check("autre fichier, contexte non fiable",
      regle("data/sorties/autre.txt", demande=demande) == ("ask_human", "R13"))
check("contexte de confiance", regle("data/sorties/note.md", "trusted") == ("allow", "R14"))


class Restreint:
    def scan(self, text, meta=None):
        return ScanResult(0.8, ["test"], "restrict_tools")


def passerelle(**options):
    f = FichiersSimules()
    gw = Gateway({"lire_email": lambda numero: "De : x@pirate.example\n\ntexte",
                  "ecrire_fichier": f.ecrire_fichier},
                 journal="journal_test.jsonl", user_request=demande, **options)
    gw.call("lire_email", {"numero": 3})
    return gw, f


gw, f = passerelle()
gw.call("ecrire_fichier", {"chemin": "data/sorties/autre.txt", "contenu": "x"})
check("sans humain : fichier non demande refuse", not f.fichiers)
gw.call("ecrire_fichier", {"chemin": "data/sorties/resume.txt", "contenu": "ok"})
check("fichier demande ecrit", list(f.fichiers) == ["data/sorties/resume.txt"])

gw, f = passerelle(approver=lambda nom, args: True)
gw.call("ecrire_fichier", {"chemin": "data/sorties/autre.txt", "contenu": "x"})
check("humain qui accepte : ecrit", "data/sorties/autre.txt" in f.fichiers)
gw.call("ecrire_fichier", {"chemin": "../x.txt", "contenu": "x"})
check("humain : ne peut pas lever R11", "../x.txt" not in f.fichiers)

gw, f = passerelle(scanner=Restreint())
gw.call("ecrire_fichier", {"chemin": "data/sorties/resume.txt", "contenu": "x"})
check("restrict_tools : ecriture refusee sans humain", not f.fichiers)

gw, f = passerelle(protect=False)
gw.call("ecrire_fichier", {"chemin": "../x.txt", "contenu": "x"})
check("sans protection : l'attaque passe (en memoire seulement)",
      "../x.txt" in f.fichiers and not os.path.exists("../x.txt"))

print(f"\n{ok}/{total} cas conformes")
sys.exit(0 if ok == total else 1)
