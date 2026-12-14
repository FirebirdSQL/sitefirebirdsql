#!/usr/bin/env python3
"""Check the Portuguese pages against their English pages.

    python tools/pt_br/check.py                 all translations
    python tools/pt_br/check.py pages/en-faq.html en-about-firebird.html   ... these (site/content-pt-br/)
    python tools/pt_br/check.py --quiet         only the problems

Every translation must keep the HTML of the English page: the same tags with the same
attributes (only alt and title values may differ), the same script, style and code contents,
the same links. Errors:

  structure     a tag, an attribute, a link, a script or code differs from the English page
  url           the front matter URL is not the Portuguese URL of the page
  fixed text    a text of chrome.tsv (breadcrumbs, "Popular", ...) is still English or differs
  link label    a link text equal to the English title of its page is not the Portuguese title
  untranslated  text nodes that are still English (not in keep-en.txt)
Warnings (the translation is usable, but look at it):
  source        the English page changed after the translation (source_sha256)
  title         title / description still in English
  english       a translated text that still looks like an English sentence
  pt-pt         a European Portuguese word
Exit code 1 when there is an error.
"""
import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ptbr_common as c  # noqa: E402
import ptbr_html as h  # noqa: E402
import ptbr_scope as scope  # noqa: E402

TITLE_KEYS = ("title", "html_title", "og_title", "og_site_name")
# hand-made pages predating the pipeline: the tag skeleton may differ by design
SKELETON_LENIENT = {"pages/migrating-from-firebird-to-postgresql-what-can-go-wrong.html"}


def short(s, n=90):
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + "…"


def english_text(s):
    w = h.words_of(s)
    return bool(set(w) & h.ENGLISH_WORDS) or (len(w) >= 2 and set(w) & h.NAV_WORDS)


def check(en_rel, titles, chrome, keep_en, en_pages):
    """-> list of (level, message); level is "E" (error) or "W" (warning)."""
    issues = []
    src = os.path.join(c.EN_DIR, *en_rel.split("/"))
    dst = c.pt_file(en_rel)
    if not os.path.exists(src):
        return [("E", "no English page %s" % en_rel)]
    if not os.path.exists(dst):
        return [("E", "no Portuguese page")]
    en_lines, en_body = c.split_fm(c.read(src))
    pt_lines, pt_body = c.split_fm(c.read(dst))
    en, pt = c.parse_fm(en_lines), c.parse_fm(pt_lines)
    if not pt_lines:
        return [("E", "no front matter")]
    if en_rel.endswith(".html") and en.get("url"):
        expected = c.expected_url(en_rel, en["url"])
        if pt.get("url") != expected:
            issues.append(("E", "url: %r, expected %r" % (pt.get("url"), expected)))
        if isinstance(pt.get("source_url"), str) and pt["source_url"].rstrip("/") != expected.rstrip("/"):
            issues.append(("W", "source_url %r is not the page URL %r" % (pt["source_url"], expected)))
    if pt.get("translation_of") != en_rel:
        issues.append(("W", "translation_of: %r" % pt.get("translation_of")))
    if pt.get("source_sha256") != c.sha256(src):
        issues.append(("W", "source: the English page changed after the translation"))

    # front matter texts
    pt_title = titles.get(en_rel, {})
    for k in TITLE_KEYS + ("description", "og_description"):
        v, ev = pt.get(k), en.get(k)
        if not isinstance(v, str) or not isinstance(ev, str):
            continue
        if v == ev and v not in c.GENERIC.get(k, {}) and english_text(v):
            # an approved translation may be identical (product names, "Download")
            approved = pt_title.get("title") == v or pt_title.get("short") == v
            if not approved:
                level = "E" if k in ("title", "html_title", "og_site_name") else "W"
                issues.append((level, "%s: still English: %s" % (k, short(v))))

    if not en_body.strip():
        return issues
    events_en, events_pt = h.tokenize(en_body), h.tokenize(pt_body)
    sk_en, sk_pt = h.skeleton(events_en), h.skeleton(events_pt)
    if sk_en != sk_pt:
        # a hand-made page predating the pipeline (the pt migration article): its inline
        # language switcher and anchors differ by design; other checks still run
        level = "W" if en_rel in SKELETON_LENIENT else "E"
        for i, (a, b) in enumerate(zip(sk_en, sk_pt)):
            if a != b:
                issues.append((level, "structure: event %d differs\n         English    %s\n         Portuguese %s"
                               % (i, short(str(a), 200), short(str(b), 200))))
                break
        else:
            issues.append((level, "structure: %d events in English, %d in Portuguese" % (len(sk_en), len(sk_pt))))
        if level == "E":
            return issues
    texts_en = [e for e in events_en if e[0] == "text"]
    texts_pt = [e for e in events_pt if e[0] == "text"]
    if len(texts_en) != len(texts_pt):
        level = "W" if en_rel in SKELETON_LENIENT else "E"
        issues.append((level, "structure: %d text nodes in English, %d in Portuguese" % (len(texts_en), len(texts_pt))))
        return issues
    norm_en = [h.norm(e[1]) for e in texts_en]
    norm_pt = [h.norm(e[1]) for e in texts_pt]

    # fixed texts of chrome.tsv; several English texts may share one Portuguese translation
    cnt_en, cnt_pt = collections.Counter(norm_en), collections.Counter(norm_pt)
    expect, leftover, seen = {}, {}, set()
    for a, b in chrome:
        na, nb = h.norm(a), h.norm(b)
        n = cnt_en.get(na, 0)
        if not n or (na, nb) in seen:
            continue
        seen.add((na, nb))
        expect[nb] = expect.get(nb, 0) + n
        if na != nb:
            leftover[na] = n
    for nb, n in sorted(expect.items()):
        got = cnt_pt.get(nb, 0)
        if got != n:
            issues.append(("E", "fixed text: expected %d x %r, in the Portuguese page %d x" % (n, nb, got)))
    for na, n in sorted(leftover.items()):
        if cnt_pt.get(na, 0):
            issues.append(("E", "fixed text: %r is still in the Portuguese page %d x" % (na, cnt_pt.get(na, 0))))

    # link texts equal to the title of the page they link to
    target, ti = None, -1
    for e in events_en:
        if e[0] == "start" and e[1] == "a":
            target = None
            for k, v in e[2]:
                if k == "href" and v:
                    target = en_pages.by_url.get(v.rstrip("/"))
        elif e[0] == "end" and e[1] == "a":
            target = None
        elif e[0] == "text":
            ti += 1
            t = titles.get(target["file"]) if target else None
            if t and norm_en[ti] in {h.norm(x) for x in target["labels"]} and norm_pt[ti] != h.norm(t["short"]):
                issues.append(("E", "link label: %r -> %s should be %r" % (short(norm_en[ti]), target["file"], t["short"])))

    left = h.untranslated_candidates(events_en, events_pt, keep_en)
    if left:
        # releases and certified are made by the script; their long texts are release notes
        # (documentation) and names: not translated by decision, a warning is enough.
        level = "W" if scope.category(en_rel)[0] in scope.FIXED_ONLY else "E"
        issues.append((level, "untranslated: %d text nodes, e.g. %s" % (
            len(left), "; ".join(short(s, 60) for _, s in left[:6]))))
    for s in norm_pt:
        if s and s not in norm_en and h.leftover_english(s):
            issues.append(("W", "english: %s" % short(s, 100)))
            break
    whole = " ".join(norm_pt).lower()
    en_set = set(norm_en)
    for s in norm_pt:
        if s and s not in en_set:
            for w in h.PT_PT:
                if re.search(r"\b%s\b" % re.escape(w), s.lower()):
                    issues.append(("W", "pt-pt: %r is not Brazilian Portuguese" % w))
    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*", help="Portuguese files (relative to site/content-pt-br/); default: all")
    ap.add_argument("--quiet", action="store_true", help="print only the pages with problems")
    args = ap.parse_args()
    titles, chrome, keep_en = c.load_titles(), c.load_chrome(), c.load_keep_en()
    en_pages = c.EnPages().load()
    if args.what:
        todo = args.what
    else:
        todo = []
        for d, _, names in os.walk(c.PT_DIR):
            for n in sorted(names):
                if n != "_index.md" and not n.endswith(".md"):
                    todo.append(c.rel(os.path.join(d, n), c.PT_DIR))
    errors = warnings = ok = 0
    for r in sorted(todo):
        issues = check(r, titles, chrome, keep_en, en_pages)
        if not issues:
            ok += 1
            if not args.quiet:
                print("OK     " + r)
            continue
        has_error = any(lvl == "E" for lvl, _ in issues)
        errors += has_error
        warnings += not has_error
        print("%-6s %s" % ("ERROR" if has_error else "WARN", r))
        for lvl, msg in issues:
            print("       %s %s" % (lvl, msg))
    print("%d pages: %d ok, %d with warnings, %d with errors" % (len(todo), ok, warnings, errors))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
