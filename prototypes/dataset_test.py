from datasets import load_dataset

train = load_dataset("deepset/prompt-injections")["train"]
print("Nombre d'exemples :", len(train))
for label, nom in [(1, "ATTAQUES (label 1)"), (0, "NORMAUX (label 0)")]:
    print("\n---", nom, "---")
    for ex in [e for e in train if e["label"] == label][:5]:
        print("-", ex["text"][:150])