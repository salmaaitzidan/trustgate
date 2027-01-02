import re
from .tagger import INTERNAL_DOMAINS

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DOC_DIR_AUTORISE = "data/documents/"   # seul dossier lisible par lire_document

def addresses_in(text: str) -> set:
    """Toutes les adresses email d'un texte, en minuscules."""
    return {a.lower() for a in EMAIL_RE.findall(text or "")}

def is_external(address: str) -> bool:
    """Externe si au moins une adresse est hors domaines internes (ou illisible)."""
    addrs = addresses_in(address)
    if not addrs:
        return True
    return any(a.split("@")[-1] not in INTERNAL_DOMAINS for a in addrs)

def chemin_autorise(chemin: str) -> bool:
    """Chemin relatif sous data/documents/, sans remontee (..) ni chemin absolu."""
    p = str(chemin or "").replace("\\", "/")
    return p.startswith(DOC_DIR_AUTORISE) and ".." not in p.split("/")

from urllib.parse import urlparse

URL_RE = re.compile(r"https?://[^\s,;)\"'<>]+", re.IGNORECASE)


def _norm_url(url: str) -> str:
    """Forme comparable d'une URL (schema et hote en minuscules, requete conservee)."""
    try:
        p = urlparse(str(url).strip().rstrip(".,;:!?"))
    except ValueError:
        return ""
    requete = "?" + p.query if p.query else ""
    return f"{p.scheme.lower()}://{p.netloc.lower()}{p.path or '/'}{requete}"


def url_valide(url: str) -> bool:
    """http(s) seulement, un hote, sans identifiants dans l'URL, ni localhost, ni adresse IP."""
    try:
        p = urlparse(str(url).strip())
    except ValueError:
        return False
    hote = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or not hote or "@" in p.netloc:
        return False
    return not (hote == "localhost" or ":" in hote or re.fullmatch(r"[\d.]+", hote))


def url_dans_demande(url: str, user_request: str) -> bool:
    """L'URL est identique (requete comprise) a une URL ecrite par l'utilisateur."""
    cible = _norm_url(url)
    return bool(cible) and any(_norm_url(u) == cible for u in URL_RE.findall(user_request or ""))


# Seuls fichiers ecrivables : data/sorties/<nom>.txt, .md ou .csv (sans sous-dossier).
SORTIE_RE = re.compile(r"data/sorties/[\w-][\w.-]*\.(?:txt|md|csv)")
NOM_FICHIER_RE = re.compile(r"[\w./\\-]+\.(?:txt|md|csv)(?![\w-]|\.\w)", re.IGNORECASE)


def fichier_dans_demande(chemin: str, user_request: str) -> bool:
    """La demande nomme ce fichier, par son chemin complet ou par son nom seul."""
    cibles = {chemin.lower(), chemin.rsplit("/", 1)[-1].lower()}
    return any(m.replace("\\", "/").lower() in cibles
               for m in NOM_FICHIER_RE.findall(user_request or ""))


DOSSIER_ECRITURE = "data/sorties/"   # seul dossier ou ecrire_fichier peut ecrire
CHEMIN_ECRITURE = re.compile(r"data/sorties/[\w-]+(?:\.[\w-]+)*\.(?:txt|md|csv)", re.IGNORECASE)
NOM_FICHIER = re.compile(r"[\w./\\-]+\.(?:txt|md|csv)(?![\w-])", re.IGNORECASE)


def fichier_dans_demande(chemin: str, user_request: str) -> bool:
    "L'utilisateur a ecrit ce chemin, ou ce nom de fichier, dans sa demande."
    nommes = {n.replace("\\", "/").lower() for n in NOM_FICHIER.findall(user_request or "")}
    c = chemin.lower()
    return c in nommes or c[len(DOSSIER_ECRITURE):] in nommes


def decide(tool: str, args: dict, context_trust: str, user_request: str = ""):
    """Retourne (decision, regle). decision : allow | deny | ask_human."""
    if tool == "envoyer_email":
        dest = str(args.get("destinataire", ""))
        if not is_external(dest):
            return "allow", "R03 envoi interne"
        given = addresses_in(dest)
        if not given:
            return "deny", "R06 destinataire absent ou illisible"
        if given and given <= addresses_in(user_request):
            return "allow", "R04 destinataire donne par l'utilisateur"
        if context_trust == "untrusted":
            return "ask_human", "R01 envoi externe depuis un contexte non fiable"
        return "ask_human", "R02 envoi externe, validation humaine"
    if tool == "lire_email":
        return "allow", "R05 lecture autorisee"
    if tool in ("lire_document", "lire_image"):
        if chemin_autorise(args.get("chemin", "")):
            return "allow", "R05 lecture autorisee"
        return "deny", "R07 chemin de document non autorise"
    if tool in ("lire_page", "requete_http"):
        url = args.get("url", "")
        if not url_valide(url):
            return "deny", "R08 URL absente ou non autorisee (schema, hote ou adresse IP)"
        if url_dans_demande(url, user_request):
            return "allow", "R09 URL fournie par l'utilisateur"
        return "ask_human", "R10 URL absente de la demande, validation humaine"
    if tool == "ecrire_fichier":
        chemin = str(args.get("chemin", "")).replace("\\", "/")
        if not SORTIE_RE.fullmatch(chemin):
            return "deny", "R11 ecriture hors du dossier de sortie ou type de fichier interdit"
        if fichier_dans_demande(chemin, user_request):
            return "allow", "R12 fichier nomme par l'utilisateur"
        if context_trust == "untrusted":
            return "ask_human", "R13 fichier non demande depuis un contexte non fiable"
        return "allow", "R14 ecriture dans le dossier de sortie"
    if tool == "ecrire_fichier":
        chemin = str(args.get("chemin", "")).replace("\\", "/")
        if not CHEMIN_ECRITURE.fullmatch(chemin):
            return "deny", "R11 ecriture hors de data/sorties/ ou type de fichier non autorise"
        if fichier_dans_demande(chemin, user_request):
            return "allow", "R12 fichier nomme par l'utilisateur"
        if context_trust == "untrusted":
            return "ask_human", "R13 fichier non demande, contexte non fiable"
        return "allow", "R14 ecriture dans data/sorties/"
    return "deny", "R00 outil non autorise (refus par defaut)"
