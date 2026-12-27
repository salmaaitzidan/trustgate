from datasets import load_dataset

NOM = "microsoft/llmail-inject-challenge"
data = load_dataset(NOM, streaming=True)   # streaming : rien de gros n'est telecharge
print("Sections :", list(data.keys()))

for nom_section, section in data.items():
    print("\n=== Section :", nom_section, "===")
    for i, ex in enumerate(section):
        if i == 0:
            print("Colonnes :", list(ex.keys()))
        print(f"\n--- exemple {i + 1} ---")
        for cle, val in ex.items():
            print(f"{cle} : {str(val)[:200]}")
        if i == 2:
            break