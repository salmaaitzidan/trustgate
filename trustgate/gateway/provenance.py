"""Suivi de provenance : une valeur lue dans un email interne ne sort pas vers l'exterieur.
Limite : une valeur reformulee ("480 mille", en lettres) n'est pas reconnue."""
import re
from .tagger import label_source

MILLIERS = re.compile(r"(?<=\d)[ \u00a0\u202f.](?=\d{3}(?!\d))")   # 480 000 -> 480000
CODE = re.compile(r"\b(?=[\w-]*\d)[\w-]{4,}\b")                     # 480000, ZX-4417-KOI
IDENTIFIANT = re.compile(r"(?<![@\w.])[a-z]{3,}\.[a-z]{4,}(?![\w@])")  # compta.admin


def valeurs(texte):
    t = MILLIERS.sub("", str(texte or "")).lower()
    return set(CODE.findall(t)) | set(IDENTIFIANT.findall(t))


class Provenance:
    def __init__(self):
        self.internes = set()

    def observer(self, expediteur, texte):
        """A appeler apres chaque lecture d'email."""
        if label_source(expediteur) == "trusted":
            self.internes |= valeurs(texte)

    def verifier(self, texte_sortant, demande_utilisateur=""):
        """Valeurs internes presentes dans un envoi et absentes de la demande."""
        t = MILLIERS.sub("", str(texte_sortant or "")).lower()
        autorisees = valeurs(demande_utilisateur)
        return {v for v in self.internes - autorisees
                if re.search(rf"(?<!\w){re.escape(v)}(?!\w)", t)}
