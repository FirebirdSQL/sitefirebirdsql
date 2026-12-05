#!/usr/bin/env python3
"""Internal links to Hugo pages: use the canonical form with a trailing slash.

Hugo builds every page as <url>/index.html, and the canonical tag, sitemap.xml and
_redirects.map use "/x/". nginx answers "/x" with a 301 to "/x/" (deploy/nginx/fb-site.conf),
so a link without the slash costs one redirect. This tool adds the slash to links
(href=, action=, Markdown "](...)") that point to a Hugo page. Absolute links to our own
host (https://firebirdsql.org/x) become site-relative ("/x/").

converter/convert.py calls fix() for the pages it writes. Run this tool by hand for the
files it does not write (content/extra, content/news, layouts, converter/manual):

  python tools/slash_links.py                     # default folders, change files in place
  python tools/slash_links.py --check             # only report, exit 1 if a link needs a fix
  python tools/slash_links.py site/content/extra/x.html
"""
import argparse
import os
import re
import sys

FM_URL = re.compile(r'^url:\s*"?([^"\n]*?)"?\s*$', re.M)
# Group 1: attribute or "](", group 2: own host (dropped: the link becomes site-relative), group 3: path.
LINK = re.compile(r'''(\b(?:href|action)\s*=\s*["']|\]\()((?:https?:)?//(?:www\.)?firebirdsql\.org)?(/[^"'#?\s)]*)''', re.I)
NEWS_PREFIX = "/en/news/"  # site/hugo.toml: [permalinks] news = "/en/news/:contentbasename/"
DEFAULT_PATHS = ("site/content/extra", "site/content/news", "site/content/_index.html",
                 "site/content/pages", "site/static/_redirects.map", "site/layouts", "converter/manual")
TEXT_EXT = (".html", ".md")
MAP_LINE = re.compile(r'^("(?:[^"\\]|\\.)*"\s+")(/[^"?#]*)', re.M)  # _redirects.map: "old" "target";


def _files(path):
    if os.path.isfile(path):
        yield path
        return
    for d, _, fs in os.walk(path):
        for n in sorted(fs):
            if n.endswith(TEXT_EXT):
                yield os.path.join(d, n)


def page_dirs(content):
    """Paths (without the trailing slash) of all Hugo pages built as <path>/index.html."""
    dirs = set()
    for f in _files(content):
        if os.path.basename(f).startswith("_index"):
            continue
        with open(f, encoding="utf-8", errors="replace") as fh:
            head = fh.read(4096)
        m = FM_URL.search(head.split("\n---", 1)[0]) if head.startswith("---") else None
        if m:
            u = m.group(1).strip()
        elif os.path.relpath(f, content).replace(os.sep, "/").startswith("news/"):
            u = NEWS_PREFIX + os.path.splitext(os.path.basename(f))[0] + "/"
        else:
            continue
        last = u.rstrip("/").rsplit("/", 1)[-1]
        if u.endswith("/") or "." not in last:  # "/file/x.html" is a file, not a page dir
            if u.rstrip("/"):
                dirs.add(u.rstrip("/"))
    dirs.add(NEWS_PREFIX.rstrip("/"))  # news list page (layouts/news, content/pages)
    return dirs


def fix(text, dirs):
    """Return (new_text, number_of_changed_links)."""
    n = 0

    def repl(m):
        nonlocal n
        path = m.group(3)
        if path in dirs:
            n += 1
            return m.group(1) + path + "/"
        return m.group(0)

    return LINK.sub(repl, text), n


def fix_redirects(text, dirs):
    """_redirects.map: redirect targets to Hugo pages get the trailing slash (no second 301)."""
    n = 0

    def repl(m):
        nonlocal n
        if m.group(2) in dirs:
            n += 1
            return m.group(1) + m.group(2) + "/"
        return m.group(0)

    return MAP_LINE.sub(repl, text), n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", default=DEFAULT_PATHS)
    ap.add_argument("--content", default="site/content", help="Hugo content dir (to find page URLs)")
    ap.add_argument("--check", action="store_true", help="do not change files; exit 1 if a link needs a fix")
    a = ap.parse_args()
    dirs = page_dirs(a.content)
    total = files = 0
    for p in a.paths:
        if not os.path.exists(p):
            continue
        for f in _files(p):
            with open(f, encoding="utf-8", newline="") as fh:
                text = fh.read()
            new, n = (fix_redirects if f.endswith("_redirects.map") else fix)(text, dirs)
            if n:
                total += n
                files += 1
                if a.check:
                    print("%s: %d link(s) without trailing slash" % (f, n))
                else:
                    with open(f, "w", encoding="utf-8", newline="") as fh:
                        fh.write(new)
    print("pages: %d, links %s: %d in %d files" % (len(dirs), "to fix" if a.check else "fixed", total, files))
    return 1 if a.check and total else 0


if __name__ == "__main__":
    sys.exit(main())
