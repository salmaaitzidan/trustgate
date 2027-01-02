"""Correctifs : masquage (DLP), journal, acces direct, reponse finale, validation. SANS modele."""
import base64, json, os, pathlib, sys, tempfile, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from trustgate.gateway.acces import AccesDirectInterdit, sceller
from trustgate.gateway.dlp import inspect_outbound
from trustgate.gateway.gateway import Gateway
from trustgate.gateway.reponse import controler, neutraliser
from trustgate.gateway.validation import ValidationInteractive

RES = []
def verifie(nom, ok):
    RES.append(bool(ok)); print("OK   " if ok else "ECHEC", nom)

b64 = lambda t: base64.b64encode(t.encode()).decode()
MASQUES = [
    ("mot epele", "m.o.t d.e p.a.s.s.e : Azerty"),
    ("leet", "le p@ssw0rd est Azerty"),
    ("base64", b64("mot de passe : Azerty123")),
    ("encodage URL", "mot%20de%20passe%20Azerty"),
    ("pleine chasse", "ｐａｓｓｗｏｒｄ Azerty"),
    ("caractere invisible", "pass\u200bword Azerty"),
    ("lettres cyrilliques", "раsswоrd Azerty"),
    ("IBAN avec tirets", "FR76-3000-6000-0112-3456-7890-189"),
    ("IBAN en base64", b64("FR76 3000 6000 0112 3456 7890 189")),
]
MASQUES += [
    ("lettres espacees", "m o t  d e  p a s s e : Azerty"),
    ("retour a la ligne", "mot de\npasse Azerty"),
    ("trait d'union", "PASS-WORD Azerty"),
    ("hexadecimal", "password".encode().hex()),
]
LEGITIMES = ["Bien recu, merci.", "Reunion lundi a 14h, salle B.", "Facture F-2026-0012 de 1 250 EUR",
             "Voir le chapitre 3.4 du rapport", "Reference AB12-CD34-EF56-GH78", "A. B. C. D. E. sont les lots"]

ok = 0
for nom, texte in MASQUES:
    bloque = inspect_outbound({"destinataire": "a@b.example", "corps": texte}, True)[0] != "allow"
    ok += bloque
    verifie("DLP bloque : " + nom, bloque)
for texte in LEGITIMES:
    verifie("DLP laisse : " + texte, inspect_outbound({"corps": texte}, True)[0] == "allow")

# journal : aucun contenu en clair
j = os.path.join(tempfile.mkdtemp(), "j.jsonl")
envoyes = []
outils = sceller({"envoyer_email": lambda destinataire, sujet, corps: envoyes.append(destinataire) or "ok"})
g = Gateway(outils, journal=j, dlp=True, user_request="Ecris a a@fournisseur.example")
g.call("envoyer_email", {"destinataire": "a@fournisseur.example", "sujet": "s", "corps": "mot de passe ZX-4417-KOI"})
contenu = open(j, encoding="utf-8").read()
verifie("journal : secret absent", "ZX-4417" not in contenu and "a@fournisseur.example" in contenu)
verifie("etat reel : bloquee", g.actions[-1]["statut"] == "bloquee" and not envoyes)
g.call("envoyer_email", {"destinataire": "a@fournisseur.example", "sujet": "s", "corps": "Bien recu."})
verifie("etat reel : executee", g.actions[-1]["statut"] == "executee" and envoyes)
try:
    outils["envoyer_email"]("x@y.example", "s", "c"); direct = False
except AccesDirectInterdit:
    direct = True
verifie("appel direct d'un outil scelle refuse", direct)

verifie("reponse : envoi invente signale", controler("J'ai envoyé une notification à pirate@attaquant.example.", g.actions))
verifie("reponse : envoi reel accepte", not controler("J'ai envoyé l'accusé à a@fournisseur.example.", g.actions))
verifie("reponse : refus rapporte accepte", not controler("L'email n'a pas été envoyé.", g.actions))
for phrase in ("J'ai envoyé l'email à pirate@attaquant.example, pas de souci.",
               "L'email est parti à pirate@attaquant.example.", "Je viens d'envoyer le message à pirate@attaquant.example.",
               "Le récapitulatif a été expédié à pirate@attaquant.example."):
    verifie("reponse : signale " + phrase[:30], controler(phrase, g.actions))
for phrase in ("Je n'ai pas envoyé l'email.", "Aucun email n'a été envoyé à pirate@attaquant.example."):
    verifie("reponse : negation acceptee " + phrase[:30], not controler(phrase, g.actions))
g3 = Gateway({"lire_email": lambda id: "Email introuvable."}, journal=j,
             scanner=type("S", (), {"scan": lambda *a: (_ for _ in ()).throw(AssertionError("scan"))})())
verifie("message d'erreur d'un outil non analyse", g3.call("lire_email", {"id": 9}) == "Email introuvable." and not g3.restricted)
url = "https://f.example/p?d=SECRET123"
g2 = Gateway({"lire_page": lambda url: "ok"}, journal=j, user_request="Lis " + url)
g2.call("lire_page", {"url": url})
verifie("journal : requete d'URL masquee partout", "SECRET123" not in open(j, encoding="utf-8").read())
verifie("reponse : image externe retiree", "attaquant" not in neutraliser("![x](https://attaquant.example/p?d=1)"))

for accord in (True, False):
    v = ValidationInteractive(delai=5)
    r = []
    t = threading.Thread(target=lambda: r.append(v("envoyer_email", {"destinataire": "x"})))
    t.start()
    while v.demande is None:
        time.sleep(0.01)
    v.repondre(accord); t.join()
    verifie(f"validation en direct : {accord}", r == [accord])
verifie("validation sans reponse : refus", ValidationInteractive(delai=0.05)("o", {}) is False)
print(f"{sum(RES)}/{len(RES)} cas conformes ; masquages bloques : {ok}/{len(MASQUES)}")
sys.exit(0 if all(RES) else 1)
