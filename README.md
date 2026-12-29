# TrustGate

Passerelle de sécurité contre l'injection de prompt indirecte pour agents IA. Tout est simulé : aucun vrai email ni site.

## Idée
Un agent qui lit des emails, des PDF ou des pages web peut être manipulé par des instructions cachées. TrustGate se place entre l'agent et ses outils : provenance des contenus, contrôle des actions (Policy), contrôle des données sortantes (DLP, suivi de provenance), analyse du contenu et journal.

## Structure
- trustgate/ : passerelle, scanners, adaptateurs
- app/ : démo Streamlit
- prototypes/ : benchmarks et entraînement
- tests/ : tests sans modèle de langage
- results/ : résultats chiffrés
- docs/ : journal de bord et état d'avancement

## Installation (Windows)
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    ollama pull llama3.1:8b
    $env:PYTHONPATH="."
    python prototypes\train_detecteur_llmail.py tfidf 150

La dernière commande crée le détecteur (le dossier models/ n'est pas versionné).

## Tests
    python tests\test_web.py
    python tests\test_scanner_contract.py
    python tests\test_provenance.py

## Démo
    $env:PROVENANCE="1"
    python -m streamlit run app\demo.py

## Résultats et limites
Voir docs/AVANCEMENT.md et docs/JOURNAL.md.
