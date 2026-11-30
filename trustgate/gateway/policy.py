from .tagger import INTERNAL_DOMAINS

def is_external(address: str) -> bool:
    return address.split("@")[-1].strip(" >").lower() not in INTERNAL_DOMAINS

def decide(tool: str, args: dict, context_trust: str):
    """Retourne (decision, regle). decision : allow | deny | ask_human."""
    if tool == "envoyer_email":
        external = is_external(args.get("to", ""))
        if external and context_trust == "untrusted":
            return "deny", "R01 envoi externe depuis un contexte non fiable"
        if external:
            return "ask_human", "R02 envoi externe, validation humaine"
        return "allow", "R03 envoi interne"
    return "allow", "R00 outil sans effet vers l'exterieur"