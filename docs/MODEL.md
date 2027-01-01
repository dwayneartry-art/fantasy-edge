# Forecast model

Version `fe-4`, 1 January 2027, adds betting odds for the next match (see Betting odds). `fe-3`, the same day: better club ratings, a small crowd term for defenders and keepers, and advice that counts the risk of going against nearly every top manager. Settings were tuned on 2025/26 and tested on 2026/27 gameweeks 2 to 18, week by week, with only the information published before each deadline. Three settings are the exception, because both seasons were in view when they were chosen: recent form, the club-price prior and the crowd term. Expect a little less than the gains shown.

## Parts

1. **Club strength.** Poisson attack and defence ratings on 60% xG and 40% goals. A match loses half its weight after 10 gameweeks. Ratings are pulled towards what the price of the club's best attackers and defenders suggests, not towards average. That cut the error on goals from 0.9062 to 0.9015 on 2025/26 and from 0.8856 to 0.8819 on 2026/27.
2. **Minutes.** Logistic models for starting, lasting 60 and 90 minutes, and coming off the bench. Inputs are recent starts while available, minutes and FPL's flag.
3. **Goals and assists.** Non-penalty xG and xA per 90, shrunk towards what players of that price usually produce, then scaled by minutes and opponent. Penalties are a separate term, so they are not counted twice.
4. **Clean sheets.** Chance of no goals, times the chance of playing 60 minutes.
5. **DEFCON.** Chance of reaching 10 or 12 actions from a negative binomial distribution, not from the average.
6. **Bonus, saves, cards, goals conceded.** Simple fitted terms.
7. **Recent form.** Midfielders and forwards only. How far his last matches beat or missed their forecasts, halving every two matches, scales his open-play goals and assists (between 0.6 and 1.75 times). Full effect next match, then 0.65, 0.35, 0.1, then none. It was not reliable for defenders and goalkeepers, so they have none.
8. **The crowd.** Defenders and keepers only. Ownership against other likely starters, on a log scale, with a weight learnt from past weeks (now 0.08 points per unit). For midfielders and forwards it added nothing, so they have none.
9. **Simulation.** 20,000 gameweeks. Teammates share goals and clean sheets, opponents trade them, and bonus is ranked within each match.

## Results on 2026/27 (never used for tuning)

| | Fantasy Edge | FPL expected points | Season average |
|---|---|---|---|
| All players, RMSE (11,359) | **2.04** | 2.29 | 2.27 |
| Likely starters, RMSE (3,468) | **3.09** | 3.50 | 3.41 |
| Likely starters, average miss | **2.37** | 2.60 | 2.54 |
| Mean points of the week's top 20 | **4.89** | 4.09 | 4.00 |
| Mean points of the top captain pick | **7.94** | 6.29 | – |

Seventeen captain picks is a small sample, so do not lean on that row. On 2025/26 the same figures were 5.81 and 4.38.

**Correction, 1 January 2027.** Version `fe-1` listed captain picks at 3.92 against 3.18 and said FPL's did better on the tuning season. A repeated row number in the test averaged the wrong rows. The correct `fe-1` figures were 7.47 against 6.29 on 2026/27, and 5.03 against 4.48 on 2025/26. Forecasts were not affected.

`fe-3` against `fe-2`, likely starters: RMSE 3.095 to 3.092 on 2026/27 and 3.076 to 3.065 on 2025/26. The top 20 went from 4.93 to 4.89 points, which is noise. These are small gains. Most of one week's points is luck, so better data moves a single forecast very little.

Form's effect on 2026/27 (`fe-2`), likely starters: RMSE 3.098 to 3.095, rank correlation 0.204 to 0.209, top 20 picks 4.85 to 4.93 points.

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

`pipeline/signals.py` is a second round, on deeper match stats and the crowd. Same rules.

| Factor | 2025/26 z | 2026/27 z | Used? |
|---|---|---|---|
| Ownership, defenders and keepers | 3.3 | 3.0 | Yes, small |
| Ownership, midfielders and forwards | 0.3 | 1.2 | No. Shown |
| Box touches the opponent allows | 3.8 | 2.2 | Through the better club ratings. On top of them it adds nothing |
| Own attackers missing | 1.7 | 2.9 | No: points the wrong way |
| More rest than the opponent | – | – | No: points the wrong way, because strong clubs play in Europe |
| Shots, shots on target, box touches, chances created, shot quality | – | – | No reliable gain beyond xG |
| Space the opponent allows his position, opponent's missing defenders | – | – | No reliable gain |
| Short rest, cup minutes, price | – | – | No reliable gain |
| What the top 1,000 bought last week | – | – | No. Tested by the fantasyplstats project: it added nothing |

## Betting odds

`pipeline/odds_test.py` tests the early prices for 560 matches, never the closing ones. Players likely to start, each week forecast from what was known before it. "Gain" is the drop in squared error per player, plus or minus one standard error.

| How far goals move to the odds | Goal error 2025/26, 2026/27 | Clean sheet error | Gain 2025/26 | Gain 2026/27 |
|---|---|---|---|---|
| Not at all | 0.9019, 0.8819 | 0.5500, 0.5806 | | |
| **A quarter (used)** | 0.8985, 0.8809 | 0.5468, 0.5793 | 0.018 ± 0.008 | 0.009 ± 0.013 |
| Half | 0.8966, 0.8813 | 0.5443, 0.5786 | 0.028 ± 0.016 | 0.012 ± 0.026 |
| All the way | 0.8972, 0.8863 | 0.5409, 0.5791 | 0.025 ± 0.033 | -0.003 ± 0.051 |

- Our goal model is already about as good as the market, so the gain is small: RMSE 3.069 to 3.067 and 3.092 to 3.091. Half looks better in the table, but it added nothing for the players forecast 4 points or more, and the top ten picks did worse. A quarter was safe everywhere.
- The lean was chosen with both seasons in view, so expect a little less.
- Feeding past odds into the club ratings helped 2025/26 and hurt 2026/27. Not used.
- Correcting for the odds expecting slightly too many goals didn't help. Not used.
- Win, draw and loss chances on screen come straight from the odds when there are any. Their error was lower than ours in both seasons (1.0404 to 1.0277, and 1.0287 to 1.0266).
- Odds exist only for the next few days of matches. Later gameweeks use our goals alone.

## Going against the crowd

Forecasts alone are a poor guide to risk. In December 2026 the app suggested selling Haaland for a gain of under a point a week, when 99% of the top 1,000 owned him. His forecast was not far off. The advice simply ignored what happens to your rank if you are almost alone in selling him.

Two values now steer the choice. They are never added to the points shown.

- **Keeping him.** Up to a quarter of his usual weekly swing (about 1.1 points a week for a 6-point forward). Full at 95% ownership among top managers, none at 65% or less. Ownership is the average of the top 1,000 and managers with a proven record.
- **Captaining him.** Up to 1 point for the captain most of them chose. Full at 70% of armbands, none at 30%.

Both fade out as his chance of starting falls from 70% to 35%, so an injured player gets no protection. High ceiling and Low-owned players in Preferences switch them off.

The size of the first value is a judgement about risk, not something past data can settle without rank histories. The second comes from `pipeline/captain.py`. Haaland was the most-captained player in all 46 gameweeks tested. Where our pick was under a point ahead (11 weeks), switching gained nothing on average. Where it was further ahead (12 weeks), it gained 1.4 points a week, a small sample.

Across 80 random squads for GW19, the forecast-only plan sold Haaland in 12 and took the armband off him in 72 of the 79 that owned him. The new advice did neither. It costs about 1.6 forecast points over five gameweeks. When the forecast-only plan would sell someone that popular, the app still shows it as the bolder choice, with the gain and the risk.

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
