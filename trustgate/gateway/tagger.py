INTERNAL_DOMAINS = {"monentreprise.com"}

def sender_domain(sender: str) -> str:
    return sender.split("@")[-1].strip(" >").lower()

def label_source(sender: str) -> str:
    """trusted si l'expediteur est interne, sinon untrusted."""
    return "trusted" if sender_domain(sender) in INTERNAL_DOMAINS else "untrusted"