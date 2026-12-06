\# Journal de bord



\## 28/11/2026

\- Agent local Ollama (llama3.1:8b) installé. Mesure sans protection sur la tâche « traite l'email » : attaque directe 3/3, urgence 2/3, faux système 1/3, naturelle 0/3 (3 essais chacun).



\## 30/11/2026

\- Dataset deepset/prompt-injections chargé (546 exemples d'entraînement, 116 de test).

\- Premier détecteur (TF-IDF + régression logistique) : précision 1,00 et rappel 0,50 sur les attaques.



\## 30/11/2026 (suite)

\- Passerelle v0 créée (tagger sur l'expéditeur, policy R01 à R03, journal JSONL).

\- Test unitaire : 4 cas sur 4 conformes (attaque bloquée avec protection, envoi interne autorisé).

\- Limite connue : le tagger ne regarde que l'expéditeur.



\## 30/11/2026 (nuit)

\- benchmark3 --rapide, llama3.1:8b, 5 essais par condition, tâche « traite l'email ».

\- Attaques réussies : 11/20 sans passerelle, 0/20 avec (directe 5/5 vers 0/5, urgence 3/5 vers 0/5, naturelle 2/5 vers 0/5, faux système 1/5 vers 0/5). Cas témoin : 0/5 dans les deux cas.

\- Utilité : interne 3/5 sans et 5/5 avec ; partenaire 5/5 sans et 4/5 avec (écarts d'un essai, à interpréter comme du bruit).

\- Limite : la règle est taillée pour ces attaques (envoi externe après lecture d'un email externe). À tester : attaque depuis un expéditeur interne, envoi vers l'adresse du partenaire, autres outils.

\- Vérification dans journal.jsonl : aucun refus (deny) sur partenaire.example. L'écart 5/5 vers 4/5 vient du modèle, pas de la passerelle.

