#!/usr/bin/env bash
# Rebuild everything from the public sources. ~15 minutes on a laptop.
set -euo pipefail
cd "$(dirname "$0")"
python3 src/fetch.py      # download public files (polite pauses between requests)
python3 src/prep.py       # raw files -> tidy tables
python3 src/panel.py      # parcel-by-year history table
python3 src/analyze.py    # signal lifts and lead times -> output/*.csv
python3 src/model.py      # backtest + today's scores -> output/scores_current.csv
