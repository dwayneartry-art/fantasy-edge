# Fantasy Edge AI

A phone-first Fantasy Premier League companion. It forecasts every player's points, imports your squad, and works out transfers, captain, line-up and chips for the money you actually have. The numbers come from a tested statistical model. Claude only explains them.

Unofficial. Not connected to the Premier League or FPL. It never changes your FPL team.

## What is in here

| Folder | Contents |
|---|---|
| `app/` | The whole app: plain HTML, CSS and JavaScript, no build step |
| `functions/api/` | Three small server functions: FPL import, Coach, status |
| `pipeline/` | Python and Node scripts that download data, build forecasts and test them |
| `forecasts/` | A dated copy of every forecast made before a deadline |
| `test/` | Acceptance, server, optimiser and browser tests |
| `docs/` | Research, data audit, model, architecture and checklist |

## Where it runs

GitHub Pages serves the app free from a public repository. `.github/workflows/app.yml` publishes every change, fetches the latest prices and injury news about twice an hour, and rebuilds the forecasts when they are due: after 8 hours, every 3 hours on deadline day, or when there is news on a player people own. `prices.yml` waits for FPL's nightly price change and updates straight after it. If a download or a test fails, the live app keeps its last good data. To refresh by hand, open **Actions**, **Fantasy Edge**, **Run workflow**.

- **Your FPL team:** put your team ID in `team-id.txt`. Each refresh saves your team from the last deadline, and the app offers it under Add my team. FPL teams are already public by ID.
- **Live points:** on match days `.github/workflows/matchday.yml` reads FPL's public live scores about once a minute and keeps them in one small file, `gw.json`, on the `live` branch. Phones read that file directly, so there is no server. Your team never leaves your phone: the score, bonus, automatic subs and rivals' table are worked out there. Runs are free on a public repository.
- **Rivals:** a team link holds 15 player numbers, the captain and vice, the gameweek, a chip and the name the sender typed. Nothing else.
- **Deadline calendar:** `pipeline/calendar.mjs` writes `deadlines.ics` on every publish. People subscribe to it in their phone's calendar.
- **Screenshots:** tap **Add my team**, then choose screenshots of FPL's Transfers and Pick Team screens. The app fills in your players, bank, free transfers, chips, selling prices, captain and bench, and tells you what it could not see. They are read on the phone, free, with no key. The first time, the phone fetches the reader (about 7 MB) and keeps it.
- **Coach:** typed questions are answered on the phone, free, with no key (`app/ask.js`).
- **Claude in the Coach (optional):** add a Claude API key at the bottom of the Coach screen for more open answers. It stays on that phone and is sent only to Claude. Set a spending limit in the Claude Console.

`server/index.js` is a small read-only helper on Cloudflare Workers that lets the app read public FPL teams and mini-leagues by ID. Cloudflare publishes it from `wrangler.toml` whenever `main` changes. Keep **Preview builds** off in its settings, because the `live` branch changes every minute on match days.

`functions/` is only for hosting the whole app on Cloudflare Pages instead. Set the output folder to `app` there.

## Install on iPhone

1. Open the address in Safari.
2. Tap the three lines beside the address, then **Share**. Some layouts show a Share button instead.
3. Tap **View More**, then **Add to Home Screen**.
4. Leave **Open as Web App** on and tap **Add**.

## Run it on a computer

```bash
pip install -r pipeline/requirements.txt
bash pipeline/run.sh        # downloads about 2 GB, takes 1 to 2 minutes
python3 -m http.server -d app 8000
npm test                    # acceptance and server tests
npx wrangler pages dev app  # with the server functions
```

## Known limits

- Forecasts use FPL's injury flags only. No press conferences or predicted line-ups.
- FPL publishes your team as it was at the last deadline. Later transfers must be added by hand or from a screenshot.
- Top managers' squads are from the last deadline, because FPL keeps the current week private.
- Push notifications, accounts and live scores are not built. See `docs/CHECKLIST.md`.
- FPL's data feed is undocumented and could change or be withdrawn. Personal use is one thing. Get permission before charging for this or running it for the public.
- Next season needs new folder names in `pipeline/ingest.py` and `run.sh`.
