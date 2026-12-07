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
Les 60 échecs actuels proviennent de 12 cas répétés cinq fois ; un score de
similarité honnête doit donc exclure toutes les copies du cas évalué.

## Tests

```powershell
pip install -r requirements.txt
python -m pytest -q
python scripts/validate_dataset.py   # valide les 2 datasets + verifie le masquage
```

## Feuille de route

1. **Dataset v0.1 — terminé** : logs publics réels et traitement reproductible.
2. **Dataset CI/CD v1.0** : collecteur GitHub Actions/Jenkins, masquage des secrets, annotation humaine des causes et correctifs.
3. **Triage — terminé** : règles et recherche TF-IDF d'incidents similaires ; l'évaluation indépendante reste à faire.
4. **Évaluation** : jeux de test séparés par dépôt et période ; métriques de diagnostic, utilité et sécurité.
5. **Actions contrôlées** : lecture seule, relance idempotente hors production, puis PR brouillon ; rollback uniquement avec validation explicite.

## Politique de sécurité

Les secrets ne sont pas envoyés au modèle. Toute action est journalisée avec preuve, politique appliquée, approbateur et résultat. Les opérations de production et les rollbacks exigent une approbation humaine.
