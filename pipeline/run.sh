#!/usr/bin/env bash
# Downloads open data, rebuilds the forecasts and tests them. Usage: bash pipeline/run.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; export FE_DATA="${FE_DATA:-$ROOT/.data}" FE_OUT="${FE_OUT:-$ROOT/.work}" FE_APP="$ROOT/app"; mkdir -p "$FE_DATA/h2h" "$FE_OUT"
V=https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data
get() { rm -rf "$2"; git clone -q --depth 1 ${3:-} "$1" "$2"; }
get https://github.com/randdalf/fplcache "$FE_DATA/fplcache"
get https://github.com/olbauday/FPL-Core-Insights "$FE_DATA/core" "--filter=blob:none --sparse"; git -C "$FE_DATA/core" sparse-checkout set data/2026-2027 data/2025-2026
[ -s "$FE_DATA/merged_2025-26.csv" ] || curl -fsS "$V/2025-26/gws/merged_gw.csv" -o "$FE_DATA/merged_2025-26.csv"
for s in 2019-20 2020-21 2021-22 2022-23 2023-24 2024-25 2025-26; do for f in fixtures teams; do [ -s "$FE_DATA/h2h/$s-$f.csv" ] || curl -fsS "$V/$s/$f.csv" -o "$FE_DATA/h2h/$s-$f.csv"; done; done
cd "$ROOT/pipeline"; python3 ingest.py; python3 -W ignore backtest.py > "$FE_OUT/backtest.log"; python3 -W ignore export.py > "$FE_OUT/export.log"; node finish.js; node ../test/acceptance.js; node archive.js; node myteam.js
