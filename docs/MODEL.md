# Forecast model

Version `fe-1`. Settings were tuned on 2025/26 and tested on 2026/27 gameweeks 2 to 18, week by week, with only the information published before each deadline.

## Parts

1. **Club strength.** Poisson attack and defence ratings on 60% xG and 40% goals. A match loses half its weight after 10 gameweeks. Ratings are pulled towards average.
2. **Minutes.** Logistic models for starting, lasting 60 and 90 minutes, and coming off the bench. Inputs are recent starts while available, minutes and FPL's flag.
3. **Goals and assists.** Non-penalty xG and xA per 90, shrunk towards what players of that price usually produce, then scaled by minutes and opponent. Penalties are a separate term, so they are not counted twice.
4. **Clean sheets.** Chance of no goals, times the chance of playing 60 minutes.
5. **DEFCON.** Chance of reaching 10 or 12 actions from a negative binomial distribution, not from the average.
6. **Bonus, saves, cards, goals conceded.** Simple fitted terms.
7. **Simulation.** 20,000 gameweeks. Teammates share goals and clean sheets, opponents trade them, and bonus is ranked within each match.

## Results on 2026/27 (never used for tuning)

| | Fantasy Edge | FPL expected points | Season average |
|---|---|---|---|
| All players, RMSE (11,359) | **2.04** | 2.29 | 2.27 |
| Likely starters, RMSE (3,468) | **3.10** | 3.50 | 3.41 |
| Likely starters, average miss | **2.36** | 2.60 | 2.54 |
| Mean points of the week's top 20 | **4.86** | 4.10 | 4.00 |
| Mean points of the top captain pick | **3.92** | 3.18 | – |

Seventeen captain picks is a small sample. On the tuning season FPL's top pick did better than ours, so do not lean on that row.

Goals and assists added up almost exactly (461 forecast, 460 scored; 423 forecast, 424 given). Clean sheets did not: 935 forecast, 1,097 kept.

## Curveball Score

Forecast against price 35, reliable minutes 20, unlucky in front of goal 15, fixtures 10, set pieces 10, low ownership 10. The top five each week, held for three gameweeks:

| | Curveball top 5 | Low-owned starters, same price and position |
|---|---|---|
| 2025/26, 27 weeks | 11.8 | 8.8 |
| 2026/27, 12 weeks | 13.2 | 9.8 |

## Do blank streaks predict a return?

No. Across 4,238 player-weeks for midfielders and forwards, longer streaks went with fewer returns. Once forecast chances were included, streak length added nothing (coefficient −0.004, z = −0.3).

## Optimiser

Compared with an exact mixed-integer solver on the same objective: squads built from scratch were within 0.5%, and transfers from random squads were 0.06% off on average, 0.7% at worst.

A plan must beat rolling by 1 point to be recommended, and a hit must beat the best free plan by 2. Starters within 0.6 points of each other are treated as too close to call, and your own pick is kept.
