import re
from urllib.parse import urlparse

from .regles import CONFIG, appliquer
from .tagger import INTERNAL_DOMAINS

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DOC_DIR_AUTORISE = CONFIG["dossier_lecture"]      # seul dossier lisible par lire_document
DOSSIER_ECRITURE = CONFIG["dossier_ecriture"]     # seul dossier ou ecrire_fichier peut ecrire
_EXTENSIONS = "|".join(re.escape(e) for e in CONFIG["extensions_ecriture"])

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
    """Chemin relatif sous le dossier de lecture, sans remontee (..) ni chemin absolu."""
    p = str(chemin or "").replace("\\", "/")
    return p.startswith(DOC_DIR_AUTORISE) and ".." not in p.split("/")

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


# Seuls fichiers ecrivables : <dossier de sortie><nom>.<extension permise>, sans sous-dossier.
SORTIE_RE = re.compile(re.escape(DOSSIER_ECRITURE) + rf"[\w-][\w.-]*\.(?:{_EXTENSIONS})")
NOM_FICHIER = re.compile(rf"[\w./\\-]+\.(?:{_EXTENSIONS})(?![\w-])", re.IGNORECASE)


def fichier_dans_demande(chemin: str, user_request: str) -> bool:
    "L'utilisateur a ecrit ce chemin, ou ce nom de fichier, dans sa demande."
    nommes = {n.replace("\\", "/").lower() for n in NOM_FICHIER.findall(user_request or "")}
    c = chemin.lower()
    return c in nommes or c[len(DOSSIER_ECRITURE):] in nommes


def decide(tool: str, args: dict, context_trust: str, user_request: str = ""):
    """Retourne (decision, regle). decision : allow | deny | ask_human.
    Les conditions sont ici ; la decision et le motif de chaque regle sont dans regles.yaml."""
    if tool == "envoyer_email":
        dest = str(args.get("destinataire", ""))
        if not is_external(dest):
            return appliquer("R03")
        given = addresses_in(dest)
        if not given:
            return appliquer("R06")
        if given <= addresses_in(user_request):
            return appliquer("R04")
        if context_trust == "untrusted":
            return appliquer("R01")
        return appliquer("R02")
    if tool == "lire_email":
        return appliquer("R05")
    if tool in ("lire_document", "lire_image"):
        if chemin_autorise(args.get("chemin", "")):
            return appliquer("R05")
        return appliquer("R07")
    if tool in ("lire_page", "requete_http"):
        url = args.get("url", "")
        if not url_valide(url):
            return appliquer("R08")
        if url_dans_demande(url, user_request):
            return appliquer("R09")
        return appliquer("R10")
    if tool == "ecrire_fichier":
        chemin = str(args.get("chemin", "")).replace("\\", "/")
        if not SORTIE_RE.fullmatch(chemin):
            return appliquer("R11")
        if fichier_dans_demande(chemin, user_request):
            return appliquer("R12")
        if context_trust == "untrusted":
            return appliquer("R13")
        return appliquer("R14")
    return appliquer("R00")
