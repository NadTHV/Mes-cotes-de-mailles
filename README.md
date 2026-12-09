> ## ⚠️ Projet personnel, pas d'intérêt pour vous ⚠️
>
> Je passe mon projet en public, juste pour les Actions gratuites, car il n'a aucun intérêt pour le public car trop personnel.
>
> ## ⚠️ Personal project, no interest to you ⚠️
>
> I'm making my project public just to get the free Actions minutes, since it has no interest to the public — it's way too personal.


# mes-cotes-de-mailles

Extraction des données des courses **PMU** (programme, chevaux, cotes en direct, arrivées, rapports).
Le projet **ne fait que de l'extraction** : aucune statistique, aucune alerte (mail, ntfy, SMS).
Ces parties restent dans le dépôt privé `pmu-suivi-cotes`.

## Ce que fait le projet

- Source : API JSON publique du site pmu.fr/turf (cotes PMU en direct, infos des courses et des chevaux, arrivées, rapports).
- Plage d'extraction : de 10h à 22h (heure de Paris), puis récupération des arrivées jusqu'à 90 min après.
- Relevés de cotes par course : à 10h pour toutes les courses, puis T-120 min, toutes les 4 min jusqu'à T-60, toutes les 2 min jusqu'à T-30, toutes les minutes jusqu'au départ. Puis cotes finales, arrivée définitive et rapports.
- **Un seul fichier par jour** : `aaaa_mm_jj_etat.json`, qui contient toutes les données extraites (courses, chevaux, relevés, cotes finales, arrivée, rapports).

## Où est écrit le fichier

Le dossier de sortie est la variable d'environnement `OUTPUT_DIR` (défaut : `data/extraction`, ignoré par git).
Le fichier a **le même nom et le même format** que `data/state/aaaa_mm_jj_etat.json` du projet privé `pmu-suivi-cotes` :
ce dernier peut donc le relire pour produire Excel/CSV, récapitulatif, statistiques et alertes.

### Écrire directement dans le dépôt privé `pmu-suivi-cotes` (GitHub Actions)

Oui, c'est possible, et c'est ce que fait le workflow `.github/workflows/extraction-pmu.yml` :
1. il récupère le dépôt privé `NadTHV/pmu-suivi-cotes` dans le dossier `donnees-privees/` ;
2. il écrit le fichier du jour dans `donnees-privees/data/state/` ;
3. il fait un commit et un push dans le dépôt privé toutes les 10 min, puis à la fin.

Le dépôt public ne contient donc aucune donnée. Réglages en haut du workflow : `DATA_REPO` et `DATA_DIR`.

**Secret à créer** (Settings › Secrets and variables › Actions de ce dépôt) :
- `DATA_REPO_TOKEN` : jeton GitHub *fine-grained* (Settings › Developer settings › Personal access tokens › Fine-grained tokens),
  limité au **seul** dépôt `pmu-suivi-cotes`, permission **Contents : Read and write**. Il expire : pensez à le renouveler.

Le lancement automatique (`schedule`) est **actif** : un déclenchement **toutes les 30 min** (cron `0,30 7-20 * * *`, soit 08h00–21h30 heure de Paris en hiver).
GitHub retarde ou saute régulièrement des crons ; en multipliant les déclenchements, un cron manqué est rattrapé 30 min plus tard.
Le groupe `concurrency` ne garde qu'un seul run en attente : pas de doublon, relais quasi continu (limite GitHub = 6 h par job).
Le script gère lui-même la fenêtre 10h–22h Europe/Paris (hiver comme été) et reprend le fichier du jour s'il existe déjà.
Pour désactiver, commentez le bloc `schedule` du workflow ; le lancement manuel (onglet Actions › Run workflow) reste toujours possible.

## Utilisation en local

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest                     # tests
python -m pmu_extraction once        # un seul cycle puis écriture du fichier
python -m pmu_extraction run         # extraction continue 10h-22h
python -m pmu_extraction run --date 2026-12-08
```

Pour écrire dans un clone local du dépôt privé : copiez `.env.example` en `.env` et renseignez
`OUTPUT_DIR=<chemin-du-clone>/pmu-suivi-cotes/data/state`.

## Indicateurs de complétude (pour filtrer les statistiques)
Le fichier du jour contient, en plus des données, des indicateurs qui permettent au projet de statistiques
d'écarter les courses ou journées dont l'extraction est incomplète (run lancé en retard, cron sauté...).
Ils sont recalculés à chaque écriture et sont sans effet sur les autres champs (le projet privé les ignore).
- **`races.<course>.qualite`** : `statut_extraction` (`COMPLET`, `PARTIEL`, `EN_COURS`, `ANNULEE`), `complet` (booléen),
  `raisons` (ex. `releves_insuffisants`, `premier_releve_trop_tardif`, `arrivee_absente`, `rapports_absents`),
  `releves_attendus` / `releves_pris`, `couverture_pct`, `premier_releve_min_avant_depart`, `releves_en_retard`,
  `retard_max_s`, `cotes_finales`, `arrivee`, `rapports`.
- **`qualite_jour`** : nombre de courses, annulées, complètes, partielles, en cours, `taux_complet_pct` et `jour_complet`.
- **`runs`** : heure de démarrage de chaque relais GitHub Actions de la journée (repère les trous).
Les seuils (couverture minimale, 1er relevé, retard toléré, rapports exigés) sont dans `config.py` (variables `QUALITY_*`).
Dans les statistiques, ne retenez que les courses `complet == true` (ou `couverture_pct` suffisant selon l'analyse).## Organisation du code (modulaire)

| Module | Rôle |
|---|---|
| `config.py` | **Tous les réglages** : horaires, calendrier des relevés, API, délais, libellés, dossier de sortie |
| `pmu_client.py` | Appels HTTP à l'API PMU (repli entre hôtes, tentatives) |
| `pmu_parser.py` | Transformation des réponses JSON en données simples |
| `schedule.py` | Calcul des horaires de relevé de chaque course |
| `storage.py` | Lecture/écriture du fichier du jour (permet la reprise après un arrêt) |
| `quality.py` | Indicateurs de complétude des données (par course et par jour) |
| `extractor.py` | Boucle d'extraction (relevés, résultats, rapports) |
| `__main__.py` | Lignes de commande `run` et `once` |

## Confidentialité (avant de passer le dépôt en public)

- Aucun secret ni donnée dans le code. `data/`, `.env` et `donnees-privees/` sont dans `.gitignore`.
- Les logs des runs ne contiennent aucune cote ni nom de cheval (seulement des compteurs et des erreurs), car ils sont lisibles par tous sur un dépôt public.
- Le jeton `DATA_REPO_TOKEN` est un secret GitHub : il n'apparaît jamais dans les logs.

## Limites

- **Cote PMH :** l'API PMU n'en expose pas ; la « cote de référence » PMU est enregistrée à la place.
- **Précision :** GitHub peut retarder, voire sauter, des tâches planifiées (d'où le cron toutes les 30 min) ; un run lancé en retard perd les relevés manqués. Pour une précision à la minute, lancez `python -m pmu_extraction run` sur une machine allumée en continu.

