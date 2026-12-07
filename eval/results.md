# Évaluation

Les cas staged sont évalués en laissant de côté toutes les répétitions du même job_name.
Les règles et le seuil de similarité ont été choisis avec connaissance des 12 scénarios ; leurs scores sont descriptifs.
Les incidents organic, s'ils existent, sont rapportés séparément.

## staged

| Méthode | Corrects | Exactitude | Couverture |
|---|---:|---:|---:|
| rules | 60/60 | 100.0% | 100.0% |
| similar | 20/60 | 33.3% | 33.3% |

Détail par catégorie et matrice de confusion : `eval/results.json`.
