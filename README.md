\# TrustGate



Passerelle de sécurité contre l'injection de prompt indirecte pour agents IA.



\## Idée

Un agent IA qui lit des contenus externes (emails, documents, pages web...) peut être manipulé par des instructions cachées. TrustGate se place entre l'agent et ses outils : il étiquette la provenance des contenus, contrôle chaque action avant exécution, filtre les sorties et journalise tout.



\## Structure

\- trustgate/ : code du projet (scanner, gateway, adapters, agent)

\- policies/ : réservé (les règles sont dans trustgate/gateway/policy.py et dlp.py)

\- prototypes/ : premiers scripts d'essai

\- data/ : données (non versionnées)

\- results/ : résultats chiffrés

\- tests/ : tests

\- docs/ : documentation et journal de bord



\## Installation (Windows)

python -m venv venv

venv\\Scripts\\activate

pip install -r requirements.txt

ollama pull llama3.1:8b



\## État d'avancement

Voir docs/JOURNAL.md

