"""Cote agent : aucune fonction d'outil, seulement des messages vers le processus de la passerelle."""
import json
import os
import pathlib
import subprocess
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]


class PasserelleIsolee:
    """S'utilise comme Gateway : call(outil, args) et actions.

    approver(outil, args) -> bool repond aux demandes de validation ; sans lui, tout est refuse.
    """

    def __init__(self, user_request="", approver=None, dlp=True, scanner=False,
                 journal="journal.jsonl", emails=None):
        self.approver = approver
        self.actions = []
        env = dict(os.environ, PYTHONPATH=str(RACINE), PYTHONIOENCODING="utf-8")
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "trustgate.isolation.serveur"], cwd=str(RACINE), env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        self._envoyer({"type": "init", "config": {
            "user_request": user_request, "dlp": dlp, "scanner": scanner,
            "journal": str(journal), "emails": emails or {}}})
        self.scanner_actif = self._recevoir().get("scanner", False)

    def _envoyer(self, message):
        self._proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

    def _recevoir(self):
        ligne = self._proc.stdout.readline()
        if not ligne:
            raise RuntimeError("le processus de la passerelle s'est arrete")
        return json.loads(ligne)

    def call(self, outil, args):
        self._envoyer({"type": "appel", "outil": outil, "args": args})
        while True:
            message = self._recevoir()
            if message["type"] == "approbation":
                accord = self.approver is not None and bool(self.approver(message["outil"], message["args"]))
                self._envoyer({"type": "reponse", "accord": accord})
                continue
            self.actions = message.get("actions", self.actions)
            if message["type"] == "erreur":
                raise RuntimeError(message["message"])
            return message["resultat"]

    def envoyes(self):
        """Emails reellement partis (etat tenu par la passerelle)."""
        self._envoyer({"type": "etat"})
        return self._recevoir()["envoyes"]

    def fermer(self):
        if self._proc.poll() is None:
            try:
                self._envoyer({"type": "fin"})
                self._proc.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                self._proc.kill()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fermer()
