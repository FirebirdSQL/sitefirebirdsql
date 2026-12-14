"""What is translated. Every English page (relative to site/content) gets a category:

  core        the pages of the site (about, downloads, community, support, Foundation, drivers, ...)
  releases    pages of the Firebird releases (en-firebird-<version>): fixed texts only
  technical   technical articles and how-to
  events      past events (conferences, tours, the webinar)
  dev         how the core is developed (devel-*, building the code, coding style, patches)
  history     history pages
  certified   lists of certified specialists: fixed texts only, the names stay
  misc        small pages
  emberwings  the EmberWings magazines: the last, separate stage
  None        not translated (see NOT_TRANSLATED)

The lists follow the decisions in docs/pt-br-translation.md ("Scope").
"""
import re

import ptbr_common as c

P = "pages/"

TECHNICAL = {P + n + ".html" for n in (
    "encryption-plugin-framework-for-firebird", "migration-framework-for-firebird",
    "more-information-about-differences-between-firebird-and-postgresql",
    "writing-custom-providers-for-firebird",
    "en-autostarting-interbase-firebird-on-linux", "en-connecting-to-firebird-1-5-on-linux",
    "en-convert-data-from-another-dbms-to-firebird", "en-firebird-1-5-character-sets-collations",
    "en-firebird-2-0-enhancements", "en-firebird-date-literals", "en-firebird-technical-specifications",
    "en-how-we-installed-interbase-6-on-red-hat-6-2-7", "en-instant-gbak-restore-on-win2k",
    "en-is-firebird-4-slower-than-firebird-3-no-it-is-not",
    "en-iso-9075-sql-standard-keywords-reserved-words", "en-multi-version-concurrency-control",
    "en-net-examples-of-use", "en-some-solutions-to-old-problems",
    "en-some-stored-procedures-to-massage-dates", "en-sql-conformance",
    "en-writing-udfs-for-interbase", "en-writing-udfs-in-delphi-for-interbase-firebird",
    "en-full-text-search-udr", "en-sphinx-full-text-search",
)}

EVENTS = {P + n + ".html" for n in (
    "en-firebird-2016-tour-big-databases",
    "en-firebird-2019-conference-workshop-all-about-transactions",
    "en-firebird-conference-2011", "en-firebird-conference-2011-topics", "en-firebird-conference-2012",
    "en-firebird-conference-2012-main-topics", "en-firebird-conference-2014", "en-firebird-conference-2016",
    "en-firebird-conference-2019", "en-firebird-conference-2019-detailed-descriptions-of-all-talks-and-workshops",
    "en-firebird-conference-tour-2013", "en-firebird-performance-tour-2019",
    "en-firebird-performance-webinar-26-nov-2024", "en-firebird-tour-2013-details", "en-firebird-tour-2015",
    "en-firebird-tour-2017-optimization", "en-firebird-tour-moscow", "en-firebird-seminar-feedback",
    "en-firebird-international-conference-2014-main-topics",
)}

DEV = {P + n + ".html" for n in (
    "en-building-the-code", "en-building-the-code-posix", "en-building-the-code-windows",
    "en-coding-style", "en-code-repository", "en-contributing-patches", "en-methodology-and-tools",
    "en-firebird-test-suite", "en-project-structure",
    "en-devel-core", "en-devel-docs", "en-devel-jdbc-driver", "en-devel-lab", "en-devel-mailing-lists",
    "en-devel-net-provider", "en-devel-odbc-driver", "en-devel-php-driver", "en-devel-python-driver",
    "en-devel-qa",
)}

HISTORY = {P + n + ".html" for n in (
    "en-historical-reference", "en-ann-harrison-s-reminiscences-on-interbase-s-beginnings",
    "en-further-recollections-from-ann-harrison", "en-how-jim-starkey-remembers-it",
    "en-firebird-foundation-retrospective",
)}

MISC = {P + n + ".html" for n in (
    "en-branding-blacklist", "en-firebird-gloat-logos", "en-denis-simonov-author", "en-archives",
    "en-map", "en-news",
)}

# English page -> why it is not translated.
NOT_TRANSLATED = {}
for _n in ("en-firebird-butler-dev", "en-firebird-butler-doc", "en-firebird-butler-dwn",
           "en-butlerjavasdk", "en-butler-sdk-for-free-pascal"):
    NOT_TRANSLATED[P + _n + ".html"] = "Firebird Butler"
for _n in ("en-articles-of-association", "en-interbase-public-license",
           "en-initial-developer-s-public-license-version-1-0", "en-public-documentation-license",
           "en-procedure-for-issuing-and-review-of-grants", "en-ff-reports", "en-ff-reports-archives",
           "en-public-reports-documents", "en-doc-funding-2017", "en-website-adapt-funding-2019"):
    NOT_TRANSLATED[P + _n + ".html"] = "legal and internal documents of the Foundation"
for _n in ("en-ff-reports", "en-ff-reports-archives"):
    NOT_TRANSLATED[P + _n + ".html"] = "redirected to the Foundation page"
for _n in ("en-developers-reports", "en-developers-reports-archive"):
    NOT_TRANSLATED[P + _n + ".html"] = "developer reports"
NOT_TRANSLATED[P + "en-saturnin.html"] = "not translated (decision)"
for _n in ("en-archives",):
    NOT_TRANSLATED[P + _n + ".html"] = "redirected to the documentation page (was empty, no inbound links)"
NOT_TRANSLATED[P + "migration-von-firebird-zu-postgresql-was-kann-schiefgehen.html"] = "German page"

NOT_TRANSLATED_RE = [
    (re.compile(r"^pages/en-report-"), "developer reports"),
    (re.compile(r"^pages/en-community-news"), "news archive"),
    (re.compile(r"^pages/en-newsletter"), "news archive"),
    (re.compile(r"^pages/en-news-"), "news archive"),
    (re.compile(r"^news/"), "news archive"),
    (re.compile(r"(^|/)extra/pt-"), "already in Portuguese"),
]
# Pages that match a pattern above but are translated.
EXCEPTIONS = {P + "en-news-portals.html",
              P + "en-news-entity-framework-core-11-provider-for-firebird-is-ready.html"}

RELEASES = re.compile(r"^pages/en-firebird-\d")
CERTIFIED = re.compile(r"^pages/en-certified")
EMBERWINGS = re.compile(r"^extra/emberwings-.*\.html$")

CATEGORIES = ("core", "releases", "technical", "events", "dev", "history", "certified", "misc", "emberwings")
# Pages with fixed texts only (no running text to translate): prepare.py makes them completely.
FIXED_ONLY = ("releases", "certified")


def category(en_rel):
    """-> (category or None, reason when None)."""
    if en_rel in EXCEPTIONS:
        return "core", ""
    if en_rel in NOT_TRANSLATED:
        return None, NOT_TRANSLATED[en_rel]
    for rx, why in NOT_TRANSLATED_RE:
        if rx.search(en_rel):
            return None, why
    if not en_rel.endswith((".html", ".md")):
        return None, "not a page"
    if en_rel.endswith("_index.md"):
        return None, "section index"
    if en_rel in EVENTS:
        return "events", ""
    if en_rel in TECHNICAL:
        return "technical", ""
    if en_rel in DEV:
        return "dev", ""
    if en_rel in HISTORY:
        return "history", ""
    if en_rel in MISC:
        return "misc", ""
    if RELEASES.match(en_rel):
        return "releases", ""
    if CERTIFIED.match(en_rel):
        return "certified", ""
    if EMBERWINGS.match(en_rel):
        return "emberwings", ""
    return "core", ""


def in_scope(en_rel):
    return category(en_rel)[0] is not None


def select(want=None):
    """English files (relative paths) of the categories in `want` (all categories by default)."""
    out = []
    for r in sorted(c.en_files()):
        cat, _ = category(r)
        if cat and (not want or cat in want):
            out.append(r)
    return out
