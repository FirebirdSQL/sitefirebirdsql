# Plan: small pull requests and automatic publication

Goal: a small change gives a small PR. GitHub Actions builds the site and publishes it after the merge.

This plan gives the details for stage C step 1 (CI) of [cms-shutdown-plan.md](cms-shutdown-plan.md).
It adds one thing that plan does not have: common blocks move out of the page files.

Revision 2 (2026-12-28): checked against the sources. Changes are in section 7.

## 1. Facts from the sources (2026-12-28)

Page files:

| Folder | Pages | With sidebar |
|---|---|---|
| `site/content/pages` | 1225 | 1214 |
| `site/content-pt-br/pages` | 231 | 221 |
| `site/content/extra` | 18 | 5 |
| `site/content-pt-br/extra` | 15 | 2 |

The sidebar is inside the body of each page. It has three parts:

| Part | Variants (EN pages) | Notes |
|---|---|---|
| "Popular" list | 2 | 1211 pages are equal. 3 hand-made pages differ: `en-donate`, `firebird-associate`, `firebird-partner` |
| Banners (tail) | 2 | 1213 pages are equal. `download-file.html` differs |
| Section menu | 90 | 1028 pages have an **empty** menu. 186 pages have a menu, in 89 variants |

- Section menu: the largest group is 47 pages (release pages: `en-firebird-1-0`, ...). The next groups have 24, 12 and 10 pages. 78 variants are used by one page each.
- The menu is a tree. Only the branch of the current page is open. This is why pages of one section have different menus.
- The release links are in two places: the "Popular" list (all pages) and the menu of the 47 release pages.
- The "Popular" list exists a second time in `site/layouts/partials/news-sidebar.html`. The release is written in the code there. The labels are already in `site/i18n/*.toml` (`sidebar.*`).
- pt-br pages: the sidebar texts are translated in the body, with `tools/pt_br/chrome.tsv` (245 rows).
- Header, footer and `<head>` are Hugo partials already. They do not cause large PRs.

Build and deploy:

- `public/` is not in git. No workflow exists. The deploy is manual: `deploy/deploy.sh`, to `newtest.firebirdsql.org` (direct DNS, no Cloudflare proxy).
- Hugo: 0.164.0 extended.
- The final CMS conversion was merged on 2026-12-25. PR #48 edited `site/content/pages` directly.
- `converter/convert.py` needs `raw/` (not in git). It also writes `site/static/_redirects.map` (1194 rows, in git) from the CMS data and `deploy/removed-assets.tsv`.
- `tools/verify_site.py` needs the asset folder (`--assets` is required, about 1 GB, on the server only). It cannot run in a PR check.
- `deploy.sh` switches the `current` link first, then runs `nginx -t`. A bad `_redirects.map` stops the script after the switch.

Large PRs so far:

| Commit | Files | Cause |
|---|---|---|
| `25d2715` release 5.0.5 | 1480 | release links in the "Popular" list and in the release menu |
| `770c7fe` trailing slash | 1252 | one rule for all links |
| `f5201ef` pt-br sync | 234 | the same changes, copied to the translation |

## 2. Principle

- One fact has one source file. Hugo puts it into all pages during the build.
- Git holds sources only. Built pages are never added to a PR.
- Each stage must give **the same `public/`** as before, for both languages. This is the proof that the change is safe.

Check for each stage (`tools/compare_public.py` is new: it compares two folders and ignores white space):

```
cd site && hugo --quiet -d ../public-before      # on main
cd site && hugo --quiet -d ../public-after       # on the branch
python tools/compare_public.py public-before public-after   # expected: 0 different files
```

## Status (2026-12-28)

| Stage | Pull request | State |
|---|---|---|
| 1. PR check | #50 | ready, check passes |
| 2. "Popular" list and banners | #51 | ready, check passes |
| 3. Section menu | #52 | ready |
| 4. Converter writes markers | #53 | ready; removal of the converter waits for a decision |
| 5. Publication | #54 | ready, off until `DEPLOY_ENABLED` is set |
| 6. Rules for authors | in #51–#54 | done, 1 item open |

Merge order: #50, #51, #52, #53, #54. Each PR is based on the previous one.

## 3. Stages

Each stage is one PR. The check workflow comes first: it then checks all the next PRs.

### Stage 1. PR check in GitHub Actions (0.5 day)

File `.github/workflows/check.yml`, event `pull_request`, no secrets:

- Install Hugo 0.164.0 extended (fixed version).
- `cd site && hugo --panicOnWarning -d ../public`: a warning is an error.
- `python tools/slash_links.py --check`
- `python tools/pt_br/check.py --quiet`: report only. 65 translations fail on `main` now
  (the English page changed after the translation). It becomes a gate when `main` is clean.
- Check the syntax of `site/static/_redirects.map` (each row: `"from" "to";`).
- `python tools/test_pdf_magazine.py`
- Not here: `verify_site.py` (needs the assets). It runs after the deploy, see stage 5.

Done in the same PR, so that the checks pass on `main`: `hugo.Data` in `seo.html` (Hugo warning),
7 links without the slash. A build from a clean worktree works without `assets/` and `raw/` (15–80 s).

### Stage 2. "Popular" list and banners (done)

- `site/data/popular.toml`: the 6 links. The texts are in `i18n` (`sidebar.*`).
- Partial `sidebar-popular.html`. `news-sidebar.html` uses it too: the second copy is gone.
- `tools/sidebar_markers.py` puts `<!-- fb:popular -->` in place of the block, in all content folders.
  It replaces a block only when it is equal to the output of the partial. A second run changes nothing.
- `partials/page-blocks.html` replaces the marker. It runs **after** `lang-links.html`: the partial
  makes the links of the translation itself (`langurl.html`), and `lang-links.html` has less text to scan.
- `tools/compare_public.py` compares two `public/` folders.
- `check.yml` runs `python tools/sidebar_markers.py --check`.

Result of the check:

- 1442 page files have the marker (1214 + 5 English, 221 + 2 Portuguese). No page kept an own list.
- `public/`: 1912 files, 6 differ. They are the Portuguese Markdown news: the list had the English text
  "EmberWings Magazine", now it has "Revista EmberWings" as on the other Portuguese pages.
- `tools/pt_br/check.py`: the same result as on `main` (65 pages with errors, not from this change).
- All 226 translations already had the warning "the English page changed" before this change
  (from the release commit). So no `source_sha256` was updated.

Result: a change in the "Popular" list or in the banners is 1 file.

### Stage 3. Section menu (done)

What the sources show (different from section 1): a menu is the **full tree of its section** on each page.
Only the mark of the current row differs. So 6 menus are enough: `downloads`, `documentation`,
`development`, `community`, `support`, `about`.

- `site/data/menus.toml`: the rows of the 6 menus, with English and Portuguese texts.
- Partial `sidebar-menu.html`. Marker `<!-- fb:menu NAME -->`; `sel=` says which row is the current one
  when it is not the row with the URL of the page.
- `tools/sidebar_markers.py` writes the marker. `--sync` also replaces old copies of a menu.
- `tools/compare_public.py`: white space next to inline tags (`a`, `i`, `span`) now counts.

Result of the check:

- 363 page files have the menu marker: 190 English, 173 Portuguese.
- English: all 190 menus were equal to the data. In `public/`, 35 pages differ: `&nbsp;` before
  "Issue Tracker" is now a normal space (no visible change).
- Portuguese: 81 menus were equal. 92 were old copies: links to Firebird 5.0.4 / 4.0.7 / 3.0.14 in the
  "Downloads" menu (63 pages), and different translations of 3 rows (29 pages). They now show the current menu.
- In all 129 different pages, only the menu block differs.
- `tools/pt_br/check.py`: **5 pages with errors, before 65.** The old menu copies were the cause.

Result: a new release is `menus.toml` + `popular.toml` + the release page. **About 3 files, not 1480.**

### Stage 4. Converter and redirects (part 1 done)

Part of stage C step 2 of the shutdown plan.

Done:

- `converter/convert.py` runs `tools/sidebar_markers.py` at the end. A converter run does not bring the
  full blocks back.

Test (2026-12-28): a converter run in a clean worktree, with the CMS copy in `raw/`.
Only 25 files differ from git after the run. **All of them are changes that were made directly in git
after the final conversion.** A converter run now removes these changes:

- 20 pages edited in `site/content/pages/` (`en-shop`, `en-shop-products`, `en-donate`, `firebird-partner`,
  `firebird-associate`, `en-map`, `en-devel-core`, `en-historical-reference`, `en-third-party-tools`, ...);
- 3 pages that were deleted in git (`en-archives`, `en-ff-reports`, `en-ff-reports-archives`);
- `site/content/_index.html` and 9 rows of `site/static/_redirects.map`.

So the converter is not safe to run any more. `site/content/pages/` and `_redirects.map` are the sources now.

Open (needs a decision, see section 6):

- Remove the converter steps from `README.md` and `docs/adding-content.md`, then remove `converter/`,
  `scraper/` and `global-replace.tsv`. PR #35 still changes `converter/manual/`: agree with its author first.
- `deploy/removed-assets.tsv` goes into `_redirects.map` only through the converter. Add `tools/redirects.py`
  for these rows, or edit the map by hand and remove the TSV.
- The move of pages into topic folders (shutdown plan) is a separate PR. Do not mix it with other
  changes of the pages: git must see the moves as renames.

### Stage 5. Publication in GitHub Actions (written, not turned on)

- `.github/workflows/deploy.yml`, event `push` to `main`: build, `tools/check_site.sh`, `deploy/deploy.sh`,
  then `verify_site.py` on the server through SSH (report only).
- It is off until the repository variable `DEPLOY_ENABLED` is `true`. The steps to turn it on are in
  `README.md`, "Automatic publication": a new SSH key for CI, 3 secrets, the environment `production`.
- `concurrency: deploy`: two deploys do not run at the same time.
- PRs from forks get no secrets: the deploy runs only after the merge.
- `deploy.sh`: if `nginx -t` fails, `current` goes back to the previous release.
  **Not tested on the server**: test it with the first manual deploy.
- `.github/actions/setup-hugo` and `tools/check_site.sh`: one copy of the Hugo install and of the checks
  for both workflows.
- Branch protection on `main` (PR and green checks): a repository setting, see `README.md`.

### Stage 6. Rules for authors (done in the stages)

- `docs/adding-content.md`: markers, `popular.toml`, `menus.toml`, the release example.
- `README.md`: automatic publication.
- Open: remove the converter text from `README.md` and `docs/adding-content.md` (with stage 4, part 2).
- Open: `tools/wrap_article.py` and `tools/hqbird_page.py` write pages without the right column: no change needed.
  Check again when a tool starts to write a sidebar.
- Rule: do not add built pages to a PR.

## 4. Expected result

| Change | Files in the PR now | After the plan |
|---|---|---|
| New release | about 1480 | about 3 (+ pt-br release page) |
| New "Popular" link or banner | about 1440 | 1 |
| New page in a section with a menu | up to 47 (× 2 languages) | 2 |
| Publication | manual `deploy.sh` | automatic after the merge |

## 5. Risks

| Risk | Action |
|---|---|
| The partial gives different HTML for some pages | `compare_public.py`; pages with a difference keep their own block |
| Menu rules are not regular (78 variants have one page) | Stage 3a tests all variants before a page changes |
| The converter runs again and writes the blocks back | Stage 4; the check in `check.yml` finds old blocks |
| A bad redirect map stops nginx reload | Syntax check in CI; rollback in `deploy.sh` |
| The CI key gives write access to production | Separate key, environment `production`, deploy only from `main` |
| The build is slower (1456 pages get two replaces) | Measure in stage 2. `partialCached` for the "Popular" list |

## 6. Open decisions

- Deploy to production: automatic, or with one approval?
- Who adds the SSH key and the host to the repository secrets?
- Is the case studies work in `converter/manual/` finished?
- `removed-assets.tsv`: keep it with a small tool, or edit `_redirects.map` by hand?

## 7. Changes in revision 2

- The check workflow moved to stage 1. It now checks the large mechanical PRs.
- Section menu: only 186 pages have it, not all. But the release links are in the menu of 47 release pages. Stage 3 is needed for small release PRs.
- Stage 3 has two PRs: the model first, the page changes second.
- Stage 0 (inventory) is done. Its results are in section 1.
- `verify_site.py` moved from the PR check to the step after the deploy: it needs the assets.
- New: `_redirects.map` needs a new source after the converter is removed.
- New: `content/extra`, the 4 pages with different blocks, `chrome.tsv`, the order of marker and `lang-links.html`.
- New: rollback in `deploy.sh`, separate CI key, deploy host `newtest.firebirdsql.org`.
- Linked to `cms-shutdown-plan.md`: CI, branch protection, converter removal, topic folders.
