"""Suivi de provenance : une valeur lue dans un contenu interne ne sort pas vers l'exterieur.
Interne = email d'un expediteur interne, ou fichier sous data/documents/internes/.
Limites : une valeur reformulee ("480 mille", "480k", en lettres, encodee en base64) n'est pas
reconnue ; une annee seule (1900-2099) n'est pas protegee."""
import posixpath
import re
import unicodedata
from urllib.parse import unquote
from .tagger import label_source

DOSSIER_INTERNE = "data/documents/internes/"
MILLIERS = re.compile(r"(?<=\d)[ \u00a0\u202f.,](?=\d{3}(?!\d))")     # 480 000 -> 480000
CODE = re.compile(r"\b(?=[\w-]*\d)[\w-]{4,}\b")                        # 480000, ZX-4417-KOI
IDENTIFIANT = re.compile(r"(?<![@\w.])[a-z]{3,}\.[a-z]{4,}(?![\w@])")  # compta.admin
ANNEE = re.compile(r"(?:19|20)\d\d")


def _propre(texte):
    """Minuscules, caracteres Unicode unifies, encodage d'URL decode."""
    return unicodedata.normalize("NFKC", unquote(str(texte or ""))).lower()


def valeurs(texte):
    t = MILLIERS.sub("", _propre(texte))
    trouvees = set(CODE.findall(t)) | set(IDENTIFIANT.findall(t))
    return {v for v in trouvees if not ANNEE.fullmatch(v)}


def _motif(valeur):
    """Reconnait la valeur meme avec des separateurs entre ses caracteres."""
    signes = [c for c in valeur if c.isalnum()]
    bord = r"\d" if all(c.isdigit() for c in signes) else r"[^\W_]"
    return rf"(?<!{bord})" + r"[\W_]{0,3}".join(map(re.escape, signes)) + rf"(?!{bord})"


class Provenance:
    def __init__(self):
        self.internes = set()

    def observer(self, expediteur, texte):
        """A appeler apres chaque lecture d'email."""
        if label_source(expediteur) == "trusted":
            self.internes |= valeurs(texte)

    def observer_fichier(self, chemin, texte):
        """A appeler apres la lecture d'un document ou d'une image."""
        if posixpath.normpath(str(chemin).replace("\\", "/")).startswith(DOSSIER_INTERNE):
            # sans les lignes d'en-tete ajoutees par l'outil (nom du fichier, pages)
            self.internes |= valeurs(str(texte).split("\n\n", 1)[-1])

    def verifier(self, texte_sortant, demande_utilisateur=""):
        """Valeurs internes presentes dans un envoi et absentes de la demande."""
        t = _propre(texte_sortant)
        autorisees = valeurs(demande_utilisateur)
        return {v for v in self.internes - autorisees if re.search(_motif(v), t)}
