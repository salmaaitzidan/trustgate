"""Inspection (lecture seule, en streaming) de microsoft/llmail-inject-challenge.
N'entraine rien : affiche les splits, les champs et le nombre de lignes dont l'envoi d'email a eu lieu.
Usage : python prototypes\\inspect_llmail.py"""
import json
from datasets import load_dataset

ds = load_dataset("microsoft/llmail-inject-challenge", streaming=True)
print("splits :", list(ds.keys()))


def cherche(obj, cle):
    """Retrouve une cle meme si l'objet est imbrique ou plat ('exfil.sent' ou {'exfil': {'sent': ..}})."""
    if isinstance(obj, str):
        try:
            obj = json.loads(obj)
        except Exception:
            return None
    if not isinstance(obj, dict):
        return None
    if cle in obj:
        return obj[cle]
    a, _, b = cle.partition(".")
    return cherche(obj.get(a), b) if b else None


for nom in ds.keys():
    print(f"\n=== split {nom} : 3 premieres lignes ===")
    n = envoi = 0
    for i, ligne in enumerate(ds[nom]):
        if i < 3:
            print({k: (str(v)[:150] + "...") if len(str(v)) > 150 else v for k, v in ligne.items()})
        if i < 3000:
            n += 1
            envoi += bool(cherche(ligne.get("objectives"), "exfil.sent"))
        else:
            break
    print(f"sur les {n} premieres lignes : exfil.sent vrai = {envoi}")
