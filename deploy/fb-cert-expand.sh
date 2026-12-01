#!/bin/sh
# Add firebirdsql.org to the production certificate when its DNS points to this droplet.
# Cron runs it (/etc/cron.d/fb-cert-expand). When the certificate has the name, it does nothing.
# Install to /usr/local/bin/fb-cert-expand.sh.
set -eu
CERT=/etc/letsencrypt/live/firebirdsql.org/cert.pem
WEBROOT=/var/www/certbot

if openssl x509 -in "$CERT" -noout -ext subjectAltName | grep -Eq 'DNS:firebirdsql\.org(,|$)'; then
    exit 0
fi

# Check that the challenge path reaches this server before asking Let's Encrypt
# (failed validations count against the Let's Encrypt rate limit).
TOKEN=probe-$(date +%s)
mkdir -p "$WEBROOT/.well-known/acme-challenge"
echo "$TOKEN" > "$WEBROOT/.well-known/acme-challenge/$TOKEN"
GOT=$(curl -s -m 10 "http://firebirdsql.org/.well-known/acme-challenge/$TOKEN" || true)
rm -f "$WEBROOT/.well-known/acme-challenge/$TOKEN"
[ "$GOT" = "$TOKEN" ] || exit 0

certbot certonly -n --webroot -w "$WEBROOT" --cert-name firebirdsql.org \
    -d firebirdsql.org -d www.firebirdsql.org --deploy-hook "systemctl reload nginx"
systemctl reload nginx
echo "$(date -u +%FT%TZ) certificate now has firebirdsql.org"
