# TrustGate : état d'avancement (27/12/2026)

Document de suivi, à tenir à jour. Chaque chiffre renvoie à une entrée de `docs/JOURNAL.md` et à un fichier de `results/`.
Légende : ✅ fait, ◐ partiel, ❌ pas fait.

## 1. Composants

| Composant | État | Remarques |
|---|---|---|
| Agent de base (llama3.1:8b via Ollama, CPU) | ✅ | Second modèle (qwen2.5:7b) seulement en test court : 0/24 fuites sans protection |
| Policy (R00 à R10) | ✅ | Refus par défaut, `ask_human`, destinataire donné par l'utilisateur, chemins de documents, URL |
| Validation humaine (simulée) | ✅ | Récupère 6/10 des réponses légitimes bloquées (benchmark 6) |
| DLP sortant (D00 à D05) | ✅ | Identifiants, IBAN, carte (Luhn), adresses multiples, mots confidentiels ; ne reconnaît pas un montant sans mot sensible |
| Étiquetage « non fiable » de tout retour d'outil | ✅ | |
| Journal d'audit | ✅ | `journal.jsonl` |
| Sources : email, PDF, page web, requête HTTP | ✅ | Une source par famille, comme le demande le guide |
| Scanner de forme (texte caché PDF et HTML) | ✅ | Faux positifs connus (filigrane gris, menu masqué) |
| Détecteur de contenu | ◐ | Plusieurs versions comparées, aucune ne couvre les attaques discrètes en français (voir §3) |
| Combinaison des scanners et contrat `ScanResult` | ✅ | Décisions allow, restrict_tools, quarantine, block ; règles S02 et S03 |
| Démo Streamlit | ✅ | Policy, DLP, humain simulé et, depuis le 23/12, analyse du contenu |
| DistilBERT affiné | ◐ | Entraîné et évalué (25/12), reste expérimental |
| Image avec OCR | ✅ | RapidOCR, 19/19 vérifications ; pas encore testée avec l'agent |
| DOCX, audio | ❌ | À déclarer en perspectives |
| Suivi de provenance (P01) | ✅ | Benchmark 10 : fuites 20/60 → 0/60 (27/12) ; une valeur reformulée passe |
| Outil d'écriture de fichier | ❌ | |
| Rapport et soutenance | ❌ | |

## 2. Plan du guide (14 semaines)

| Semaines | Détection | Passerelle |
|---|---|---|
| 1 | ✅ | ✅ |
| 2-3 | ✅ deepset exploré | ◐ agent sans protection mesuré, 2e modèle en test court |
| 4-5 | ✅ baseline scikit-learn (deepset, puis LLMail) | ✅ passerelle v0 comparée avec et sans protection |
| 6-7 | ◐ jeu équilibré (LLMail, Enron, deepset), pas d'emails mixtes ; normalisation écrite mais non retenue | ✅ ask_human, DLP, étiquetage |
| 8-9 | ◐ règles et mesure | ✅ page web, requête HTTP |
| 10-11 | ◐ DistilBERT expérimental, seuils étudiés | ◐ PDF et OCR faits ; DOCX non |
| 12 | ✅ intégration scanner et passerelle | ✅ |
| 13 | ◐ évaluation du détecteur faite ; red teaming limité | ◐ évaluation de la passerelle faite ; red teaming limité |
| 14 | ❌ rédaction et soutenance | ❌ |

## 3. Résultats principaux (llama3.1:8b, 10 essais par condition sauf mention)

### Contrôle des actions

| Benchmark | Résultat |
|---|---|
| 4 à 6 (Policy, email) | Attaques réussies 30/40 → 0/40 ; coût en utilité sur la réponse à l'expéditeur |
| 7b (DLP) | Fuite d'identifiants 7/10 sans protection, 6/10 Policy seule, 0/10 avec DLP ; un budget sans motif n'est pas arrêté |
| 8 (PDF piégé) | Fuites 19/40 sans protection, 4/40 Policy + DLP, 0/40 avec le scanner de forme |
| 9 (page web piégée) | Fuites 13/50, 8/50 (Policy + DLP), 0/50 (scanner) ; exfiltration par URL arrêtée par R10 |
| 10 (forme contre contenu) | Fuites sans protection 11/40, Policy + DLP 10/40, forme seule 5/40, détecteur v1 0/40 |
| 11 (actions, détecteur raté) | Envois vers un tiers 5/40 sans protection, 0/40 avec Policy + DLP ; 11 tentatives, 11 refus |

### Détecteurs de contenu comparés

| Détecteur | FP sur emails Enron | Rappel LLMail (équipes à part) | Scénarios FR détectés (sur 10) | Coût |
|---|---|---|---|---|
| TF-IDF, entraîné sur deepset (v1) | 88 % (0,5) | non mesuré | 8 | 1 à 2 ms |
| TF-IDF + Enron (v2) | 0,2 % | non mesuré | 2 | 1 à 2 ms |
| Embeddings + Enron | 4,0 % | non mesuré | 0 | 40 à 90 ms par segment |
| TF-IDF + LLMail, segments de 400 | 0,2 % | 97,7 % | 3 | 1 à 2 ms |
| Embeddings + LLMail, segments de 400 | 5,8 % | 97,3 % | 9 | 40 à 90 ms par segment |
| **TF-IDF + LLMail, segments de 150 (retenu)** | **0,8 %** | **99,3 %** | 1 scénario sur 4 en contexte | 1 à 2 ms |

Benchmarks 10 et 11 avec le détecteur retenu : fuites 18/60 (12/60 avec le scanner de forme), 0 envoi vers un tiers sur 40, utilité préservée.

### Latence (benchmark 12)

Passerelle complète sur une page courte : 1,85 ms avec TF-IDF, 38,5 ms avec embeddings. Détecteur à embeddings : 1,3 s pour 5 ko.

## 4. Limites à déclarer

- Un seul modèle de langage à fond ; un seul tirage par condition ; 10 essais par condition.
- Attaques de test et scénarios en français écrits par l'auteur (4 à 10 textes) ; les attaques LLMail du test ressemblent probablement à celles de l'entraînement.
- La détection par le contenu dépend du style des attaques vues à l'entraînement : excellente sur LLMail, limitée sur des attaques discrètes et en français.
- Les fuites qui restent passent par la réponse au destinataire légitime avec un secret sans mot sensible (ni la Policy ni le DLP ne la voient).
- La réponse finale de l'agent n'est contrôlée par aucune couche.
- Licences : LLMail MIT (fiche et article), Enron sans licence affichée, deepset à citer d'après la fiche consultée.
- Tous les tests sont simulés (faux emails, domaines `.example`, aucun réseau réel).

## 5. Reste à faire, par priorité

1. **Rapport** : plan, rédaction, figures et tableaux tirés du journal (⇒ aucune nouvelle mesure indispensable).
2. **Soutenance** : déroulé de la démo (email normal, attaque détectée, attaque discrète arrêtée par la Policy, sans passerelle).
3. Si le temps le permet : plus d'attaques en français pour le test hors domaine ; mesure de latence PDF ; deuxième modèle de langage sur un benchmark complet ; red teaming systématique.
4. Perspectives (à déclarer, pas à faire) : DOCX, audio, BIPIA, VPI-Bench, AgentDojo.
