#!/bin/sh
# Render banner.html to join-firebird-team.png (1908x852) with headless Edge or Chrome,
# then copy it to the site banner folder.
# Usage: sh tools/banners/qa-crowdfunding/render.sh
set -e
cd "$(dirname "$0")"
BROWSER="${BROWSER:-/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe}"
"$BROWSER" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1908,852 --virtual-time-budget=5000 \
  --screenshot="$(pwd -W 2>/dev/null || pwd)/join-firebird-team.png" "file:///$(pwd -W 2>/dev/null || pwd)/banner.html"
cp join-firebird-team.png ../../../site/static/68854C93/join-firebird-team/join-firebird-team.png
echo "Done: site/static/68854C93/join-firebird-team/join-firebird-team.png"
echo "Now increase ?v= in site/static/68854C93/join-firebird-team/join-firebird-team.html"
