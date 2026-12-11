# PREV_RISQUE · Risques naturels par commune

Projet du bureau d'études 2026-2027 (ENSAR, 2ᵉ année Science des données, Université de Poitiers) :
base territoriale unifiée sur les risques naturels et technologiques, à l'échelle de la **commune**,
et application interactive pour l'explorer.

**Équipe** : Axelle Blanchet, Mathis Boutin, Lanseni Camara, Younes Ouloum.

## Ce que contient le dépôt

```
.
├── app/
│   ├── app.py                  # Application Streamlit
│   ├── requirements.txt
│   └── .streamlit/config.toml  # Thème
├── data/
│   └── clean/                  # Données nettoyées (voir ci-dessous)
├── latex/
│   └── main.tex                # Source du livrable 3 (rapport)
└── README.md
```

## Périmètre

- France entière, une ligne par commune, clé = code INSEE (5 caractères, en texte).
- Référentiel géographique : COG 2026, soit **34 875 communes** et **126 variables**.
- Les anciens codes sont convertis grâce à la table de passage de l'INSEE ; Paris, Lyon et Marseille sont traitées comme des communes entières.

## Sources

| Source | Contenu |
|---|---|
| Géorisques (GASPAR), export du 5 octobre 2026 | Arrêtés de catastrophe naturelle (CatNat), risques du DDRM, PPR naturels, technologiques et miniers, AZI, DICRIM, TIM |
| INSEE | Population, logements, établissements, niveau de vie, structure par âge (RP 2022), table de passage des codes |
| Corine Land Cover 2018 | Occupation du sol |
| Communes de France 2026 | Altitude, relief, équipements, grille de densité, coordonnées |

Toutes ces données sont publiques et en accès libre.

## Fichiers de données attendus

Dans `data/clean/` :

| Fichier | Rôle |
|---|---|
| `base_communes_v3_qualifiee.csv` | **Obligatoire** : la base principale |
| `catnat_commune_annee.csv` | Facultatif : séries temporelles des arrêtés |
| `catnat_par_commune_propre.csv` ou `catnat_agrege_communes.csv` | Facultatif : noms des communes |

Facultatif aussi : `data/raw/contours/communes-1000m.geojson`, utilisé seulement pour récupérer les noms de communes.

## Lancer l'application

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

Si la commande `streamlit` n'est pas reconnue (Windows) :

```bash
python -m pip install -r app/requirements.txt
python -m streamlit run app/app.py
```

L'application lit le dossier `data/` du répertoire courant. Pour pointer vers un autre dossier, définir la variable `PREV_DATA` :

```powershell
# Windows PowerShell
$env:PREV_DATA="C:\chemin\vers\data"
python -m streamlit run app/app.py
```

```bash
# Linux / macOS
PREV_DATA=/chemin/vers/data streamlit run app/app.py
```

L'application s'ouvre sur http://localhost:8501.

## Fonctionnalités

- **Carte** : carte interactive des communes (points ou densité), variable au choix parmi 14, fonds clair, sombre ou rues, top 15 des communes.
- **Types de risques** : communes touchées par type d'arrêté, évolution annuelle, intensité par département.
- **Exposition × vulnérabilité** : nuage des communes par quadrants et classement des plus prioritaires.
- **Fiche commune** : indicateurs, profil radar comparé à la médiane du département, historique des arrêtés.
- **Qualité des données** : indicateurs de qualité, valeurs manquantes, avant/après winsorisation, export CSV.
- **Méthode** : définition des scores et limites.

Filtres dans la barre latérale : région, département, population, statut, exclusion des communes à valeurs imputées.

## Score de priorité

Chaque indicateur est converti en rang percentile (0 à 100), puis :

```
Exposition    = (w1·P(CatNat 10 ans) + w2·P(familles DDRM) + w3·P(PPR opposables)) / (w1+w2+w3)
Vulnérabilité = 0,35·P(part des 75 ans et plus) + 0,30·P(−niveau de vie) + 0,35·P(densité)
Score         = α·Exposition + (1−α)·Vulnérabilité
```

Par défaut : w1 = 0,5 ; w2 = w3 = 0,25 ; α = 0,6. Une commune est « prioritaire » si son score
fait partie des 10 % les plus élevés de métropole. Tous les paramètres se règlent dans l'application.
Le score sert à **trier et comparer** ; ce n'est pas une probabilité de sinistre.

## Traitement des données

Règles principales (détail dans le livrable 2 et en annexe du livrable 3) :

- Imputation par la **médiane** du département, puis de la région, puis de la France, uniquement pour le niveau de vie médian et le relief, avec un indicateur de qualité par variable imputée.
- Valeurs extrêmes : copies **winsorisées** (percentiles 1 % et 99 %, suffixe `_w`) ; les valeurs d'origine sont conservées.
- Variables abandonnées : `taux_pauvrete` (85 % de valeurs manquantes) et `clc_part_nodata`.
- `total_catnat` compte des **lignes d'arrêtés** (arrêté × commune × risque × période), pas des événements distincts.

## Limites connues

- Le retrait-gonflement des argiles (RGA), les installations classées, le zonage sismique et les mouvements de terrain ne sont pas encore intégrés.
- L'historique CatNat mesure des arrêtés reconnus, pas des dommages ni des probabilités.
- `reg_code` perd son zéro initial pour l'outre-mer dans le fichier ; l'application le corrige au chargement.
- Les sources n'ont pas toutes le même millésime (2018 à 2025).

## Déployer l'application (Streamlit Community Cloud)

1. Pousser ce dépôt sur GitHub, avec les fichiers de `data/clean/` (au-delà de 100 Mo par fichier, GitHub refuse : utiliser Git LFS).
2. Sur [share.streamlit.io](https://share.streamlit.io), créer une application depuis le dépôt, fichier principal `app/app.py`.

## Rapport

La source LaTeX du livrable 3 est dans `latex/main.tex` ; elle se compile avec pdfLaTeX (deux passes), par exemple sur Overleaf.
Les captures attendues sont dans `latex/img/` : `streamlit_carte.png`, `streamlit_fiche.png`, `powerbi_page1.png`, `powerbi_page2.png` (et les logos `logoA.png`, `logoB.png`, facultatifs).
