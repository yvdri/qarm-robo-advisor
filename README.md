# QARM II — Robo-Advisor ETF

Conseiller en investissement automatisé (web app **Streamlit**) : chaque client reçoit un portefeuille d'ETF adapté à son profil de risque, son horizon, sa monnaie de référence et ses contraintes. Un même moteur sert des clients très différents, et l'app réagit en direct quand on modifie une contrainte ou une view.

> **Statut : squelette.** L'arborescence, la documentation et les signatures du moteur sont en place, mais aucune logique quantitative n'est encore codée. Plusieurs choix de design restent ouverts (section [Décisions de design](#décisions-de-design)). Dernière mise à jour du README : 2026-11-17.

## Contexte

Projet de groupe (5 personnes) du cours **Quantitative Asset and Risk Management II** (HEC Lausanne, MScF).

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
prix ETF → rendements dans la monnaie du client → Σ̂, μ̂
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
├── app.py                  # page d'accueil Streamlit
├── pages/                  # une page par étape (interface uniquement)
│   ├── 1_Profil.py         # questionnaire, profil, horizon, monnaie, exclusions
│   ├── 2_Views.py          # saisie des views + curseurs de confiance
│   ├── 3_Portefeuille.py   # allocation, alertes, décomposition du risque
│   └── 4_Analyses.py       # stress tests, proba de perte, backtest
├── src/                    # le moteur, sans aucun import Streamlit
│   ├── data.py             # chargement, conversion de devise, univers, Σ̂
│   ├── profile.py          # questionnaire, profil → budgets, vol cible, bornes, TE*, alertes 1-2
│   ├── saa.py              # risk budgeting + cash pour la vol cible
│   ├── black_litterman.py  # prior, P/Q/Ω, posterior, views momentum
│   ├── optimization.py     # MV sous contraintes (+ contrainte de TE)
│   ├── risk.py             # contributions au risque, stress tests, VaR/ES
│   └── backtest.py         # fenêtre glissante, turnover, coûts
├── data/                   # prix ETF pré-téléchargés (CSV)
├── scripts/
│   └── download_data.py    # téléchargement yfinance → data/ (une fois, hors app)
├── notebooks/              # exploration et graphiques pendant le dev
├── tests/                  # tests des invariants (pytest)
├── docs/
│   ├── PROJECT_BRIEF.md    # produit, inputs, univers, sorties, décisions ouvertes
│   └── METHODOLOGY.md      # pipeline complet, formules, tests de cohérence
├── pytest.ini
├── requirements.txt
└── README.md
```

Règles d'architecture :
- `src/` est un **moteur pur** (numpy, pandas, scipy, cvxpy), avec des fonctions testables dont la docstring donne la formule et le cours (ex. « LN5 — risk contributions ») ;
- `pages/` ne fait que de l'interface : lire les entrées, appeler `src/`, afficher ;
- les données sont téléchargées **une seule fois** par `scripts/download_data.py` puis lues en CSV : l'app n'appelle jamais yfinance en direct ;
- seules les entrées utilisateur vont dans `st.session_state`, tout le reste est recalculé (avec `st.cache_data`).

## Installation et lancement

Version de Python testée : 3.13 (installation de `requirements.txt` et lancement de l'app vérifiés).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

```bash
streamlit run app.py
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
- les CSV de `data/` sont commités (le site déployé en a besoin) ; `.venv/` ne l'est jamais (déjà dans `.gitignore`), pas plus qu'un mot de passe ou une clé.

## Données

- Uniquement des **ETF**, rendements **mensuels** sur 15 à 20 ans, téléchargés avec `yfinance` puis stockés en CSV dans `data/`.
- **Deux univers** : un univers d'estimation (ETF US à long historique, convertis dans la monnaie du client, plus les actifs locaux) pour Σ̂, la SAA, Black-Litterman et le backtest, et un univers d'implémentation (l'ETF équivalent coté dans la monnaie du client) affiché comme « véhicule d'investissement ».
- **Cash** : rendement constant (taux court de la monnaie), volatilité nulle, hors de la matrice de covariance.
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
- [ ] 1. Données : script de téléchargement, univers ETF, conversion de devise, cash, Σ̂ (CHF uniquement au départ)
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
| 3 | Granularité de l'univers actions : régions, ou secteurs US plus autres régions (éviter de mélanger US, secteurs US et small caps, Σ quasi singulière) | Ouverte | — |
| 4 | Sharpe du prior : Sharpe historique de la SAA (proposé) ou valeur fixée comme dans l'Example 4 du LN4 | Ouverte | — |
| 5 | Rendement attendu pour la probabilité de perte et la VaR : μ̄ posterior, μ̂ historique ou autre | Ouverte | — |
| 6 | Liste définitive des ETF, et vérification des historiques SIX et Xetra sur yfinance | Ouverte | — |
| 7 | Taux court du cash par monnaie (CHF : SARON, portail de données de la BNS) | Ouverte | — |
| 8 | Calibrage de Q et de la confiance des views momentum | Ouverte | — |
| 9 | Langue de l'interface : français ou anglais | Ouverte | — |
| 10 | Données StockTwits du professeur : couvrent-elles des ETF ? (bonus LN7 uniquement) | Partiellement répondue | Le CSV ne contient que 6 ETF sur 19 tickers, voir [Données](#données) ; reste à demander au professeur s'il existe d'autres données |

Questions de structure soulevées à la création du squelette :

| Sujet | Statut | Proposition |
|---|---|---|
| Le menu Streamlit affiche « app » pour l'accueil (nom du fichier d'entrée) | Ouverte | Libeller l'accueil « Accueil » via `st.navigation` et `st.Page`, qui remplace la découverte automatique de `pages/` |

### Décisions prises en discussion

| Date | Décision |
|---|---|
| 2026-11-17 | Ajout de `src/profile.py` : questionnaire, profil et horizon → budgets de risque, vol cible, bornes, TE*, budgets par ETF et alertes 1 et 2 |
| 2026-11-17 | Ajout de `scripts/download_data.py` : seul endroit qui appelle yfinance, il remplit `data/` |
| 2026-11-17 | Dépôt GitHub **privé** `qarm-robo-advisor`. Workflow git simple : travail sur `main`, `git pull` avant de commencer et avant de pousser, petits commits, une personne par fichier à la fois (voir [Travailler au quotidien](#travailler-au-quotidien-git)) |

### Décisions déjà fixées par le cadrage

- Produit : robo-advisor **ETF uniquement**, SAA par risk budgeting puis TAA par Black-Litterman, avec la SAA comme prior.
- Rendements **mensuels**, annualisation μ × 12, Σ × 12, σ × √12.
- Cash : rendement constant, volatilité nulle, **hors de Σ̂**.
- Deux univers : estimation (ETF US, convertis) et implémentation (ETF coté dans la monnaie du client).
- On **retire** les ETF exclus de l'univers (poids forcé à 0 incompatible avec la barrière logarithmique), puis on renormalise les budgets.
- Σ̂ par shrinkage Ledoit-Wolf, cible constant correlation, et on utilise Σ (pas Σ̄) pour la ré-optimisation.
- Développement en **CHF uniquement** au départ.
- Données en CSV pré-téléchargés, aucun appel yfinance au runtime. Graphiques en **plotly**.

### Choix provisoires du squelette (à confirmer)

- Langue de l'interface en français et README en français, en attendant la décision n° 9.
- Poids et rendements attendus sous forme de `pd.Series`, Σ sous forme de `pd.DataFrame`, indexés par nom d'ETF.
- Primitives de risque (σ, contributions au risque) dans `risk.py`, importées par `saa.py` et `optimization.py`.
- Chaque test d'invariant de `docs/METHODOLOGY.md` existe sous forme de test ignoré, à activer module par module.

## Limites connues

- Seules les **views momentum** peuvent être backtestées : le client ne détenait pas ses views dans le passé. À dire explicitement en présentation.
- Le risk budgeting met beaucoup de capital dans les actifs peu volatils (voir décision n° 2).

## Équipe

À compléter (5 personnes).
