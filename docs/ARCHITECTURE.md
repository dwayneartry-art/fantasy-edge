# Architecture

## Decision

A static app with the forecasts precomputed, instead of React, a Python API and a database.

- **Why:** forecasts change a few times a day, so they can be files. The optimiser takes about a second on the phone itself. There is nothing to keep running, pay for or patch.
- **Trade-off:** no accounts. Your squad is saved on your device, or in your private storage when the app runs inside Claude.
- **When to change it:** add a database when you need syncing between devices, notifications or many users.

## Parts

| File | Job | Depends on |
|---|---|---|
| `pipeline/ingest.py` | Download, tidy, reconcile with official totals | Open data |
| `pipeline/model.py`, `backtest.py` | Forecasts and the honest test | ingest |
| `pipeline/export.py`, `finish.js` | `data.json`, `hist.json`, simulations | model, engine |
| `pipeline/odds.py`, `odds.yml` | Betting odds, kept as fair chances in `odds/matches.json` | football-data.co.uk |
| `pipeline/top.py` | What top managers own and captain, and creators' plans | Open data |
| `pipeline/signals.py`, `captain.py`, `odds_test.py` | Tests behind the crowd term and the captain rule. Not part of an update | backtest |
| `pipeline/past.py`, `factors.py` | Ten past seasons, and the test of which factors help | Open data |
| `pipeline/live.mjs` | `live.json`: prices, flags and price meter, straight from FPL. Decides when forecasts need rebuilding | FPL |
| `pipeline/pricewatch.mjs` | Waits for the nightly price change, then starts an update | FPL |
| `app/engine.js` | Rules, line-up, simulation, transfers, chips, wildcard | Data only |
| `app/analysis.js` | Form, streaks, verdicts, audit, strategies | engine |
| `app/ui.js`, `app.js`, `more.js`, `main.js` | Screens, saving, import, sharing | analysis |
| `app/player.js` | The player page: verdict, next five, records | analysis |
| `app/whatif.js` | Reads a "what if", works the plan out again and says what it costs | ask, analysis |
| `app/coach.js` | 15 lookup tools for Claude, and the quick answers | analysis |
| `app/ask.js` | Reads typed questions on the phone (players, clubs, positions, prices, keep, sell, buy, "or") and answers them without AI | analysis, coach |
| `functions/api/*` | FPL import and Coach relay | Cloudflare |

The forecasts, optimiser and every screen work with no AI provider at all.

## Data shapes

- `data.json`: gameweeks, chips, rules, clubs, fixtures with expected goals, players with forecasts, accuracy record.
- `hist.json`: one row per player per match, and past meetings.
- `past.json`: every earlier Premier League appearance of current players since 2016/17.
- `live.json`: made on every deploy, never committed. The phone puts it on top of `data.json` if it is newer. A player who becomes less likely to play loses forecast points at once. Gains wait for the next full rebuild.
- Saved on the device: confirmed squad, the line-up as it stood at each deadline, last public squad, rivals, watchlist, final scores, drafts, preferences, ticked-off steps, locked advice.
- `forecasts/gwNN-*.json`: frozen forecast with data time, model version and a checksum.

### If you add a database

```sql
create table profile (id uuid primary key, created_at timestamptz default now());
create table squad (id bigserial primary key, profile_id uuid references profile on delete cascade, kind text check (kind in ('confirmed','public','draft','rival')), gw int not null, players int[] not null check (cardinality(players) = 15), bank_tenths int not null check (bank_tenths >= 0), free_transfers int not null, paid jsonb, chips jsonb, saved_at timestamptz default now());
create table preference (profile_id uuid primary key references profile on delete cascade, value jsonb not null);
create table forecast (season text, gw int, player_id int, model text, data_time timestamptz, value jsonb, primary key (season, gw, player_id, model, data_time));
create table advice (id bigserial primary key, profile_id uuid references profile on delete cascade, gw int, model text, data_time timestamptz, body jsonb not null, saved_at timestamptz default now());
revoke update on advice, forecast from public;
alter table squad enable row level security; alter table preference enable row level security; alter table advice enable row level security;
```

## Running costs

| Item | Cost |
|---|---|
| GitHub Pages and Actions | Free for a public repository |
| Cloudflare Pages (alternative) | Free up to 100,000 server calls a day |
| Data | Free |
| Coach | Pay per use through your own Claude API key. Off by default |

## Safety

- The import function allows three FPL addresses and refuses everything else.
- The API key stays on the server. The Coach needs a passcode.
- A strict content policy blocks outside scripts.
- Screenshots are read on the device by `app/reader.js` and Tesseract (Apache 2.0, in `app/ocr`), and are not uploaded or stored. Only the copy inside Claude, or a phone with a Claude key when the reader finds too little, sends a shrunk copy to Claude.
- Player news and AI text are shown as plain text, never run as code.
