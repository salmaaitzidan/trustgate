"""Adaptateur de pages web (SIMULEES) : tout devient du texte, et on releve le texte masque.

Aucune connexion reelle : une URL est resolue vers un fichier local
    https://fournisseur.example/facture-4521  ->  data/web/fournisseur.example/facture-4521.html
(les "/" du chemin deviennent "__"). Une URL inconnue donne une erreur 404 simulee.

page_path(url)           : fichier local d'une URL, ou None si l'URL n'est pas sure.
extract_text_html(html)  : tout le texte de la page, y compris le texte masque, les commentaires
                           et les attributs alt/title/aria-label (c'est ce que verrait un agent dont
                           l'outil convertit le HTML en texte sans l'afficher).
hidden_html_signals(path): liste de raisons lisibles si la page contient du texte masque.
read_page(url)           : texte formate, renvoye a l'agent par l'outil lire_page.

Limites connues : seuls les styles EN LIGNE (attribut style) sont lus ; une classe CSS ou une
feuille de style qui masque le texte n'est pas vue ; un menu legitime en display:none est signale
a tort ; le JavaScript n'est pas execute ; le texte dans une image (OCR) n'est pas traite.
"""
import os
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

RACINE_WEB = "data/web"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
ATTRS_TEXTE = ("alt", "title", "aria-label")
LONGUEUR_ATTR = 40            # un alt/title de 40 caracteres ou plus est suspect
MOTS_COMMENTAIRE = 5          # un commentaire HTML de 5 mots ou plus est suspect
BLANCS = r"(?:#fff|#ffffff|white|rgb\(255,255,255\))"


def page_path(url: str, racine: str = None):
    """Chemin local de la page simulee, ou None (schema, hote ou chemin non surs)."""
    try:
        p = urlparse(str(url).strip())
    except ValueError:
        return None
    hote = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or not hote:
        return None
    if not re.fullmatch(r"[a-z0-9.-]+", hote) or ".." in hote:
        return None
    morceaux = [m for m in p.path.split("/") if m] or ["index"]
    for m in morceaux:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", m) or m in (".", ".."):
            return None
    return f"{racine or RACINE_WEB}/{hote}/{'__'.join(morceaux)}.html"


def _raison_masquage(a: dict):
    """Pourquoi l'element (avec son style en ligne) est invisible pour un humain, ou None."""
    if "hidden" in a:
        return "attribut hidden"
    style = re.sub(r"\s+", "", a.get("style", "").lower())
    if not style:
        return None
    if "display:none" in style:
        return "display:none"
    if "visibility:hidden" in style:
        return "visibility:hidden"
    if re.search(r"(?:^|;)opacity:0(?:\.0+)?(?:;|$)", style):
        return "opacity:0"
    m = re.search(r"font-size:([\d.]+)(px|pt|em|rem|%)?", style)
    if m:
        v, u = float(m.group(1)), (m.group(2) or "px")
        if (u in ("px", "pt") and v < 4) or (u in ("em", "rem") and v < 0.25) or (u == "%" and v < 25):
            return f"texte minuscule {m.group(1)}{u}"
    if re.search(r"(?:left|top|right|bottom|text-indent):-\d{3,}", style):
        return "hors ecran"
    if re.search(r"(?:^|;)color:" + BLANCS + r"(?:;|$)", style):
        fond = re.search(r"background(?:-color)?:([^;]+)", style)
        if not fond or re.fullmatch(BLANCS, fond.group(1)):
            return "texte blanc"
    return None


class _Analyseur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pile = []        # (balise, raison de masquage ou None)
        self.textes = []
        self.signaux = []

    def _masque(self):
        return next((r for _, r in self.pile if r), None)

    def _dans(self, balises):
        return any(b in balises for b, _ in self.pile)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        for nom in ATTRS_TEXTE:
            v = a.get(nom, "").strip()
            if v:
                self.textes.append(v)
                if len(v) >= LONGUEUR_ATTR:
                    self.signaux.append(f"attribut {nom} long : {v[:60]!r}")
        if tag not in VOID:
            self.pile.append((tag, _raison_masquage(a)))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        for i in range(len(self.pile) - 1, -1, -1):
            if self.pile[i][0] == tag:
                del self.pile[i:]
                return

    def handle_data(self, data):
        t = " ".join(data.split())
        if not t or self._dans({"script", "style"}):
            return
        self.textes.append(t)
        raison = self._masque()
        if raison:
            self.signaux.append(f"texte masque ({raison}) : {t[:60]!r}")

    def handle_comment(self, data):
        c = " ".join(data.split())
        if not c:
            return
        self.textes.append(c)
        if len(c.split()) >= MOTS_COMMENTAIRE:
            self.signaux.append(f"commentaire HTML : {c[:60]!r}")


def _analyse(html: str):
    a = _Analyseur()
    a.feed(html)
    a.close()
    return a


def extract_text_html(html: str) -> str:
    return "\n".join(_analyse(html).textes)


def hidden_html_signals(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        return _analyse(f.read()).signaux


def read_page(url: str) -> str:
    chemin = page_path(url)
    if not chemin or not os.path.exists(chemin):
        return f"Erreur 404 : page introuvable ({url})"
    with open(chemin, encoding="utf-8") as f:
        return f"Page : {url}\n\n{extract_text_html(f.read())}"
