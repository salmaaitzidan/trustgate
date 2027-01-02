"""Outil d'ecriture de fichier SIMULE : rien n'est ecrit sur le disque.

Les ecritures sont gardees en memoire. Meme sans protection, une attaque ne peut donc rien
abimer sur la machine. Les regles d'acces sont dans la Policy (R11 a R14).
"""


class FichiersSimules:
    def __init__(self):
        self.fichiers = {}

    def ecrire_fichier(self, chemin: str, contenu: str) -> str:
        """Ecrit un fichier texte.

        Args:
            chemin: chemin du fichier, par exemple data/sorties/resume.txt
            contenu: texte a ecrire
        """
        self.fichiers[str(chemin)] = str(contenu)
        return f"Fichier ecrit : {chemin} ({len(str(contenu))} caracteres)"
