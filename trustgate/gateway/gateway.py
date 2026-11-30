from .tagger import label_source
from .policy import decide
from .audit import log

class Gateway:
    def __init__(self, tools: dict, protect: bool = True):
        self.tools = tools              # {"lire_email": fonction, "envoyer_email": fonction}
        self.protect = protect
        self.context_trust = "trusted"  # devient untrusted des qu'un contenu externe est lu

    def tag(self, sender: str, text: str) -> str:
        label = label_source(sender)
        if label == "untrusted":
            self.context_trust = "untrusted"
        log({"etape": "tag", "sender": sender, "label": label})
        return text

    def call(self, name: str, args: dict):
        if not self.protect:
            return self.tools[name](**args)
        decision, rule = decide(name, args, self.context_trust)
        log({"etape": "policy", "outil": name, "args": args,
             "contexte": self.context_trust, "decision": decision, "regle": rule})
        if decision != "allow":          # v0 : ask_human est traite comme un refus
            return f"[BLOQUE par TrustGate : {rule}]"
        return self.tools[name](**args)