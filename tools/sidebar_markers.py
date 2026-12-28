#!/usr/bin/env python3
"""Common blocks of the page bodies -> markers. Standard library only.

The CMS pages carry common blocks in their body. A change of such a block changed all
page files. This tool puts a marker in place of the block; Hugo writes the block from one
source during the build (site/layouts/partials/page-blocks.html).

  <!-- fb:popular -->   the "Popular" list and the banners of the right column
                        source: site/data/popular.toml + site/i18n/<lang>.toml ("sidebar.*")

A block is replaced only when it is equal to the block that the partial writes (white space
is ignored). A page with a different block (hand-made list) keeps it. A second run changes
nothing.

When an English page changes, the Portuguese page that was up to date gets the new
source_sha256 (see docs/pt-br-translation.md): the marker is not a change of the text.

  python tools/sidebar_markers.py            change the page files
  python tools/sidebar_markers.py --check    only report; exit 1 if a page has the old block
"""
import argparse
import hashlib
import os
import re
import sys
import tomllib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = os.path.join(ROOT, "site")
CONTENT = {"en": os.path.join(SITE, "content"), "pt-br": os.path.join(SITE, "content-pt-br")}
MARK = "<!-- fb:popular -->"
START = '<div class="most-share-post">'


def norm(s):
    """HTML without the white space that a browser ignores between tags."""
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"\s*([<>])\s*", r"\1", s).strip()


def load_toml(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def expected(lang):
    """The block as partials/sidebar-popular.html writes it, with English URLs (norm form)."""
    items = load_toml(os.path.join(SITE, "data", "popular.toml"))["item"]
    words = load_toml(os.path.join(SITE, "i18n", lang + ".toml"))["sidebar"]
    out = ['<div class="most-share-post"><div class="section-title"><h3 class="title">%s</h3></div></div>' % words["popular"],
           '<div class="most-share-post-items">']
    for i, it in enumerate(items, 1):
        text = words[it["label"].split(".", 1)[1]] if "label" in it else it["title"]
        out.append('<div class="most-share-post-item"><h3 class="title"><a href="%s">%s</a></h3>'
                   '<div class="count"><span>%d</span></div></div>' % (it["url"], text, i))
    out.append('</div><div class="banners-wrapper mt-45"><div id="banners_PRIGHT"></div></div>'
               "<script type=\"text/javascript\">$(document).ready(function(){ GetBanners ('PRIGHT',0) });</script>")
    return norm("".join(out))


def find_block(text, want):
    """(start, end) of the block equal to `want`, or None."""
    pos = len(text)
    while True:
        a = text.rfind(START, 0, pos)
        if a < 0:
            return None
        b = text.find("banners-wrapper", a)
        e = text.find("</script>", b) if b >= 0 else -1
        if e >= 0 and norm(text[a:e + 9]) == want:
            return a, e + 9
        pos = a


def html_files(folder):
    for d, _, names in os.walk(folder):
        for n in sorted(names):
            if n.endswith(".html"):
                yield os.path.join(d, n)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only report; exit 1 if a page has the old block")
    args = ap.parse_args()

    changed, old_sha = 0, {}
    marked, own = 0, []
    for lang, folder in CONTENT.items():
        want = expected(lang)
        for path in html_files(folder):
            raw = read(path)
            text = raw.decode("utf-8")
            hit = find_block(text, want)
            rel = os.path.relpath(path, folder).replace(os.sep, "/")
            if not hit:
                if MARK in text:
                    marked += 1
                elif "most-share-post-items" in text:
                    own.append("%s: %s" % (lang, rel))
                continue
            changed += 1
            if args.check:
                print("old block: %s" % os.path.relpath(path, ROOT).replace(os.sep, "/"))
                continue
            new = (text[:hit[0]] + MARK + text[hit[1]:]).encode("utf-8")
            if lang == "en":
                old_sha[rel] = (hashlib.sha256(raw).hexdigest(), hashlib.sha256(new).hexdigest())
            with open(path, "wb") as f:
                f.write(new)

    # Portuguese pages that were up to date stay up to date.
    sha_fixed = 0
    if not args.check and old_sha:
        for path in html_files(CONTENT["pt-br"]):
            text = read(path).decode("utf-8")
            head = text[:text.find("\n---", 3) + 1]
            m = re.search(r'^translation_of:\s*"([^"]+)"\s*$', head, re.M)
            s = re.search(r'^(source_sha256:\s*")([0-9a-f]{64})(")\s*$', head, re.M)
            if m and s and m.group(1) in old_sha and s.group(2) == old_sha[m.group(1)][0]:
                text = text[:s.start(2)] + old_sha[m.group(1)][1] + text[s.end(2):]
                with open(path, "wb") as f:
                    f.write(text.encode("utf-8"))
                sha_fixed += 1

    if args.check:
        print("pages with the old block: %d, with the marker: %d, with an own list: %d" % (changed, marked, len(own)))
        return 1 if changed else 0
    print("pages changed: %d, already with the marker: %d, source_sha256 updated: %d" % (changed, marked, sha_fixed))
    for o in own:
        print("own list, not changed: " + o)
    return 0


if __name__ == "__main__":
    sys.exit(main())
