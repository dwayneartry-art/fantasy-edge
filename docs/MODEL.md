# Forecast model

Version `fe-2`, 1 January 2027: adds recent form. Settings were tuned on 2025/26 and tested on 2026/27 gameweeks 2 to 18, week by week, with only the information published before each deadline. The form settings are the exception: they were chosen with both seasons in view, so expect a little less than the gain shown.

## Parts

1. **Club strength.** Poisson attack and defence ratings on 60% xG and 40% goals. A match loses half its weight after 10 gameweeks. Ratings are pulled towards average.
2. **Minutes.** Logistic models for starting, lasting 60 and 90 minutes, and coming off the bench. Inputs are recent starts while available, minutes and FPL's flag.
3. **Goals and assists.** Non-penalty xG and xA per 90, shrunk towards what players of that price usually produce, then scaled by minutes and opponent. Penalties are a separate term, so they are not counted twice.
4. **Clean sheets.** Chance of no goals, times the chance of playing 60 minutes.
5. **DEFCON.** Chance of reaching 10 or 12 actions from a negative binomial distribution, not from the average.
6. **Bonus, saves, cards, goals conceded.** Simple fitted terms.
7. **Recent form.** Midfielders and forwards only. How far his last matches beat or missed their forecasts, halving every two matches, scales his open-play goals and assists (between 0.6 and 1.75 times). Full effect next match, then 0.65, 0.35, 0.1, then none. It was not reliable for defenders and goalkeepers, so they have none.
8. **Simulation.** 20,000 gameweeks. Teammates share goals and clean sheets, opponents trade them, and bonus is ranked within each match.

## Results on 2026/27 (never used for tuning)

| | Fantasy Edge | FPL expected points | Season average |
|---|---|---|---|
| All players, RMSE (11,359) | **2.04** | 2.29 | 2.27 |
| Likely starters, RMSE (3,468) | **3.10** | 3.50 | 3.41 |
| Likely starters, average miss | **2.37** | 2.60 | 2.54 |
| Mean points of the week's top 20 | **4.93** | 4.09 | 4.00 |
| Mean points of the top captain pick | **7.94** | 6.29 | – |

Seventeen captain picks is a small sample, so do not lean on that row. On 2025/26 the same figures were 4.81 and 4.38.

**Correction, 1 January 2027.** Version `fe-1` listed captain picks at 3.92 against 3.18 and said FPL's did better on the tuning season. A repeated row number in the test averaged the wrong rows. The correct `fe-1` figures were 7.47 against 6.29 on 2026/27, and 5.03 against 4.48 on 2025/26. Forecasts were not affected.

Form's effect on 2026/27, likely starters: RMSE 3.098 to 3.095, rank correlation 0.204 to 0.209, top 20 picks 4.85 to 4.93 points.

## Which factors help?

`pipeline/factors.py` asks whether each factor explains what the forecast (without form) missed. Learnt on 2025/26 (6,311 rows), judged on 2026/27 (3,468 rows). Likely starters in all positions. A z above 2 in both seasons, in the sensible direction, would count as reliable.

| Factor | 2025/26 z | 2026/27 z | Used? |
|---|---|---|---|
| Last 3 matches, against expectation | 0.7 | 2.9 | Yes, as form. Clearer for midfielders and forwards alone |
| Last 5 matches, against expectation | 0.6 | 3.5 | Yes, as form |
| Goal or assist last time | 1.9 | 0.9 | Through form |
| 10+ points last time | 0.0 | 0.9 | No |
| Length of blank run | −0.3 | −0.3 | No. Shown |
| Scoring more than his chances | 0.6 | −0.3 | No |
| His own record against this opponent | 0.3 | 0.6 | No. Shown |
| His club's goals against this opponent | −0.4 | 0.0 | No. Shown |
| Opponent's goals against his club | 2.0 | 1.8 | No: points the wrong way (defenders did better) |
| His own home and away record | −1.7 | −1.6 | No: points the wrong way. Shown |
| His club's last 5 | 2.3 | 0.6 | No: made 2026/27 worse |
| His club's own home and away record | 1.6 | 0.6 | No. Shown |

Home advantage, club attack and defence, and chances were already in the model.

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

On 1 January 2027 the weekly planner was widened after finding plans up to 4.8 points short of the best. On 12 squads it is now within 0.4 at worst, and usually exact, against a much wider search.

Earlier, compared with an exact mixed-integer solver on the same objective: squads built from scratch were within 0.5%, and transfers from random squads were 0.06% off on average, 0.7% at worst.

Plans within 1 point of each other are a tie. The app then shows both, and recommends the one that keeps the more widely owned players, because being wrong about them costs more rank.

A plan must beat rolling by 1 point to be recommended, and a hit must beat the best free plan by 2. Starters within 0.6 points of each other are treated as too close to call, and your own pick is kept.
