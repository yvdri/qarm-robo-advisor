# Project brief — QARM II Robo-Advisor

## Pitch
Un conseiller en investissement automatisé (web app Streamlit) qui propose à chaque client un portefeuille d'ETF adapté à son profil, son horizon, sa monnaie et ses contraintes.
- La **SAA** est construite par risk budgeting : elle ne repose que sur la covariance.
- **Black-Litterman** ajoute une couche tactique à partir des views du client (la view momentum, pour un client sans opinion, est codée mais pas proposée dans l'app pour le moment).
- Les views ne peuvent jamais trop éloigner le portefeuille de sa SAA : l'écart est borné par un budget de tracking error propre au profil.

Ce qui nous distingue : un même moteur sert des clients très différents, et l'app réagit en direct quand on modifie une contrainte ou une view. C'est ce que le prof testera en jouant le client.

## Parcours client : les inputs

| Input | Options | Utilisé pour |
|---|---|---|
| Questionnaire | 5–6 questions : **capacité** (horizon, part du patrimoine, revenus) et **tolérance** (réaction à une baisse de 20 %, perte max acceptable) | Score → profil recommandé (le plus prudent des deux scores) ; alerte si le profil déclaré est plus agressif |
| Profil de risque | Conservateur, Neutre, Agressif | Budgets de risque, vol cible de la SAA, budget de TE |
| Horizon | Court (1–3 ans), Moyen (3–8 ans), Long (8+ ans) | Bornes par classe, vol cible, probabilité de perte |
| Monnaie de référence | CHF, EUR, USD | Conversion des rendements, bloc d'actifs locaux |
| Limites par classe | Bornes min/max saisies par le client | Contraintes de l'optimisation ; alerte si hors du cadre du profil |
| Critères rédhibitoires | Géographies, secteurs, taille | Exclusion des ETF concernés |
| Views (optionnel) | Relatives seulement (« A bat B » : deux classes, deux marchés, deux secteurs du S&P 500, ou un choix contre le reste du portefeuille), chacune avec sa force et son curseur de confiance 0–100 % | $P$, $Q$, $\Omega$ de Black-Litterman ; le cash reste celui de la SAA |

Le capital disponible n'est pas demandé : il ne joue aucun rôle dans l'optimisation.

**Alertes**
1. Le profil déclaré est plus agressif que le score du questionnaire.
2. Les limites saisies par le client contredisent les bornes de son profil.
3. La volatilité ex-ante du portefeuille final dépasse la vol cible.

## Univers et données
- Portefeuilles composés uniquement d'ETF. Les rendements sont **mensuels** sur 15 à 20 ans, calculés à partir des indices total return de **Datastream** (export manuel), avec le SARON (BNS) et l'EURIBOR (BCE) pour le cash. Tout est stocké tel quel dans `data/raw/` (voir le README, section « Données »).
- Blocs : actions (par région), obligations (souverain court et long, corporate IG, high yield), autres (or, matières premières, REIT), actifs locaux par monnaie (CHF, EUR), cash.
- **Cash** : rendement constant (taux court de la monnaie), volatilité nulle, **hors de la matrice de covariance** (sinon $\Sigma$ est singulière).
- **Deux univers** :
  - univers d'estimation : séries Datastream à long historique, converties dans la monnaie du client, plus les actifs locaux. Il sert à $\Sigma$, à la SAA, à BL et au backtest ;
  - univers d'implémentation : l'ETF équivalent coté dans la monnaie du client (SIX, Xetra), affiché comme « véhicule d'investissement » dans la recommandation finale.
- Option : couverture de change des obligations étrangères (rendement couvert ≈ rendement local + écart de taux).

## Sorties de l'app

| Sortie | Contenu | Cours |
|---|---|---|
| Allocation | Poids par ETF et par classe, véhicule d'implémentation, écart SAA → portefeuille final | LN1, LN4 |
| Décomposition du risque | Poids vs contributions au risque, budget visé vs obtenu, diversification ratio | LN5, LN6 |
| Stress tests | Rendement des poids actuels en 2008, mars 2020 et 2022 | — |
| Probabilité de perte | Probabilité de perte sur l'horizon, VaR et ES gaussiennes | LN6 |
| Backtest | Fenêtre glissante de 60 mois, rebalancement trimestriel, turnover et coûts | LN2, LN3 |
| Views momentum | Momentum 12-1 mois, view relative « tiers supérieur bat tiers inférieur » | LN4 |

Comparaisons du backtest : SAA seule, SAA + BL avec views momentum, et un benchmark simple (60/40 ou équipondéré). Seules les views momentum peuvent être backtestées : le client n'avait pas ses views dans le passé. C'est une limite à dire en présentation.

## Clients types pour la démo (chargeables en un clic)
1. Retraité, conservateur, horizon court, en CHF.
2. Trentenaire agressif, horizon long, exclut l'énergie, view positive sur les émergents.
3. Client neutre qui saisit des contraintes contradictoires, pour montrer les alertes.

## Ordre de développement
1. Données : univers ETF, conversion de devise, cash, $\hat\Sigma$. **Commencer en CHF uniquement.**
2. SAA par risk budgeting sous contraintes, avec vol cible.
3. Black-Litterman : saisie des views, curseur de confiance, budget de TE.
4. Alertes et décomposition du risque.
5. Questionnaire de profil, stress tests et probabilité de perte.
6. Backtest avec turnover et views momentum.
7. Bonus : monnaies EUR et USD, couverture de change, resampling après BL (LN3), views de sentiment (LN7).

## Décisions ouvertes
À trancher par le groupe.

1. **Budget de TE et $\tau$.** Avec la formule de confiance retenue, $\omega_k = \frac{1-c_k}{c_k}\,\tau\,p_k\Sigma p_k^\top$, $\Omega$ est proportionnel à $\tau$, donc $\tau$ s'annule dans le posterior : $\bar\mu$ et la TE ne dépendent pas de $\tau$. Calibrer $\tau$ sur la TE est donc impossible avec cette formule.
   - Option A (recommandée) : garder le curseur de confiance et imposer la TE comme **contrainte** de l'optimisation finale, $\sqrt{(x - x_0)^\top\Sigma(x - x_0)} \le TE^*$. $\tau$ est alors fixé (ex. 0.05) sans effet.
   - Option B (méthode des slides du LN4) : $\Omega = \mathrm{diag}(\varpi_k^2)$, indépendant de $\tau$, puis calibrage de $\tau$ sur la TE par bisection.
   - *Dans le code, à confirmer : option A, avec des budgets de TE de 1 %, 2 % et 3 % par profil. Le notebook `04_black_litterman.ipynb` refait aussi la méthode du lab (option B).*
2. **Calibrage des budgets de risque.** Le risk budgeting met beaucoup de capital dans les actifs peu volatils. Avec 75 % du risque en actions, on obtient environ 40 % d'actions en capital, et comme le poids risqué est plafonné à 100 %, la vol cible d'un profil agressif risque d'être inatteignable. Ordres de grandeur (à recalculer sur le vrai $\Sigma$) : environ 58 / 83 / 94 % du risque en actions pour 30 / 50 / 70 % d'actions en capital.
3. **Granularité de l'univers actions.** Ne pas mélanger un ETF « actions US », les secteurs US (Select Sector SPDR) et les small caps US (IWM) : ce sont trois découpages du même marché, ce qui rend $\Sigma$ quasi singulière. Choisir soit les régions, soit les secteurs US plus les autres régions.
4. **Sharpe du prior** : Sharpe historique de la SAA (proposé), ou une valeur fixée comme dans l'Example 4 du LN4. *Dans le code, à confirmer : Sharpe historique.*
6. Liste définitive de l'univers : quelles séries Datastream retenir, et quel ETF (SIX, Xetra) sert de véhicule d'implémentation pour chacune. *Partiellement répondue : les données Datastream sont récupérées.*
7. Taux court du cash pour chaque monnaie. *Partiellement répondue : SARON, EURIBOR et T-bill US 3 mois sont récupérés, reste à choisir l'échéance.*
8. Calibrage de $Q$ et de la confiance des views momentum. *Dans le code, à confirmer : force de 1 %, 2 % ou 4 % par an au-dessus de ce que suppose la SAA ; view momentum de 2 % par an avec 40 % de confiance.*
9. Langue de l'interface : français ou anglais.
10. Données StockTwits du prof : demander si elles couvrent des ETF (seulement pour le bonus LN7).

## Décision validée

5. **Méthode du rendement attendu** : les mesures gaussiennes de VaR, d'ES et de probabilité de perte utilisent les rendements attendus postérieurs de Black-Litterman $\bar\mu$. Sans views actives, $\bar\mu$ est égal au prior implicite. Le rendement attendu total du portefeuille inclut la rémunération du cash :
   $$\mu_p = x^\top\bar\mu + w_{cash}\,r_f.$$
   Les rendements et la volatilité sont annualisés et exprimés dans la monnaie de référence du client. Ces estimations prospectives sont conditionnelles aux hypothèses de Black-Litterman et aux views du client.
