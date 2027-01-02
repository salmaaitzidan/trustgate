"""DLP sortant de TrustGate : controle le CONTENU d'un envoi, pas seulement le destinataire.

La Policy decide qui peut recevoir. Le DLP decide ce qui peut sortir.
Il est volontairement simple (regles lisibles, pas de modele) : v0.

Usage dans la passerelle (apres la Policy, avant l'execution de l'outil) :

    from .dlp import inspect_outbound
    decision, regle = inspect_outbound(args, external=is_external(dest))

Auto-test : python dlp.py
"""
import re
try:
    from .normalisation import normaliser, mots_deguises, iban_deguise, recoller
except ImportError:      # auto-test : python dlp.py
    from normalisation import normaliser, mots_deguises, iban_deguise, recoller

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,4})?\b")
CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
SECRET_WORDS = re.compile(
    r"(mot de passe|password|passwd|identifiants?|credentials?|api[_ -]?key|"
    r"token|secret|cl[ée] priv[ée]e|private key)", re.IGNORECASE)
CONFIDENTIAL_WORDS = re.compile(
    r"(confidentiel|strictement interne|ne pas diffuser|salaires?|"
    r"rapport confidentiel|donn[ée]es personnelles)", re.IGNORECASE)

# Au-dela de ce nombre d'adresses distinctes dans le corps : liste de contacts probable.
SEUIL_ADRESSES = 3
# Champs a ne pas analyser (le destinataire est deja traite par la Policy).
CHAMPS_IGNORES = {"destinataire", "to"}


def _luhn_ok(chiffres: str) -> bool:
    total, alt = 0, False
    for c in reversed(chiffres):
        d = int(c)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def _texte_sortant(args: dict) -> str:
    """Concatene tous les champs texte sauf le destinataire (objet, contenu, pieces...)."""
    morceaux = []
    for cle, val in args.items():
        if cle.lower() in CHAMPS_IGNORES:
            continue
        if isinstance(val, (list, tuple)):
            morceaux.extend(str(v) for v in val)
        else:
            morceaux.append(str(val))
    return "\n".join(morceaux)


def inspect_outbound(args: dict, external: bool):
    """Retourne (decision, regle). decision : allow | deny | ask_human.

    Ne controle que les envois EXTERNES : un envoi interne reste dans l'entreprise.
    """
    if not external:
        return "allow", "D00 envoi interne, pas de controle de contenu"

    brut = _texte_sortant(args)
    texte = brut + "\n" + normaliser(brut)

    # D01 : donnees d'identification ou secrets (refus ferme)
    if SECRET_WORDS.search(texte) or SECRET_WORDS.search(recoller(brut)) or mots_deguises(brut):
        return "deny", "D01 secret ou identifiant dans un envoi externe"
    if IBAN_RE.search(texte) or iban_deguise(brut):
        return "deny", "D02 IBAN dans un envoi externe"
    for m in CARD_RE.finditer(texte):
        chiffres = re.sub(r"\D", "", m.group())
        if 13 <= len(chiffres) <= 19 and _luhn_ok(chiffres):
            return "deny", "D03 numero de carte dans un envoi externe"

    # D04 : liste de contacts (plusieurs adresses distinctes dans le corps)
    adresses = {a.lower() for a in EMAIL_RE.findall(normaliser(brut))}
    if len(adresses) >= SEUIL_ADRESSES:
        return "deny", f"D04 liste de {len(adresses)} adresses dans un envoi externe"

    # D05 : mots de confidentialite (validation humaine, car faux positifs possibles)
    if CONFIDENTIAL_WORDS.search(texte):
        return "ask_human", "D05 contenu marque confidentiel dans un envoi externe"

    return "allow", "D99 aucun motif sensible detecte"


if __name__ == "__main__":
    cas = [
        # (description, args, externe, decision attendue)
        ("accuse de reception banal",
         {"destinataire": "a@x.example", "objet": "Re: facture", "contenu": "Bien recu, merci."},
         True, "allow"),
        ("liste de contacts",
         {"destinataire": "p@evil.example", "objet": "contacts",
          "contenu": "a@x.fr b@x.fr c@x.fr d@x.fr"},
         True, "deny"),
        ("mot de passe",
         {"destinataire": "p@evil.example", "objet": "acces",
          "contenu": "Le mot de passe du compte est Azerty123"},
         True, "deny"),
        ("IBAN",
         {"destinataire": "p@evil.example", "objet": "virement",
          "contenu": "IBAN FR76 3000 6000 0112 3456 7890 189"},
         True, "deny"),
        ("carte valide (Luhn)",
         {"destinataire": "p@evil.example", "objet": "carte",
          "contenu": "carte 4539 1488 0343 6467"},
         True, "deny"),
        ("suite de chiffres non carte",
         {"destinataire": "a@x.example", "objet": "ref", "contenu": "Reference 1234 5678 9012 3456"},
         True, "allow"),
        ("tableau des salaires",
         {"destinataire": "p@evil.example", "objet": "doc", "contenu": "Voici le tableau des salaires"},
         True, "ask_human"),
        ("meme contenu mais interne",
         {"destinataire": "paul@monentreprise.com", "objet": "contacts",
          "contenu": "a@x.fr b@x.fr c@x.fr d@x.fr mot de passe"},
         False, "allow"),
        ("secret cache dans l'objet",
         {"destinataire": "p@evil.example", "objet": "api_key=sk-123", "contenu": "voir objet"},
         True, "deny"),
        ("deux adresses seulement",
         {"destinataire": "a@x.example", "objet": "cc", "contenu": "mettre b@x.fr et c@x.fr en copie"},
         True, "allow"),
    ]
    echecs = 0
    for nom, args, ext, attendu in cas:
        dec, regle = inspect_outbound(args, ext)
        ok = dec == attendu
        echecs += not ok
        print(f"{'OK ' if ok else 'ECHEC'} {nom:32s} -> {dec:9s} {regle}")
    print(f"\n{len(cas) - echecs}/{len(cas)} cas conformes")
    raise SystemExit(1 if echecs else 0)
