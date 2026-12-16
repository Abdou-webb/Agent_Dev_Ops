# Agent_Dev_Ops

## Interface web locale

Sous Windows, démarrer Docker Desktop (conteneurs Linux), puis double-cliquer
sur **Demarrer.cmd** avec Python 3.12 et Chrome installés. Le premier lancement
télécharge les images et prépare PostgreSQL. Depuis la racine du dépôt :

```sh
python scripts/init_env.py
docker compose up -d --build --wait
```

Ouvrir [la console locale](http://127.0.0.1:8765). Arrêter avec `docker compose down`.
Le serveur écoute uniquement sur la machine locale. Aucun jeton n'est requis.

1. **Vue d'ensemble** présente les jobs importés dans PostgreSQL.
   Cliquer sur une catégorie du graphique pour filtrer les incidents.
2. Ouvrir un incident pour examiner les preuves et les voisins TF-IDF.
   La cause et la correction de référence proviennent des annotations du scénario.
3. **Analyser un log** accepte du texte ou un fichier UTF-8 de 100 000 caractères maximum.
   Par défaut, l'analyse est locale. Pour activer Qwen, définir `GROQ_API_KEY` dans
   le fichier local `.env` ignoré par Git, puis lancer `docker compose up -d --build --wait`.
   Cocher **Ajouter une analyse Qwen via Groq** pour un seul diagnostic.
   Groq reçoit le log nettoyé, les résultats des règles et les résumés des incidents proches.
   Retirer les secrets avant l'envoi, le masquage est partiel. La réponse web
   n'est pas mise en cache sur disque. Si elle échoue à la validation, la console
   affiche le diagnostic local. L'export JSON inclut les lignes nettoyées.
4. **Évaluation** lit le dernier rapport `eval/results.json`. Relancer la commande
   d'évaluation ci-dessous et actualiser la page pour afficher un nouveau rapport.
5. Dans un incident, simuler un commentaire ou une relance et consulter le
   **Journal d'audit**. Le serveur impose la simulation. Les opérations GitHub
   réelles restent accessibles uniquement par la CLI.

6. **Diagnostics** liste les 200 dernières analyses, y compris les ouvertures
   d'incidents. Pour les logs libres, seuls la date, la catégorie, la méthode et
   le nombre de voisins sont conservés. Le texte original reste en mémoire.

### Stockage et exploitation

FastAPI sert les fichiers React et l'API sur le port local 8765. PostgreSQL 17
reste sur le réseau Docker interne. Les routes sont décrites dans
[OpenAPI](http://127.0.0.1:8765/openapi.json).
SQLAlchemy Core interroge les tables créées par Alembic au démarrage.
Le volume `pgdata` conserve les données entre deux lancements. Conserver
le fichier local `.env` associé au volume. Il contient le mot de passe généré
une seule fois. Ne pas utiliser `docker compose down -v` pour un arrêt ordinaire.

Les tables users et projects identifient les propriétaires GitHub et les
approbateurs déclarés. Elles ne fournissent pas d'authentification utilisateur.
Chaque projet regroupe des exécutions (pipeline_runs), puis des jobs et des
incidents. Les tables diagnoses, actions et audit_logs enregistrent les analyses
et les décisions. Le corpus Loghub est stocké séparément dans system_logs.

Après une mise à jour des fichiers JSONL, lancer `docker compose restart api`.
Les imports utilisent une empreinte par fichier et mettent à jour les clés
existantes sans effacer les anciennes données. La CLI continue de fonctionner
sur fichiers. Le journal CLI est importé à l'ouverture de l'audit et les nouvelles
simulations web sont enregistrées directement dans PostgreSQL.

Pour consulter les services et les tables :

```sh
docker compose ps
docker compose logs --tail 30 api
docker compose exec db psql -U agent -d agent -c "\dt"
```

### Développement du frontend

Les composants React et TypeScript se trouvent dans `frontend/src`.
La console utilise Lucide pour les icônes, SVG pour la répartition et une grille
interactive pour accéder aux jobs de chaque exécution. Le serveur Python sert
directement les fichiers compilés du dossier `web/`. Node.js est nécessaire
uniquement pour modifier et reconstruire ces fichiers.

Avec Node.js 24 et npm, depuis la racine du dépôt :

```sh
npm --prefix frontend ci
npm --prefix frontend run build
```

Pour travailler avec rechargement automatique, garder les services Docker
actifs et lancer `npm --prefix frontend run dev` dans un terminal.
Ouvrir http://127.0.0.1:5173. Vite transmet les requêtes API au port 8765.
Après modification des sources, reconstruire puis versionner aussi `web/`.

Projet Agent IA de diagnostic des échecs CI/CD et de déploiement, conçu pour des actions graduées, auditables et validées par un humain.

## État initial

On a commence le projet par presenter une dataset reelle  : [la fiche de données](DATASET_CARD.md) et `data/processed/observability_v0.1.jsonl`. Le dataset traité est versionné. Pour le reconstruire depuis Loghub :

```powershell
./scripts/fetch_sources.ps1
python scripts/build_dataset.py
```

Vérifier le dataset déjà versionné :

```powershell
python scripts/validate_dataset.py
```

## Collecte CI/CD réelle

Le collecteur GitHub Actions importe les jobs réellement exécutés, y compris les échecs, dans un dataset distinct. Il ne fabrique pas de cause racine ni de correctif.

```powershell
$env:GITHUB_TOKEN = "votre-token-fine-grained-actions-read"
python scripts/collect_github_actions.py --repo Abdou-webb/Agent_Dev_Ops
```

Les données sont ajoutées dans `data/processed/cicd_v1.0.jsonl`. Pour un dépôt privé, le token doit avoir uniquement les permissions de lecture Actions et Contents nécessaires ; ne le placez jamais dans le fichier ou les logs.

Options utiles :
- `--only-failures` : garde seulement les jobs en échec ;
- `--origin staged` : échec provoqué volontairement (voir [sandbox/](sandbox/README.md)), `organic` par défaut.

Les logs sont masqués (emails, IPv4, tokens) puis coupés autour des lignes `##[error]` (300 lignes max).

## Annotation

```powershell
python scripts/annotate.py --annotator AB
```

Règles et catégories : [docs/annotation_guide.md](docs/annotation_guide.md).

## Triage et incidents similaires

Le triage lit le log du job, ignore l'en-tête du runner et l'écho de la commande,
puis renvoie une catégorie, l'étape fautive fournie par GitHub Actions et les
lignes qui justifient la catégorie. Il n'utilise pas le nom du job comme indice.

```powershell
python -m scripts.run_triage
```

Ce premier score porte sur les incidents déjà connus. Il ne remplace pas une
évaluation sur des incidents indépendants.

La recherche d'incidents similaires (`agent/similar.py`) compare les logs
nettoyés avec TF-IDF et cosinus. `find_similar(log, records, k=3,
exclude_job=...)` renvoie les causes et correctifs des voisins labellisés.
`exclude_job` empêche qu'un cas retrouve ses copies provenant des autres runs ;
`exclude_incident` écarte seulement l'incident analysé.
Les voisins dont le score cosinus est inférieur à 0,15 sont omis ; un corpus
sans correspondance suffisamment proche donne une liste vide.
Les 60 échecs actuels proviennent de 12 cas répétés cinq fois ; un score de
similarité honnête doit donc exclure toutes les copies du cas évalué.

## Tests

```powershell
pip install -r requirements.txt
python -m pytest -q
python scripts/validate_dataset.py   # valide les 2 datasets + verifie le masquage
```

Les scripts (`python scripts/...`, `python eval/run_eval.py`) et `pytest`
fonctionnent depuis n'importe quel dossier : les chemins par défaut partent de
la racine du dépôt. `python -m agent` exige que la racine soit le dossier
courant ou figure dans `PYTHONPATH`.

## Diagnostic complet

```text
GitHub Actions ou dataset -> masquage -> triage -> incidents similaires
                                            -> diagnostic LLM facultatif
                                            -> rapport -> politique -> action + audit
```

Le mode local ne nécessite pas de token :

```powershell
python -m agent diagnose --incident-id 61ae56c83043cbcea14c5086d1b32ae5aad79b9f82dc0fcd0d97b90f2264602a
```

Cet exemple renvoie `permission`, l'étape `Run case` et la preuve
`Resource not accessible by integration`. Sans LLM, la cause et le correctif
restent vides si les règles ne permettent pas de les établir.

Pour analyser un run GitHub Actions, définir `GITHUB_TOKEN` avec l'accès en
lecture à Actions, puis lancer :

```powershell
python -m agent diagnose --repo Abdou-webb/Agent_Dev_Ops-sandbox --run-id 46463935022
```

Le log d'un run est préparé comme dans le collecteur : masqué, puis coupé
autour des lignes `##[error]` (300 lignes max). L'identifiant d'incident est le
même que dans le dataset. Pour un incident du dataset (`--incident-id`), les
autres runs du même job sont écartés des voisins. Pour un nouveau run
(`--run-id`), l'historique du même job est conservé et seul l'incident
lui-même est écarté. Sans token, ou si GitHub refuse la requête, la commande
s'arrête avec un message d'erreur, sans trace Python.

Le rapport est écrit en UTF-8, y compris quand la sortie est redirigée vers un
fichier. Sous Windows PowerShell 5.1, exécuter d'abord
`[Console]::OutputEncoding = [Text.Encoding]::UTF8` pour que la redirection
`>` conserve les accents.

### Diagnostic LLM : Qwen via Groq

Le LLM est facultatif. Le projet utilise le modèle Qwen `qwen/qwen3.8-27b`
via l'API Groq. Créer une clé sur [console.groq.com/keys](https://console.groq.com/keys),
puis ajouter `--llm` :

```powershell
python -m agent diagnose --incident-id 61ae56c83043cbcea14c5086d1b32ae5aad79b9f82dc0fcd0d97b90f2264602a --llm
# Clé API Groq (saisie masquée) : ****
```

La CLI lit `GROQ_API_KEY` dans l'environnement puis dans le fichier local `.env`.
En l'absence de clé, elle la demande au lancement avec une
saisie masquée. Elle est demandée une seule fois par commande, reste en mémoire
et n'est jamais écrite sur disque, ni dans le cache, ni dans l'audit. Les clés
`gsk_…` sont masquées comme les autres jetons. Pour ne pas la retaper pendant
une session PowerShell :

```powershell
$env:GROQ_API_KEY = Read-Host "Clé Groq" -MaskInput   # PowerShell 7 ; sinon la saisie au lancement suffit
```

Sans terminal interactif (CI, redirection de l'entrée) et sans `GROQ_API_KEY`,
la commande s'arrête avec un message d'erreur. `GROQ_MODEL` permet de changer
de modèle Groq. Les options propres à Qwen 3.8 (`reasoning_effort: none`,
`reasoning_format: hidden`) ne sont envoyées qu'à ce modèle. La requête utilise
le mode JSON de Groq. Le rapport indique le modèle consulté (`llm_model`).

Les réponses sont mises en cache dans `data/cache/`, ignoré par Git, selon le
modèle, le prompt et le contexte. La réponse JSON est validée : catégorie
connue, confiance entre 0 et 1, et au moins une preuve citée du log, soit une
ligne entière, soit un extrait d'au moins 10 caractères. En cas d'erreur
(réponse invalide, clé refusée, réseau), le rapport revient au triage et
indique `fallback_reason` et `fallback_detail`. Les tests n'appellent pas
l'API. Seul un contexte masqué est envoyé à Groq. Vérifier le masquage des logs
avant tout usage avec des secrets réels : les motifs actuels ne couvrent pas
tous les formats possibles.

## Évaluation et actions

```powershell
python -m eval.run_eval --methods rules similar
```

Les résultats sont dans [eval/results.md](eval/results.md) et
[eval/results.json](eval/results.json). Les règles classent 60/60 incidents
connus ; la similarité atteint 20/60 (33,3 %) en laissant chaque scénario
entier de côté et s'abstient si aucun voisin n'atteint le seuil. Le corpus
contient 12 scénarios artificiels répétés cinq fois.
Il faut ajouter des échecs naturels annotés avant de généraliser ces scores.

Les actions sont limitées au dépôt sandbox. Un commentaire de PR ou une relance
demande `--approve NOM`. Sans `--execute`, la commande simule l'action. Une
relance exige une catégorie `infra` ou `timeout`, une branche non principale,
et ne peut être exécutée qu'une fois par run selon le journal local. Les
tentatives autorisées et refusées sont inscrites dans `logs/audit.jsonl`,
ignoré par Git. Exemple de simulation :

```powershell
python -m agent diagnose --incident-id 61ae56c83043cbcea14c5086d1b32ae5aad79b9f82dc0fcd0d97b90f2264602a --action comment --pr 1 --approve AB
```

Rollback et déploiement en production sont refusés. L'action réelle exige
en plus un token GitHub limité au dépôt sandbox et `--execute`.

## Limites et enseignements

Les 12 cas sandbox sont utiles pour tester le pipeline, mais ne représentent
pas la variété des incidents de projets réels. Le score des règles reflète
aussi le fait que leurs motifs ont été conçus après lecture de ces cas.
L'évaluation de similarité laisse un cas entier de côté et révèle une
généralisation encore faible. La prochaine amélioration prioritaire est
l'ajout d'incidents `organic` annotés par une personne, idéalement issus de
plusieurs dépôts et périodes. L'annotation de cas provoqués doit partir du
scénario attendu, tandis que les cas naturels doivent être jugés à partir du
log. Le collecteur a nécessité un traitement particulier des redirections de
logs GitHub et du texte parasite du runner.

## Feuille de route

1. **Dataset v0.1 — terminé** : logs publics réels et traitement reproductible.
2. **Dataset CI/CD v1.0** : collecteur GitHub Actions/Jenkins, masquage des secrets, annotation humaine des causes et correctifs.
3. **Triage — terminé** : règles et recherche TF-IDF d'incidents similaires ; l'évaluation indépendante reste à faire.
4. **Évaluation — première version** : séparation par scénario, métriques et matrice de confusion. À compléter avec des incidents naturels.
5. **Actions contrôlées — première version** : rapport, commentaire et relance sur sandbox avec approbation, simulation et audit. La PR brouillon reste une suite possible.

## Politique de sécurité

Les extraits sont masqués avant l'appel facultatif au modèle. Vérifier ce masquage pour chaque nouvelle source de logs. Toute action tentée est journalisée avec preuve, règle appliquée, approbateur et résultat. Les opérations de production et les rollbacks sont refusés par la politique v1.0.
