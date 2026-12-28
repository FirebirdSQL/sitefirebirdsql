#!/usr/bin/env bash
# Upload public/ to the droplet as a new release and switch the "current" symlink.
# Usage: HOST=<droplet ip> ./deploy/deploy.sh   (run from repo root after hugo build)
set -euo pipefail
HOST="${HOST:?set HOST to the droplet address}"
KEY="${KEY:-$HOME/.ssh/id_ed25519_fbweb}"
KEEP="${KEEP:-5}"
TS=$(date -u +%Y%m%d%H%M%S)
SSH=(ssh -i "$KEY" -o BatchMode=yes "deploy@$HOST")

[ -f public/index.html ] || { echo "public/index.html missing: run hugo first"; exit 1; }
# If nginx does not accept the new files (a bad _redirects.map), "current" goes back to the old release.
tar -C public -czf - . | "${SSH[@]}" "set -e; C=/srv/firebirdsql/current; R=/srv/firebirdsql/releases/$TS; \
  P=\$(readlink \$C || true); mkdir -p \$R; tar -C \$R -xzf -; \
  ln -sfn \$R \$C.new && mv -T \$C.new \$C; \
  if ! sudo /usr/sbin/nginx -t; then \
    if [ -n \"\$P\" ]; then ln -sfn \$P \$C.new && mv -T \$C.new \$C; fi; \
    rm -rf \$R; echo \"nginx -t failed: current is \${P:-not set}, the new release is removed\"; exit 1; \
  fi; \
  sudo /usr/bin/systemctl reload nginx; \
  ls -1dt /srv/firebirdsql/releases/* | tail -n +$((KEEP+1)) | xargs -r rm -rf; echo deployed \$R"
