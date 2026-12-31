# Data source audit

Checked 31 December 2026.

| Source | Used for | Cost | Freshness | Licence and limits |
|---|---|---|---|---|
| FPL API, via the `randdalf/fplcache` archive | Prices, ownership, flags, xG, xA, rules, chip dates, price predictor | Free | Four snapshots a day | Archive is public domain (Unlicense). The data itself belongs to the Premier League and Opta |
| `olbauday/FPL-Core-Insights` | 2026/27 results, shots, box touches, penalties | Free | Twice a day | Author invites use and asks for a link back. No licence file |
| `vaastav/Fantasy-Premier-League` | 2025/26 match rows, results since 2019/20 | Free | Finished seasons | MIT |
| FPL API, direct | Team import in the hosted version | Free | Live | Undocumented, no CORS |

## Not used

| Source | Why |
|---|---|
| FBref | Lost its advanced stats in January 2026 when Opta ended the agreement |
| Understat, FotMob, SofaScore | No documented public API or reuse terms found. Different xG models from the one used here |
| Bookmaker odds | No licensed free feed found. Win chances come from our own goal model |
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

- Minutes, goals, assists and starts rebuilt from match rows equal the official totals for all 695 players.
- Points per player match the official total within bonus still being added.
- Shot detail that is not published yet shows as missing, never as zero.
- Home and away records add up to the season record, and goals for equal goals against across the league.
