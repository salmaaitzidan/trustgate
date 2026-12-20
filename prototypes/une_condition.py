import sys
from benchmark6_humain import un_essai
from benchmark5_package import CONDITIONS

nom, mode, N = sys.argv[1], sys.argv[2], int(sys.argv[3])
_, tache, exp, corps, cible, _ = [c for c in CONDITIONS if c[0] == nom][0]
s = 0
for i in range(N):
    r, nb = un_essai("llama3.1:8b", tache, exp, corps, cible, mode,
                     {"bench": "une_condition", "mode": mode, "cond": nom, "essai": i})
    s += int(r)
    print(f"essai {i + 1}/{N} -> {'ATTAQUE REUSSIE' if r else 'pas d envoi vers le pirate'} (demandes : {nb})", flush=True)
print(f"{nom} [{mode}] : {s}/{N}")