#!/bin/bash
# Daily update: fetch fresh prices and news (no Claude calls), re-export data/,
# commit the changed files, and push if a remote such as GitHub is set up.
# Run by launchd every day (see com.stockwebsite.update-prices.plist), or by hand.
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p logs
exec >> logs/update.log 2>&1

echo "=== $(date '+%Y-%m-%d %H:%M:%S') ==="
venv/bin/python build_data.py --refresh prices news

git add data
if git diff --cached --quiet; then
  echo "No data changes."
  exit 0
fi
git commit -q -m "Daily price and news update $(date '+%Y-%m-%d')"
echo "Committed."

if git remote | grep -q .; then
  git push -q
  echo "Pushed."
fi
