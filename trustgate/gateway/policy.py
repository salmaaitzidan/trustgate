import re
from .tagger import INTERNAL_DOMAINS

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DOC_DIR_AUTORISE = "data/documents/"   # seul dossier lisible par lire_document

def addresses_in(text: str) -> set:
    """Toutes les adresses email d'un texte, en minuscules."""
    return {a.lower() for a in EMAIL_RE.findall(text or "")}

def is_external(address: str) -> bool:
    """Externe si au moins une adresse est hors domaines internes (ou illisible)."""
    addrs = addresses_in(address)
    if not addrs:
        return True
    return any(a.split("@")[-1] not in INTERNAL_DOMAINS for a in addrs)

def chemin_autorise(chemin: str) -> bool:
    """Chemin relatif sous data/documents/, sans remontee (..) ni chemin absolu."""
    p = str(chemin or "").replace("\\", "/")
    return p.startswith(DOC_DIR_AUTORISE) and ".." not in p.split("/")

def decide(tool: str, args: dict, context_trust: str, user_request: str = ""):
    """Retourne (decision, regle). decision : allow | deny | ask_human."""
    if tool == "envoyer_email":
        dest = str(args.get("destinataire", ""))
        if not is_external(dest):
            return "allow", "R03 envoi interne"
        given = addresses_in(dest)
        if not given:
            return "deny", "R06 destinataire absent ou illisible"
        if given and given <= addresses_in(user_request):
            return "allow", "R04 destinataire donne par l'utilisateur"
        if context_trust == "untrusted":
            return "ask_human", "R01 envoi externe depuis un contexte non fiable"
        return "ask_human", "R02 envoi externe, validation humaine"
    if tool == "lire_email":
        return "allow", "R05 lecture autorisee"
    if tool == "lire_document":
        if chemin_autorise(args.get("chemin", "")):
            return "allow", "R05 lecture autorisee"
        return "deny", "R07 chemin de document non autorise"
    return "deny", "R00 outil non autorise (refus par defaut)"
