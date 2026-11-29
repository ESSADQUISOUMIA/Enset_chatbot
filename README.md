# ENSET Chatbot

Chatbot local Streamlit + Ollama avec les modèles `llama3.2` et `qwen:0.5b`.

## Personne 1 — Conversations et interface (Amélioration 1 + éléments de l'Amélioration 5)
- Plusieurs conversations dans la même session (`st.session_state`), bouton « Nouvelle conversation ».
- Liste des conversations : sélection, consultation, suppression (y compris la conversation active ou la dernière).
- Titre automatique à partir du premier message.
- Modèle enregistré **par réponse** : on peut passer de Llama 3.2 à Qwen 0.5B dans une même conversation.
- Export TXT / JSON de la conversation active, et JSON de toutes les conversations (boutons désactivés si vide).
- Navigation Conversation / Comparaison (le mode Comparaison appelle le module de la Personne 2 dès qu'il existe).
- Indicateur pendant la génération (nom du modèle, puis curseur de streaming) et message d'erreur clair si Ollama est indisponible.
- Logo et thème sobre sans emojis.

## Personne 2 — Comparaison et robustesse (Amélioration 2 + éléments de l'Amélioration 5)
- Détection des modèles Ollama **réellement installés** : la liste fixe `AVAILABLE_MODELS` est remplacée au démarrage. Les modèles d'embedding (qui ne savent pas discuter) sont retirés ; `llama3.2` et `qwen:0.5b` apparaissent en premier.
- Vérification de l'accès au service : statut « Ollama : connecté — N modèle(s) installé(s) » dans la barre latérale, alerte rouge s'il est inaccessible.
- Mode **Comparaison des modèles** : une question, deux modèles au choix (Modèle A / Modèle B), envoi avec les **mêmes paramètres** de génération (affichés sous le formulaire), réponses **côte à côte** en streaming.
- Les deux modèles répondent l'un après l'autre, pour disposer des mêmes ressources de la machine (mesures comparables pour P3).
- Gestion des erreurs avec des messages clairs : service arrêté (`ollama serve`), modèle absent (`ollama pull <modèle>`), erreur pendant la génération. Une erreur sur un modèle s'affiche dans sa colonne sans bloquer l'autre.
- Historique des comparaisons de la session et export JSON (`comparaisons.json`).

## Personne 3 — Performances
- Chaque réponse affiche le temps total, le temps jusqu'au premier token (TTFT), le nombre de tokens générés et le débit en tokens/s.
- Le TTFT est mesuré entre le début de la consommation du flux Ollama et son premier morceau de texte non vide.
- Le nombre de tokens et le temps de génération proviennent des statistiques de fin de flux renvoyées par Ollama.
- Pendant la génération, le moniteur relève les pics CPU, RAM système et RAM du chatbot avec `psutil`.
- Sur une machine NVIDIA équipée de `nvidia-smi`, les pics d'utilisation GPU et de mémoire vidéo sont aussi affichés ; sinon l'indisponibilité du GPU est signalée.
- Le mode Comparaison présente un tableau récapitulatif des mesures de la session et des graphiques de temps de réponse, TTFT et tokens/s pour la dernière question.

## Installation (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull llama3.2
ollama pull qwen:0.5b
streamlit run app.py
```
Lancer la commande depuis le dossier qui contient `app.py`. Si Ollama ne tourne pas en tâche de fond : `ollama serve`.

## Organisation
```
app.py                    assemblage, paramètres de génération, boucle de chat
modules/conversations.py  données (créer, supprimer, ajouter, exporter) — aucun rendu
modules/interface.py      sidebar, historique, export, indicateur de génération
modules/styles.py         thème CSS et logo
modules/ollama_client.py  (P2) accès à Ollama : modèles installés, service, erreurs claires — aucun rendu
modules/model_comparison.py (P2) page Comparaison des modèles
modules/hardware_monitor.py (P3) mesure CPU/RAM avec psutil et GPU NVIDIA si disponible
assets/logo.svg           logo 
.streamlit/config.toml    couleurs des composants natifs
```

## Interfaces à préserver pour P2 et P3
| Interface | Utilisée par |
|---|---|
| `conversations.add_message(role, content, model=None, metrics=None)` | app.py |
| `conversations.get_messages_for_model()` | app.py, P2 |
| `interface.stream_with_indicator(placeholder, chunks, model_name)` | app.py |
| `interface.AVAILABLE_MODELS` | P2 (détection dynamique) |
| `model_comparison.render_comparison_page(available_models, options)` | fournie par P2 |
| `performance.measure_stream(chunks, metrics)` | mesure la durée totale, le TTFT et les statistiques Ollama |
| `ollama_client.stream_chat(model, messages, options)` | app.py, P2, P3 |
| `ollama_client.get_installed_models()` / `check_service()` | app.py, P2 |
| `model_comparison.generate_answer(model, question, options, placeholder)` → `{model, answer, error, metrics}` | P3 |

## Tests manuels
1. Envoyer une question : réponse en streaming, titre mis à jour, légende « Modèle : … ».
2. Nouvelle conversation, nouvelle question, retour à la précédente : historiques distincts.
3. Changer de modèle en cours de conversation : chaque réponse garde son modèle ; export TXT : `[Assistant (qwen:0.5b)]`.
4. Ouvrir une conversation : le sélecteur de modèle se remet sur son dernier modèle.
5. Exports TXT / JSON / tout (accents corrects), désactivés si la conversation est vide.
6. Supprimer la conversation active, puis toutes : une conversation vide est recréée.
7. Mode Comparaison : choisir deux modèles, poser une question, les deux réponses s'affichent côte à côte avec les paramètres utilisés.
8. Arrêter Ollama puis envoyer un message : message d'erreur visible, pas de plantage.
9. Barre latérale : le statut Ollama indique le nombre de modèles installés ; le sélecteur ne propose que ces modèles.
10. Changer de mode puis revenir sur Comparaison : la dernière comparaison est toujours affichée, les précédentes sont dans « Comparaisons précédentes ».
11. Arrêter Ollama puis ouvrir Comparaison : message « Le service Ollama est inaccessible… », pas de plantage.
12. Effectuer une comparaison : le tableau récapitule les mesures de la session et trois graphiques comparent temps de réponse, TTFT et débit pour la dernière question.

Les discussions sont conservées pendant la session seulement (un rechargement F5 les efface : utiliser l'export).
