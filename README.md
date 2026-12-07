# Agent_Dev_Ops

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
`exclude_job` empêche qu'un cas retrouve ses copies provenant des autres runs.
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

Le LLM est facultatif : définir `ANTHROPIC_API_KEY` et `ANTHROPIC_MODEL`, puis
ajouter `--llm`. Les réponses sont mises en cache dans `data/cache/`, ignoré
par Git. La réponse JSON est validée ; en cas d'erreur, le rapport revient
au triage. Les tests n'appellent pas l'API. Vérifier le masquage des logs avant
tout usage avec des secrets réels : les motifs actuels ne couvrent pas tous
les formats possibles.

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
