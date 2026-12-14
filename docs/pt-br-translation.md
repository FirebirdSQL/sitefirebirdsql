# The Portuguese (Brazil) version of the site

The site has two languages: English (the default, URLs unchanged) and Brazilian Portuguese
under `/pt-br/`. The language of the page chrome (menus, search, dates) comes from the
layouts; the page texts live in the content files.

## How it works

| | English | Portuguese |
|---|---|---|
| Content directory | `site/content/` | `site/content-pt-br/`, same file names |
| URL of a page | `/en/<slug>/` | `/pt-br/<slug>/` (the root-level pages: `/pt-br/<slug>/`) |
| Front matter | `url: "/en/x/"` | `url: "/pt-br/x/"`, `translation_of: <English file>`, `source_sha256: <hash of the English page>` |
| Language config | `[languages.en]` | `[languages.pt-br]` in `site/hugo.toml` (`contentDir`, menus, search page, date formats) |
| Strings of the layouts | `site/i18n/en.toml` | `site/i18n/pt-br.toml` |

* A page and its translation are linked by the **same relative path** in the two content
  directories (for example `pages/en-faq.html` and `pages/en-faq.html`). From that, Hugo
  builds the hreflang alternates, `og:locale:alternate` and the language selector of the header.
* Links inside the page bodies stay English (`/en/...`). At render time
  `site/layouts/partials/lang-links.html` sends each link to the Portuguese page **when the
  translation exists**; otherwise the link stays English. Fragment links (`#anchor`) and
  external links are not touched.
* The search has an index per language: `/index.json` and `/pt-br/index.json`. The Portuguese
  index also contains the English pages without a translation, so nothing is unfindable.
* The redirects (`site/static/_redirects.map`, 948 old `/pt/...` URLs) are not affected: the
  new prefix `/pt-br/` does not conflict with them. The one exception is the article
  `/pt/migrating-from-firebird-to-postgresql-what-can-go-wrong/`, which predates the
  translation project and keeps its address; its file lives in
  `site/content-pt-br/pages/migrating-from-firebird-to-postgresql-what-can-go-wrong.html`.

## Rules of the translation

1. **Brazilian Portuguese** (not the European variant: ficheiro → arquivo, utilizador →
   usuário, equipa → equipe, registo → registro).
2. **Not translated**: Firebird, product and company names (HQbird, IBSurgeon FirstAID,
   FastReport, Jaybird), file names, code, SQL, commands, e-mail addresses, the names of the
   downloadable documents (a document title may keep the English name: its content is English).
3. Dates: "Nov 27, 2026" → "27 de nov de 2026", "November 27, 2026" → "27 de novembro de
   2026", "17 Apr 2026" → "17 abr 2026" (`chrome.tsv` rows of `prepare.py` do this
   automatically; the dates of the Markdown news come from the layouts).
4. A page that is not translated yet keeps the English links; a visitor reaches it in English.
5. Glossary of the recurring words (the same words are used by `site/i18n/pt-br.toml` and
   `tools/pt_br/chrome.tsv`; keep them consistent):

   | English | Português |
   |---|---|
   | Home | Início |
   | About Firebird | Sobre o Firebird |
   | Documentation | Documentação |
   | Downloads | Downloads |
   | Community | Comunidade |
   | Support | Suporte |
   | Development | Desenvolvimento |
   | Certification | Certificação |
   | Shop | Loja |
   | Case Studies | Estudos de caso |
   | News & Events | Notícias e eventos |
   | Release Notes | Notas de versão |
   | Reference Manuals | Manuais de referência |
   | Popular | Populares |
   | Site Map | Mapa do site |
   | Learn more | Saiba mais |
   | backup | backup |
   | restore | restore |
   | database | banco de dados |
   | release | lançamento / versão |
   | plugin | plugin |

## Scope (what is translated)

`tools/pt_br/ptbr_scope.py` is the single source of truth. Summary:

| Category | Pages | How |
|---|---|---|
| core | 104 site pages | full translation |
| releases | 46 release pages | script (`chrome.tsv`); the version-specific notes stay English |
| certified | 13 lists of specialists | script; the names stay |
| technical | 24 technical articles | full translation; code and SQL stay English |
| events | 19 past events | full translation |
| dev | 19 core-development pages | full translation |
| history | 5 history essays | full translation |
| misc | 6 small pages | full translation |
| emberwings | 10 magazines | a separate stage at the end |
| — not translated — | ≈ 999 pages | the news archive, developer reports, Firebird Butler, the legal and internal documents of the Foundation, Saturnin, the German page, the documentation under `/file/documentation/` |

As of 2026-12-04 everything in scope is translated, including the 10 EmberWings
magazines: 245 of the 245 in-scope pages, `tools/pt_br/check.py` reports 0 errors
over the whole set.

## The tools (`tools/pt_br/`)

    python tools/pt_br/status.py                coverage by category
    python tools/pt_br/status.py --list core    pages of a category without a translation
    python tools/pt_br/status.py --drift        translations whose English page changed
    python tools/pt_br/status.py --excluded     what is not translated, and why

    python tools/pt_br/prepare.py [files/categories] [--pairs FILE] [--refresh] [--force]
        makes the Portuguese skeleton: front matter, fixed texts, dates; `--pairs` adds
        per-page translation pairs (a TSV of "English text <TAB> Portuguese text",
        matched on normalized text)

    python tools/pt_br/check.py [--quiet] [files]
        every translation must keep the HTML of the English page: the same tags with the
        same attributes (alt / title / aria-label values may differ), the same script and
        code contents, the same links; texts of chrome.tsv present as often as in the
        English page; no untranslated sentences left. Exit code 1 on errors.

After changing an English page:

    python tools/pt_br/prepare.py --refresh <file>        # English file name relative to site/content/, e.g. extra/x.html
    python tools/pt_br/check.py <file>

`--refresh` updates the fixed texts, the dates and the front matter of the translation, and
reports `source: the English page changed` until the running text is re-translated (the
`source_sha256` comparison; see `status.py --drift`).

## Files of the fixed texts and titles

| File | Content |
|---|---|
| `tools/pt_br/chrome.tsv` | recurring texts of the page bodies: breadcrumbs, section menus, the download tables of the release pages, dates |
| `tools/pt_br/titles.tsv` | Portuguese titles of the pages: `English file <TAB> title <TAB> short title` (the short one is the breadcrumb, the side column and the link texts) |
| `tools/pt_br/keep-en.txt` | text nodes that stay English (product names, document titles) |
| `tools/pt_br/ptbr_scope.py` | the scope: categories and the list of the not-translated pages with reasons |

## Do not run

* `converter/make_layouts.py` — it would overwrite six layout files with the one-language
  CMS markup and drop the multilingual setup.
* `converter/convert.py` — it rewrites `site/content/pages/` and the redirect map (its pt
  redirect logic already knows about `content-pt-br/`, but during the transition period a
  run would still overwrite hand edits in `pages/`).
