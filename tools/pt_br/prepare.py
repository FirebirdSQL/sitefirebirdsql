#!/usr/bin/env python3
"""Make the Portuguese skeleton of English pages.

    python tools/pt_br/prepare.py                     every page in scope that has no translation yet
    python tools/pt_br/prepare.py core releases       ... of these categories (ptbr_scope.py)
    python tools/pt_br/prepare.py pages/en-faq.html   ... of these English files (site/content/...)
    python tools/pt_br/prepare.py --refresh [..]      again over the existing translations: only the
                                                      fixed texts, dates and link labels (idempotent)
    python tools/pt_br/prepare.py --force [..]        rebuild the skeleton (the translation is lost)

The skeleton (site/content-pt-br/<same file name>) has the Portuguese front matter: the URL
(/en/x -> /pt-br/x), the menu item, the title from titles.tsv, the hash of the English page.
The body is the English body with what a rule can translate: breadcrumbs and other fixed texts
(chrome.tsv), dates, link texts equal to the title of the page they link to. The rest of the
text is translated by hand, see docs/pt-br-translation.md. Then: python tools/pt_br/check.py
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ptbr_common as c  # noqa: E402
import ptbr_html as h  # noqa: E402
import ptbr_scope as scope  # noqa: E402

GENERIC_KEYS = ("description", "og_description")
PREFIX = "Firebird: "


def pt_front_matter(lines, fm, en_rel, titles):
    t = titles.get(en_rel, {})
    out = []
    for line in lines:
        k = c.fm_key(line)
        v = c.fm_value(line) if k else None
        new = v
        if k == "url" and isinstance(v, str):
            new = c.expected_url(en_rel, v)
        elif k == "menu_active" and isinstance(v, str):
            new = c.pt_url(v)
        elif k == "source_url" and isinstance(v, str):
            en_src = fm.get("source_url")
            if isinstance(en_src, str) and en_src.rstrip("/") == (fm.get("url") or "").rstrip("/"):
                new = c.expected_url(en_rel, fm.get("url") or "/")
            elif isinstance(en_src, str):
                new = c.pt_url(en_src)
            # an own source_url without an English one is kept
        elif k in ("title", "html_title") and t.get("title") and isinstance(v, str):
            # both get the Portuguese title; an English html_title of its own stays as it is
            en_title = fm.get("title")
            if k == "title" or v == en_title or (isinstance(en_title, str) and v == PREFIX + en_title):
                new = t["title"]
        elif k == "og_title" and isinstance(v, str):
            if v in c.GENERIC[k]:
                new = c.GENERIC[k][v]
            elif t.get("title"):
                en_title = fm.get("title")
                pt_short = t["title"][len(PREFIX):] if t["title"].startswith(PREFIX) else t["title"]
                if v == en_title:
                    new = t["title"]
                elif isinstance(en_title, str) and en_title.startswith(PREFIX) and v == en_title[len(PREFIX):]:
                    new = pt_short
        elif k == "og_site_name" and isinstance(v, str) and t.get("short"):
            new = t["short"]
        elif k in GENERIC_KEYS and isinstance(v, str):
            new = c.GENERIC.get(k, {}).get(v, v)
        if new != v:
            line = "%s: %s" % (k, c.dump_value(new))
        out.append(line)
    out = c.set_fm(out, "translation_of", en_rel)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*", help="categories or English files (default: all categories)")
    ap.add_argument("--refresh", action="store_true", help="apply the fixed texts again to existing translations")
    ap.add_argument("--force", action="store_true", help="rebuild the skeleton of existing translations")
    ap.add_argument("--pairs", metavar="FILE", help="TSV file with per-page translation pairs "
                    "(normalized English text <TAB> Portuguese), applied to the text nodes")
    ap.add_argument("--limit", type=int, default=0, help="take only the first N pending pages")
    args = ap.parse_args()

    cats = [w for w in args.what if w in scope.CATEGORIES]
    files = [w for w in args.what if w not in scope.CATEGORIES]
    known = c.en_files()
    for f in files:
        if f not in known:
            sys.exit("not an English page: %s" % f)
        if not scope.in_scope(f):
            sys.exit("not translated by decision: %s (%s)" % (f, scope.category(f)[1]))
    todo = files + (scope.select(cats) if cats else ([] if files else scope.select()))
    en_pages = c.EnPages().load()
    titles = c.load_titles()
    chrome = c.load_chrome()
    extra = {}
    if args.pairs:
        for row in c.load_tsv(os.path.abspath(args.pairs)):
            if len(row) >= 2 and row[0].strip():
                extra[h.norm(row[0])] = row[1].strip()
    missing_titles = []
    created = refreshed = skipped = 0
    for en_rel in todo:
        dst = c.pt_file(en_rel)
        src = os.path.join(c.EN_DIR, *en_rel.split("/"))
        exists = os.path.exists(dst)
        if exists and not (args.refresh or args.force):
            skipped += 1
            continue
        if not exists and args.refresh:
            continue
        if exists and args.force:
            os.remove(dst)
            exists = False
        if not exists and en_rel not in titles and scope.category(en_rel)[0] not in scope.FIXED_ONLY:
            missing_titles.append(en_rel)
        lines, body = c.split_fm(c.read(src))
        if exists:
            # refresh: the translation stays, only texts that are still English are replaced
            pt_lines, pt_body = c.split_fm(c.read(dst))
            pt_body = h.translate_fixed(pt_body, en_rel, en_pages, titles, chrome, extra)
            pt_lines = pt_front_matter(pt_lines, c.parse_fm(lines), en_rel, titles)
            new_lines = pt_lines
        else:
            pt_body = h.translate_fixed(body, en_rel, en_pages, titles, chrome, extra)
            new_lines = pt_front_matter(lines, c.parse_fm(lines), en_rel, titles)
        # the hash is of the English page as it is now
        new_lines = c.set_fm(new_lines, "source_sha256", c.sha256(src))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write("---\n" + "\n".join(new_lines) + "\n---\n" + pt_body)
        if exists:
            refreshed += 1
        else:
            created += 1
        if args.limit and created >= args.limit:
            break
    print("created %d, refreshed %d, already there %d" % (created, refreshed, skipped))
    if missing_titles:
        print("no Portuguese title in tools/pt_br/titles.tsv for %d new pages, the English title is kept:" % len(missing_titles))
        for r in missing_titles:
            print("  " + r)


if __name__ == "__main__":
    main()
