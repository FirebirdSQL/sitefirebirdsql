# Plan: improve Google indexing of firebirdsql.org

Source: Search Console "Page indexing" export, property `https://www.firebirdsql.org`, 2026-12-05.
The export has only totals, no URL lists. Facts below were checked against the repo
and a local build (`site/public`) on 2026-12-05.

## 1. What the report shows

Trend (2026-09-14 → 2026-11-30): indexed 2455 → 2973, not indexed 1964 → 2267.

| Reason | Pages | Cause |
|---|---|---|
| Duplicate without user-selected canonical | 1276 | One page answers at 2 URLs, signals disagree (2.1–2.3) |
| Crawled – currently not indexed | 538 | Unknown without URL list; probably old short news |
| Page with redirect | 409 | Mostly expected: www → non-www, old CMS URLs |
| Not found (404) | 32 | Old URLs without a redirect |
| Server error (5xx) / 403 / other 4xx / soft 404 | 3 / 2 / 1 / 1 | Need URL list |
| Alternate page with proper canonical | 5 | OK, no action |

This export is for the **www** property. The canonical host is `https://firebirdsql.org`
(`baseURL` in `site/hugo.toml`; www → 301 in `deploy/nginx/firebirdsql.org.conf:37,65`).
For www, "Page with redirect" will grow. This is correct.

## 2. Causes found in the sources

### 2.1 Every page answers at two URLs with status 200
`deploy/nginx/fb-site.conf:22-24`: `try_files $uri $uri/index.html $uri.html`
("Same URL works with and without trailing slash, no redirect").

### 2.2 Four signals, two URL forms
For a page with `url: "/en/emberwings-magazine"`:

| Signal | Source | Form |
|---|---|---|
| canonical | `head.html:87`, from `source_url` | `/en/emberwings-magazine` (no slash) |
| sitemap.xml | Hugo `.Permalink` | `/en/emberwings-magazine/` (slash) |
| 301 from old CMS URLs | `_redirects.map` (1185 entries) | `/en/.../` (slash) |
| internal links | `site/content/**` | 10199 no slash, 8757 slash |

Front matter: 940 pages have `url` without slash, 291 with slash, 11 end in `.html`.
`source_url` = `url` in 1222 files, so canonical copies the `url` form.
Google sees conflicting signals and picks its own canonical.

### 2.3 Pages without canonical
`source_url: ""` or no `source_url` → no canonical tag. Examples:
EmberWings web issues `site/content/extra/emberwings-*.html` (`/file/emberwings/*.html`),
news in `site/content/news/*.md`. In the build: 1228 of 1248 pages have canonical.

### 2.4 No 404 page in the build
`fb-site.conf:41` has `error_page 404 /404.html`, but Hugo builds no `404.html`
(no `site/layouts/404.html`). Check what the server returns now: it may be the nginx default page,
or a file from `/srv/firebirdsql/assets`. Possible cause of "Soft 404".

## 3. Plan

Status 2026-12-05: Steps 1–4 are done and deployed. Step 5 is partly done. Step 6 waits for Google.

| Step | Status | PR |
|---|---|---|
| 1. One URL per page | deployed | #19, nginx fix #24 |
| 2. 404 page | deployed | #23 |
| 3. Domain property | done (DNS TXT + Search Console, sitemap submitted) | — |
| 4. 404 / 5xx errors | deployed: 301 for 73 old URLs | #24 |
| 5. Crawled – not indexed | partly deployed; 463 short news open | #25 |
| 6. Validation | Validate fix pressed; check about 2026-01-16 | — |

Incident 2026-12-05 13:16–13:30 UTC: the first nginx slash rule (#19) made all files from assets return 404.
Cause: `set` inside `if` in `location /` skips `try_files`. Fixed in #24 (rule at server level).

### Step 1 — one URL per page — deployed (#19, #24)
Use the form **with slash** (`/en/x/`): sitemap, the 1185 redirects and Hugo output already use it.
1. `head.html`: canonical = `.Permalink` for every page. Stop using `source_url` for canonical.
   This also fixes 2.3 (EmberWings issues, news).
2. Front matter: no change needed; Hugo already builds `/en/x/index.html` for `url: "/en/x"`.
3. nginx `fb-site.conf`: 301 `/en/x` → `/en/x/` only when `$uri/index.html` exists
   (for example `location / { if (-f $document_root$uri/index.html) { return 301 $uri/$is_args$args; } ... }`,
   or a `try_files` to a named location that returns 301).
   Do not touch URLs with an extension (`.html`, `.pdf`, `/file/emberwings/*.html`) and files from `@assets`.
4. Internal links: in the same PR, or before it, change the 10199 links without slash
   to the slash form (script over `site/content/**`). Else each link costs a redirect.
5. Absolute links to our own site (61 links to `http(s)://(www.)firebirdsql.org`): make them relative.
6. Extend `tools/verify_site.py`: for each built page, canonical = its URL in sitemap.xml;
   every `_redirects.map` target exists in the build.
7. Check on `newtest.firebirdsql.org`:
   `curl -sI https://newtest.firebirdsql.org/en/emberwings-magazine` → 301 to `/en/emberwings-magazine/`;
   `curl -sI https://newtest.firebirdsql.org/en/emberwings-magazine/` → 200.

### Step 2 — 404 page — deployed (#23)
Live check 2026-12-05: the server already returned status 404, but with a bare page
("Please try again later", no menu). Now: site layout, search box, popular pages, `noindex`, no canonical.
1. Add `site/layouts/404.html` (site layout, link to search and home, `<meta name="robots" content="noindex">`).
2. Check `curl -sI https://newtest.firebirdsql.org/no-such-page` → status 404, our page.

### Step 3 — Search Console setup — done 2026-12-05
Domain property `firebirdsql.org` verified with a DNS TXT record (`google-site-verification=...`) in Cloudflare.
Keep this TXT record: without it Google removes the verification. sitemap.xml is submitted.

1. Add a **Domain property** `firebirdsql.org` (DNS TXT record in Cloudflare).
   It covers www, non-www, http and https in one report.
2. Submit `https://firebirdsql.org/sitemap.xml` there.
3. Use this property for future exports. Keep www only to watch the redirects.

### Step 4 — errors — deployed (#24)
Search Console gave no URL lists, so the source was the nginx access log (Googlebot IPs `66.249.*`, 2026-11-23..12-05):
0 × 5xx; 37 × 403 (`.git`, dotfiles, `.well-known`: correct); 180 unique error URLs, 135 still 404.
New 301 rules at the top of `deploy/nginx/docs_redirects.conf` fix 73 of them (all targets return 200).
About 60 stay 404: spam and scanner URLs, removed old files, old javadoc package paths.

1. Export URL lists: 404, 5xx, 403, other 4xx, soft 404 (open the reason → Export).
2. 404: add the old URL to the redirect map, or leave 404 if the page is gone on purpose.
3. 5xx / 403: find these URLs in the nginx error log.

### Step 5 — "Crawled – currently not indexed" (538) — partly deployed (#25)
No URL list in the export, so the build was measured (sitemap pages, words of main text, same title, same text).

| Group | Pages | Action |
|---|---|---|
| News list pages `/en/*/fx/N/` (title "News & Events") | 75 | `noindex, follow`, not in sitemap |
| Developer's reports `/en/report-*-YYYYMM/`: one title per developer | 126 | month in the title: "... (January 2017)" |
| Same text at 2–3 URLs | 12 | canonical to the main URL (`site/data/duplicates.yaml`), not in sitemap |
| Short old news `/en/news/*` (60–149 words) | 463 | **open**: keep, merge, or noindex — decide with the URL list |

Logic: `site/layouts/partials/seo.html` (used by `head.html` and `_default/sitemap.xml`).
Next: in 4–6 weeks export the URL list of "Crawled – currently not indexed" and compare with the short news.

### Step 6 — validation
1. After deploy of Step 1: press **Validate fix** for "Duplicate without user-selected canonical".
   After Step 2 and 4: for "Not found (404)" and "Soft 404".
2. Check in 4–6 weeks (about 2026-01-16), in the **Domain property**. Target: "Duplicate without user-selected canonical" < 100,
   indexed pages ≈ number of URLs in sitemap.xml (1158 after #25).
3. Then export "Crawled – currently not indexed" and decide on the 463 short news pages (Step 5).

## 4. Not in scope
- `hreflang`: the site has 1210 English pages and 1 Portuguese page. Not needed now.
- Change of Address tool: Google does not support www → non-www moves there; the 301 is enough.
