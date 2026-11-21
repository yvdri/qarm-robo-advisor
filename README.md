# QARM II — Robo-Advisor ETF

Conseiller en investissement automatisé (web app **Streamlit**) : chaque client reçoit un portefeuille d'ETF adapté à son profil de risque, son horizon, sa monnaie de référence et ses contraintes. Un même moteur sert des clients très différents, et l'app réagit en direct quand on modifie une contrainte ou une view.

> **Statut : squelette.** L'arborescence, la documentation, les signatures du moteur et les données brutes (voir [Données](#données)) sont en place, mais aucune logique quantitative n'est encore codée. Plusieurs choix de design restent ouverts (section [Décisions de design](#décisions-de-design)). Dernière mise à jour du README : 2026-11-21.

## Contexte

Projet de groupe (6 personnes) du cours **Quantitative Asset and Risk Management II** (HEC Lausanne, MScF).

- **Livrables** : ce dépôt GitHub et la web app Streamlit déployée. Pas de rapport.
- **Présentation** de 15 minutes : le professeur joue le client et pose ses questions en direct.
- **Notation** : contenu (complexité du client et des données, adéquation de la stratégie, lien avec le cours), présentation (clarté, réponses en direct), web app (design, interactivité, complétude, absence de bugs).

## Principe

Deux couches, et une seule source de risque : la covariance.

| Couche | Méthode | Rôle |
|---|---|---|
| **SAA** (allocation stratégique) | Risk budgeting sur la covariance, mélangé avec du cash pour atteindre la volatilité cible du profil | Aucune prévision de rendement. C'est l'allocation de long terme du client |
| **TAA** (allocation tactique) | Black-Litterman avec la SAA du client comme prior, puis optimisation moyenne-variance sous contraintes | Intègre les views du client, ou des views momentum s'il n'en a pas |

Les views ne peuvent jamais éloigner le portefeuille trop loin de sa SAA : l'écart est borné par un **budget de tracking error** propre au profil.

```
indices Datastream → rendements dans la monnaie du client → Σ̂, μ̂
        → profil (budgets de risque, vol cible, bornes, TE*)
        → SAA risquée x_RB → mélange avec le cash → SAA x0
        → prior μ̃ → views → posterior μ̄
        → portefeuille final x* → analyses de risque et backtest
```

Formules et tests de cohérence : [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## Parcours client

**Entrées** : questionnaire (capacité et tolérance au risque), profil de risque (conservateur, neutre, agressif), horizon (court, moyen, long), monnaie de référence (CHF, EUR, USD), limites par classe d'actifs, critères rédhibitoires (géographies, secteurs, taille) et views optionnelles avec un curseur de confiance. Le capital n'est pas demandé : il ne joue aucun rôle dans l'optimisation.

**Alertes** :
1. le profil déclaré est plus agressif que le score du questionnaire ;
2. les limites saisies contredisent les bornes du profil ;
3. la volatilité ex-ante du portefeuille final dépasse la volatilité cible.

**Sorties** : allocation par ETF et par classe (avec le véhicule d'investissement), décomposition du risque, stress tests (2008, mars 2020, 2022), probabilité de perte, VaR et ES gaussiennes, backtest.

**Clients types** pour la démo, chargeables en un clic :
1. retraité conservateur, horizon court, en CHF ;
2. trentenaire agressif, horizon long, qui exclut l'énergie et a une view positive sur les émergents ;
3. client neutre aux contraintes contradictoires, pour montrer les alertes.

Détail complet : [`docs/PROJECT_BRIEF.md`](docs/PROJECT_BRIEF.md).

## Arborescence

```
qarm-robo-advisor/
├── app.py                  # point d'entrée Streamlit : thème, navigation en haut (st.navigation)
├── ui.py                   # couleurs et style partagés par les pages (graphiques plotly)
├── .streamlit/config.toml  # thème sombre de l'app (direction de design B)
├── app_pages/              # une page par étape (interface uniquement)
│   ├── 0_Home.py           # accueil
│   ├── 1_Profile.py        # profil, monnaie, horizon
│   ├── 2_Views.py          # saisie des views + curseurs de confiance
│   ├── 3_Portfolio.py      # SAA recommandée, risque par classe, historique
│   └── 4_Analyses.py       # stress tests, proba de perte, backtest
├── src/                    # le moteur, sans aucun import Streamlit
│   ├── data.py             # chargement, conversion de devise, univers, Σ̂
│   ├── profile.py          # questionnaire, profil → budgets, vol cible, bornes, TE*, alertes 1-2
│   ├── saa.py              # risk budgeting + cash pour la vol cible
│   ├── black_litterman.py  # prior, P/Q/Ω, posterior, views momentum
│   ├── optimization.py     # MV sous contraintes (+ contrainte de TE)
│   ├── risk.py             # contributions au risque, stress tests, VaR/ES
│   └── backtest.py         # fenêtre glissante, turnover, coûts
├── data/
│   ├── raw/                # données brutes : datastream.xlsx, SARON (BNS), EURIBOR (BCE)
│   ├── clean/              # monthly_returns.csv, monthly_prices.csv, series.csv (écrits par build_clean_data.py)
│   ├── sp500tr_yahoo.csv   # S&P 500 Total Return mensuel (Yahoo), dates en fin de mois
│   └── sp500tr_yahoo_daily.csv  # même série, clôtures quotidiennes
├── scripts/
│   ├── download_rates.py   # télécharge SARON et EURIBOR → data/raw/ (une fois, hors app)
│   ├── build_clean_data.py # data/raw/ + S&P 500 TR → fichiers propres de data/clean/
│   └── fetch_sp500tr.py    # télécharge le S&P 500 TR (Yahoo) → data/ (une fois, hors app)
├── notebooks/              # exploration et graphiques pendant le dev
│   ├── 01_eda_by_group.ipynb    # analyse exploratoire par groupe de séries (stats, corrélations, devise, normalité)
│   ├── 02_sector_weights.ipynb  # poids des 11 secteurs dans le S&P 500 retrouvés par régression
│   └── 03_saa.ipynb             # SAA par risk budgeting, client en USD
├── tests/                  # tests des invariants (pytest)
├── docs/
│   ├── PROJECT_BRIEF.md    # produit, inputs, univers, sorties, décisions ouvertes
│   └── METHODOLOGY.md      # pipeline complet, formules, tests de cohérence
├── pytest.ini
├── requirements.txt        # dépendances de l'app (déploiement)
├── requirements-dev.txt    # + notebooks et scripts de téléchargement (yfinance, jupyter…)
└── README.md
```

Règles d'architecture :
- `src/` est un **moteur pur** (numpy, pandas, scipy, cvxpy), avec des fonctions testables dont la docstring donne la formule et le cours (ex. « LN5 — risk contributions ») ;
- `app_pages/` ne fait que de l'interface : lire les entrées, appeler `src/`, afficher ;
- les données brutes sont dans `data/raw/` (Datastream, plus SARON et EURIBOR téléchargés **une seule fois** par `scripts/download_rates.py`), et le S&P 500 Total Return dans `data/sp500tr_yahoo.csv` (téléchargé **une seule fois** par `scripts/fetch_sp500tr.py`) : l'app ne se connecte jamais à internet ;
- seules les entrées utilisateur vont dans `st.session_state`, tout le reste est recalculé (avec `st.cache_data`).

## Installation et lancement

Version de Python testée : 3.13 (installation de `requirements.txt` et lancement de l'app vérifiés). Quand un `git pull` modifie `requirements.txt`, relancer `pip install -r requirements.txt`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

```bash
streamlit run app.py
```

Pour les notebooks et les scripts de téléchargement (pas nécessaire pour lancer l'app) :

```bash
pip install -r requirements-dev.txt
```

Tests (tous marqués « skipped » tant que le moteur n'est pas implémenté) :

```bash
pytest
```

## Travailler au quotidien (git)

Toutes les commandes se lancent depuis la racine du dépôt (`qarm-robo-advisor/`).

**Première fois** (nouveau membre du groupe) :

```bash
git clone <url-du-dépôt>
cd qarm-robo-advisor
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

**Quand je commence à travailler** : d'abord récupérer le travail des autres, puis lancer l'app.

```bash
cd qarm-robo-advisor
source .venv/bin/activate
git pull
streamlit run app.py
```

**Pendant** : de petits commits fréquents (une idée = un commit).

```bash
git status
git add -A
git commit -m "saa: ajoute le risk budgeting exact"
```

**Quand j'ai fini** : arrêter Streamlit avec `Ctrl+C`, puis, dans cet ordre :

```bash
pytest
git add -A
git commit -m "module: ce qui a changé"
git pull --rebase
git push
```

Règles :
- `git pull` avant de commencer, et avant chaque `git push` ;
- on se répartit le travail **par fichier** (`data.py`, `saa.py`…) : deux personnes ne modifient pas le même fichier en même temps ;
- en cas de conflit au `git pull`, on s'arrête et on demande de l'aide, et on ne fait **jamais** `git push --force` ;
- les fichiers de `data/` (dont `data/raw/`) sont commités (le site déployé en a besoin) ; `.venv/` ne l'est jamais (déjà dans `.gitignore`), pas plus qu'un mot de passe ou une clé.

## Données

Les données sont dans `data/` et **commitées** (le site déployé en a besoin) : l'app lit ces fichiers et ne se connecte jamais à internet. Les séries viennent de **Datastream** (indices, change, T-bill US), de la **BNS** (SARON), de la **BCE** (EURIBOR) et de **Yahoo Finance** (S&P 500 Total Return seulement, absent du classeur Datastream). yfinance ne sert qu'au script ponctuel `scripts/fetch_sp500tr.py` : c'est une dépendance de développement (`requirements-dev.txt`), que ni l'app ni les notebooks n'importent.

| Fichier | Contenu | Source | Période |
|---|---|---|---|
| `sp500tr_yahoo.csv` (dans `data/`) | S&P 500 Total Return (`^SP500TR`), niveau mensuel en USD, dividendes réinvestis | Yahoo Finance, via `scripts/fetch_sp500tr.py` | 1988-01 à 2026-10 |
| `sp500tr_yahoo_daily.csv` (dans `data/`) | Même série, clôtures quotidiennes | Yahoo Finance, via `scripts/fetch_sp500tr.py` | 1988-01-04 à 2026-10-30 |
| `datastream.xlsx` | 6 feuilles : indices actions, obligations et immobilier, matières premières, or, change, T-bill US (détail plus bas) | Datastream, export manuel | selon la série, jusqu'au 2026-11-17 |
| `snb_money_market_monthly.csv` | taux monétaires mensuels : SARON, plus EURIBOR, SOFR, €STR, SONIA, TONA | BNS, cube `zimoma` | SARON de 1999-06 à 2026-10 |
| `snb_saron_daily.csv` | SARON quotidien et taux directeur de la BNS | BNS, cube `snbgwdzid` | SARON de 2009-08 à 2026-11-13 |
| `ecb_euribor_{1m,3m,6m,12m}_monthly.csv` | EURIBOR, moyenne mensuelle des fixings quotidiens | BCE, dataflow `FM` | 1994-01 à 2026-10 |

`scripts/download_rates.py` télécharge les fichiers de la BNS et de la BCE et les écrit **tels quels** : rien n'est nettoyé dans le script. On ne le relance que pour rafraîchir les taux. Le classeur Datastream ne se télécharge pas par script. La BCE ne publie pas d'EURIBOR quotidien.

Contenu de `datastream.xlsx` : niveaux **quotidiens** de séries *total return* (dividendes et coupons réinvestis), sauf mention contraire. Les **tickers Datastream** sont dans la formule `DSGRID` de la case A1 de chaque feuille (le type de donnée demandé est `RI`, return index, sur `Sheet1` et `Sheet2`).

| Feuille | Séries (ticker Datastream) | Début |
|---|---|---|
| `Sheet1` | 10 secteurs S&P 500 (`SP5EENE` énergie, `SP5EMAT` matériaux, `SP5EIND` industrie, `SP5ECOD` consommation discrétionnaire, `SP5ECST` consommation de base, `SP5EHCR` santé, `SP5EFIN` finance, `SP5EINT` technologie, `SP5ETEL` communication, `SP5EUTL` services publics), immobilier S&P 500 (`SP5ER11`, depuis 2001-10), Russell 2000 (`FRUSS2L`), MSCI Europe (`MSEROP$`), Japon (`MSJPAN$`), émergents (`MSEMKF$`), Suisse (`MSSWITL`), ACWI (`MSACWF$`) | 1989-09 |
| `Sheet2` | FTSE USBIG Corporate (`FTCRPII`), FTSE High Yield (`FTHYMKT`, 1989-01), emprunts d'État DS à 1-3 ans, 7-10 ans et plus de 10 ans pour la Suisse (`ASWGVG1`, `ASWGVG4`, `ASWGVG5`), la zone euro (`AEMGVG1`, `AEMGVG4`, `AEMGVG5`, depuis 1999-01) et les États-Unis (`AUSGVG1`, `AUSGVG4`, `AUSGVG5`), FTSE EPRA Nareit Developed (`FEGLOB$`, 1989-12) | 1980-01 |
| `Sheet4` | S&P GSCI Commodity (`GSCITOT`) | 1969-12 |
| `Sheet3` | Or, Gold Bullion LBM en $ par once (`GOLDBLN`) | 1968-01 |
| `Sheet6` | Change (WMR) : `SWISSF$` (francs suisses pour 1 USD) et `USEURSP` (USD pour 1 euro) | 1993-12 |
| `Sheet7` | T-bill US à 3 mois (`USGBILL3`), mensuel, en % | 1972-01 |

Contenu de `data/sp500tr_yahoo.csv` : deux colonnes, `date` (fin de mois) et `sp500tr` (niveau de l'indice). Contrairement aux fichiers de `data/raw/`, le fichier est légèrement retraité par `scripts/fetch_sp500tr.py` :
- Yahoo date chaque barre mensuelle au 1er du mois alors que la clôture est celle du dernier jour de bourse, donc les dates sont ramenées en fin de mois ;
- le mois en cours est exclu ;
- chaque clôture mensuelle est vérifiée contre le dernier cours quotidien du mois.

L'alignement avec Datastream a été vérifié (2026-11-19) :
- la corrélation avec MSCI ACWI est de 0,96 à décalage 0 et proche de 0 à ±1 mois ;
- on retrouve les chiffres publiés : −16,80 % en octobre 2008 et −12,35 % en mars 2020.

Le même script écrit `data/sp500tr_yahoo_daily.csv` : les clôtures quotidiennes, mêmes colonnes, jusqu'au dernier jour du même mois. Il sert au notebook `02_sector_weights.ipynb`. Attention, cette série quotidienne contient quelques erreurs de Yahoo (5 jours sur 6 289 depuis 2001-11, détectés dans ce notebook) :
- une clôture figée le 2019-03-12 ;
- un cours de milieu de séance le 2019-07-03, une séance écourtée ;
- des sauts isolés le 2014-12-10 et le 2019-07-05.

Ces erreurs ne touchent pas le fichier mensuel.

Pour rafraîchir : `python scripts/fetch_sp500tr.py` (après `pip install -r requirements-dev.txt`).

**Monnaie des données brutes** (lue dans les tickers, puis vérifiée dans les données) :

| Monnaie | Séries |
|---|---|
| **USD** | S&P 500 Total Return (Yahoo), secteurs S&P 500, Russell 2000, MSCI Europe, Japon, émergents et ACWI, FTSE USBIG Corporate et High Yield, emprunts d'État US, FTSE EPRA Nareit Developed, S&P GSCI, or, T-bill US 3 mois |
| **CHF** | MSCI Suisse (`MSSWITL`, version en monnaie locale), emprunts d'État suisses (`ASWGVG`), SARON (BNS) |
| **EUR** | emprunts d'État de la zone euro (`AEMGVG`), EURIBOR (BCE) |
| **Change** | `SWISSF$` : CHF pour 1 USD ; `USEURSP` : USD pour 1 EUR |

Les données brutes restent dans leur monnaie d'origine : la conversion vers la monnaie du client se fera dans `src/data.py` (pas encore codé). Les taux (SARON, EURIBOR, T-bill) sont des taux annuels en %.

Points d'attention pour le nettoyage (`src/data.py`) :
- les séries sont quotidiennes : on garde le dernier niveau de chaque mois pour passer en mensuel ;
- les valeurs manquantes sont écrites « NA » (du texte) ; la cellule A1 de chaque feuille affiche « Retrieving... » (c'est la formule `DSGRID`, pas une donnée) ;
- `Sheet2` contient une colonne `#ERROR` (code Datastream invalide) et la série EPRA Nareit en double : on ignore les deux ;
- `Sheet3` : la première valeur de l'or (35,16 le 1968-01-03) a été enregistrée comme une date par Excel, à corriger à la lecture ;
- `Sheet7` : la dernière valeur est datée 2026-11-30, donc le mois en cours : à traiter comme provisoire ;
- **sens du change**, vérifié sur des dates connues : « SWISS FRANC TO US $ » donne des CHF pour 1 USD, et « US $ TO EURO » des USD pour 1 EUR (à inverser pour avoir le prix d'1 USD en euros) ;
- **conversion de monnaie** (la monnaie de chaque série est donnée dans le tableau ci-dessus ; elle a été vérifiée avec le choc de la BNS du 2015-01-15 et la corrélation des rendements mensuels avec le change). Pour un client CHF, les séries en USD passent par le change USD/CHF, celles en CHF restent telles quelles, et celles en EUR par le change croisé (USD par EUR × CHF par USD) ;
- le SARON est négatif de 2015 à 2022 (minimum −0,79 %) : c'est normal. Le SARON mensuel de la BNS et la moyenne des SARON quotidiens diffèrent de 0,03 point en moyenne (jusqu'à 0,5) : la convention du mensuel (fin de mois ou moyenne) est à vérifier ;
- avant 1999 (lancement de l'EURIBOR), la série de la BCE est une reconstitution (zone euro à composition changeante).

Principes :
- **Rendements mensuels** sur 15 à 20 ans, calculés à partir des niveaux des indices.
- **Deux univers** : un univers d'estimation (les séries Datastream, converties dans la monnaie du client, plus les actifs locaux) pour Σ̂, la SAA, Black-Litterman et le backtest, et un univers d'implémentation (l'ETF équivalent coté dans la monnaie du client) affiché comme « véhicule d'investissement ». Le choix des séries retenues et des ETF véhicules reste ouvert (décisions n° 3 et 6).
- **Cash** : rendement constant (taux court de la monnaie), volatilité nulle, hors de la matrice de covariance. Les données sont là pour les trois monnaies (SARON pour le CHF, EURIBOR pour l'EUR, T-bill US 3 mois pour l'USD) ; l'échéance de chacun reste à choisir (décision n° 7).
- Le fichier StockTwits du professeur (`../../Class /sentratio_and_price_st.csv`) est quotidien, va de 2011 à mars 2020 et porte surtout sur des actions (AAPL, TSLA…), avec seulement SPY, QQQ, IWM, GLD, UVXY et JNUG comme ETF. Il ne sert pas à l'univers, au mieux au bonus sentiment (LN7).

## Lien avec le cours

| Cours | Sujet | Où dans le code |
|---|---|---|
| LN1 | Markowitz, frontière efficiente | `optimization.py` |
| LN2 | CAPM, benchmark, tracking error, information ratio | budget de TE, métriques |
| LN3 | Stabilité, shrinkage Ledoit-Wolf, turnover et coûts | `data.py`, `backtest.py` |
| LN4 | Black-Litterman | `black_litterman.py` |
| LN5 | Risk budgeting avec la volatilité, ERC | `saa.py`, `risk.py` |
| LN6 | Risk budgeting général, VaR/ES, diversification | `saa.py`, `risk.py` |
| LN7 | NLP, sentiment StockTwits | bonus éventuel |

Le matériel du cours (slides et labs) est dans `../../Class /`, hors du dépôt. Attention : le nom du dossier se termine par une espace.

## Avancement

Ordre de développement prévu :

- [x] 0. Squelette du dépôt : arborescence, docs, signatures des modules, pages vides, tests en attente
- [ ] 1. Données : données brutes récupérées (Datastream, SARON, EURIBOR) ; reste le nettoyage, l'univers, la conversion de devise, le cash et Σ̂ (CHF uniquement au départ)
- [ ] 2. SAA par risk budgeting sous contraintes, avec vol cible
- [ ] 3. Black-Litterman : views, curseur de confiance, budget de TE
- [ ] 4. Alertes et décomposition du risque
- [ ] 5. Questionnaire de profil, stress tests et probabilité de perte
- [ ] 6. Backtest avec turnover et views momentum
- [ ] 7. Bonus : EUR et USD, couverture de change, resampling après BL (LN3), views de sentiment (LN7)

## Décisions de design

Source de vérité détaillée : section « Décisions ouvertes » de [`docs/PROJECT_BRIEF.md`](docs/PROJECT_BRIEF.md). Ce tableau suit leur **statut** et se met à jour à chaque décision.

### Décisions ouvertes

| N° | Sujet | Statut | Valeur retenue |
|---|---|---|---|
| 1 | Budget de TE et τ : TE comme contrainte de l'optimisation finale (option A, recommandée) ou Ω indépendant de τ avec calibrage de τ (option B). Avec la formule de confiance actuelle, τ s'annule dans le posterior | Ouverte | — |
| 2 | Calibrage des budgets de risque par classe : la vol cible d'un profil agressif risque d'être inatteignable si on met trop de budget en actions | Ouverte | — |
| 3 | Granularité de l'univers actions : régions, ou secteurs US plus autres régions (éviter de mélanger US, secteurs US et small caps, Σ quasi singulière). Le jeu de données contient les deux découpages : secteurs S&P 500, Russell 2000 et régions MSCI | Ouverte | — |
| 4 | Sharpe du prior : Sharpe historique de la SAA (proposé) ou valeur fixée comme dans l'Example 4 du LN4 | Ouverte | — |
| 5 | Rendement attendu pour la probabilité de perte et la VaR : μ̄ posterior, μ̂ historique ou autre | Ouverte | — |
| 6 | Liste définitive de l'univers : quelles séries Datastream retenir, et quel ETF (SIX, Xetra) sert de véhicule d'implémentation pour chacune | Partiellement répondue | Les séries d'estimation sont des indices Datastream, plus le S&P 500 Total Return de Yahoo (liste dans [Données](#données)). Reste le choix des séries et des ETF véhicules, et la vérification de leurs historiques |
| 7 | Taux court du cash par monnaie | Partiellement répondue | Données récupérées : SARON (CHF), EURIBOR 1M, 3M, 6M et 12M (EUR), T-bill US 3 mois (USD). Reste à choisir l'échéance de chaque taux |
| 8 | Calibrage de Q et de la confiance des views momentum | Ouverte | — |
| 9 | Langue de l'interface : français ou anglais | Répondue | Anglais pour tout le projet (code, notebooks, app). Le README reste à traduire |
| 10 | Données StockTwits du professeur : couvrent-elles des ETF ? (bonus LN7 uniquement) | Partiellement répondue | Le CSV ne contient que 6 ETF sur 19 tickers, voir [Données](#données) ; reste à demander au professeur s'il existe d'autres données |

Questions de structure soulevées à la création du squelette :

| Sujet | Statut | Proposition |
|---|---|---|
| Le menu Streamlit affiche « app » pour l'accueil (nom du fichier d'entrée) | Répondue | `app.py` utilise `st.navigation` (menu en haut, page « Home ») ; les pages sont dans `app_pages/` pour que Streamlit ne les découvre plus automatiquement |

### Décisions prises en discussion

| Date | Décision |
|---|---|
| 2026-11-17 | Ajout de `src/profile.py` : questionnaire, profil et horizon → budgets de risque, vol cible, bornes, TE*, budgets par ETF et alertes 1 et 2 |
| 2026-11-17 | Ajout de `scripts/download_data.py` : seul endroit qui appelle yfinance, il remplit `data/` (remplacé le 2026-11-18, voir plus bas) |
| 2026-11-17 | Dépôt GitHub **privé** `qarm-robo-advisor`. Workflow git simple : travail sur `main`, `git pull` avant de commencer et avant de pousser, petits commits, une personne par fichier à la fois (voir [Travailler au quotidien](#travailler-au-quotidien-git)) |
| 2026-11-18 | Source des données : **Datastream** (indices total return, change, T-bill US) à la place de yfinance. `yfinance` est retiré de `requirements.txt`, `openpyxl` ajouté pour lire le classeur, `scripts/download_data.py` supprimé |
| 2026-11-18 | Ajout de `scripts/download_rates.py` : SARON (BNS) et EURIBOR (BCE), écrits tels quels dans `data/raw/`. Le classeur Datastream, nommé `abc` au départ, devient `data/raw/datastream.xlsx` |
| 2026-11-18 | Le classeur Datastream est gardé **tel quel**, sans ré-export : MSCI Suisse reste en CHF (version locale `MSSWITL`) et il n'y a pas d'obligations internationales (WGBI) |
| 2026-11-19 | Le **S&P 500 Total Return** vient de Yahoo Finance (`^SP500TR`) plutôt que d'un ré-export Datastream : `scripts/fetch_sp500tr.py` écrit `data/sp500tr_yahoo.csv` une seule fois. `yfinance` revient comme dépendance de développement uniquement (`requirements-dev.txt`, avec jupyter, matplotlib et seaborn pour les notebooks). La règle « l'app ne se connecte jamais à internet » est inchangée |
| 2026-11-19 | Ajout de `notebooks/01_eda.ipynb` (analyse exploratoire). Période commune des séries : 2001-11 à 2026-10, limitée par le secteur Real Estate du S&P 500 (`SP5ER11`) |
| 2026-11-20 | Ajout de `notebooks/02_poids_secteurs.ipynb` : poids des 11 secteurs dans le S&P 500 retrouvés par régression contrainte (poids ≥ 0, somme 1) des rendements quotidiens. `scripts/fetch_sp500tr.py` écrit aussi `data/sp500tr_yahoo_daily.csv` |
| 2026-11-20 | Ajout de `scripts/build_clean_data.py`, de `data/clean/` et de `notebooks/03_saa.ipynb` (SAA par risk budgeting sur 4 classes, client en USD) |
| 2026-11-21 | Tout le projet passe en **anglais** (code, notebooks, noms de fichiers, app) : `data/clean/monthly_returns.csv`, `02_sector_weights.ipynb`, `pages/1_Profile.py`, `pages/3_Portfolio.py`… |
| 2026-11-21 | `data/clean/monthly_returns.csv` contient aussi le cash en CHF (SARON) et en EUR (EURIBOR 3 mois) |
| 2026-11-21 | Suppression de `notebooks/01_eda.ipynb` et `01_eda_simple.ipynb` : l'EDA est désormais `notebooks/01_eda_by_group.ipynb` |
| 2026-11-21 | Première version du site : `src/saa.py` (SAA de `03_saa`), pages Profile et Portfolio branchées, style sombre (direction B) dans `.streamlit/config.toml` et `ui.py`, navigation en haut ; `pages/` devient `app_pages/` |

### Décisions déjà fixées par le cadrage

- Produit : robo-advisor **ETF uniquement**, SAA par risk budgeting puis TAA par Black-Litterman, avec la SAA comme prior.
- Rendements **mensuels**, annualisation μ × 12, Σ × 12, σ × √12.
- Cash : rendement constant, volatilité nulle, **hors de Σ̂**.
- Deux univers : estimation (séries Datastream, converties dans la monnaie du client) et implémentation (ETF coté dans la monnaie du client).
- On **retire** les ETF exclus de l'univers (poids forcé à 0 incompatible avec la barrière logarithmique), puis on renormalise les budgets.
- Σ̂ par shrinkage Ledoit-Wolf, cible constant correlation, et on utilise Σ (pas Σ̄) pour la ré-optimisation.
- Développement en **CHF uniquement** au départ.
- Données pré-téléchargées et commitées dans `data/` (Datastream, BNS, BCE dans `data/raw/` ; S&P 500 TR de Yahoo dans `data/sp500tr_yahoo.csv`), aucun appel réseau au runtime. Graphiques en **plotly**.

### Choix provisoires du squelette (à confirmer)

- README encore en français, à traduire (décision n° 9 : tout le projet passe en anglais).
- Poids et rendements attendus sous forme de `pd.Series`, Σ sous forme de `pd.DataFrame`, indexés par nom d'actif.
- Primitives de risque (σ, contributions au risque) dans `risk.py`, importées par `saa.py` et `optimization.py`.
- Chaque test d'invariant de `docs/METHODOLOGY.md` existe sous forme de test ignoré, à activer module par module.

## Limites connues

- Seules les **views momentum** peuvent être backtestées : le client ne détenait pas ses views dans le passé. À dire explicitement en présentation.
- Le risk budgeting met beaucoup de capital dans les actifs peu volatils (voir décision n° 2).
- L'estimation se fait sur des **indices** total return, pas sur les ETF : les frais de gestion, l'écart de réplication et les coûts de transaction ne sont pas dans les rendements historiques. À dire en présentation.

## Équipe

À compléter (6 personnes).
