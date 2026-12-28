#!/usr/bin/env bash
# Checks of the source files. The PR check and the deploy run it; run it before a commit too:
#   bash tools/check_site.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== internal links use the trailing slash"
python tools/slash_links.py --check

echo "== common blocks are markers, not copies (docs/adding-content.md)"
python tools/sidebar_markers.py --check

echo "== redirect map syntax (nginx map rows)"
if grep -n -v -E '^"[^"]+" "[^"]+";$' site/static/_redirects.map; then
  echo "site/static/_redirects.map: the rows above are not: \"from\" \"to\";"
  exit 1
fi
echo "checks passed"
