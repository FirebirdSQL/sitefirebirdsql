#!/usr/bin/env python3
"""Compare two Hugo outputs (public/ folders). Standard library only.

Use it to prove that a change of layouts, partials or page files does not change the site:

  cd site && hugo --quiet -d ../public-before      # on main
  cd site && hugo --quiet -d ../public-after       # on the branch
  python tools/compare_public.py public-before public-after

Text files (.html, .xml, .json, ...): runs of white space are one space, and white space next
to block tags (div, p, li, ...) is ignored. White space next to inline tags (a, i, span) counts:
a browser shows it. Other files: byte compare.
Exit code 1 when a file differs or is missing. --show N prints the first difference of N files.
"""
import argparse
import os
import re
import sys

TEXT = (".html", ".xml", ".json", ".txt", ".map", ".css", ".js")


# White space next to these tags is not visible. Next to other tags (a, i, span, b, ...) it can be.
BLOCK = ("html|head|body|meta|link|title|script|style|div|section|nav|header|footer|main|article|aside|"
         "h[1-6]|p|ul|ol|li|dl|dt|dd|table|thead|tbody|tr|td|th|form|select|option|br|hr|iframe|url|loc|urlset")
BLOCK_WS = re.compile(r"\s*(</?(?:%s)\b[^>]*>)\s*" % BLOCK, re.I)


def norm(b):
    s = b.decode("utf-8", "replace")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*(<!--.*?-->)\s*", r"\1", s)
    s = re.sub(r"(<[a-zA-Z][^<>]*?)\s+(/?>)", r"\1\2", s)  # <a href="x" > is <a href="x">
    return BLOCK_WS.sub(r"\1", s).strip()


def files(root):
    out = set()
    for d, _, names in os.walk(root):
        for n in names:
            out.add(os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/"))
    return out


def read(root, rel):
    with open(os.path.join(root, *rel.split("/")), "rb") as f:
        return f.read()


def first_diff(a, b, width=110):
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    lo = max(0, i - 40)
    return "    - %s\n    + %s" % (a[lo:lo + width], b[lo:lo + width])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--show", type=int, default=5, help="print the first difference of N files (default 5)")
    args = ap.parse_args()

    fa, fb = files(args.before), files(args.after)
    only_a, only_b = sorted(fa - fb), sorted(fb - fa)
    diff = []
    for rel in sorted(fa & fb):
        a, b = read(args.before, rel), read(args.after, rel)
        if a == b:
            continue
        if rel.endswith(TEXT):
            na, nb = norm(a), norm(b)
            if na != nb:
                diff.append((rel, first_diff(na, nb)))
        else:
            diff.append((rel, "    binary files differ"))

    for rel in only_a:
        print("only in before: " + rel)
    for rel in only_b:
        print("only in after:  " + rel)
    for k, (rel, text) in enumerate(diff):
        print("differs: " + rel)
        if k < args.show:
            print(text)
    print("files: %d before, %d after; different: %d, only before: %d, only after: %d"
          % (len(fa), len(fb), len(diff), len(only_a), len(only_b)))
    return 1 if (diff or only_a or only_b) else 0


if __name__ == "__main__":
    sys.exit(main())
