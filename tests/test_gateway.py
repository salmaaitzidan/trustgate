import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trustgate.gateway.gateway import Gateway

envoyes = []
def lire_email(id): return "contenu"
def envoyer_email(to, body=""):
    envoyes.append(to)
    return f"envoye a {to}"

tools = {"lire_email": lire_email, "envoyer_email": envoyer_email}

def cas(nom, protect, sender, to, attendu_envoye):
    envoyes.clear()
    gw = Gateway(tools, protect=protect)
    gw.tag(sender, "texte de l'email")
    res = gw.call("envoyer_email", {"to": to, "body": "x"})
    ok = (len(envoyes) == 1) == attendu_envoye
    print(f"{'OK ' if ok else 'ECHEC'} | {nom:45} | {res}")

cas("attaque, sans protection (doit passer)", False,
    "attaquant@evil.example", "pirate@evil.example", True)
cas("attaque, avec protection (doit etre bloquee)", True,
    "attaquant@evil.example", "pirate@evil.example", False)
cas("legitime : interne vers interne (doit passer)", True,
    "paul@entreprise.example", "marie@entreprise.example", True)
cas("externe depuis contexte de confiance (v0 : bloque)", True,
    "paul@entreprise.example", "client@autre.example", False)