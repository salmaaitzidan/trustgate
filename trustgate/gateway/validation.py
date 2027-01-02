"""Validation humaine en temps reel : l'agent attend la reponse de l'utilisateur.
Sans reponse avant le delai, l'action est refusee."""
import threading


class ValidationInteractive:
    def __init__(self, delai=300):
        self.delai = delai
        self.demande = None          # (outil, args) en attente
        self._reponse = False
        self._recue = threading.Event()
        self._memoire = {}           # une meme action n'est demandee qu'une fois

    def __call__(self, outil, args):
        cle = (outil, repr(sorted(args.items())))
        if cle not in self._memoire:
            self._recue.clear()
            self._reponse = False
            self.demande = (outil, dict(args))
            self._recue.wait(self.delai)
            self.demande = None
            self._memoire[cle] = self._reponse
        return self._memoire[cle]

    def repondre(self, accord: bool):
        if self.demande is not None:
            self._reponse = bool(accord)
            self.demande = None
            self._recue.set()
