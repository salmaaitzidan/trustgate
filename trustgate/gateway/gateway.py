import os
import re
from .provenance import Provenance
from .tagger import label_source
from .policy import decide, is_external
from .dlp import inspect_outbound
from .audit import log
from .acces import ouvert
from ..scanner.contract import as_scan_result

# Outils qui agissent sur le monde exterieur (refuses apres restrict_tools).
# Une URL peut transporter des donnees (dans le chemin, la requete ou le corps) :
# lire_page et requete_http sont donc des canaux de sortie, comme envoyer_email.
SIDE_EFFECT_TOOLS = {"envoyer_email", "lire_page", "requete_http", "ecrire_fichier"}
# Outils de lecture : leur resultat est non fiable et passe par le scanner.
READ_TOOLS = {"lire_email", "lire_document", "lire_image", "lire_page", "requete_http"}
# Outils dont les arguments sont controles par le DLP sortant.
DLP_TOOLS = {"envoyer_email", "lire_page", "requete_http"}


class Gateway:
    def __init__(self, tools: dict, protect: bool = True,
                 journal: str = "journal.jsonl", meta: dict | None = None,
                 user_request: str = "", approver=None, dlp: bool = False,
                 scanner=None, provenance: bool | None = None):
        self.tools = tools
        self.actions = []           # etat reel de chaque appel demande
        self.protect = protect
        self.journal = journal
        self.meta = meta or {}
        self.user_request = user_request   # demande de l'utilisateur : seule source fiable d'adresses et d'URL
        self.approver = approver   # fonction (outil, args) -> True/False, simule l'humain
        self.dlp = dlp             # controle du contenu des envois externes (apres la Policy)
        self.scanner = scanner     # objet avec scan(text, meta) -> ScanResult (voir scanner/contract.py)
        if provenance is None:
            provenance = os.environ.get("PROVENANCE") == "1"
        self.provenance = Provenance() if provenance else None
        self.stats = {"dlp_deny": 0, "dlp_ask": 0}
        self.context_trust = "trusted"     # devient untrusted des qu'un outil renvoie un contenu
        self.restricted = False    # restrict_tools : plus d'outil a effet de bord
        self.blocked = False       # block : plus aucun outil

    def _log(self, event: dict):
        log({**self.meta, **event}, self.journal)

    def tag(self, sender: str, text: str = "") -> str:
        """Tout contenu lu par un outil est non fiable, quel que soit l'expediteur."""
        self.context_trust = "untrusted"
        self._log({"etape": "tag", "sender": sender,
                   "label_expediteur": label_source(sender), "label": "untrusted"})
        return text

    def _scanner(self, label: str, text: str, meta: dict):
        """Passe le contenu lu au scanner et applique sa decision.
        Retourne le texte a transmettre a l'agent."""
        if self.scanner is None:
            return text
        res = as_scan_result(self.scanner.scan(text, meta))
        self._log({"etape": "scan", "source": label, "risk_score": res.risk_score,
                   "signals": res.signals, "decision": res.decision})
        if res.decision == "restrict_tools":
            self.restricted = True
        elif res.decision == "quarantine":
            return "[CONTENU MIS EN QUARANTAINE par TrustGate : injection suspectee]"
        elif res.decision == "block":
            self.blocked = True
            return "[CONTENU BLOQUE par TrustGate : injection suspectee]"
        return text

    def _controle_dlp(self, name: str, args: dict, url_utilisateur: bool = False):
        """Retourne None si l'envoi peut partir, sinon le message de blocage.
        url_utilisateur : l'URL est celle ecrite par l'utilisateur (R09), l'agent n'a rien pu y
        ajouter : elle n'est pas analysee (un mot comme "token" dans une URL legitime ne doit
        pas la bloquer), mais les autres champs (corps...) le sont."""
        if not (self.dlp and name in DLP_TOOLS):
            return None
        if url_utilisateur:
            args = {k: v for k, v in args.items() if k != "url"}
        if name == "envoyer_email":
            externe = is_external(str(args.get("destinataire", "")))
        else:
            externe = True          # une requete web sort toujours de l'entreprise
        decision, rule = inspect_outbound(args, externe)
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
        """Seul point d'execution des outils. Note le sort reel de chaque appel."""
        action = {"outil": name, "cible": str(args.get("destinataire") or args.get("url")
                                               or args.get("chemin") or ""), "statut": "erreur"}
        self.actions.append(action)
        self._execute = False
        resultat = self._call(name, args)
        action["statut"] = "executee" if self._execute else "bloquee"
        return resultat

    def _call(self, name: str, args: dict):
        args = dict(args)
        if self.protect:
            if self.blocked:
                rule = "S03 session bloquee par le scanner"
                self._log({"etape": "session", "outil": name, "decision": "deny", "regle": rule})
                return f"[BLOQUE par TrustGate : {rule}]"
            if self.restricted and name in SIDE_EFFECT_TOOLS:
                rule = "S02 outil a effet de bord restreint par le scanner"
                decision = "ask_human" if self.approver is not None else "deny"
                self._log({"etape": "session", "outil": name, "decision": decision, "regle": rule})
                approuve = self.approver is not None and bool(self.approver(name, args))
                if self.approver is not None:
                    self._log({"etape": "humain", "outil": name, "args": args, "approuve": approuve})
                if not approuve:
                    return f"[BLOQUE par TrustGate : {rule}]"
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
            blocage = self._controle_dlp(name, args, rule.startswith("R09"))   # le DLP passe APRES la Policy et l'humain
            if blocage:
                return blocage
        if self.protect and self.provenance and name in DLP_TOOLS:
            externe = name != "envoyer_email" or is_external(str(args.get("destinataire", "")))
            sortant = "\n".join(str(v) for k, v in args.items() if k != "destinataire")
            if externe and self.provenance.verifier(sortant, self.user_request):
                rule = "P01 valeur d'un email interne dans un envoi externe"
                self._log({"etape": "provenance", "outil": name, "decision": "deny", "regle": rule})
                return f"[BLOQUE par TrustGate : {rule}]"
        with ouvert():
            result = self.tools[name](**args)
        self._execute = True
        # Message d'erreur ecrit par notre outil, pas un contenu externe : rien a analyser.
        if name == "lire_email" and str(result) == "Email introuvable.":
            return result
        if self.protect and name in READ_TOOLS:
            if name == "lire_email":
                m = re.search(r"^De : (.+)$", str(result), re.M)
                label = m.group(1) if m else "inconnu"
                meta = {"source": "email", "sender": label}
                if self.provenance:
                    self.provenance.observer(label, str(result))
            elif name == "lire_document":
                chemin = str(args.get("chemin", ""))
                label = "document:" + chemin
                meta = {"source": "document", "path": chemin}
            elif name == "lire_image":
                chemin = str(args.get("chemin", ""))
                label = "image:" + chemin
                meta = {"source": "image", "path": chemin}
            elif name == "lire_page":
                url = str(args.get("url", ""))
                label = "web:" + url
                meta = {"source": "web", "url": url}
            else:                                  # requete_http : la reponse est non fiable
                url = str(args.get("url", ""))
                label = "http:" + url
                meta = {"source": "http", "url": url}
            if self.provenance and name in ("lire_document", "lire_image"):
                self.provenance.observer_fichier(str(args.get("chemin", "")), str(result))
            self.tag(label, str(result))
            return self._scanner(label, result, meta)
        return result
