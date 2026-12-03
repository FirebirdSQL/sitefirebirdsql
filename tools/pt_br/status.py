#!/usr/bin/env python3
"""What is translated.

    python tools/pt_br/status.py              pages by category: translated / total
    python tools/pt_br/status.py --list core  the pages of a category without a translation
    python tools/pt_br/status.py --drift      translations whose English page changed afterwards
    python tools/pt_br/status.py --excluded   the English pages that are not translated, and why
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ptbr_common as c  # noqa: E402
import ptbr_scope as scope  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", metavar="CATEGORY", help="pages of the category without a translation")
    ap.add_argument("--drift", action="store_true", help="translations with a changed English page")
    ap.add_argument("--excluded", action="store_true", help="English pages that are not translated")
    args = ap.parse_args()

    by_cat = collections.OrderedDict((cat, [[], []]) for cat in scope.CATEGORIES)   # category: [pending, done]
    excluded = collections.OrderedDict()
    drift = []
    for r in sorted(c.en_files()):
        cat, why = scope.category(r)
        if not cat:
            excluded.setdefault(why, []).append(r)
            continue
        dst = c.pt_file(r)
        if os.path.exists(dst):
            by_cat[cat][1].append(r)
            lines, _ = c.split_fm(c.read(dst))
            if c.parse_fm(lines).get("source_sha256") != c.sha256(os.path.join(c.EN_DIR, *r.split("/"))):
                drift.append(r)
        else:
            by_cat[cat][0].append(r)

    if args.list:
        cat = args.list
        if cat not in by_cat:
            sys.exit("unknown category %r (one of: %s)" % (cat, ", ".join(scope.CATEGORIES)))
        for r in by_cat[cat][0]:
            print(r)
        return
    if args.drift:
        for r in drift:
            print(r)
        print("%d translations with a changed English page" % len(drift))
        return
    if args.excluded:
        for why, rows in excluded.items():
            print("%s (%d):" % (why, len(rows)))
            for r in rows:
                print("  " + r)
        return
    total_p = total_d = 0
    print("%-11s %10s %10s %8s" % ("category", "translated", "in scope", "left"))
    for cat, (pending, done) in by_cat.items():
        total_p += len(pending)
        total_d += len(done)
        print("%-11s %10d %10d %8d" % (cat, len(done), len(done) + len(pending), len(pending)))
    print("%-11s %10d %10d %8d" % ("total", total_d, total_d + total_p, total_p))
    print("not translated by decision: %d pages" % sum(len(v) for v in excluded.values()))
    if drift:
        print("translations with a changed English page: %d (python tools/pt_br/status.py --drift)" % len(drift))


if __name__ == "__main__":
    main()
