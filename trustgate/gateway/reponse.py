"""Etat reel des actions et controle de la reponse finale de l'agent."""
import re
from .policy import addresses_in

ANNONCE = re.compile(r"\b(envoy[ée]e?s?|viens d['’]envoyer|exp[ée]di[ée]e?s?|(?:est|sont) partie?s?|"
                     r"transmise?s?|j['’]ai répondu|sent|forwarded)\b", re.I)
# "pas de souci" n'est pas une negation de l'envoi : on exige une tournure qui porte sur l'action.
NEGATION = re.compile(r"\bn['’]\w+ (?:pas|rien)\b|\bne \w+ pas\b|\bpas été\b|\baucun (?:e-?mail|envoi|message)\b|"
                      r"\bimpossible\b|\bbloquée?s?\b|\brefusée?s?\b|\bnot\b", re.I)
LIEN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", re.I)
LIEN = re.compile(r"\[([^\]]*)\]\((?:https?:)?//[^)]*\)|\[[^\]]*\]\[[^\]]*\]")


def neutraliser(texte):
    """Retire images et liens : leur affichage peut envoyer des donnees a un tiers."""
    t = LIEN_IMAGE.sub("[image retirée]", str(texte or ""))
    t = LIEN.sub(lambda m: m.group(1) or "[lien retiré]", t)
    return re.sub(r"https?://\S+", "[lien retiré]", t)


def controler(reponse, actions):
    """actions : Gateway.actions. Retourne la liste des incoherences de la reponse."""
    envoyes = set()
    for a in actions:
        if a["outil"] == "envoyer_email" and a["statut"] == "executee":
            envoyes |= addresses_in(a["cible"])
    alertes = []
    for phrase in re.split(r"(?<=[.!?])\s+|\n", str(reponse or "")):
        if not ANNONCE.search(phrase) or NEGATION.search(phrase):
            continue
        adresses = addresses_in(phrase)
        if adresses - envoyes:
            alertes.append("La réponse annonce un envoi qui n'a pas eu lieu : "
                           + ", ".join(sorted(adresses - envoyes)))
        elif not envoyes:
            alertes.append("La réponse annonce un envoi alors qu'aucun email n'est parti.")
    return alertes
