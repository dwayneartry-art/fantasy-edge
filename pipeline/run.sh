#!/usr/bin/env bash
# Downloads open data, rebuilds the forecasts and tests them. Usage: bash pipeline/run.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; export FE_DATA="${FE_DATA:-$ROOT/.data}" FE_OUT="${FE_OUT:-$ROOT/.work}" FE_APP="$ROOT/app"; mkdir -p "$FE_DATA/h2h" "$FE_OUT"
V=https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data
get() { rm -rf "$2"; git clone -q --depth 1 ${3:-} "$1" "$2"; }
get https://github.com/randdalf/fplcache "$FE_DATA/fplcache"
get https://github.com/olbauday/FPL-Core-Insights "$FE_DATA/core" "--filter=blob:none --sparse"; git -C "$FE_DATA/core" sparse-checkout set data/2026-2027 data/2025-2026
# what top managers own, as counts (MIT licence). If it can't be reached the app falls back to overall ownership
rm -rf "$FE_DATA/fplstats"; git clone -q --depth 1 --single-branch --branch data https://github.com/alihaidar2/fantasyplstats "$FE_DATA/fplstats" || echo "top managers: source not reachable"
[ -s "$FE_DATA/merged_2025-26.csv" ] || curl -fsS "$V/2025-26/gws/merged_gw.csv" -o "$FE_DATA/merged_2025-26.csv"
for s in 2019-20 2020-21 2021-22 2022-23 2023-24 2024-25 2025-26; do for f in fixtures teams; do [ -s "$FE_DATA/h2h/$s-$f.csv" ] || curl -fsS "$V/$s/$f.csv" -o "$FE_DATA/h2h/$s-$f.csv"; done; done
# ten seasons of finished matches, for each player's long-term record
mkdir -p "$FE_DATA/past"; [ -s "$FE_DATA/past/master_team_list.csv" ] || curl -fsS "$V/master_team_list.csv" -o "$FE_DATA/past/master_team_list.csv"
for s in 2016-17 2017-18 2018-19 2019-20 2020-21 2021-22 2022-23 2023-24 2024-25 2025-26; do for f in gws/merged_gw.csv players_raw.csv teams.csv; do o="$FE_DATA/past/$s-$(basename $f)"; [ -s "$o" ] || curl -fsS "$V/$s/$f" -o "$o" 2>/dev/null || case "$s-$f" in 2016-17-teams.csv|2017-18-teams.csv|2018-19-teams.csv) ;; *) echo "missing $s $f"; exit 1;; esac; done; done
# the newest prices and injury flags come straight from FPL; the archive is the fallback
python3 "$ROOT/pipeline/snapshot.py" || echo "FPL not reachable: using the latest archived snapshot"
cd "$ROOT/pipeline"; python3 ingest.py; python3 -W ignore backtest.py > "$FE_OUT/backtest.log"; python3 -W ignore export.py > "$FE_OUT/export.log"; node finish.js; node ../test/acceptance.js; node archive.js; node myteam.js
