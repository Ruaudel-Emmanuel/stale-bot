# stale-bot

Déploiement du bot officiel **[actions/stale](https://github.com/actions/stale)** sur tous les
dépôts actifs du compte. **Complémentaire de GitHub-Auditor** (qui ne fait que *rapporter*) :
ici le bot *agit* — label « stale » puis fermeture automatique.

## ⚙️ Comportement (template `stale.yml`)

- **Cron natif GitHub** : `30 3 * * *` → 1x/jour à 03:30 UTC, sur les runners GitHub
  (aucune ressource VPS, pas de systemd timer). Déclenchable à la main : `workflow_dispatch`.
- **Issues** : stale après **60 j** sans activité → fermeture auto **14 j** après (74 j au total).
- **PR** : stale après **90 j**, fermeture **30 j** après.
- **Exemptions** : labels `pinned`, `security`. Le bot ignore toute issue/PR avec activité récente.
- Permissions du workflow : `issues: write`, `pull-requests: write` (GITHUB_TOKEN).

### Personnaliser `stale.yml`

| Paramètre | Valeur actuelle | Effet |
|---|---|---|
| `cron: '30 3 * * *'` | 03:30 UTC chaque jour | fréquence du run (cron GitHub natif) |
| `days-before-stale` | 60 | issue marquée « stale » après 60 j sans activité |
| `days-before-close` | 14 | issue fermée 14 j après le label stale |
| `days-before-pr-stale` | 90 | PR marquée stale après 90 j |
| `days-before-pr-close` | 30 | PR fermée 30 j après |
| `stale-issue-label` | `stale` | label posé (créé si absent) |
| `exempt-issue-labels` / `exempt-pr-labels` | `pinned,security` | labels qui empêchent toute action |
| `*-message` | messages FR | textes publiés en commentaire |
| `uses: actions/stale@<SHA-40>` | v11 épinglé | **toujours épingler en SHA-40** (supply chain) |

### Intégrer sur votre propre dépôt

```bash
mkdir -p .github/workflows
cp stale.yml .github/workflows/stale.yml   # ce template, déjà épinglé en SHA
git add .github/workflows/stale.yml
git commit -m "chore: ajoute le bot stale (1x/jour)"
git push
```

Le bot tourne ensuite seul, 1x/jour, sans aucune ressource serveur.

### Logs

Chaque run est visible dans l'onglet **Actions → « Stale issues & PRs »** du dépôt cible
(détails par étape, nombre d'issues/PR traitées). Pour un run manuel avec logs frais :
Actions → Run workflow (`workflow_dispatch`).

## 🧪 Tests

```bash
python3 -m unittest discover -s tests -v
```

10 tests, 100 % stdlib, aucun réseau : déploiement (main direct / main protégé → branche+PR /
déjà présent / erreur), lecture du PAT, envoi Telegram dégradé, et **garde-fous sur le
template** (SHA-40 épinglé, paramètres clés présents, template racine = copie déployée).

## 🚀 Déploiement sur tous les dépôts

- Push direct sur `main` quand c'est autorisé.
- Si `main` est protégé (ruleset « PR requise ») → branche `chore/add-stale-bot` + **PR ouverte** :
  à merger manuellement (liste dans le rapport Telegram).
- Rapport Telegram à chaque déploiement. PAT : `Contents: read+write`.

## 🧪 Test

Après déploiement sur un repo, déclencher un run manuel :
Actions → « Stale issues & PRs » → Run workflow (ou API `workflow_dispatch`).
Vérifier ensuite l'onglet Issues : les issues inactives > 60 j portent le label `stale`.

## 🔒 Sécurité

Aucun secret dans ce repo. Le PAT reste dans `/home/ubuntu/.env` sur le VPS.
