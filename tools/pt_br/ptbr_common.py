"""Shared helpers of the Portuguese (pt-br) tools: paths, front matter, URL mapping, tables.

    python tools/pt_br/prepare.py ...   skeleton of a translation from the English page
    python tools/pt_br/check.py ...     a translation against its English page
    python tools/pt_br/status.py ...    what is translated

Rules of the translation are in docs/pt-br-translation.md.
"""
import csv
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = os.path.join(ROOT, "site")
EN_DIR = os.path.join(SITE, "content")            # English pages (the default language)
PT_DIR = os.path.join(SITE, "content-pt-br")       # Portuguese pages, same file names as in EN_DIR
HERE = os.path.dirname(os.path.abspath(__file__))
LANG = "pt-br"

# The generic values of the CMS pages. The Portuguese strings are the same as in site/i18n/pt-br.toml.
GENERIC = {
    "description": {
        "Firebird SQL: The true open-source relational database":
            "Firebird SQL: O verdadeiro banco de dados relacional de código aberto",
    },
    "og_description": {
        "Firebird SQL: The true open-source relational database":
            "Firebird SQL: O verdadeiro banco de dados relacional de código aberto",
    },
    "og_title": {
        "Firebird: The true open source database for Windows, Linux, Mac OS X and more":
            "Firebird: O verdadeiro banco de dados de código aberto para Windows, Linux, Mac OS X e mais",
    },
}

FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*\r?\n?", re.S)


def rel(path, start):
    """Path relative to start, with forward slashes."""
    return os.path.relpath(path, start).replace("\\", "/")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def split_fm(text):
    """'---\\nfront matter\\n---\\nbody' -> (front matter lines, body). Without front matter: ([], text)."""
    m = FM_RE.match(text)
    if not m:
        return [], text
    return m.group(1).split("\n"), text[m.end():]


def fm_key(line):
    m = re.match(r"([A-Za-z_][A-Za-z0-9_]*):(?:\s|$)", line)
    return m.group(1) if m else None


def fm_value(line):
    """Value of a 'key: value' front matter line: a string (JSON or bare word), a bool, or None."""
    v = line.split(":", 1)[1].strip()
    if not v:
        return None
    if v[0] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v
    if v in ("true", "false"):
        return v == "true"
    return v


def parse_fm(lines):
    """Ordered dict of the simple 'key: value' lines (nested lines of a key are not included)."""
    out = {}
    for line in lines:
        k = fm_key(line)
        if k and k not in out:
            out[k] = fm_value(line)
    return out


def dump_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return ""
    if not isinstance(v, str):
        return str(v)
    return json.dumps(v, ensure_ascii=False)


def set_fm(lines, key, value):
    """Front matter lines with key set to value (the line keeps its place; a new key goes last)."""
    out, done = [], False
    for line in lines:
        if fm_key(line) == key:
            if not done:
                out.append("%s: %s" % (key, dump_value(value)))
                done = True
            continue
        out.append(line)
    if not done:
        out.append("%s: %s" % (key, dump_value(value)))
    return out


def en_files():
    """English content files: {relative path: absolute path}, _index.md files excluded."""
    out = {}
    for d, _, names in os.walk(EN_DIR):
        for n in names:
            if n == "_index.md":
                continue
            p = os.path.join(d, n)
            out[rel(p, EN_DIR)] = p
    return out


def pt_file(en_rel):
    return os.path.join(PT_DIR, *en_rel.split("/"))


def split_url(u):
    """'/en/x/?a=1#b' -> ('/en/x/', '?a=1#b')."""
    m = re.match(r"^([^?#]*)([?#].*)?$", u)
    return m.group(1), m.group(2) or ""


def pt_url(u):
    """The English URL of a page -> the URL of its Portuguese version."""
    if not u:
        return u
    path, rest = split_url(u)
    p = path.rstrip("/")
    if p == "/%s" % LANG or p.startswith("/%s/" % LANG):
        return u    # already Portuguese (the function is idempotent)
    if p in ("", "/en", "/en/start"):
        target = "/%s" % LANG
    elif p.startswith("/en/"):
        target = "/%s/%s" % (LANG, p[len("/en/"):])
    elif p.startswith("/"):
        target = "/%s%s" % (LANG, p)
    else:
        target = p
    if path.endswith("/"):
        target += "/"
    return target + rest


# The Portuguese article that existed before the translation project keeps its /pt/ address.
KEEP_URL = {"pages/migrating-from-firebird-to-postgresql-what-can-go-wrong.html":
            "/pt/migrating-from-firebird-to-postgresql-what-can-go-wrong/"}


def expected_url(en_rel, en_url):
    """The URL the Portuguese page of the English page must have."""
    return KEEP_URL.get(en_rel) or pt_url(en_url)


def load_tsv(name):
    """tools/pt_br/<name>.tsv (or an explicit path to a .tsv file): rows of a tab-separated
    file; '#' starts a comment line."""
    rows = []
    path = name if name.endswith(".tsv") else os.path.join(HERE, name + ".tsv")
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n").rstrip("\r")
            if not line.strip() or line.startswith("#"):
                continue
            rows.append(line.split("\t"))
    return rows


def load_titles():
    """titles.tsv: {English file: {"title": ..., "short": ...}}."""
    out = {}
    for row in load_tsv("titles"):
        if len(row) >= 3 and row[0].strip():
            out[row[0].strip()] = {"title": row[1].strip(), "short": row[2].strip()}
    return out


def load_chrome():
    """chrome.tsv: [(English text, Portuguese text)] for whole text nodes and alt/title attributes."""
    return [(a.strip(), b.strip()) for a, b, *_ in [r + [""] * (2 - len(r)) for r in load_tsv("chrome")] if a]


def load_keep_en():
    """keep-en.txt: text nodes that stay in English in the Portuguese pages."""
    path = os.path.join(HERE, "keep-en.txt")
    if not os.path.exists(path):
        return set()
    return {line.strip() for line in read(path).splitlines() if line.strip() and not line.startswith("#")}


class EnPages:
    """The English pages by URL: labels used as link texts and in breadcrumbs."""

    def __init__(self):
        self.by_url = {}      # URL without the trailing slash -> {"file": rel, "labels": set()}
        self.by_file = {}     # English file (relative path) -> the same dict

    def load(self):
        for r, p in sorted(en_files().items()):
            if not (r.endswith(".html") or r.endswith(".md")):
                continue
            lines, _ = split_fm(read(p))
            fm = parse_fm(lines)
            if not fm.get("url"):
                continue
            labels = set()
            for k in ("html_title", "title", "og_site_name"):
                v = fm.get(k)
                if isinstance(v, str) and v.strip():
                    labels.add(v.strip())
                    labels.add(re.sub(r"(?i)^firebird:\s*", "", v.strip()).strip())
            info = {"file": r, "labels": labels}
            self.by_url[fm["url"].rstrip("/")] = info
            self.by_file[r] = info
        return self

    def labels_of_file(self, en_rel):
        return self.by_file.get(en_rel, {}).get("labels", set())
