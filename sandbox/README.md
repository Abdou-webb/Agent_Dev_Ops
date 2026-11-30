# Sandbox d'échecs CI

Ce dossier sert à créer un **dépôt GitHub séparé** (ex. `Agent_Dev_Ops-sandbox`) qui échoue volontairement. Le but est d'avoir rapidement de vrais logs d'échec GitHub Actions. Ne pas le mettre dans le dépôt principal, sinon la CI principale passe au rouge.

## Mise en place

```powershell
# 1. créer un dépôt vide sur GitHub, puis :
mkdir ..\Agent_Dev_Ops-sandbox
Copy-Item -Recurse sandbox\.github ..\Agent_Dev_Ops-sandbox\
cd ..\Agent_Dev_Ops-sandbox
git init; git add .; git commit -m "sandbox echecs CI"
git remote add origin https://github.com/<user>/Agent_Dev_Ops-sandbox.git
git push -u origin main

# 2. lancer le workflow plusieurs fois (12 jobs en échec par run)
gh workflow run failures.yml
```

5 runs donnent environ 60 jobs en échec.

## Collecte

```powershell
$env:GITHUB_TOKEN = "<token fine-grained, Actions: read>"
python scripts/collect_github_actions.py --repo <user>/Agent_Dev_Ops-sandbox --only-failures --origin staged --limit 10
```

## Labels

```powershell
python scripts/label_sandbox.py   # applique expected_labels.json aux incidents staged
```

Les labels de référence sont dans [expected_labels.json](expected_labels.json). Si tu ajoutes un cas dans `failures.yml`, ajoute aussi sa ligne dans ce fichier.

## Catégories attendues

| Cas | Catégorie attendue |
|---|---|
| case-01, case-02 | test |
| case-03, case-04, case-05 | dependency |
| case-06 | lint |
| case-07 | build |
| case-08, case-09 | config |
| case-10 | permission |
| case-11 | infra |
| case-12 | timeout |

## Limites

- Les cas sont simples et se répètent d'un run à l'autre. Il faut les compléter avec des échecs « organic » venant de vrais projets (`--origin organic`).
- À l'évaluation, ne pas mélanger les runs d'un même cas entre train et test.
