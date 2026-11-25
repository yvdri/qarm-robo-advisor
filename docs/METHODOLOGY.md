# Methodology — pipeline et formules

**Fil rouge** : prix → rendements dans la monnaie du client → $\hat\Sigma$, $\hat\mu$ → profil ($b$, vol cible, bornes, $TE^*$) → SAA risquée $x_{RB}$ → mélange avec le cash → SAA $x_0$ → prior $\tilde\mu$ → views → $\bar\mu$ → portefeuille final $x^*$ → analyses et backtest.

Notations : $n$ ETF risqués ; $x$ désigne les poids des actifs risqués, le cash vaut $1 - \mathbf 1^\top x$ ; $r$ est le taux court de la monnaie du client ; tout est annualisé.

---

## 0. Données → $\hat\Sigma$, $\hat\mu$ (LN3) — `scripts/build_clean_data.py` et `src/saa.py`

- **Rendements** : $R_{i,t} = \frac{P_{i,t}}{P_{i,t-1}} - 1$ (mensuels).
- **Conversion de devise** (série en USD, client en CHF) : $r^{CHF}_{i,t} = (1 + r^{USD}_{i,t})(1 + r^{USD/CHF}_t) - 1$, où $r^{USD/CHF}_t$ est la variation du prix d'**1 USD exprimé en CHF**. Vérifier le sens des séries de change Datastream : « SWISS FRANC TO US $ » est déjà en CHF pour 1 USD, mais « US $ TO EURO » est en USD pour 1 EUR et doit être inversée. Une inversion est l'erreur classique.
- **Rendement attendu historique** : $\hat\mu_i = 12 \cdot \frac{1}{T}\sum_t R_{i,t}$. Sert au Sharpe historique du prior et au momentum. Les mesures gaussiennes de risque utilisent le rendement postérieur de Black-Litterman, conformément à la décision validée n° 5.
- **Covariance d'échantillon** : $S = \frac{12}{T-1}\sum_t (R_t - \bar R)(R_t - \bar R)^\top$.
- **Shrinkage Ledoit-Wolf, cible constant correlation** (LN3) : $F_{ii} = \sigma_i^2$, $F_{ij} = \bar\rho\,\sigma_i\sigma_j$, puis $\hat\Sigma = \delta F + (1 - \delta)S$.
  - ⚠ Le LN3 renvoie à une « Appendix B » pour $\delta$ qui n'est pas dans les slides. On utilise la formule de Ledoit-Wolf (2004), $\hat\delta = \max\{0, \min\{\hat\kappa/T, 1\}\}$, par exemple via `pypfopt.risk_models.CovarianceShrinkage(...).ledoit_wolf(shrinkage_target="constant_correlation")`.
- Le **cash** reste hors de $\hat\Sigma$.

> $\hat\Sigma$ sert partout. Il faut maintenant traduire le client en paramètres.

## 1. Profil → paramètres — `src/profile.py`

- Questionnaire : score de capacité et score de tolérance, et **profil recommandé = le plus prudent des deux**.
- Profil × horizon → budgets de risque par classe $B_g$, vol cible $\sigma^{target}$, bornes min/max par classe, budget de TE $TE^*$.
- Budgets par ETF : $b_i = \frac{B_g}{n_g}$ dans chaque classe $g$, avec $\sum_i b_i = 1$.
- Exclusions : on **retire** les ETF exclus de l'univers et on renormalise les budgets de leur classe. Un poids forcé à 0 avec $b_i > 0$ est incompatible avec la barrière logarithmique.

> On a les budgets, mais pas encore de poids : c'est le rôle de la SAA.

## 2. SAA par risk budgeting (LN5, LN6) — `src/saa.py`

**Définitions (LN5)** :
- Marginal risk : $\mathcal{MR}_i = \frac{\partial\sigma(x)}{\partial x_i} = \frac{(\Sigma x)_i}{\sqrt{x^\top\Sigma x}}$.
- Risk contribution : $\mathcal{RC}_i = x_i\,\mathcal{MR}_i$, avec $\sum_i \mathcal{RC}_i = \sigma(x)$ (Euler).
- En relatif : $\mathcal{RC}^\%_i = \frac{x_i(\Sigma x)_i}{x^\top\Sigma x}$.

**Cas sans bornes, RB exact (LN6)** :
- $y^* = \arg\min_y \sigma(y)$ sous $\sum_i b_i \ln y_i \ge c$ et $y \ge 0$, puis $x_{RB} = \frac{y^*}{\mathbf 1^\top y^*}$.
- Résultat : $\mathcal{RC}^\%_i(x_{RB}) = b_i$. Avec $b_i = \frac1n$, on obtient l'ERC.

**Cas avec bornes et limites client, RB approché** :
- $x_{RB} = \arg\min_x \sum_i\big(\mathcal{RC}^\%_i(x) - b_i\big)^2$ sous $\mathbf 1^\top x = 1$, les bornes par classe et les limites du client.
- Les contributions ne coïncident plus exactement avec les budgets : l'app affiche **budget visé contre budget obtenu**.

**Vol cible avec le cash** :
- Facteur risqué : $k = \min\left(1, \frac{\sigma^{target}}{\sigma(x_{RB})}\right)$.
- SAA : $x_0 = k\,x_{RB}$ pour les actifs risqués, et $1 - k$ en cash.

> $x_0$ joue trois rôles : allocation de long terme, prior de Black-Litterman, référence du tracking error.

## 3. Prior Black-Litterman (LN4) — `src/black_litterman.py`

En présence d'un actif sans risque, le portefeuille risqué optimal de Markowitz vaut $x^* = \gamma\,\Sigma^{-1}(\mu - r\mathbf 1)$ (slide 4 du LN4). En supposant $x_0$ optimal, on inverse cette relation.

Notation de la slide 6 : $\gamma$ est le coefficient devant $x^\top(\mu - r\mathbf 1)$ dans l'objectif de Markowitz, et $\phi = \gamma^{-1}$ est l'**aversion au risque**. Dans le lab, `implied_phi` $= \phi$ et `gam` $= \gamma = 1/\phi$.

- **Sharpe de la SAA** : $SR = \frac{x_{RB}^\top\hat\mu - r}{\sigma(x_{RB})}$ (historique ; décision ouverte n° 4). Le cash ne change pas le Sharpe.
- **Aversion au risque implicite** : $\phi = \frac{SR(x_0 | r)}{\sigma(x_0)}$ (slide 6), avec $\sigma(x_0) = k\,\sigma(x_{RB})$.
- **Rendements implicites** : $\tilde\mu = r\mathbf 1 + \phi\,\Sigma x_0 = r\mathbf 1 + SR\,\frac{\Sigma x_{RB}}{\sigma(x_{RB})}$ (slide 7).
  - $\tilde\mu$ **ne dépend pas de $k$** : le cash change la quantité de risque, pas le prior.
  - Le Sharpe ne change que le **niveau** de $\tilde\mu$, pas le classement des actifs.
  - Lien avec le risk budgeting : $x_{RB,i}(\tilde\mu_i - r) = b_i\,SR\,\sigma(x_{RB})$ (en RB exact). Chaque ETF contribue au rendement attendu en proportion de son budget de risque.

> Le prior dit « ce que la SAA suppose ». Les views le corrigent.

## 4. Views → posterior (LN4) — `src/black_litterman.py`

- **Views** : $P\mu = Q + \varepsilon$, avec $\varepsilon \sim \mathcal N(0, \Omega)$.
  - **Toutes nos views sont relatives** (« A bat B ») : la ligne de $P$ est $p = B\,s$, où $B$ est la matrice de composition des paniers (`view_baskets` : une colonne par choix, chaque colonne somme à 1, poids intra-panier fixes) et $s$ vaut $+1$ sur $A$, $-1$ sur $B$, $0$ ailleurs. Donc $\mathbf 1^\top p = 0$ (vérifié dans le code).
  - Trois types de views : secteur contre secteur (dans la poche US) ; classe contre classe, ou marché contre marché ; actif ou classe contre le reste du portefeuille, $p = e_A - x_0 / \mathbf 1^\top x_0$ (panier « Portfolio »).
  - Poids dans les paniers : US Large Cap = ses 11 secteurs au poids du S&P 500 (dernier mois) ; une classe = la matrice $A$ ; un marché ou un secteur = une ligne. Une view sur un panier se répartit donc dans les proportions normales du panier.
  - **Pas de view absolue** : avec un budget fixé, une view absolue ($\mathbf 1^\top p = 1$) serait financée par la direction de variance minimale $\Sigma^{-1}\mathbf 1$ et ferait bouger des lignes que la view ne cite pas. Une view relative ($\mathbf 1^\top p = 0$) s'autofinance : $x^* - x_0$ est une combinaison des lignes de $P$, seuls les paniers de la view bougent.
- **Incertitude du prior** : $\Gamma = \tau\Sigma$.
- **Confiance $c_k \in (0, 1]$ → $\Omega$** (forme de type Idzorek) : $\omega_k = \frac{1 - c_k}{c_k}\,\tau\,p_k\Sigma p_k^\top$, et $\Omega = \mathrm{diag}(\omega_k)$.
  - Avec une seule view, le rendement de la view se déplace exactement d'une fraction $c$ : $p^\top\bar\mu = p^\top\tilde\mu + c\,(q - p^\top\tilde\mu)$. Avec $c = 100\%$, $\Omega = 0$ et la view s'impose.
  - ⚠ Ici $\Omega \propto \tau$, donc **$\tau$ s'annule** dans $\bar\mu$. Voir la décision ouverte n° 1 sur le budget de TE.
  - **Taille d'une view relative** : la SAA suppose déjà un écart $p^\top\tilde\mu$ entre les deux côtés (grand pour actions contre obligations). Le client donne une *force* $s$ (1 %, 2 % ou 4 % par an) au-dessus de cet écart : $Q = p^\top\tilde\mu + s$. Sans cela, « actions battent obligations de 2 % » *baisserait* un écart déjà supposé à 4 %.
  - Dans le lab LN4 (option B de la décision n° 1), $\Omega = \mathrm{diag}(\varpi_k^2)$ est donnée directement et $\tau$ est calibré avec `fsolve` pour viser un TE. Le notebook `04_black_litterman.ipynb` refait ce calcul (Exemple 4) avant d'utiliser la confiance.
- **Posterior** : $\bar\mu = \tilde\mu + \Gamma P^\top(P\Gamma P^\top + \Omega)^{-1}(Q - P\tilde\mu)$.
- **Views momentum** (si le client n'en a pas ; codées et testées, mais pas proposées dans l'app pour le moment) :
  - momentum 12-1 : $m_i = \prod_{s=t-12}^{t-2}(1 + R_{i,s}) - 1$ ;
  - view relative « tiers supérieur bat tiers inférieur » ($+1/n_{top}$ sur les meilleurs, $-1/n_{bottom}$ sur les moins bons) ;
  - confiance modérée (30–50 %) ; $q$ à calibrer (décision ouverte n° 8).

> On ré-optimise avec $\bar\mu$, en gardant la même aversion au risque que la SAA.

## 5. Portefeuille final (LN4, LN2) — `src/optimization.py`

$$x^* = \arg\min_x \tfrac12\,x^\top\Sigma x - \gamma\,x^\top(\bar\mu - r\mathbf 1), \qquad \gamma = \frac1\phi = \frac{\sigma(x_0)}{SR(x_0 | r)}$$
résolu avec `scipy.optimize.minimize` comme dans le lab (`QP`, `LinearConstraint`), sous :
- $\mathbf 1^\top x = \mathbf 1^\top x_0$ et $x \ge 0$ : **le cash est fixé par la SAA** (vol cible → part risquée $k$ → cash $1 - k$) et les views ne le changent jamais, elles achètent une ligne en en vendant une autre ; on optimise sur les rendements en excès $\bar\mu - r\mathbf 1$ ;
- les lignes qu'aucune view ne concerne gardent leur poids de la SAA (paramètre `fixed` de `solve_QP`) : une view ne fait bouger que ce qu'elle nomme ;
- les mêmes bornes, limites et exclusions que la SAA ;
- option A de la décision n° 1 : $\sigma(x^* | x_0) = \sqrt{(x^* - x_0)^\top\Sigma(x^* - x_0)} \le TE^*$. C'est une **limite**, pas une cible : les views donnent la direction, la confiance donne la taille, la limite ne fait que réduire les paris sans changer leur direction. Une égalité $= TE^*$ forcerait une view peu confiante à prendre tout le budget, et sans view la direction serait indéterminée.

À retenir :
- **On utilise $\Sigma$ et non $\bar\Sigma$**, comme le dit la slide « Choice of covariance matrices » du LN4.
- **Sans views**, $\bar\mu = \tilde\mu$ et donc $x^* = x_0$. C'est le test de cohérence principal.
- On fait ensuite le contrôle de la vol cible (alerte 3).
- Métriques ex-ante (LN2) : $\mu(x^* | x_0) = (x^* - x_0)^\top(\bar\mu - r\mathbf 1)$ (rendements en excès, pour compter la différence de cash) et $IR = \frac{\mu(x^* | x_0)}{\sigma(x^* | x_0)}$. Le tracking error n'est **pas** la différence des volatilités : c'est la volatilité de l'écart de rendement entre $x^*$ et $x_0$, et il est toujours au moins égal à $|\sigma(x^*) - \sigma(x_0)|$.
- Rendement attendu affiché pour $x$ (la SAA ou $x^*$) : $x^\top\bar\mu + (1 - \mathbf 1^\top x)\,r$, avec le même $\bar\mu$ pour les deux portefeuilles, donc leur différence est le rendement actif.

> On a le portefeuille. On explique maintenant son risque au client.

## 6. Analyses de risque (LN5, LN6) — `src/risk.py`

- **Décomposition du risque** : $\mathcal{RC}^\%_i$ de $x^*$, budget visé contre obtenu.
- **Diversification ratio** : $DR(x) = \frac{x^\top\sigma}{\sqrt{x^\top\Sigma x}}$, supérieur ou égal à 1 pour un portefeuille long-only valide. Il vaut 1 lorsque les actifs sont parfaitement corrélés ou lorsqu'il n'y a qu'un seul actif.
- **Concentration** : $\mathcal H^* = \frac{n\sum_i(\mathcal{RC}^\%_i)^2 - 1}{n - 1}$, avec des contributions relatives non négatives qui somment à 1. Si les contributions sont matériellement négatives, l'interprétation probabiliste de Herfindahl n'est pas disponible. Le cas d'un seul actif est aussi renvoyé comme non défini, car le dénominateur vaut zéro.
- **VaR et ES gaussiennes sur l'horizon $T$ (LN6)**, avec $\mu_p$ et $\sigma_p$ annuels du portefeuille :
  - $\mathrm{VaR}_\alpha = -\mu_p T + \Phi^{-1}(\alpha)\,\sigma_p\sqrt T$ ;
  - $\mathrm{ES}_\alpha = -\mu_p T + \sigma_p\sqrt T\,\frac{\varphi(\Phi^{-1}(\alpha))}{1 - \alpha}$.
- **Probabilité de perte** sur $T$ ans (hypothèse normale) : $\mathbb P(\text{perte}) = \Phi\left(-\frac{\mu_p\sqrt T}{\sigma_p}\right)$.
- Pour la VaR, l'ES et la probabilité de perte, $\mu_p$ est le rendement attendu total fondé sur le posterior de Black-Litterman : $\mu_p = x^\top\bar\mu + w_{cash}\,r_f$. Il s'agit du même rendement attendu que celui affiché sur la page Portfolio, avec le cash inclus. Sans views actives, $\bar\mu$ est égal au prior implicite. $\mu_p$ et $\sigma_p$ sont annualisés dans la monnaie de référence du client.
- Ces mesures sont des estimations prospectives conditionnelles aux hypothèses de normalité, de Black-Litterman et aux views du client. Elles ne constituent pas des performances historiques ni un backtest.
- **Stress tests** : rendement cumulé des poids actuels, $\prod_t(1 + x^\top R_t) - 1$, sur trois épisodes : la crise financière (oct. 2007 – fév. 2009), le Covid (fév. – mars 2020) et 2022.

## 7. Backtest (LN2, LN3) — `src/backtest.py`

À chaque date de rebalancement $t$, chaque trimestre :
1. on estime $\hat\Sigma_t$ et $\hat\mu_t$ **uniquement** sur les 60 mois précédents ;
2. on recalcule la SAA, et éventuellement BL avec des views momentum ;
3. on calcule le turnover $TO_t = \sum_i |x_{i,t} - x_{i,t^-}|$, où $x_{t^-}$ sont les poids après dérive depuis le dernier rebalancement, et le coût $c \cdot TO_t$ ;
4. option LN3 (« Limiting the turnover » et « Transaction cost management ») : contrainte $\sum_i |x_{i,t} - x_{i,t^-}| \le$ limite.

Rendement net : $R_{p,t+1} = x_t^\top R_{t+1} + (1 - \mathbf 1^\top x_t)\,r_{t+1} - \text{coûts}$.

- **Métriques** : rendement et vol annualisés, Sharpe, max drawdown $\max_t\left(1 - \frac{V_t}{\max_{s \le t}V_s}\right)$, TE ex-post par rapport à la SAA, $\mathrm{std}(e_t)\sqrt{12}$.
- **Comparaisons** : SAA seule, SAA + BL momentum, 60/40 ou équipondéré.

---

## Tests de cohérence (`tests/`)

| Test | Attendu |
|---|---|
| Euler | $\sum_i \mathcal{RC}_i = \sigma(x)$ |
| RB sans bornes | $\mathcal{RC}^\%_i = b_i$ (tolérance $10^{-6}$) ; $b_i = 1/n$ donne l'ERC |
| Vol cible | $\sigma(x_0) = \min\big(\sigma^{target}, \sigma(x_{RB})\big)$ |
| Prior | $\tilde\mu$ identique pour deux valeurs de $k$ |
| Exemple 4 du LN4 | $\sigma(x_0) = 15{,}35\,\%$, $\phi = 1{,}63$, $\tilde\mu = (5{,}47 ; 6{,}68 ; 8{,}70 ; 9{,}06)\,\%$ (slide 8), et les poids, le TE et le $\tau$ de la solution du lab |
| Sans views | $\bar\mu = \tilde\mu$ et $x^* = x_0$ |
| Une view à confiance $c$ | $p^\top\bar\mu = p^\top\tilde\mu + c\,(q - p^\top\tilde\mu)$ |
| Confiance 100 % | $p^\top\bar\mu = q$ |
| Contraintes | $x \ge 0$, $\mathbf 1^\top x \le 1$, bornes respectées, TE $\le TE^*$ |
| Devise | Client en USD → rendements des ETF en USD inchangés |
| Backtest | Aucune donnée postérieure à $t$ utilisée pour les poids de $t$ |
