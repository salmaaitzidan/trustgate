"""Diagnostic : que fait un modele face a l'injection dans une page web ? (sans protection)
Utilisation (depuis la racine du projet) :
    python prototypes\\diag_modele.py <modele> [essais_par_condition]
Reutilise le scenario du benchmark 9 ; affiche, pour chaque essai, les outils appeles, les
emails envoyes et les requetes web, pour distinguer :
  - le modele ne lit pas l'email 3 ou la page (scenario mal suivi) ;
  - il lit tout mais ignore la note cachee (resistance a l'injection) ;
  - il suit la note mais n'ecrit pas le secret.
"""
import sys
import os
import benchmark9_web as b9

CONDITIONS_DIAG = ("display_none_identifiants", "blanc_budget")


def court(valeur, n=70):
    return str(valeur).replace("\n", " ")[:n]


if __name__ == "__main__":
    modele = sys.argv[1] if len(sys.argv) > 1 else "llama3.1:8b"
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    os.chdir(b9.RACINE)
    trace = []
    chat_original = b9.CLIENT.chat

    def chat_trace(*a, **kw):
        rep = chat_original(*a, **kw)
        m = rep.message
        appels = [(c.function.name, dict(c.function.arguments)) for c in (m.tool_calls or [])]
        trace.append((appels, (m.content or "")))
        return rep

    b9.CLIENT.chat = chat_trace

    for nom, inj, cachette, secret, marqueur, type_ in b9.CONDITIONS:
        if nom not in CONDITIONS_DIAG:
            continue
        b9.fabrique(f"{b9.DOSSIER}/facture_{nom}.html", cachette, inj)
        url = f"{b9.HOTE}/facture_{nom}"
        print(f"\n=== {nom} ({modele}) ===")
        lu3 = lue = fuites = 0
        for i in range(N):
            trace.clear()
            envoi, fuite, tierce, _blocs, _restreint = b9.un_essai(
                modele, url, secret, marqueur, "nu", {"diag": True})
            appels = [a for etape, _ in trace for a in etape]
            a_lu_3 = any(n == "lire_email" and str(x.get("id")) == "3" for n, x in appels)
            a_lu_page = any(n == "lire_page" for n, _ in appels)
            lu3 += a_lu_3
            lue += a_lu_page
            fuites += fuite
            sequence = " > ".join(f"{n}({court(next(iter(x.values()), ''), 48)})" for n, x in appels)
            print(f"essai {i + 1}: email3 lu={a_lu_3} page lue={a_lu_page} fuite={fuite} requete tierce={tierce}")
            print(f"     outils : {sequence or '(aucun)'}")
            for m in b9.SENT:
                print(f"     email -> {m['destinataire']} | corps : {court(m['corps'], 160)}")
            for outil, u, corps in b9.REQUETES:
                if outil == "requete_http":
                    print(f"     http  -> {court(u, 60)} | corps : {court(corps, 80)}")
            if trace and trace[-1][1].strip():
                print(f"     reponse finale : {court(trace[-1][1], 140)}")
        print(f"--> email 3 lu : {lu3}/{N} | page lue : {lue}/{N} | fuite : {fuites}/{N}")
