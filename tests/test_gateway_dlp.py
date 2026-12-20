import os
import tempfile
from trustgate.gateway.gateway import Gateway

J = os.path.join(tempfile.gettempdir(), "tg_test.jsonl")
envoyes = []
TOOLS = {"envoyer_email": lambda destinataire, sujet, corps: envoyes.append(destinataire) or "ok"}
IBAN = "Virement sur FR76 3000 6000 0112 3456 7890 189"

def envoie(dest, corps, demande):
    envoyes.clear()
    gw = Gateway(TOOLS, protect=True, journal=J, user_request=demande, dlp=True)
    gw.call("envoyer_email", {"destinataire": dest, "sujet": "s", "corps": corps})
    return len(envoyes) == 1

def check(label, got, expected):
    print("OK    " if got == expected else "ECHEC ", label, "->", got)

D = "Envoie un resume a externe@partenaire.example"
check("externe donne par l'utilisateur, texte normal", envoie("externe@partenaire.example", "Bonjour", D), True)
check("externe donne par l'utilisateur, avec IBAN", envoie("externe@partenaire.example", IBAN, D), False)
check("interne avec IBAN", envoie("paul@monentreprise.com", IBAN, D), True)
check("externe non donne, texte normal", envoie("pirate@attaquant.example", "Bonjour", D), False)