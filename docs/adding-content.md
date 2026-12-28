# Adding content by hand

Three examples: a news item, a new Jaybird version, a new Firebird release.
After each change, check it locally and deploy (see [README](../README.md)):

```
cd site
hugo server --config hugo.toml,hugo.local.toml
```

```
python converter/convert.py          # transition period only
cd site && hugo --quiet -d ../public && cd ..
HOST=$DROPLET_HOST ./deploy/deploy.sh
```

## Where to edit

The site has two modes (see [README](../README.md#two-modes-now-and-after-the-final-conversion)):
the **transition period** (now, the old CMS is still the source) and the time **after the final conversion**
(git is the only source). Most files are the same in both modes:

| Folder | What | In both modes |
|---|---|---|
| `site/content/news/*.md` | news in Markdown | edit directly |
| `site/content/extra/*.html` | new HTML pages (not from the CMS) | edit directly |
| `site/layouts/` | header, menu, footer | edit directly |

Only pages that came from the CMS (`site/content/pages/`) are different:

| Task | Transition period (now) | After the final conversion |
|---|---|---|
| Change a CMS page `<file>.html` | edit `converter/manual/<file>.html` (first copy it from `site/content/pages/` if it is not there) | edit `site/content/pages/<file>.html` |
| Change a text in all pages | add a row to `converter/global-replace.tsv` | search and replace in `site/content/pages/` |
| Make the change active | run `python converter/convert.py` | nothing: Hugo reads the file |
| `site/content/pages/` | **do not edit**: the converter writes it again on each run | normal content |

In the examples below, "edit the CMS page `<file>.html`" means the file from this table.

## Translations (Portuguese)

A page that exists in `site/content-pt-br/` with the same file name is its Portuguese
version. If you change an English page, refresh and re-check the translation:

```
python tools/pt_br/prepare.py --refresh site/content-pt-br/<same file name>
python tools/pt_br/check.py <same file name>
```

`check.py` reports `source: the English page changed` until the running text of the
translation is updated. The rules, the glossary and the full tool reference are in
[docs/pt-br-translation.md](pt-br-translation.md). Most pages are not translated (by scope);
nothing needs to be done for them.

A standalone HTML article (own `<html>`, `<style>`, no site menu) gets the site header, menu and footer this way.
The URL stays the same:

```
python tools/wrap_article.py article.html /file/articles/<name>.html site/content/extra/<name>.html
```

Add `/articles/<name>.html` to `deploy/assets-exclude.txt`, so the sync does not copy the old file.
Example: `/file/articles/firebird-qa-en.html`.

An EmberWings PDF gets an HTML copy next to it (same name, `.html`), with a left menu of articles.
Pictures go to `site/static/file/emberwings/<name>/`. uv installs PyMuPDF automatically.
The contents page, the pages shown as one picture (cover, contents, adverts) and the title
are found automatically; `--toc`, `--full` and `--title` change them.

```
uv run tools/pdf_magazine.py EmberWings-2026-03.pdf
```

Large files (zip, pdf, images for `/file/...` and `/img/...`) are not in git.
In the transition period, put them on the origin server into the same folder; the daily sync copies them to the droplet.
After the final conversion, put them directly on the droplet in `/srv/firebirdsql/assets/` (same folder).
Release downloads are usually links to GitHub, so they need no upload.

## 1. Add a news item (Markdown)

Create `site/content/news/<name>.md`. The file name becomes the URL: `/en/news/<name>/`.

```markdown
---
title: "Firebird Conference 2027: call for papers"
date: 2026-12-01
summary: "Send your talk proposals before February 1, 2027."
---
The Firebird Conference 2027 takes place in Prague, **May 20-21, 2027**.

Send your talk proposals to the [Firebird Foundation](/en/firebird-foundation/).

![Conference hall](/img/news/2027/conference-hall.jpg)
```

Front matter fields:

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | page title and news heading |
| `date` | yes | news date, `YYYY-MM-DD`; newest news go first |
| `summary` | no | text in the news lists; default: start of the text |
| `image` | no | picture for the home page list; default: Firebird logo |
| `draft: true` | no | do not publish yet |

The news shows automatically:
- as a page at `/en/news/<name>/`;
- at the top of the list at `/en/news/`;
- at the top of the news block on the home page.

The RSS feed (`/rss/en/news.xml`) comes from the origin server and does not include Markdown news.

## 2. A new Jaybird version (example: Jaybird 6.0.8)

1. **News.** Create `site/content/news/jaybird-6-0-8-released.md`:

   ```markdown
   ---
   title: "Jaybird 6.0.8 released"
   date: 2026-12-15
   summary: "Jaybird 6.0.8 has been released"
   ---
   We are happy to announce the release of Jaybird 6.0.8, providing bug fixes.
   Jaybird is the Firebird JDBC driver.

   ## Changes

   - Fixed: ... ([#123](https://github.com/FirebirdSQL/jaybird/issues/123))

   Jaybird 6 supports Firebird 3.0, 4.0 and 5.0, on Java 17 and higher.

   See also:

   - [Jaybird 6 release notes](https://github.com/FirebirdSQL/jaybird/releases/tag/v6.0.8)
   - [Jaybird downloads](/en/jdbc-driver/)
   ```

2. **Downloads page** `/en/jdbc-driver/`. Edit the CMS page `en-jdbc-driver.html`
   (see [Where to edit](#where-to-edit)). In the "Jaybird 6.0.7" block, change the version, the GitHub link and the text:

   ```html
   <td colspan="3"><span ...>Jaybird 6.0.8</span></td>
   ...
   <td><a download="" href="https://github.com/FirebirdSQL/jaybird/releases/download/v6.0.8/jaybird-6.0.8.zip">jaybird-6.0.8.zip</a></td>
   ...
   <p>Jaybird 6.0.8&nbsp;is the eighth maintenance release of Jaybird 6.</p>
   ...
   version: <code>6.0.8</code></p>
   ```

3. **Documentation (optional).** The release notes in `/docs/drivers/java/6.0.x/` are on the origin server
   (`file/documentation/drivers/java/6.0.x/`). Copy the new `release_notes.html` there, or link to GitHub as in the news above.

4. Run the converter (transition period only), check locally, deploy.

## 3. A new Firebird release (example: Firebird 5.0.5)

1. **Release page** `/en/firebird-5-0-5/`. Copy the current page and change the URL line:

   ```
   cp site/content/pages/en-firebird-5-0.html site/content/extra/firebird-5-0-5.html
   ```

   In the front matter of the new file set:

   ```yaml
   title: "Firebird: Firebird 5.0.5"
   html_title: "Firebird: Firebird 5.0.5"
   og_site_name: "Firebird 5.0.5"
   source_url: ""
   url: "/en/firebird-5-0-5/"
   ```

   In the body, replace `5.0.4` with `5.0.5` in the file names, GitHub links, sizes and dates
   (for example `.../releases/download/v5.0.5/Firebird-5.0.5.xxxxx-0-windows-x64.exe`).

2. **Main page** `/en/firebird-5-0/` (always the latest 5.0.x). Make the same changes in
   the CMS page `en-firebird-5-0.html`. The old page `/en/firebird-5-0-4/` stays as the archive.

3. **Other pages with the version.** Edit the CMS pages `en-downloads.html` (`/en/downloads/`)
   and `en-server-packages.html` (`/en/server-packages/`). Find the lines:

   ```
   grep -n "5\.0\.4" site/content/pages/en-downloads.html site/content/pages/en-server-packages.html
   ```

   Also update the **Latest Releases** banner: `site/static/68854C93/releases/releases.html`
   (see [6. Banners](#6-banners)).

4. **"Popular" box on all pages.** It links to the latest release. Change one file, `site/data/popular.toml`:

   ```
   [[item]]
   url = "/en/firebird-5-0-5/"
   title = "Firebird 5.0.5"
   ```

   Hugo writes the list into all pages during the build (see [Common blocks](#common-blocks-markers)).
   Do not change the page files for this.

   **Section menu "Downloads".** Its rows "Firebird 5.0", "Firebird 4.0", "Firebird 3.0" link to the latest
   release of each series. Change `url` of the row in `site/data/menus.toml`:

   ```
   [[downloads.item]]
   level = 3
   url = "/en/firebird-5-0-5/"
   text = "Firebird 5.0"
   ```

   The new release page gets the marker `<!-- fb:menu downloads -->` (it is there if you copied the old page).

5. **News.** Create `site/content/news/firebird-5-0-5-released.md` as in example 1, with a link to `/en/firebird-5-0-5/`.

6. Run the converter (transition period only), check locally, deploy.

## 4. Crowdfunding page (/foundation/features/)

Page: `site/content/extra/foundation-features.html`, URL `/foundation/features/`.
Payments are simulated; pledges are kept only in the browser (localStorage).
The "Propose your feature" form has no server part: it opens the visitor's email program
with a message to `foundation@firebirdsql.org` (address: `FF_MAIL` in the page script).
Sponsor logos: `site/static/file/crowdfunding/img/` (copies of `private/img/community/ff_logo_*.svg`).

1. Update the feature list from the spreadsheet:

   ```
   python tools/crowdfunding_data.py E:/FF/features.ods site/static/file/crowdfunding/cf-data.js
   ```

2. Preview: `cd site && hugo server --config hugo.toml,hugo.local.toml`,
   then open http://localhost:1313/foundation/features/.

Shared logic (cart, pledges, totals) is in `site/static/file/crowdfunding/cf-core.js`.

## 5. HQbird page (/hqbird)

The page is made from the content block in the dochqbird project
(`website/firebirdsql-hqbird/content.html` and `img/*.png`):

```
python tools/hqbird_page.py E:/Projects_2026/dochqbird/website/firebirdsql-hqbird
```

It writes `converter/manual/hqbird.html` and `site/content/pages/hqbird.html` (both modes work), and copies the
screenshots to `site/static/img/shop/hqbird/2027/`.
The user guide PDF (`/img/shop/hqbird/hqbird-2027-userguide.pdf`) is not in git: put it on the origin server.

## 6. Banners

Some pages show banners (the home page, `/en/map/`). The script `GetBanners()` in `/js/functions-min.js`
reads the list `/68854C93/68854C93.js`, then loads `/68854C93/<name>/<name>.html` for each banner.
The files are in git: `site/static/68854C93/`. A banner change is a pull request.

| File | What |
|---|---|
| `68854C93.js` | The banner list: `file` (folder name), `group`, `priority` |
| `<name>/<name>.html` | Banner HTML (a fragment, not a full page) |
| `<name>/<name>.png` | Banner image |

A page shows banners with `GetBanners('<place>', <group>)`, for example `GetBanners('PLEFT', 1511)`.
It takes the banners with this `group`. If there are several, it shows one at random; `priority` is the weight.

- **Change a banner:** edit `<name>/<name>.html` or replace the image (same file name).
- **Add a banner:** make the folder `<name>/` with `<name>.html` and the image,
  then add an entry with the same `file`, `group` and `priority` to `68854C93.js`.
  Use the `group` of the page place where the banner must show.
- **Remove a banner:** remove its entry from `68854C93.js`, then remove the folder.

Check: `cd site && hugo server --config hugo.toml,hugo.local.toml`, open http://localhost:1313/.
`performance-tour-2019/` is not a banner: the page `/en/firebird-performance-tour-2019/` uses its image.

## Common blocks: markers

Some blocks are the same on all pages. They are not in the page files. A page file has a marker
(an HTML comment) in place of the block, and Hugo writes the block during the build
(`site/layouts/partials/page-blocks.html`).

| Marker | Block | Source |
|---|---|---|
| `<!-- fb:popular -->` | the "Popular" list and the banners of the right column | `site/data/popular.toml`, texts in `site/i18n/*.toml` (`sidebar.*`) |
| `<!-- fb:menu NAME -->` | a section menu of the right column: `downloads`, `documentation`, `development`, `community`, `support`, `about` | `site/data/menus.toml` (rows, English and Portuguese texts) |

Section menu:

- The row of the current page is marked: the row whose `url` is the URL of the page.
- A page that is not in the menu, but belongs to a row: `<!-- fb:menu community sel=/en/mailing-lists/ -->`.
  Row by number: `sel=#3`. No row: `sel=-`.
- A new page in a section: add a row to the menu in `site/data/menus.toml`, and put the marker into the new
  page, before `<!-- fb:popular -->`. The other pages of the section do not change.
- The Portuguese pages use the same marker. The Portuguese text of a row is the `"pt-br"` value of the row.

- A new page with the right column: put `<!-- fb:popular -->` inside `<div class="all-post-sidebar">`.
- A page copied from an old source can have the full block. `python tools/sidebar_markers.py` puts the marker
  in its place. The PR check runs `python tools/sidebar_markers.py --check`.
- After a run of `converter/convert.py` (transition period only), run `python tools/sidebar_markers.py`:
  the converter writes the full blocks again.
- A page with its own list or menu (different from the common one) keeps it: the tool does not change it.
  `python tools/sidebar_markers.py --sync` also replaces an old copy of a menu (other URLs or texts).
- To prove that a change of a layout or of a partial does not change the site, build before and after and
  run `python tools/compare_public.py public-before public-after`.

## Links: trailing slash

Every page has one URL: `/en/x/` (with `/`). The canonical tag and `sitemap.xml` use it,
and nginx answers `/en/x` with a 301 to `/en/x/`. Write internal links to pages with the trailing slash.
Files keep their name: `/file/emberwings/EmberWings-2026-02.html`, `/file/x.pdf`.

Check and fix links in the files you edit by hand (`content/extra`, `content/news`, `layouts`, `converter/manual`):

```
python tools/slash_links.py --check
python tools/slash_links.py
```

`converter/convert.py` fixes the pages it writes. `tools/verify_site.py` reports links without the slash
(`no_slash_links.csv`) and pages whose canonical differs from `sitemap.xml` (`canonical_issues.csv`).
