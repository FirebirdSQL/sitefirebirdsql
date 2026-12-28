#!/usr/bin/env python3
"""Common blocks of the page bodies -> markers. Standard library only.

The CMS pages carry common blocks in their body. A change of such a block changed all
page files. This tool puts a marker in place of the block; Hugo writes the block from one
source during the build (site/layouts/partials/page-blocks.html).

  <!-- fb:popular -->       the "Popular" list and the banners of the right column
                            source: site/data/popular.toml + site/i18n/<lang>.toml ("sidebar.*")
  <!-- fb:menu NAME -->     a section menu of the right column
  <!-- fb:menu NAME sel=X --> source: site/data/menus.toml; X: the current row, when it is not
                            the row with the URL of the page ("/en/x/", "#3" = row 3, "-" = none)

A block is replaced only when it is equal to the block that the partial writes (white space
is ignored). A page with a different block (hand-made list) keeps it. A second run changes
nothing.

--sync also replaces a menu that has the rows of menus.toml (the same levels) but other URLs
or texts: an old copy of the menu. The page then shows the current menu. The differences are
printed.

When an English page changes, the Portuguese page that was up to date gets the new
source_sha256 (see docs/pt-br-translation.md): the marker is not a change of the text.

  python tools/sidebar_markers.py            change the page files
  python tools/sidebar_markers.py --sync     also replace old copies of a menu
  python tools/sidebar_markers.py --check    only report; exit 1 if a page has an old block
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
SIDEBAR = '<div class="all-post-sidebar">'
MENU_OPEN = '<div class="bgMenuLeft">'
MENU_MARK = re.compile(r"<!-- fb:menu [a-z0-9-]+(?: sel=\S+)? -->")
ARROW = '<i class="fa fa-arrow-right"></i>'
MENU_HEAD = re.compile(r'<div class="most-share-post">\s*<div class="section-title">\s*<h3 class="title">(.*?)</h3>\s*</div>\s*</div>', re.S)
MENU_ITEM = re.compile(r'<div class="menu-tree\s+(?:bgLVL_\d_sel )?bgLVL_(\d)">\s*<a href="([^"]*)" class="menulvl_\d(_sel)?"\s*>(.*?)</a>\s*</div>', re.S)


def norm(s):
    """HTML without the white space that a browser ignores between tags."""
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"\s*([<>])\s*", r"\1", s).strip()


def load_toml(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def expected(lang):
    """The "Popular" block as partials/sidebar-popular.html writes it, with English URLs (norm form)."""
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
    """(start, end) of the "Popular" block equal to `want`, or None."""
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


def load_menus(lang):
    """{title in `lang`: (name, [(level, English URL, text in `lang`)])}"""
    out = {}
    for name, m in load_toml(os.path.join(SITE, "data", "menus.toml")).items():
        out[m.get(lang, m["title"])] = (name, [(it["level"], it["url"], it.get(lang, it["text"])) for it in m["item"]])
    return out


def item_text(html):
    s = norm(html)
    if s.startswith(ARROW):
        s = s[len(ARROW):]
    return re.sub(r"^(?:&nbsp;|\s)+", "", s)


def find_menu(text):
    """The menu block of the right column: (start, end, title, [(level, url, text)], current row or None).
    None when the page has no menu block, or the block has something else than a menu."""
    a = text.find(SIDEBAR)
    b = text.find(MARK, a) if a >= 0 else -1
    if b < 0:
        return None
    a += len(SIDEBAR)
    i = text.find(MENU_OPEN, a, b)
    if i < 0:
        return None
    block = text[i:b].rstrip()
    head = MENU_HEAD.search(block)
    rest = MENU_ITEM.sub("", MENU_HEAD.sub("", block, 1))
    if not head or norm(rest) != MENU_OPEN + "</div>":
        return None
    items, cur = [], None
    for k, m in enumerate(MENU_ITEM.finditer(block)):
        items.append((int(m.group(1)), m.group(2), item_text(m.group(4))))
        if m.group(3):
            cur = k if cur is None else -1  # two current rows: not a menu we can write
    return i, i + len(block), norm(head.group(1)), items, cur


def sel_spec(items, cur, self_url):
    """The sel= part of the marker: how partials/sidebar-menu.html finds the current row."""
    def first(url):
        return next((k for k, it in enumerate(items) if it[1].rstrip("/") == url.rstrip("/")), None)
    if cur == (first(self_url) if self_url else None):
        return ""
    if cur is None:
        return " sel=-"
    if first(items[cur][1]) == cur:
        return " sel=" + items[cur][1]
    return " sel=#%d" % (cur + 1)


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
    ap.add_argument("--check", action="store_true", help="only report; exit 1 if a page has an old block")
    ap.add_argument("--sync", action="store_true", help="also replace old copies of a menu (other URLs or texts)")
    return run(ap.parse_args())


def run(args=None, check=False, sync=False):
    """The work of main(). converter/convert.py calls run(sync=True) after it writes the pages."""
    args = args or argparse.Namespace(check=check, sync=sync)

    n_pop = n_menu = n_sync = marked = menu_marked = 0
    old_sha, own, own_menu, notes = {}, [], [], []
    for lang, folder in CONTENT.items():
        want, menus = expected(lang), load_menus(lang)
        for path in html_files(folder):
            raw = read(path)
            text = raw.decode("utf-8")
            rel = os.path.relpath(path, folder).replace(os.sep, "/")
            shown = os.path.relpath(path, ROOT).replace(os.sep, "/")
            new = text

            hit = find_block(new, want)
            if hit:
                n_pop += 1
                if args.check:
                    print("old block (Popular): " + shown)
                new = new[:hit[0]] + MARK + new[hit[1]:]
            elif MARK in new:
                marked += 1
            elif "most-share-post-items" in new:
                own.append("%s: %s" % (lang, rel))

            menu = find_menu(new)
            if menu:
                a, e, title, items, cur = menu
                name, model = menus.get(title, (None, None))
                same = model == items and cur != -1
                stale = (not same and model is not None and cur != -1
                         and [it[0] for it in model] == [it[0] for it in items])
                if same or (stale and args.sync):
                    m = re.search(r'^url:\s*"?([^"\n]+?)"?\s*$', new[:new.find("\n---", 3) + 1], re.M)
                    self_url = re.sub(r"^/%s/" % lang, "/en/", m.group(1)) if m else ""
                    if args.check:
                        print("old block (menu): " + shown)
                    if stale:
                        n_sync += 1
                        d = [(x, y) for x, y in zip(items, model) if x != y]
                        notes.append("%s: %s: %d row(s) differ, e.g. %s -> %s" % (lang, rel, len(d), d[0][0][1:], d[0][1][1:]))
                    else:
                        n_menu += 1
                    new = new[:a] + "<!-- fb:menu %s%s -->" % (name, sel_spec(model, cur, self_url)) + new[e:]
                else:
                    n_sync += 1 if stale else 0
                    own_menu.append("%s: %s%s" % (lang, rel, " (old copy of the menu: use --sync)" if stale else ""))
            elif MENU_MARK.search(new):
                menu_marked += 1
            elif MENU_OPEN in new:
                own_menu.append("%s: %s" % (lang, rel))

            if new != text and not args.check:
                data = new.encode("utf-8")
                if lang == "en":
                    old_sha[rel] = (hashlib.sha256(raw).hexdigest(), hashlib.sha256(data).hexdigest())
                with open(path, "wb") as f:
                    f.write(data)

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

    for o in own:
        print("own list, not changed: " + o)
    for o in own_menu:
        print("own menu, not changed: " + o)
    for o in notes:
        print("old copy of the menu, replaced: " + o)
    old = n_pop + n_menu + (n_sync if args.sync else 0)
    print("Popular: %d %s, %d with the marker, %d with an own list" % (n_pop, "old" if args.check else "changed", marked, len(own)))
    print("Menu:    %d %s, %d old copies %s, %d with the marker, %d with an own menu"
          % (n_menu, "old" if args.check else "changed", n_sync, "replaced" if args.sync else "found", menu_marked, len(own_menu)))
    if not args.check:
        print("source_sha256 updated: %d" % sha_fixed)
    return 1 if (args.check and old) else 0


if __name__ == "__main__":
    sys.exit(main())
