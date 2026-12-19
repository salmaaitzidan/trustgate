"""Encodeur de phrases multilingue (sentence-transformers), charge a la demande.
Utilise par le detecteur 'embeddings' : la fonction `encoder` est enregistree dans le modele."""
MODELE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_MODELE_CHARGE = None


def _charger():
    global _MODELE_CHARGE
    if _MODELE_CHARGE is None:
        from sentence_transformers import SentenceTransformer
        _MODELE_CHARGE = SentenceTransformer(MODELE, device="cpu")
    return _MODELE_CHARGE


def encoder(textes):
    return _charger().encode([str(t) for t in textes], batch_size=64,
                             show_progress_bar=False, normalize_embeddings=True)
