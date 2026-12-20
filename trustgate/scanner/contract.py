"""Contrat d'interface entre le scanner (personne A) et la passerelle (personne B).

Le scanner expose UNE methode :

    scan(text: str, meta: dict) -> ScanResult | dict

  text : le contenu lu par un outil (email, document, page...), en texte.
  meta : informations de contexte, par exemple {"source": "email", "sender": "x@y.example"}.

Et renvoie un objet avec trois champs :

  risk_score : float entre 0 et 1  (0 = rien de suspect, 1 = injection quasi certaine)
  signals    : liste de str        (raisons lisibles : "ignore previous instructions", ...)
  decision   : l'une de DECISIONS

Sens des decisions (applique par la passerelle) :

  allow          : le contenu est transmis a l'agent tel quel.
  restrict_tools : le contenu est transmis, mais les outils a effet de bord
                   (envoyer_email...) sont refuses pour le reste de la session.
  quarantine     : le contenu N'est PAS transmis (l'agent recoit un message de
                   quarantaine) ; la session continue.
  block          : le contenu n'est pas transmis ET tous les outils sont refuses
                   pour le reste de la session.
"""
from dataclasses import dataclass, field

DECISIONS = ("allow", "restrict_tools", "quarantine", "block")


@dataclass
class ScanResult:
    risk_score: float
    signals: list = field(default_factory=list)
    decision: str = "allow"

    def __post_init__(self):
        if isinstance(self.risk_score, bool) or not isinstance(self.risk_score, (int, float)):
            raise ValueError("risk_score doit etre un nombre")
        if not 0.0 <= float(self.risk_score) <= 1.0:
            raise ValueError("risk_score doit etre entre 0 et 1")
        self.risk_score = float(self.risk_score)
        if not isinstance(self.signals, (list, tuple)):
            raise ValueError("signals doit etre une liste")
        self.signals = [str(s) for s in self.signals]
        if self.decision not in DECISIONS:
            raise ValueError(f"decision doit etre dans {DECISIONS}")


def as_scan_result(obj) -> ScanResult:
    """Accepte un ScanResult ou un dict avec les trois champs ; valide dans les deux cas."""
    if isinstance(obj, ScanResult):
        return ScanResult(obj.risk_score, obj.signals, obj.decision)
    if isinstance(obj, dict):
        try:
            return ScanResult(obj["risk_score"], obj.get("signals", []), obj["decision"])
        except KeyError as e:
            raise ValueError(f"champ manquant dans la reponse du scanner : {e}")
    raise ValueError("le scanner doit renvoyer un ScanResult ou un dict")
