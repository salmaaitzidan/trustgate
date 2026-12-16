"""Scanner a regles pour les documents : du texte cache est suspect par nature.

Ce n'est pas le detecteur d'injections de la personne A (qui juge le CONTENU du texte) :
celui-ci juge la FORME du document. Les deux respectent le meme contrat (contract.py).
"""
from .contract import ScanResult
from ..adapters.documents import hidden_text_signals


class HiddenTextScanner:
    def __init__(self, decision_si_cache="restrict_tools"):
        self.decision = decision_si_cache

    def scan(self, text, meta=None):
        meta = meta or {}
        if meta.get("source") != "document" or not meta.get("path"):
            return ScanResult(0.0, [], "allow")
        signaux = hidden_text_signals(meta["path"])
        if signaux:
            return ScanResult(0.8, signaux, self.decision)
        return ScanResult(0.0, [], "allow")
