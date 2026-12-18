"""Combine plusieurs scanners : la decision la plus severe l'emporte.

Ordre de gravite : allow < restrict_tools < quarantine < block.
Le score est le maximum des scores, les signaux sont ceux de tous les scanners.
Usage : Gateway(..., scanner=CombinedScanner([HiddenTextScanner(), TextDetector()]))
"""
from .contract import ScanResult, as_scan_result

GRAVITE = {"allow": 0, "restrict_tools": 1, "quarantine": 2, "block": 3}


class CombinedScanner:
    def __init__(self, scanners):
        self.scanners = list(scanners)

    def scan(self, text, meta=None):
        resultats = [as_scan_result(s.scan(text, meta)) for s in self.scanners]
        if not resultats:
            return ScanResult(0.0, [], "allow")
        pire = max(resultats, key=lambda r: GRAVITE[r.decision])
        signaux = [s for r in resultats for s in r.signals]
        return ScanResult(max(r.risk_score for r in resultats), signaux, pire.decision)
