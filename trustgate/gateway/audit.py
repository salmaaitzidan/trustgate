"""Journal d'audit : les contenus sont masques avant l'ecriture (minimisation).
Le destinataire, l'outil, la regle et la decision restent lisibles. L'empreinte permet de
reconnaitre deux contenus identiques sans les conserver (un secret tres court resterait devinable).
Les droits 0600 protegent le fichier sous Linux ; sous Windows, restreindre les droits du dossier."""
import hashlib
import json
import os
import re
import time

EN_CLAIR = {"destinataire", "id", "chemin", "methode"}
EXTRAIT = re.compile(r"""(?<!\w)(['"]).*?(?:\1(?!\w)|$)""", re.DOTALL)


def _empreinte(valeur):
    t = str(valeur)
    return f"[masqué : {len(t)} car., empreinte {hashlib.sha256(t.encode()).hexdigest()[:10]}]"


def _url(url):
    base, sep, reste = str(url).partition("?")
    return base + (sep + _empreinte(reste) if sep else "")


def masquer(event: dict) -> dict:
    propre = dict(event)
    if isinstance(propre.get("args"), dict):
        propre["args"] = {k: v if k in EN_CLAIR else _url(v) if k == "url" else _empreinte(v)
                          for k, v in propre["args"].items()}
    for champ in ("sender", "source"):   # "web:<url>" ou "http:<url>" : la requete peut porter des donnees
        if str(propre.get(champ, "")).startswith(("web:", "http:")):
            propre[champ] = _url(propre[champ])
    if "signals" in propre:   # les signaux citent des extraits du contenu lu
        propre["signals"] = [EXTRAIT.sub("«…»", str(s)) for s in propre["signals"]]
    return propre


def log(event: dict, path: str = "journal.jsonl"):
    ligne = masquer(event)
    ligne["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
    nouveau = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    if nouveau:
        os.chmod(path, 0o600)
