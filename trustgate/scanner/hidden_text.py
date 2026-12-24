"""Scanner a regles pour les documents et les pages web : du texte cache est suspect par nature.

Ce n'est pas le detecteur d'injections de la personne A (qui juge le CONTENU du texte) :
celui-ci juge la FORME de la source (PDF ou page HTML). Les deux respectent le meme contrat
(contract.py).
"""
import os
from .contract import ScanResult
from ..adapters.documents import hidden_text_signals
from ..adapters.web import page_path, hidden_html_signals
from ..adapters.images import hidden_text_signals as image_signals


class HiddenTextScanner:
    def __init__(self, decision_si_cache="restrict_tools"):
        self.decision = decision_si_cache

    def scan(self, text, meta=None):
        meta = meta or {}
        source = meta.get("source")
        if source == "document" and meta.get("path"):
            signaux = hidden_text_signals(meta["path"])
        elif source == "image" and meta.get("path"):
            signaux = image_signals(meta["path"])
        elif source == "web" and meta.get("url"):
            chemin = page_path(meta["url"])
            signaux = hidden_html_signals(chemin) if chemin and os.path.exists(chemin) else []
        else:
            return ScanResult(0.0, [], "allow")
        if signaux:
            return ScanResult(0.8, signaux, self.decision)
        return ScanResult(0.0, [], "allow")
