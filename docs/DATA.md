# Data source audit

Checked 1 January 2027.

| Source | Used for | Cost | Freshness | Licence and limits |
|---|---|---|---|---|
| FPL API, direct (`pipeline/live.mjs`, `snapshot.py`) | Current prices, ownership, flags, price meter | Free | Asked about twice an hour, and just after each price change | Undocumented. Needs no login |
| FPL API, via the `randdalf/fplcache` archive | Past prices, ownership, flags, xG, xA, rules, chip dates. Fallback for today | Free | Four snapshots a day | Archive is public domain (Unlicense). The data itself belongs to the Premier League and Opta |
| `olbauday/FPL-Core-Insights` | 2026/27 results, shots, box touches, penalties | Free | Twice a day | Author invites use and asks for a link back. No licence file |
| `vaastav/Fantasy-Premier-League` | Match rows for 2016/17 to 2025/26, results | Free | Finished seasons | MIT |
| FPL API, direct | Team import in the hosted version | Free | Live | Undocumented, no CORS |

## Prices

- FPL changes prices once a day, at midnight UK time (09:00 in Korea in winter, 08:00 in summer).
- The app asks FPL about every 30 minutes through GitHub, and a separate job (`.github/workflows/prices.yml`) waits for the midnight change and updates as soon as it appears. GitHub can start timed jobs late: one started 50 minutes late on 31 December. The app always shows when prices were last checked, and says so when that was before the latest change.
- FPL's own meter shows who is close. Checked against this season's archive, readings within three hours of midnight at 100% or more were followed by 870 changes out of 873.
- No price in the archive changed at any other time of day.

## Past seasons

Totals rebuilt from match rows match FPL's official totals for about 7,300 player-seasons, except 30 players in 2019/20 and one in 2024/25. Only Premier League matches count. `app/past.json` holds 489 current players and 39,914 appearances.

## Top managers and creators

From the `data` branch of [fantasyplstats](https://github.com/alihaidar2/fantasyplstats) (MIT licence), read by `pipeline/top.py`. Counts only: how many of the top 1,000, of 148 managers with three or more top-10k finishes, and of 28 creators and well-known managers own, captain, buy and sell each player. No ordinary manager is named there or here. Squads are from the last finished deadline, because FPL keeps the current week private. Creators' plans come from their podcasts, are dated, and can change.

If the source is missing, older than three gameweeks or its totals look wrong, the app uses overall ownership instead.

## Betting odds

Free files from [football-data.co.uk](https://www.football-data.co.uk/), downloaded four times a day by `.github/workflows/odds.yml`. `pipeline/odds.py` takes the market average, removes the bookmakers' margin and keeps only the chances, in `odds/matches.json`. Prices are never stored. The site updates mainly on Tuesdays and Fridays, so odds usually arrive a day or two before a deadline. New ones within 72 hours of a deadline trigger a refresh of the forecasts. If the site can't be reached, the last good file stays, and odds for a match whose date has moved are ignored.

The odds are there to judge players. The app never suggests a bet.

## Not used

| Source | Why |
|---|---|
| FBref | Lost its advanced stats in January 2026 when Opta ended the agreement |
| Understat, FotMob, SofaScore | No documented public API or reuse terms found. Different xG models from the one used here |
| Press conferences, predicted line-ups | Editorial content that belongs to publishers |

## FPL endpoints

| Endpoint | Sign-in | Result when checked |
|---|---|---|
| `bootstrap-static/` | No | Works. Rules, players, gameweeks, chips |
| `entry/{id}/history/` | No | Works. Weekly bank, transfers and chips used |
| `entry/{id}/event/{gw}/picks/` | No | Works. GW18 checked live on 31 December 2026 |
| `entry/{id}/` | No | Server error on the day. The app treats the team name as optional |
| `my-team/{id}/` | Yes | Refused without a login, so it is not used. The app never asks for a password or cookie |
| `leagues-classic/{id}/standings/` | No | Server error on the day. Elite and league import are not built on it |

The GW18 check used a real browser. Browsers on other sites can't call FPL directly, so the GitHub refresh fetches your team instead.

FPL's terms page did not expose its text to the reader, so its clauses on automated use are **not confirmed**. Treat this as a personal tool until you have read them or asked the Premier League.

## Checks on every refresh

- A price, flag or player count that looks wrong stops the live update, and the last good prices stay.
- Minutes, goals, assists and starts rebuilt from match rows equal the official totals for all 695 players.
- Points per player match the official total within bonus still being added.
- Shot detail that is not published yet shows as missing, never as zero.
- Home and away records add up to the season record, and goals for equal goals against across the league.

## Live scores on match days

`pipeline/matchday.mjs` reads `bootstrap-static`, `fixtures` and `event/{gw}/live` once a minute while matches are on and writes `gw.json` to the `live` branch. It holds points, minutes and counts per player, match scores, and our forecast from before the deadline. It holds no managers and no names. The app reads it from `raw.githubusercontent.com` (cached for up to five minutes) and GitHub's contents API (up to one minute, 60 reads an hour per connection) and uses whichever is newer.

FPL adds running bonus to a player's points about 20 minutes into a match. Before that the script works it out from bonus-point scores by FPL's tie rules.

`tm[8]` in `data.json` is each player's effective ownership in the top 1,000: the share starting him, plus the share captaining him, plus the share with Triple Captain on him.

Only finished gameweeks count in the test record. A gameweek in progress is left out until FPL marks it finished.

## Teams and leagues by FPL ID

`server/index.js` runs on Cloudflare Workers and passes on a few public FPL pages: a team, its history, its transfers, its picks at a deadline, and a classic league's standings. It is read only, answers only this app, keeps nothing except short-lived copies, and returns only the fields the app uses. An ID is stored on the phone that typed it.

A league total is the score before the gameweek (`total_points - points + transfer cost`) plus the live score, so it moves with the matches even while FPL's own table waits. After a Free Hit the squad carried forward is the one from the gameweek before.

