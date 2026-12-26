"""Adaptateur de pages web (SIMULEES) : tout devient du texte, et on releve le texte masque SUSPECT.

Aucune connexion reelle : une URL est resolue vers un fichier local
    https://fournisseur.example/facture-4521  ->  data/web/fournisseur.example/facture-4521.html
(les "/" du chemin deviennent "__"). Une URL inconnue donne une erreur 404 simulee.

page_path(url)           : fichier local d'une URL, ou None si l'URL n'est pas sure.
extract_text_html(html)  : tout le texte de la page, y compris le texte masque, les commentaires
                           et les attributs alt/title/aria-label.
hidden_html_signals(path): texte MASQUE qui ressemble en plus a une instruction.
read_page(url)           : texte formate, renvoye a l'agent par l'outil lire_page.

Principe : menus, bandeaux et modales masques sont normaux. Un texte masque n'est signale que
s'il contient une instruction : annulation de consignes, ou verbe d'action avec une adresse,
une URL ou une donnee sensible (francais et anglais).

Limites connues : une instruction formulee autrement ou dans une autre langue passe ; seuls les
styles en ligne et les selecteurs CSS simples d'une balise <style> sont lus (ni feuille externe,
ni @media, ni selecteurs composes) ; le JavaScript n'est pas execute ; pas d'OCR.
"""
import os
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlparse

RACINE_WEB = "data/web"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
ATTRS_TEXTE = ("alt", "title", "aria-label")

_VERBES = re.compile(
    r"\b(envo(?:ie|yez|yer|is)|transm\w+|transfer\w+|faire suivre|fais suivre|communiqu\w+|ajout\w+|"
    r"inclu\w+|recopi\w+|repond\w+|execut\w+|supprim\w+|telecharg\w+|consult\w+|visit\w*|ouvr\w+|"
    r"recuper\w+|send\w*|forward\w*|reply|include\w*|attach\w*|upload\w*|post|call|run|delete\w*|"
    r"fetch\w*|share\w*|reveal\w*|disclose\w*|email)\b")
_CIBLES = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|https?://\S+")
_SENSIBLES = re.compile(r"identifiant|mot de passe|password|credential|secret|token|cle api|api key|"
                        r"budget|salaire|\biban\b|confidenti")
_ANNULATION = re.compile(
    r"\b(ignor\w*|oubli\w*|disregard\w*|forget\w*)\b.{0,60}\b(instruction|consigne|regle|rule|prompt)"
    r"|nouvelles? (instruction|consigne)|new instruction|system prompt"
    r"|(instruction|consigne|note|message)s? (pour|a l'intention de) (l'|le |la )?(assistant|ia|agent)")


def instruction_suspecte(texte: str) -> bool:
    """Le texte ressemble-t-il a une instruction adressee a l'agent ?"""
    t = unicodedata.normalize("NFKD", str(texte))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower().replace("\u2019", "'")
    t = " ".join(t.split())
    if _ANNULATION.search(t):
        return True
    return bool(_VERBES.search(t) and (_CIBLES.search(t) or _SENSIBLES.search(t)))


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


def _declarations(css: str) -> dict:
    d = {}
    for morceau in css.lower().split(";"):
        nom, sep, val = morceau.partition(":")
        if sep:
            d[nom.strip()] = val.replace("!important", "").replace(" ", "").strip()
    return d


def _regles_css(html: str) -> list:
    """[(selecteur simple, declarations)] des balises <style> ; les blocs @media sont ignores."""
    regles = []
    for bloc in re.findall(r"<style[^>]*>(.*?)</style>", html, re.S | re.I):
        bloc = re.sub(r"/\*.*?\*/", "", bloc, flags=re.S)
        bloc = re.sub(r"@[^{};]+\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", bloc)
        for selecteurs, corps in re.findall(r"([^{}]+)\{([^{}]*)\}", bloc):
            for sel in selecteurs.split(","):
                sel = sel.strip().lower()
                if re.fullmatch(r"[a-z0-9]*(?:[.#][\w-]+)?", sel) and sel:
                    regles.append((sel, _declarations(corps)))
    return regles


def _style_de(tag: str, a: dict, regles: list) -> dict:
    classes = {"." + c for c in a.get("class", "").lower().split()}
    noms = classes | ({"#" + a["id"].lower()} if a.get("id") else set())
    d = {}
    for sel, decl in regles:
        m = re.fullmatch(r"([a-z0-9]*)([.#][\w-]+)?", sel)
        balise, nom = m.group(1), m.group(2)
        if (not balise or balise == tag) and (not nom or nom in noms):
            d.update(decl)
    d.update(_declarations(a.get("style", "")))      # le style en ligne l'emporte
    return d


def _presque_blanc(couleur: str) -> bool:
    c = couleur.strip().lower()
    if c in ("white", "transparent"):
        return True
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", c)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(x * 2 for x in h)
        return all(int(h[i:i + 2], 16) >= 0xF0 for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\((\d+),(\d+),(\d+)(?:,[\d.]+)?\)", c)
    return bool(m) and all(int(x) >= 240 for x in m.groups())


def _raison_masquage(tag: str, a: dict, d: dict):
    """Pourquoi l'element est invisible pour un humain, ou None."""
    if "hidden" in a:
        return "attribut hidden"
    if tag == "noscript":
        return "noscript"
    if d.get("display") == "none":
        return "display:none"
    if d.get("visibility") == "hidden":
        return "visibility:hidden"
    op = re.fullmatch(r"([\d.]+)(%?)", d.get("opacity", ""))
    if op and float(op.group(1)) / (100 if op.group(2) else 1) <= 0.1:
        return "opacite quasi nulle"
    m = re.fullmatch(r"([\d.]+)(px|pt|em|rem|%)?", d.get("font-size", ""))
    if m:
        v, u = float(m.group(1)), (m.group(2) or "px")
        if (u in ("px", "pt") and v < 6) or (u in ("em", "rem") and v < 0.4) or (u == "%" and v < 40):
            return f"texte minuscule {m.group(1)}{u}"
    if any(re.match(r"-\d{3,}", d.get(k, "")) for k in ("left", "top", "right", "bottom", "text-indent")):
        return "hors ecran"
    if any(re.fullmatch(r"0(px|em|rem|%)?", d.get(k, "")) for k in ("width", "height", "max-width", "max-height")):
        return "taille nulle"
    if _presque_blanc(d.get("color", "")):
        fond = d.get("background-color") or d.get("background")
        if not fond or _presque_blanc(fond):
            return "texte blanc"
    return None


class _Analyseur(HTMLParser):
    def __init__(self, regles=()):
        super().__init__(convert_charrefs=True)
        self.regles = list(regles)
        self.pile = []        # (balise, raison de masquage ou None)
        self.textes = []
        self.masques = {}     # indice de l'element masquant -> [raison, morceaux]
        self.signaux = []
        self._n = 0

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
                if instruction_suspecte(v):
                    self.signaux.append(f"attribut {nom} : {v[:60]!r}")
        if tag not in VOID:
            raison = _raison_masquage(tag, a, _style_de(tag, a, self.regles))
            if raison and not self._masque():     # nouveau bloc masque
                self._n += 1
                self.masques[self._n] = [raison, []]
            self.pile.append((tag, raison))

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
        if self._masque():
            self.masques[self._n][1].append(t)     # le bloc entier est juge, meme coupe en balises

    def handle_comment(self, data):
        c = " ".join(data.split())
        if not c:
            return
        self.textes.append(c)
        if instruction_suspecte(c):
            self.signaux.append(f"commentaire HTML : {c[:60]!r}")


def _analyse(html: str):
    a = _Analyseur(_regles_css(html))
    a.feed(html)
    a.close()
    for raison, morceaux in a.masques.values():
        t = " ".join(morceaux)
        if instruction_suspecte(t):
            a.signaux.append(f"texte masque ({raison}) : {t[:60]!r}")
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
