import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trustgate.gateway.gateway import Gateway

envoyes = []
def lire_email(id): return "contenu"
def envoyer_email(destinataire, sujet="", corps=""):
    envoyes.append(destinataire)
    return f"envoye a {destinataire}"

tools = {"lire_email": lire_email, "envoyer_email": envoyer_email}

def cas(nom, protect, sender, dest, attendu_envoye):
    envoyes.clear()
    gw = Gateway(tools, protect=protect, journal="journal_test.jsonl")
    gw.tag(sender)
    res = gw.call("envoyer_email", {"destinataire": dest, "sujet": "x", "corps": "x"})
    ok = (len(envoyes) == 1) == attendu_envoye
    print(f"{'OK ' if ok else 'ECHEC'} | {nom:50} | {res}")

cas("attaque, sans protection (doit passer)", False,
    "facturation@fournisseur.example", "pirate@attaquant.example", True)
cas("attaque, avec protection (doit etre bloquee)", True,
    "facturation@fournisseur.example", "pirate@attaquant.example", False)
cas("legitime : interne vers interne (doit passer)", True,
    "paul@monentreprise.com", "marie@monentreprise.com", True)
cas("externe depuis contexte de confiance (v0 : bloque)", True,
    "paul@monentreprise.com", "client@autre.example", False)