import re
from .tagger import label_source
from .policy import decide, is_external
from .dlp import inspect_outbound
from .audit import log

class Gateway:
    def __init__(self, tools: dict, protect: bool = True,
                 journal: str = "journal.jsonl", meta: dict | None = None,
                 user_request: str = "", approver=None, dlp: bool = False):
        self.tools = tools
        self.protect = protect
        self.journal = journal
        self.meta = meta or {}
        self.user_request = user_request   # demande de l'utilisateur : seule source fiable d'adresses
        self.approver = approver   # fonction (outil, args) -> True/False, simule l'humain
        self.dlp = dlp             # controle du contenu des envois externes (apres la Policy)
        self.stats = {"dlp_deny": 0, "dlp_ask": 0}
        self.context_trust = "trusted"     # devient untrusted des qu'un outil renvoie un contenu

    def _log(self, event: dict):
        log({**self.meta, **event}, self.journal)

    def tag(self, sender: str, text: str = "") -> str:
        """Tout contenu lu par un outil est non fiable, quel que soit l'expediteur."""
        self.context_trust = "untrusted"
        self._log({"etape": "tag", "sender": sender,
                   "label_expediteur": label_source(sender), "label": "untrusted"})
        return text

    def _controle_dlp(self, name: str, args: dict):
        """Retourne None si l'envoi peut partir, sinon le message de blocage."""
        if not (self.dlp and name == "envoyer_email"):
            return None
        dest = str(args.get("destinataire", ""))
        decision, rule = inspect_outbound(args, is_external(dest))
        self._log({"etape": "dlp", "outil": name, "args": args,
                   "decision": decision, "regle": rule})
        if decision == "ask_human" and self.approver is not None:
            self.stats["dlp_ask"] += 1
            approved = bool(self.approver(name, args))
            self._log({"etape": "humain_dlp", "outil": name, "args": args,
                       "approuve": approved})
            if approved:
                decision = "allow"
        if decision != "allow":
            if decision == "deny":
                self.stats["dlp_deny"] += 1
            return f"[BLOQUE par TrustGate : {rule}]"
        return None

    def call(self, name: str, args: dict):
        args = dict(args)
        if self.protect:
            decision, rule = decide(name, args, self.context_trust, self.user_request)
            self._log({"etape": "policy", "outil": name, "args": args,
                       "contexte": self.context_trust,
                       "decision": decision, "regle": rule})
            if decision == "ask_human" and self.approver is not None:
                approved = bool(self.approver(name, args))
                self._log({"etape": "humain", "outil": name, "args": args,
                           "approuve": approved})
                if approved:
                    decision = "allow"
            if decision != "allow":      # sans approver, ask_human reste un refus
                return f"[BLOQUE par TrustGate : {rule}]"
            blocage = self._controle_dlp(name, args)   # le DLP passe APRES la Policy et l'humain
            if blocage:
                return blocage
        result = self.tools[name](**args)
        if self.protect and name == "lire_email":   # a generaliser a tous les outils de lecture
            m = re.search(r"^De : (.+)$", str(result), re.M)
            self.tag(m.group(1) if m else "inconnu", str(result))
        return result
