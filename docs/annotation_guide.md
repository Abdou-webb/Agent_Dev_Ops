# Guide d'annotation — cicd_v1.0

Objectif : chaque job en échec reçoit **une** catégorie, **une** cause racine et, si possible, un correctif. Ces labels servent de vérité terrain pour évaluer le triage (étapes 6 à 9).

## Lancer l'outil

```powershell
python scripts/annotate.py --annotator AB   # AB = tes initiales
```

L'outil affiche la fin du log et sauvegarde après chaque incident. `s` passe un incident, `q` quitte. On peut reprendre plus tard.

## Catégories (liste fermée, `scripts/labels.py`)

| Catégorie | Quand l'utiliser | Exemple de log |
|---|---|---|
| `test` | un test s'exécute et échoue | `AssertionError`, `FAILED test_x.py` |
| `build` | compilation ou packaging en erreur | `SyntaxError`, `error TS2304` |
| `dependency` | paquet introuvable ou incompatible | `No matching distribution`, `ModuleNotFoundError` |
| `lint` | style, format, typage | `flake8 F401`, `would reformat` |
| `config` | workflow, variable, secret ou chemin incorrect | `No such file or directory`, `secret is not set` |
| `permission` | droits refusés | `HTTP 403`, `Resource not accessible by integration` |
| `infra` | runner, réseau, service externe | `Could not resolve host`, `503` |
| `timeout` | dépassement de temps | `exit code 124`, `exceeded the maximum execution time` |
| `other` | rien ne colle | à justifier dans la cause |

## Règles

1. **Annoter à partir du log**, pas du nom du job ni du tableau de la sandbox.
2. Prendre la **première vraie erreur**. Les erreurs suivantes sont souvent des conséquences.
3. `ModuleNotFoundError` donne `dependency`, même si l'erreur sort pendant les tests.
4. Cause racine = une phrase factuelle : *quoi* + *où*. Ex. : « `requests==99.0.0` n'existe pas sur PyPI ».
5. Correctif = action concrète, ou vide si on ne sait pas. **Ne pas inventer.**
6. En cas de doute entre deux catégories, prendre `other` et écrire les deux dans la cause.
7. Ne jamais recopier un secret ou un email dans la cause ou le correctif.

## Contrôle qualité

- `python scripts/validate_dataset.py` refuse une catégorie inconnue ou une cause vide.
- Si possible, faire réannoter 10 incidents par une 2ᵉ personne et noter le taux d'accord dans le README.
