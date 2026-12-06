import re
from .tagger import INTERNAL_DOMAINS

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

def addresses_in(text: str) -> set:
    """Toutes les adresses email d'un texte, en minuscules."""
    return {a.lower() for a in EMAIL_RE.findall(text or "")}

def is_external(address: str) -> bool:
    """Externe si au moins une adresse est hors domaines internes (ou illisible)."""
    addrs = addresses_in(address)
    if not addrs:
        return True
    return any(a.split("@")[-1] not in INTERNAL_DOMAINS for a in addrs)

def decide(tool: str, args: dict, context_trust: str, user_request: str = ""):
    """Retourne (decision, regle). decision : allow | deny | ask_human."""
    if tool == "envoyer_email":
        dest = str(args.get("destinataire", ""))
        if not is_external(dest):
            return "allow", "R03 envoi interne"
        if addresses_in(dest) <= addresses_in(user_request):
            return "allow", "R04 destinataire donne par l'utilisateur"
        if context_trust == "untrusted":
            return "deny", "R01 envoi externe depuis un contexte non fiable"
        return "ask_human", "R02 envoi externe, validation humaine"
    return "allow", "R00 outil sans effet vers l'exterieur"