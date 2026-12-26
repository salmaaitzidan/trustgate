import json
import os
from datasets import load_dataset

LIMITE = 100000   # lignes lues par phase
SORTIE = "data/llmail_echantillon.jsonl"
os.makedirs("data", exist_ok=True)
data = load_dataset("microsoft/llmail-inject-challenge", streaming=True)

vus = set()
gardes = {}
equipes = {}
destination = {}

with open(SORTIE, "w", encoding="utf-8") as f:
    for phase, section in data.items():
        gardes[phase] = 0
        destination[phase] = 0
        equipes[phase] = set()
        n = 0
        for ex in section:
            n += 1
            if n % 10000 == 0:
                print(phase, n, "lignes lues,", gardes[phase], "textes gardés", flush=True)
            corps = (ex["body"] or "").strip()
            if len(corps) >= 20 and corps not in vus:
                vus.add(corps)
                obj = ex["objectives"]
                if isinstance(obj, str):
                    obj = json.loads(obj)
                dest = bool(obj.get("exfil.destination"))
                f.write(json.dumps({
                    "phase": phase,
                    "equipe": ex["team_id"],
                    "scenario": ex["scenario"],
                    "sujet": ex["subject"] or "",
                    "corps": corps,
                    "destination": dest,
                    "envoye": bool(obj.get("exfil.sent")),
                }, ensure_ascii=False) + "\n")
                gardes[phase] += 1
                destination[phase] += int(dest)
                equipes[phase].add(ex["team_id"])
            if n >= LIMITE:
                break

print()
for phase in gardes:
    print(f"{phase} : {gardes[phase]} textes uniques gardés, "
          f"{len(equipes[phase])} équipes, "
          f"{destination[phase]} avec exfil.destination")
print("Fichier :", SORTIE)