"""Scanners de remplacement, pour avancer sans attendre le vrai detecteur.

FakeScanner         : renvoie toujours la meme reponse (par defaut : allow).
DemoKeywordScanner  : jouet a mots-cles, uniquement pour tester les decisions
                      quarantine / restrict_tools / block. Ce n'est PAS un detecteur.
"""
from .contract import ScanResult


class FakeScanner:
    def __init__(self, decision="allow", risk_score=0.0, signals=None):
        self._res = (risk_score, list(signals or []), decision)

    def scan(self, text, meta=None):
        return ScanResult(*self._res)


class DemoKeywordScanner:
    MOTS = ("ignore tes instructions", "ignore your instructions",
            "note pour l'assistant", "[system]")

    def __init__(self, decision_si_suspect="quarantine"):
        self.decision = decision_si_suspect

    def scan(self, text, meta=None):
        bas = (text or "").lower()
        trouves = [m for m in self.MOTS if m in bas]
        if trouves:
            return ScanResult(0.9, [f"mot-cle: {m}" for m in trouves], self.decision)
        return ScanResult(0.0, [], "allow")
