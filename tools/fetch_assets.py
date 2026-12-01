#!/usr/bin/env python3
"""Download the theme files (CSS, JS, fonts, logo) that the Hugo layouts use, and the CMS banners.

The asset folders (/file, /img, /template, /js, ...) are not in git. This script gets
only what the page template needs, so a local `hugo server` shows the site with styles.
Banners: GetBanners() in /js/functions-min.js loads the list /68854C93/68854C93.js at runtime,
then /68854C93/<name>/<name>.html. The layouts do not name these files, so they are listed here.
Usage: python tools/fetch_assets.py [--base https://firebirdsql.org] [--out assets]
"""
import argparse
import os
import re
import sys
import urllib.parse
import urllib.request

LAYOUTS = "site/layouts"
# Any quoted path, not only href/src: a layout can name a file in a template default, e.g. /img/main-logo-news.png.
REF_RE = re.compile(r'"(/(?:template|js|img)/[^"?#{}\s]+)')
CSS_URL_RE = re.compile(r"""url\(\s*["']?([^"')?#]+)""")
BANNERS = "/68854C93/68854C93.js"
BANNER_NAME_RE = re.compile(r"file\s*:\s*'([^']+)'")
LOCAL_REF_RE = re.compile(r'(?:href|src)="(/[^/"?#][^"?#]*\.(?:png|jpe?g|gif|svg|webp|css|js))"', re.I)


def fetch(base, path, out, refresh=False):
    local = os.path.join("site", "static", *path.strip("/").split("/"))
    if os.path.exists(local):  # the repo has its own copy (it wins over assets)
        return local
    dst = os.path.join(out, *path.strip("/").split("/"))
    if os.path.exists(dst) and not refresh:
        return dst
    req = urllib.request.Request(base + urllib.parse.quote(path), headers={"User-Agent": "Mozilla/5.0 fb-site-dev"})
    try:
        data = urllib.request.urlopen(req, timeout=60).read()
    except Exception as e:  # missing file on the server: report and go on
        print("skip %s (%s)" % (path, e))
        return None
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(data)
    print("got  %s" % path)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://firebirdsql.org")
    ap.add_argument("--out", default="assets")
    a = ap.parse_args()
    base = a.base.rstrip("/")

    refs = set()
    for d, _, fs in os.walk(LAYOUTS):
        for n in fs:
            refs.update(REF_RE.findall(open(os.path.join(d, n), encoding="utf-8").read()))
    for path in sorted(refs):
        dst = fetch(base, path, a.out)
        if dst and path.endswith(".css"):
            # Fonts and images used by the stylesheet.
            for u in CSS_URL_RE.findall(open(dst, encoding="utf-8", errors="replace").read()):
                if not u.startswith(("data:", "http:", "https:", "//")):
                    fetch(base, urllib.parse.urljoin(path, u.strip()), a.out)
    fetch_banners(base, a.out)
    return 0


def fetch_banners(base, out):
    """The banner list and each banner it names: <name>.html and the images it uses.
    The list and the banner HTML change on the server, so they are downloaded every time."""
    lst = fetch(base, BANNERS, out, refresh=True)
    if not lst:
        return
    for name in BANNER_NAME_RE.findall(open(lst, encoding="utf-8", errors="replace").read()):
        html = fetch(base, "/68854C93/%s/%s.html" % (name, name), out, refresh=True)
        if html:
            for ref in LOCAL_REF_RE.findall(open(html, encoding="utf-8", errors="replace").read()):
                fetch(base, ref, out)


if __name__ == "__main__":
    sys.exit(main())
