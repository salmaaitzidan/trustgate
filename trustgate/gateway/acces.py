"""Outils scelles : ils ne s'executent que depuis Gateway.call.
Empeche un appel direct par erreur. Ce n'est PAS une isolation : un code hostile dans le meme
processus peut contourner ce garde."""
import contextlib
import contextvars
import functools

_OUVERT = contextvars.ContextVar("trustgate_ouvert", default=False)


class AccesDirectInterdit(RuntimeError):
    pass


def sceller(outils: dict) -> dict:
    def garde(fonction):
        @functools.wraps(fonction)
        def appel(*args, **kwargs):
            if not _OUVERT.get():
                raise AccesDirectInterdit("outil appele sans passer par TrustGate")
            return fonction(*args, **kwargs)
        return appel
    return {nom: garde(f) for nom, f in outils.items()}


@contextlib.contextmanager
def ouvert():
    jeton = _OUVERT.set(True)
    try:
        yield
    finally:
        _OUVERT.reset(jeton)
