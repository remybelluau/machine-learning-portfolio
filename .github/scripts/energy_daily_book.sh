#!/usr/bin/env bash
# The branch energy-daily holds the published forecasts, and nothing else.
#   open      copy the branch into data/daily/. The first time, create it from the copy kept in the project
#   publish   commit data/daily/ on the branch and push it
# Run from energy-forecast/. BOOK: folder where the branch is checked out.
set -euo pipefail

if [ "$1" = "open" ]; then
  if git ls-remote --exit-code --heads origin energy-daily >/dev/null; then
    git fetch --depth 1 origin energy-daily
    git worktree add -B energy-daily "$BOOK" FETCH_HEAD
    rm -r data/daily
    mkdir -p data/daily
    cp -r "$BOOK"/days.csv "$BOOK"/scores.csv "$BOOK"/half_hours data/daily/
  else
    git worktree add --orphan -b energy-daily "$BOOK"
  fi
elif [ "$1" = "publish" ]; then
  cp -r data/daily/. "$BOOK"/
  cat > "$BOOK/README.md" <<'TEXT'
# Daily electricity forecasts for the Tokyo area

Written every morning by [energy-forecast](https://github.com/remybelluau/machine-learning-portfolio/tree/main/energy-forecast).
Lines are only added: the date of each commit shows when a forecast was published.

Forecasts and errors only. Source of the demand: © 東京電力 (TEPCO), processed for this project. Weather: Open-Meteo, CC BY 4.0.
TEXT
  cd "$BOOK"
  git add --all
  if git diff --cached --quiet; then
    echo "Nothing new."
    echo "new=no" >> "${GITHUB_OUTPUT:-/dev/null}"
    exit 0
  fi
  git config user.name "github-actions[bot]"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git commit --quiet -m "Forecast for $(tail -n 1 days.csv | cut -d, -f1)"
  git push origin energy-daily
else
  echo "open or publish?" >&2
  exit 2
fi
