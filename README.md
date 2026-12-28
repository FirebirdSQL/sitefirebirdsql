# firebirdsql.org static site

Static copy of https://firebirdsql.org, built with [Hugo](https://gohugo.io/).
The pages came from the old CMS; git is now their only source (see [Sources](#sources)). Large files (`/file`, `/img`, `/template`, `/js`)
are not in git: the server gets them from the origin by a daily rsync.

## Requirements

| Tool | Version | Used for |
|---|---|---|
| Hugo (extended) | 0.164 or newer | build and local server |
| Python | 3.10 or newer | theme download, converter, link check |
| Go | 1.24 or newer | crawler (only to crawl the CMS again) |

## Run the site locally

1. Get the code:

   ```
   git clone https://github.com/FirebirdSQL/sitefirebirdsql.git
   cd sitefirebirdsql
   ```

2. Download the theme files (CSS, JS, fonts, logo, about 5 MB) and the CMS banners into `assets/`:

   ```
   python tools/fetch_assets.py
   ```

3. Start the Hugo server:

   ```
   cd site
   hugo server --config hugo.toml,hugo.local.toml
   ```

4. Open http://localhost:1313/ (on the server, nginx redirects `/en/start/` to `/`; `hugo server` does not).

`hugo.local.toml` adds `../assets` as a second static folder. Hugo reloads the page when you change a file.

Pages show with styles, but images and documents inside pages (`/img/...`, `/file/...`)
are missing. To see them, copy the full asset folders (about 1 GB) into `assets/`
from the server (needs SSH access):

```
rsync -a root@$DROPLET_HOST:/srv/firebirdsql/assets/ assets/
```

## Build the site

```
cd site
hugo --quiet -d ../public
```

The result is in `public/`. nginx serves it, then the asset folders (see `deploy/nginx/`).

## Add news, a driver version or a release

See [docs/adding-content.md](docs/adding-content.md): news in Markdown, a new Jaybird version, a new Firebird release.

For magazine issues, see [EmberWings PDF conversion and publication](docs/emberwings.md).

## Sources

Git is the only source of the pages. The CMS converter and crawler (`converter/`, `scraper/`) are removed;
git history keeps them.

| What | Where | Notes |
|---|---|---|
| Pages from the old CMS | `site/content/pages/<file>.html` | normal content: edit it |
| New HTML pages | `site/content/extra/` | |
| News in Markdown | `site/content/news/` | |
| Portuguese pages | `site/content-pt-br/` | [docs/pt-br-translation.md](docs/pt-br-translation.md) |
| Blocks that are the same on all pages | `site/data/popular.toml`, `site/data/menus.toml` | the page files have markers, see [docs/adding-content.md](docs/adding-content.md#common-blocks-markers) |
| Layouts (header, footer, head) | `site/layouts/` | |
| Redirects (nginx 301 map) | `site/static/_redirects.map` | one row: `"/old/path" "/new/path/";` |
| Large files (`/file/`, `/img/`) | not in git | [docs/adding-content.md](docs/adding-content.md) |

## Change a page

- Edit `site/content/pages/<file>.html`. Hugo reads the file: no other step.
- A text that is in many pages: search and replace in `site/content/pages/` and `site/content-pt-br/pages/`.
  First check that it is not a common block (`site/data/`).
- A removed or moved page or file: add a row to `site/static/_redirects.map`.
- Before a commit: `bash tools/check_site.sh` (links, markers, redirect map). The PR check runs it too.

## Deploy

```
bash tools/check_site.sh
cd site && hugo --quiet -d ../public && cd ..
HOST=$DROPLET_HOST ./deploy/deploy.sh
```

`deploy.sh` uploads `public/` as a new release and switches the `current` link. It keeps 5 releases.
If nginx does not accept the new files, `deploy.sh` switches `current` back to the previous release.

### Automatic publication

`.github/workflows/deploy.yml` does the same steps after each merge to `main`: build, checks
(`tools/check_site.sh`), `deploy/deploy.sh`, then `verify_site.py` on the server (report only).
It is **off** until the repository variable `DEPLOY_ENABLED` is `true`. To turn it on:

1. Make a new SSH key pair for CI (not a personal key): `ssh-keygen -t ed25519 -f fbweb-ci -N ""`.
   Add `fbweb-ci.pub` to `/home/deploy/.ssh/authorized_keys` on the server.
2. GitHub, repository **Settings > Secrets and variables > Actions**, secrets:
   - `DEPLOY_SSH_KEY`: the content of `fbweb-ci`;
   - `DROPLET_HOST`: `newtest.firebirdsql.org` (direct DNS record, no Cloudflare proxy);
   - `DEPLOY_KNOWN_HOSTS`: the `known_hosts` line of the server, for the same host name as in `DROPLET_HOST`.
     Take it from your own `known_hosts` (you checked that key at your first connection):
     `ssh-keygen -F newtest.firebirdsql.org` prints it; use the line that starts with the host name.
     `ssh-keyscan newtest.firebirdsql.org` gives the same line, but an old `ssh-keyscan` (Windows) can fail
     and print nothing: an empty secret gives "Host key verification failed".
3. **Settings > Environments**: create `production`. Add required reviewers there, if a person must
   approve each deploy.
4. **Settings > Secrets and variables > Actions > Variables**: `DEPLOY_ENABLED` = `true`.
5. **Settings > Branches**: protect `main` (pull request and the `check` workflow are required).

To stop the automatic publication: set `DEPLOY_ENABLED` to `false`. The manual deploy still works.
Rollback: on the server, point `/srv/firebirdsql/current` to the previous folder in `/srv/firebirdsql/releases/`
and reload nginx.

## Production server

- `firebirdsql.org` is the canonical name (`baseURL`). `www.firebirdsql.org` redirects to it with 301.
- Both names go through Cloudflare (proxy on, SSL mode **Full (strict)**). `newtest.firebirdsql.org`
  has its own DNS record without the proxy, shows the same release with `noindex`. Deploy uses newtest.
- nginx files in `deploy/nginx/` and where they go on the server:

| Repo file | Server path |
|---|---|
| `firebirdsql.org.conf` | `/etc/nginx/sites-available/firebirdsql.org` (linked in `sites-enabled`) |
| `fb-site.conf` | `/etc/nginx/snippets/fb-site.conf` |
| `docs_redirects.conf` | `/etc/nginx/snippets/fb-docs-redirects.conf` |
| `cloudflare-realip.conf` | `/etc/nginx/conf.d/cloudflare-realip.conf` |

- Certificates: Let's Encrypt, webroot `/var/www/certbot`. Cloudflare does not redirect
  `/.well-known/acme-challenge/`, so HTTP-01 works through the proxy. `certbot renew` reloads nginx.
- `deploy/fb-cert-expand.sh` (cron every 10 minutes, `/etc/cron.d/fb-cert-expand`) adds
  `firebirdsql.org` to the certificate when its DNS points to the droplet. Log: `/var/log/fb-cert-expand.log`.

## Check links and orphan files

On the server, after a deploy:

```
python3 /usr/local/bin/verify_site.py --site /srv/firebirdsql/current --assets /srv/firebirdsql/assets \
  --docs-redirects /etc/nginx/snippets/fb-docs-redirects.conf --manifest /srv/firebirdsql/assets-manifest.tsv --out /tmp/verify
```

Reports (broken links, orphan files and pages) are copied to `reports/verify/`.

## Folders

| Folder | Content |
|---|---|
| `site/` | Hugo site: content, layouts, static files |
| `site/content-pt-br/` | the Portuguese (Brazil) pages, see [docs/pt-br-translation.md](docs/pt-br-translation.md) |
| `deploy/` | deploy and sync scripts, nginx config, droplet setup |
| `tools/` | link check, theme download, `tools/pt_br/` — the translation tools |
| `docs/` | how to add news, driver versions, releases |
| `reports/verify/` | last link check reports |

Server addresses are not in the repo. Set `DROPLET_HOST`, `ORIGIN_URL` and `DO_TOKEN_FILE`
in your shell. On the server, `/usr/local/etc/fb-sync.env` sets `ORIGIN_HOST` and `ORIGIN_PORT`.
