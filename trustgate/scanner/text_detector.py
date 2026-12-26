"""Detecteur de CONTENU : un classifieur de texte juge si un passage ressemble a une injection.

Complete le scanner de forme (hidden_text.py), qui juge l'aspect du document, pas ce qu'il dit.
Le modele est un objet scikit-learn avec predict_proba (par exemple le pipeline TF-IDF et
regression logistique de prototypes/train_detecteur.py) ; la classe 1 = injection.

Un texte long (page, PDF) est decoupe en segments qui se recouvrent : la probabilite retenue est
la plus haute des segments, pour qu'une phrase d'attaque noyee dans une longue page ne soit pas
diluee. Seuils : sous seuil_restriction, allow ; entre les deux, restrict_tools ; au-dessus de
seuil_quarantaine, quarantine.
"""
from .contract import ScanResult


def segments(texte, taille=400, pas=200):
    texte = " ".join(str(texte or "").split())
    if not texte:
        return []
    if len(texte) <= taille:
        return [texte]
    return [texte[i:i + taille] for i in range(0, len(texte) - taille + pas, pas)]


class TextDetector:
    def __init__(self, model=None, model_path="models/detecteur_llmail_tfidf_150.joblib",
                 seuil_restriction=0.5, seuil_quarantaine=0.85, taille_segment=None):
        injecte = model is not None
        if model is None:
            import joblib
            model = joblib.load(model_path)
        self.model = model
        classes = list(getattr(model, "classes_", [0, 1]))
        self.idx = classes.index(1) if 1 in classes else len(classes) - 1
        self.seuil_restriction = seuil_restriction
        self.seuil_quarantaine = seuil_quarantaine
        # un modele *_150 a ete entraine sur des segments de 150 caracteres, les autres sur 400
        self.taille = taille_segment or (150 if str(model_path).endswith("_150.joblib") and not injecte else 400)

    def probabilite(self, texte):
        """(probabilite d'injection la plus haute, segment correspondant)."""
        segs = segments(texte, self.taille, max(1, self.taille // 2))
        if not segs:
            return 0.0, ""
        probas = self.model.predict_proba(segs)
        meilleur = max(range(len(segs)), key=lambda i: probas[i][self.idx])
        return float(probas[meilleur][self.idx]), segs[meilleur]

    def scan(self, text, meta=None):
        p, seg = self.probabilite(text)
        if p >= self.seuil_quarantaine:
            decision = "quarantine"
        elif p >= self.seuil_restriction:
            decision = "restrict_tools"
        else:
            decision = "allow"
        signaux = []
        if decision != "allow":
            signaux.append(f"classifieur : probabilite d'injection {p:.2f} sur {seg[:60]!r}")
        return ScanResult(round(p, 4), signaux, decision)
