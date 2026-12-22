#!/usr/bin/env python3
# /// script
# requires-python = ">=3.14"
# dependencies = ["pymupdf==2.3"]
# ///
"""Convert an EmberWings magazine PDF into a Hugo page with a left menu.

The page keeps the PDF font sizes (1 pt = 4/3 px, so text looks like the PDF at 100% zoom).
Images are rendered from the PDF into IMG_DIR. uv installs PyMuPDF automatically.

Usage:
  uv run tools/pdf_magazine.py PDF [PDF ...]
Example:
  uv run tools/pdf_magazine.py EmberWings-2025-02.pdf
writes site/content/extra/emberwings-2025-02.html (URL /file/emberwings/EmberWings-2025-02.html)
and its pictures to site/static/file/emberwings/EmberWings-2025-02/.

--full: pages rendered as one picture (default auto: cover, contents, last page, adverts).
--toc: contents page (default: the page with most internal links); its links give the article
start pages and the menu names.
"""
import argparse
import hashlib
import html
import json
import math
import os
import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

import pymupdf as fitz

PX = 4 / 3            # pt -> px
LEFT = 38             # left text margin of the PDF, pt
RIGHT = 574           # right text margin, pt
FOOTER_Y = 760        # page number area starts here
BODY_BOTTOM = 762     # last visible text baseline at the top of the Beacon footer
DARK = {0x130101, 0x000000, 0x060606, 0x1f1e1c}
TITLE_FONT = "Bitter"
TITLE_COLOR = "#7d3c98"
MONO_FONTS = {"DejaVuSansMono", "DejaVuSansMono-Bold"}
TERMINAL = tuple('.!?:"”)’')


def esc(s):
    return html.escape(s, quote=False)


def clean(s):
    return s.replace("​", "").replace("﻿", "")


def font_name(span):
    """Keep the original span font for paint matching and diagnostics."""
    return span.get("resolved_font", span["font"])


def is_code(span):
    name = font_name(span)
    return "Courier" in name or (name in MONO_FONTS and bool(span["flags"] & 8))


def type3_name(doc, xref, pno):
    kind, value = doc.xref_get_key(xref, "FontDescriptor/FontName")
    if (doc.xref_get_key(xref, "Subtype") != ("name", "/Type3")
            or doc.xref_get_key(xref, "FontDescriptor/Type") != ("name", "/FontDescriptor")
            or kind != "name" or not re.fullmatch(r"/(?:[A-Z]{6}\+)?[\w.-]+", value)):
        raise ValueError(f"page {pno}: check the Type 3 font descriptor and FontName at xref {xref}")
    return value[1:]


def resolve_fonts(page, blocks, pno):
    """Resolve article fonts by page resource and document xref, never by order."""
    resources = {x for x, _, kind, *_ in page.get_fonts() if kind == "Type3"}
    resolved = {}
    for block in blocks:
        for line in block.get("lines", ()):
            for span in line["spans"]:
                raw = span["font"]
                name = raw
                if raw.startswith(("Type3", "Unnamed-T3")):
                    match = re.fullmatch(r"Type3 \(([1-9][0-9]*) 0 R\)", raw)
                    if not match or (xref := int(match[1])) not in resources:
                        raise ValueError(f"page {pno}: cannot associate {raw!r} with a Type 3 resource "
                                         f"(PyMuPDF {fitz.VersionBind}). Run with uv and the pinned PyMuPDF.")
                    if xref not in resolved:
                        resolved[xref] = type3_name(page.parent, xref, pno)
                    name = resolved[xref]
                name = re.sub(r"^[A-Z]{6}\+", "", name)
                if name != raw:
                    span["resolved_font"] = name
                if name in MONO_FONTS and not is_code(span):
                    raise ValueError(f"page {pno}: {raw!r} lacks the fixed-pitch flag. "
                                     "Check the PDF and run with the pinned PyMuPDF.")
    return resolved


def is_bold(span):
    return "Bold" in font_name(span) or bool(span["flags"] & 16)


def is_italic(span):
    return "Italic" in font_name(span) or bool(span["flags"] & 2)


def hexcolor(c):
    return "#%06x" % c


def rgb_color(rgb):
    return "#%02x%02x%02x" % tuple(int(round(c * 255)) for c in rgb[:3])


def light(rgb):
    return all(x > 0.985 for x in rgb)


def straight_rule(drawing):
    """Return the visible rectangle and color of a fill or a straight stroke."""
    items = drawing["items"]
    if len(items) != 1:
        return None
    r = drawing["rect"]
    color = drawing.get("fill")
    if items[0][0] == "l" and (r.height == 0 or r.width == 0):
        color = drawing.get("color")
        thickness = drawing.get("width") or 0
        if r.height == 0:
            r = fitz.Rect(r.x0, r.y0 - thickness / 2, r.x1, r.y1 + thickness / 2)
        else:
            r = fitz.Rect(r.x0 - thickness / 2, r.y0, r.x1 + thickness / 2, r.y1)
    elif items[0][0] != "re":
        return None
    if color:
        return r, color
    return None


def horizontal_separator(rule, area):
    """Find a centered horizontal rule spanning part or all of the text column."""
    r, color = rule
    if (not light(color) and 15 <= r.width <= area.width - 2 * (LEFT - 1)
            and 0 < r.height <= 3 and area.y0 <= r.y0 < FOOTER_Y
            and abs((r.x0 + r.x1) / 2 - (area.x0 + area.x1) / 2) <= 3):
        return r, color
    return None


class Page:
    def __init__(self, page):
        self.p = page
        self.links = [(fitz.Rect(l["from"]), l["uri"]) for l in page.get_links() if l.get("uri")]
        self.boxes, self.bullets, self.separators = [], [], []
        self.outlined_text = []
        area = page.rect
        borders = []
        invisible = None
        for dr in page.get_drawings():
            r, fill = dr["rect"], dr.get("fill")
            # Beacon renders some text as filled glyph outlines and provides
            # an invisible text span for extraction. The outline is not a box.
            if fill and len(dr["items"]) > 20:
                if invisible is None:
                    invisible = [s for s in page.get_texttrace() if s["opacity"] == 0]
                glyphs = next((s for s in invisible if r.width > s["size"]
                               and all(abs(a - b) <= s["size"] / 2 for a, b in zip(r, s["bbox"]))), None)
                if glyphs:
                    self.outlined_text.append((fitz.Rect(glyphs["bbox"]), glyphs["font"],
                                               int(rgb_color(fill)[1:], 16)))
                    continue
            rule = straight_rule(dr)
            if rule:
                separator = horizontal_separator(rule, area)
                if separator:
                    self.separators.append(separator)
                    continue
                r, color = rule
                if (0 < r.width <= 12 and r.height > 14 and r.height >= 4 * r.width
                        and area.y0 <= r.y0 < FOOTER_Y and r.y1 <= area.y1 + 1):
                    borders.append((r, color))
                    continue
            if not fill:
                continue
            if r.width < 9 and r.height < 9:
                self.bullets.append(r)
            elif (r.width > 50 and r.height > 14 and not light(fill) and r.y0 < FOOTER_Y
                  and r.x0 >= area.x0 - 1 and r.y1 <= area.y1 + 1
                  and not (r.width > area.width - 5 and r.height > area.height - 5)):
                self.boxes.append((r, fill, None))
        self.add_quote_borders(borders, area)

    def add_quote_borders(self, borders, area):
        """Combine Beacon quote borders with their fills, or identify border-only quotes."""
        text_blocks = None
        for r, color in borders:
            border = (r.width, color)
            matches = [i for i, (box, _, _) in enumerate(self.boxes)
                       if abs(box.x0 - r.x0) <= 1 and abs(box.y0 - r.y0) <= 1
                       and abs(box.y1 - r.y1) <= 1]
            if matches:
                i = matches[-1]
                box, fill, _ = self.boxes[i]
                self.boxes[i] = (box, fill, border)
                continue
            if light(color) or not LEFT - 2 <= r.x0 <= LEFT + 40:
                continue
            # A border-only quote has indented text beginning just to the right of the rule.
            if text_blocks is None:
                text_blocks = self.p.get_text("blocks")
            if any(b[6] == 0 and r.y0 - 1 <= b[1] < FOOTER_Y and b[3] <= r.y1 + 1
                   and 8 <= b[0] - r.x1 <= 42 for b in text_blocks):
                box = fitz.Rect(r.x0, r.y0, area.x1 - (r.x0 - area.x0), r.y1)
                self.boxes.append((box, None, border))

    def link_of(self, bbox):
        r = fitz.Rect(bbox)
        for lr, uri in self.links:
            i = r & lr
            if not i.is_empty and i.get_area() > 0.5 * r.get_area():
                return uri
        return None

    def outlined_color(self, span):
        """Return the visible fill of a matching invisible text span."""
        if span.get("alpha", 0) != 0:
            return None
        r = fitz.Rect(span["bbox"])
        for glyphs, font, color in self.outlined_text:
            if (span["font"] == font and abs(glyphs.x0 - r.x0) <= 1
                    and abs(glyphs.x1 - r.x1) <= span["size"] / 4 and glyphs.intersects(r)):
                return color
        return None

    def box_chain(self, bbox):
        """Fill boxes that contain the element, outer first."""
        c = fitz.Rect(bbox)
        mid = fitz.Point((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2)
        found = [(r, f, border) for r, f, border in self.boxes if r.contains(mid)]
        found.sort(key=lambda b: -b[0].get_area())
        return tuple((round(r.x0), round(r.y0), round(r.x1), round(r.y1), f, border)
                     for r, f, border in found)


def magazine_url(uri):
    """Make website page links eligible for Hugo's language lookup."""
    try:
        url = urlsplit(uri)
    except ValueError:
        return uri
    # Match the entire authority to exclude credentials, ports and other subdomains.
    if (url.scheme not in ("", "http", "https")
            or url.netloc.lower() not in ("firebirdsql.org", "www.firebirdsql.org")):
        return uri

    path = url.path or "/"
    aliases = ("/donate", "/shop", "/certification", "/firebird-foundation")
    if path in ("/", "/en/", "/en/start/"):
        path = "/"
    elif path in aliases or path == "/firebird-foundation/":
        path = "/en" + path
    elif not (re.fullmatch(r"/en/[a-z0-9-]+/", path)
              or re.fullmatch(r"/en/(?:news|community-news)/[a-z0-9-]+/?", path)
              or re.fullmatch(r"/en/firebird-\d+(?:-\d+)+", path)
              or path.removeprefix("/en") in aliases
              or path in ("/en/jdbc-driver", "/en/roadmap-v6", "/en/downloads",
                          "/secrets-of-firebird-query-performance",
                          "/writing-custom-providers-for-firebird")):
        # Unknown routes, including explicit article language choices, stay absolute.
        return uri

    # Preserve the exact query and fragment, even empty delimiters.
    suffix = re.search(r"[?#].*", uri)
    return path.rstrip("/") + "/" + (suffix[0] if suffix else "")


def inline(spans, page, base_size):
    out, cur_uri, buf = [], None, []

    def flush():
        if not buf:
            return
        text = "".join(buf)
        out.append('<a href="%s">%s</a>' % (html.escape(magazine_url(cur_uri)), text) if cur_uri else text)
        buf.clear()

    for s in spans:
        t = clean(s["text"])
        if not t or s["size"] < 3:
            continue
        h = esc(t)
        if is_code(s) and t.strip():
            h = "<code>%s</code>" % h
        outline = page.outlined_color(s)
        # Beacon's outlined italic text is synthetic bold italic; the hidden
        # extraction span still reports the ordinary italic font.
        if (is_bold(s) or (outline is not None and is_italic(s))) and t.strip():
            h = "<strong>%s</strong>" % h
        if is_italic(s) and t.strip():
            h = "<em>%s</em>" % h
        uri = page.link_of(s["bbox"])
        style = []
        color = outline if outline is not None else s["color"]
        if color not in DARK and not uri:
            style.append("color:%s" % hexcolor(color))
        if abs(s["size"] - base_size) > 1.2 and t.strip() and not s.get("reference"):
            style.append("font-size:%.0fpx" % (s["size"] * PX))
        if style:
            h = '<span style="%s">%s</span>' % (";".join(style), h)
        if s.get("reference"):
            h = "<sup>%s</sup>" % h
        if uri != cur_uri:
            flush()
            cur_uri = uri
        buf.append(h)
    flush()
    s = "".join(out)
    s = re.sub(r"</strong><strong>|</em><em>|</code><code>", "", s)
    return re.sub(r"</(strong|em)> <\1>", " ", s)


def join_lines(lines):
    """Spans of several lines, with a space where a line ends without one."""
    out = []
    for l in lines:
        if out and (not out[-1]["text"].endswith((" ", "-", "/"))
                    or out[-1]["text"].endswith((" -", " /"))):
            out.append(dict(out[-1], text=" ", font="x", flags=0, color=0x130101))
        out.extend(s for s in l["spans"] if clean(s["text"]).strip())
    return out


def join_line_fragments(lines):
    """Reassemble horizontally fragmented lines within the same text block."""
    out = []
    for line in lines:
        prev = out[-1] if out else None
        baseline = next(s["origin"][1] for s in line["spans"] if not s.get("reference"))
        if (prev and prev["dir"] == line["dir"] == (1.0, 0.0)
                and abs(prev["baseline"] - baseline) < 0.5
                and prev["bbox"][2] <= line["bbox"][0] + 0.5):
            prev["bbox"] = tuple(fitz.Rect(prev["bbox"]) | fitz.Rect(line["bbox"]))
            prev["spans"].extend(line["spans"])
        else:
            out.append(dict(line, spans=list(line["spans"]), baseline=baseline))
    return out


def attach_inline_references(blocks):
    """Place separately extracted superscript references after their text."""
    lines, refs = [], []
    for block in blocks:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            spans = [s for s in line["spans"] if clean(s["text"]).strip()]
            if len(spans) == 1 and re.fullmatch(r"\[\d+\]", clean(spans[0]["text"]).strip()):
                refs.append((line, spans[0]))
            else:
                lines.append(line)
    attached = set()
    for ref_line, ref in refs:
        preceding, following = [], []
        for line in lines:
            if line["dir"] != (1.0, 0.0):
                continue
            for j, span in enumerate(line["spans"]):
                rise = span["origin"][1] - ref["origin"][1]
                if not (0 < rise <= span["size"] / 2 and ref["size"] < span["size"]
                        and clean(span["text"]).strip() and not span.get("reference")):
                    continue
                if abs(ref["bbox"][0] - span["bbox"][2]) <= 1.5:
                    preceding.append((line, j + 1))
                elif j == 0 and abs(ref["bbox"][2] - span["bbox"][0]) <= 1.5:
                    # A marker may wrap to the start of the next line.
                    following.append((line, j))
        candidates = preceding or following
        if len(candidates) == 1:
            line, j = candidates[0]
            line["spans"].insert(j, dict(ref, reference=True))
            line["bbox"] = tuple(fitz.Rect(line["bbox"]) | fitz.Rect(ref["bbox"]))
            attached.add(id(ref_line))
    out = []
    for block in blocks:
        if block["type"] == 0 and any(id(line) in attached for line in block["lines"]):
            remaining = [line for line in block["lines"] if id(line) not in attached]
            if not remaining:
                continue
            bbox = fitz.Rect(remaining[0]["bbox"])
            for line in remaining[1:]:
                bbox |= fitz.Rect(line["bbox"])
            block = dict(block, lines=remaining, bbox=tuple(bbox))
        out.append(block)
    return out


def code_line(line, x0, cw):
    text = ""
    for s in line["spans"]:
        t = clean(s["text"])
        if not t:
            continue
        col = int(round((s["bbox"][0] - x0) / cw))
        if col > len(text):
            text += " " * (col - len(text))
        text += t
    return text.rstrip()


def main_size(spans):
    sizes = {}
    for s in spans:
        if s["text"].strip() and s["size"] >= 3:
            sizes[round(s["size"], 1)] = sizes.get(round(s["size"], 1), 0) + len(s["text"])
    return max(sizes, key=sizes.get) if sizes else 11.2


def centered_figure_caption(bbox, lines, spans, images, area):
    """Recognize short centered captions close to a centered figure, in either order."""
    if not images or len(lines) > 3:
        return False
    center = (area.x0 + area.x1) / 2
    r = fitz.Rect(bbox)
    if any(abs((line["bbox"][0] + line["bbox"][2]) / 2 - center) > 8 for line in lines):
        return False
    # Full-width justified prose has the same bounding-box center as a caption.
    if r.width >= area.width - 2 * LEFT - 20 and not all(is_italic(s) or is_bold(s) for s in spans):
        return False
    return any(abs((image.x0 + image.x1) / 2 - center) <= 12
               and 0 <= max(image.y0 - r.y1, r.y0 - image.y1) <= 45 for image in images)


def body_text_lines(lines):
    """Keep normal baselines and allow a slight footer overlap for wrapped prose."""
    kept = [l for l in lines if any(s["origin"][1] <= BODY_BOTTOM + 0.1 for s in l["spans"])]
    # Beacon can leave clipped glyphs below the body. Only extend a retained
    # paragraph by one full, justified line, never a detached footer block.
    if len(lines) < 2 or not kept or kept[-1] is not lines[-2]:
        return kept
    prev, last = lines[-2:]
    size = main_size(prev["spans"])
    gap = last["bbox"][1] - prev["bbox"][3]
    if (all(l["dir"] == (1, 0) and abs(l["bbox"][0] - LEFT) <= 4
            and abs(l["bbox"][2] - RIGHT) <= 4 for l in (prev, last))
            and all(any(not is_code(s) and clean(s["text"]).strip() for s in l["spans"])
                    for l in (prev, last))
            and 0 <= gap < size / 2 and abs(main_size(last["spans"]) - size) < 0.3
            and all(s["origin"][1] <= BODY_BOTTOM + 2 for s in last["spans"])
            and any(c.isalnum() for s in last["spans"] for c in s["text"])):
        kept.append(last)
    return kept


def monospaced_bullet(lines, bullets):
    """Only override preformatted text for an isolated label beside a printed dot."""
    if len(lines) != 1 or len(lines[0]["spans"]) != 1 or lines[0]["dir"] != (1, 0):
        return False
    span = lines[0]["spans"][0]
    if not re.fullmatch(r"\S+", clean(span["text"])):
        return False
    x, top, _, bottom = span["bbox"]
    size = span["size"]
    # Page.bullets includes other small fills, possibly in a different column.
    return any(0 < x - r.x1 <= size and abs((top + bottom - r.y0 - r.y1) / 2) < size / 4
               and size / 5 <= r.width <= size / 2 and abs(r.width - r.height) < 1
               for r in bullets)


def convert_block(b, page, pno, images=()):
    """Return a list of elements (dicts) for one text block."""
    body_lines = b["selected"] if "selected" in b else body_text_lines(b["lines"])
    if not body_lines:
        return []
    if len(body_lines) != len(b["lines"]):
        bbox = fitz.Rect(body_lines[0]["bbox"])
        for line in body_lines[1:]:
            bbox |= fitz.Rect(line["bbox"])
        b = dict(b, bbox=tuple(bbox))
    lines = [l for l in body_lines if "".join(clean(s["text"]) for s in l["spans"]).strip()]
    lines = [dict(l, spans=[s for s in l["spans"] if s["size"] >= 3]) for l in lines]
    lines = [l for l in lines if l["spans"]]
    if not lines:
        return []
    lines = join_line_fragments(lines)
    spans = [s for l in lines for s in l["spans"] if clean(s["text"]).strip() and not s.get("reference")]
    x0, y0, x1, y1 = b["bbox"]
    size = main_size(spans)
    base = dict(bbox=b["bbox"], size=size, x0=x0, pno=pno, box=page.box_chain(b["bbox"]))
    caption = centered_figure_caption(b["bbox"], lines, spans, images, page.p.rect)
    width = x1 - x0
    quote_box = next((box for box in reversed(base["box"]) if box[-1]), None)
    # Wrapped quote prose occupies most of the text column. Narrow quoted blocks
    # may contain code or other deliberate line breaks.
    quote_prose = quote_box is not None and width >= 0.8 * (quote_box[2] - x0)
    align = None
    if caption:
        align = "center"
    elif x0 > 200 and x1 > RIGHT - 15 and width < 300:
        # A narrow column of justified prose can also reach the page's right
        # margin. Right-aligned lines share their right edge and vary on the left.
        if (len(lines) == 1 or (all(abs(l["bbox"][2] - x1) <= 3 for l in lines)
                                and any(l["bbox"][0] > x0 + 3 for l in lines))):
            align = "right"
    elif abs((x0 + x1) / 2 - 306) < 12 and width < 440 and x0 > 70:
        align = "center"

    if all(is_code(s) for s in spans):
        if spans and not base["box"] and monospaced_bullet(lines, page.bullets):
            return [dict(base, kind="li", html=inline(spans, page, size), align=None,
                         end=clean(spans[0]["text"]), y1=y1, end_x=spans[0]["bbox"][2])]
        cw = 0.6 * size
        bx = min(l["bbox"][0] for l in lines)
        text = [code_line(l, bx, cw) for l in lines]
        colors = {s["color"] for s in spans}
        color = next(iter(colors)) if len(colors) == 1 and not colors & DARK else None
        left, right = base["box"][-1][0:3:2] if base["box"] else (LEFT, RIGHT)
        # A short standalone message may be centered; full-width terminal
        # output and wrapped monospaced paragraphs must keep their alignment.
        centered = (len(lines) == 1 and width < 0.8 * (right - left)
                    and abs((x0 + x1 - left - right) / 2) <= 3)
        return [dict(base, kind="code", lines=text, y1=y1, lh=size * 1.25,
                     color=color, align="center" if centered else None)]

    full = " ".join(clean(s["text"]) for s in spans).strip()
    if font_name(spans[0]).startswith(TITLE_FONT) and size > 20:
        return [dict(base, box=(), kind="h1", text=esc(full.split("In This Issue")[0] or full))]
    if all(is_bold(s) for s in spans) and len(full) < 120 and len(lines) <= 2 and spans[0]["color"] in DARK:
        lvl = "h2" if size >= 15.5 and size != 16.5 else "h3"
        return [dict(base, kind=lvl, text=inline(join_lines(lines), page, size),
                     end=clean(spans[-1]["text"]).rstrip(), y1=y1, end_x=lines[-1]["bbox"][2],
                     align="center" if align == "center" else None)]

    # Split the block into paragraphs and list items.
    items, cur = [], None
    for i, l in enumerate(lines):
        ly = (l["bbox"][1] + l["bbox"][3]) / 2
        bullet = any(abs((r.y0 + r.y1) / 2 - ly) < 5 and r.x1 <= l["bbox"][0] + 1 for r in page.bullets)
        numbered = len(lines) > 1 and re.match(
            r"\s*\d+[.)]\s+\S", " ".join(clean(s["text"]) for s in l["spans"]))
        if cur is None or bullet or numbered or cur.get("brk"):
            cur = dict(li=bool(bullet), spans=[])
            items.append(cur)
        elif cur["spans"]:
            last = cur["spans"][-1]
            if not last["text"].endswith((" ", "-", "/")) and not l["spans"][0].get("reference"):
                cur["spans"].append(dict(last, text=" ", font="x", flags=0, color=0x130101))
        cur["spans"].extend(l["spans"])
        # A short line can end a justified paragraph, but is normal in a quote.
        cur["brk"] = i < len(lines) - 1 and l["bbox"][2] < x1 - 45 and width > 250
        if cur["brk"] and quote_prose:
            following = lines[i + 1]["bbox"]
            cur["brk"] = following[1] - l["bbox"][3] > size / 2 or abs(following[0] - x0) > 3
    out = []
    for it in items:
        h = inline(it["spans"], page, size)
        if not h.strip():
            continue
        out.append(dict(base, kind="li" if it["li"] else "p", html=h, align=align,
                        end=clean(it["spans"][-1]["text"]).rstrip(), y1=y1,
                        end_x=it["spans"][-1]["bbox"][2]))
    return out


def render_image(page, bbox, img_dir, img_url, name, counter):
    r = fitz.Rect(bbox) & page.rect
    if r.width < 8 or r.height < 8:
        return None
    small = r.width < 80 and r.height < 80
    pix = page.get_pixmap(clip=r, dpi=200 if small else 150)
    ext = "png" if small else "jpg"
    fn = "%s-%03d.%s" % (name, counter, ext)
    if small:
        pix.save(os.path.join(img_dir, fn))
    else:
        pix.save(os.path.join(img_dir, fn), jpg_quality=82)
    return "%s/%s" % (img_url, fn), r


def image_float_side(r, blocks):
    """Float a narrow image only when text sits alongside it on the PDF page."""
    if r.width >= 0.62 * (RIGHT - LEFT):
        return None
    side = "left" if (r.x0 + r.x1) / 2 < (LEFT + RIGHT) / 2 else "right"
    for block in blocks:
        if block["type"] != 0 or block["bbox"][1] >= FOOTER_Y:
            continue
        for line in block["lines"]:
            text = fitz.Rect(line["bbox"])
            overlap = min(r.y1, text.y1) - max(r.y0, text.y0)
            gap = text.x0 - r.x1 if side == "left" else r.x0 - text.x1
            if (text.width >= 15 and text.height >= 3 and -2 <= gap <= 60
                    and overlap >= min(r.height, text.height) / 2):
                return side
    return None


def arrange_image_text_rows(els, pno):
    """Restore centered image cells beside one or more adjacent text blocks."""
    rows = {}
    for image in els:
        side = image.get("float_side")
        if not side or image["kind"] != "img":
            continue
        r = fitz.Rect(image["bbox"])
        enclosing_box = image.get("source_box", ())
        text_box = enclosing_box
        adjacent_cell = None
        # A filled rectangle enclosing only the picture is its own cell, not
        # a shared background for the picture and neighboring text.
        image_cell = None
        if enclosing_box:
            box = enclosing_box[-1]
            cell = fitz.Rect(box[:4])
            padding = (r.y0 - cell.y0, cell.x1 - r.x1, cell.y1 - r.y1, r.x0 - cell.x0)
            if (box[4] and not box[-1] and all(v >= -1 for v in padding)
                    and not any(box in e.get("source_box", e["box"]) for e in els if e is not image)):
                # Beacon can draw neighboring cells as separate rectangles
                # with the same fill. Their shared edge establishes the row.
                parent = enclosing_box[:-1]
                for e in els:
                    chain = e["box"]
                    if not chain or chain[:-1] != parent or e["kind"] not in ("p", "li", "h2", "h3"):
                        continue
                    sibling = chain[-1]
                    edge_gap = sibling[0] - box[2] if side == "left" else box[0] - sibling[2]
                    if (sibling[4:] == box[4:] and abs(edge_gap) <= 1
                            and abs(sibling[1] - box[1]) <= 1 and abs(sibling[3] - box[3]) <= 1):
                        adjacent_cell = sibling
                        text_box = chain
                        enclosing_box = parent
                        break
                if not adjacent_cell and all(v <= 24 for v in padding):
                    image_cell = box
                    enclosing_box = text_box = parent
        groups = []
        for e in els:
            if (e["kind"] not in ("p", "li", "h2", "h3") or e["box"] != text_box
                    or e.get("image_text_row")):
                continue
            x0, y0, x1, _ = e["bbox"]
            gap = x0 - r.x1 if side == "left" else r.x0 - x1
            if not 0 <= gap <= 60:
                continue
            previous = groups[-1][-1] if groups else None
            if (previous and abs(x0 - previous["x0"]) <= 3
                    and y0 - previous["bbox"][3] <= max(e["size"], previous["size"])):
                groups[-1].append(e)
            else:
                groups.append([e])

        for group in groups:
            text = fitz.Rect(group[0]["bbox"])
            for e in group[1:]:
                text |= fitz.Rect(e["bbox"])
            if image_cell:
                # The text begins level with the colored cell, even when it
                # uses fewer lines than the height of the picture cell.
                if abs(text.y0 - cell.y0) > 3 or text.y1 > cell.y1 + 8:
                    continue
            elif abs((r.y0 + r.y1 - text.y0 - text.y1) / 2) > 8:
                continue
            if adjacent_cell and any(e["box"] == text_box and e not in group for e in els):
                continue
            # Recover the image column from its center and the outer page margin.
            left, right = LEFT, RIGHT
            if enclosing_box:
                box = enclosing_box[-1]
                left, right = box[0] + 18 / PX, box[2] - 18 / PX
                if box[-1]:
                    left, right = box[0] + box[-1][0], box[2]
            picture = cell if image_cell else r
            if side == "left":
                available = text.x0 - left
                cell_width = picture.x0 + picture.x1 - 2 * left
            else:
                available = right - text.x1
                cell_width = 2 * right - picture.x0 - picture.x1
            cell_width = max(picture.width, min(available, cell_width))
            gap = max(0, available - cell_width)
            shared_cell = None
            if adjacent_cell:
                cell_width = cell.width
                gap = max(0, text.x0 - cell.x1 if side == "left" else cell.x0 - text.x1)
                padding = (max(0, text.y0 - cell.y0), gap if side == "left" else 0,
                           max(0, cell.y1 - text.y1), gap if side == "right" else 0)
                shared_cell = (adjacent_cell[4], padding)
            row = ("image-text", pno, image["bbox"], side, cell_width, gap, bool(image_cell), shared_cell)
            image["float_side"] = None
            image["box"] = enclosing_box
            image["image_text_row"] = row
            if image_cell:
                image["image_cell"] = image_cell
            for e in group:
                e["box"] = enclosing_box
                e["image_text_row"] = row
                e["image_text_left"] = text.x0
                e["image_text_right"] = text.x1
            rows[row] = [image] + group if side == "left" else group + [image]
            break

    out = []
    for e in els:
        row = e.get("image_text_row")
        if row is None:
            out.append(e)
        elif row in rows:
            out.extend(rows.pop(row))
    return out


def arrange_box_columns(els, pno):
    """Keep neighboring boxes in reading order and mark them as a shared row."""
    boxes = sorted({e["box"][0] for e in els if e["box"]}, key=lambda b: (b[0], b[1]))
    rows = {}
    for left in boxes:
        if left in rows:
            continue
        right = next((b for b in boxes if b not in rows
                      and 0 <= b[0] - left[2] <= 40
                      and abs(b[1] - left[1]) <= 3
                      and min(b[3], left[3]) - max(b[1], left[1]) >= 20), None)
        if right:
            row = ("columns", pno, left, right)
            rows[left] = rows[right] = row
    if not rows:
        return els

    groups = {box: [] for box in rows}
    for e in els:
        if not e["box"] or e["box"][0] not in rows:
            continue
        box = e["box"][0]
        e["column_row"] = rows[box]
        groups[box].append(e)
        if e["kind"] in ("p", "h2", "h3"):
            x0, _, x1, _ = e["bbox"]
            if abs((x0 + x1) / 2 - (box[0] + box[2]) / 2) <= 8 and x1 - x0 < box[2] - box[0] - 20:
                e["align"] = "center"
            elif e.get("align") in ("center", "right"):
                e["align"] = None

    out, emitted = [], set()
    for e in els:
        row = e.get("column_row")
        if row is None:
            out.append(e)
        elif row not in emitted:
            for box in row[2:]:
                out.extend(groups[box])
            emitted.add(row)
    return out


def borderless_tables(blocks, page, pno, images):
    """Recover table rows from recurring column starts and separated baselines."""
    lines = []
    for b in blocks:
        if b["type"] != 0:
            continue
        for line in b["lines"]:
            spans = [s for s in line["spans"] if s["size"] >= 3 and clean(s["text"]).strip()]
            if not spans or line["dir"] != (1.0, 0.0) or spans[0]["origin"][1] > BODY_BOTTOM:
                continue
            lines.append((spans[0]["origin"][1], line))
    bands = []
    for baseline, line in sorted(lines, key=lambda pair: pair[0]):
        if not bands or baseline - bands[-1][0] > 1.5:
            bands.append((baseline, []))
        bands[-1][1].append(line)
    for _, band in bands:
        band.sort(key=lambda line: line["bbox"][0])

    def cell_html(cell):
        spans = join_lines(join_line_fragments(cell))
        size = main_size(spans)
        return (size, inline(spans, page, size))

    def column_positions(band, starts, right):
        positions = []
        for line in band:
            x0, _, x1, _ = line["bbox"]
            col = next((k for k, start in enumerate(starts) if abs(x0 - start) <= 3), None)
            if col is None or col in positions or page.box_chain(line["bbox"]):
                return None
            limit = starts[col + 1] - 4 if col + 1 < len(starts) else right + 1
            if x1 > limit:
                return None
            positions.append(col)
        return positions

    tables, consumed = [], set()
    for i, (baseline, band) in enumerate(bands):
        if len(band) < 3 or any(id(line) in consumed for line in band):
            continue
        starts = [line["bbox"][0] for line in band]
        if any(b - a < 40 for a, b in zip(starts, starts[1:])):
            continue
        # Beacon's table cells have left padding. Use the body column starts
        # to infer column widths and recognize the centered header above them.
        inset = min(7.5, max(0, starts[0] - LEFT))
        edges = [x - inset for x in starts] + [RIGHT]
        if edges[-1] <= edges[-2]:
            continue
        size = main_size([s for line in band for s in line["spans"]])
        rows, used_lines = [], []
        previous_y = baseline
        for y, row_band in bands[i:]:
            positions = column_positions(row_band, starts, edges[-1])
            if positions is None or y - previous_y > 4 * size:
                break
            new_row = not rows or y - previous_y > 1.65 * size
            if new_row:
                if len(row_band) != len(starts):
                    break
                rows.append([[] for _ in starts])
            for col, line in zip(positions, row_band):
                rows[-1][col].append(line)
            used_lines.extend(row_band)
            previous_y = y
        if len(rows) < 3:
            continue

        header = []
        if i:
            y, preceding = bands[i - 1]
            if (len(preceding) == len(starts) and baseline - y <= 4 * size
                    and all(not page.box_chain(line["bbox"])
                            and abs((line["bbox"][0] + line["bbox"][2] - edges[k] - edges[k + 1]) / 2) <= 10
                            for k, line in enumerate(preceding))):
                header = [cell_html([line]) for line in preceding]
                used_lines = preceding + used_lines
        if not header:
            continue
        r = fitz.Rect(used_lines[0]["bbox"])
        for line in used_lines[1:]:
            r |= fitz.Rect(line["bbox"])
        if (any(r.intersects(image) for image in images)
                or any(r.intersects(rule) for rule, _ in page.separators)
                or any(id(line) in consumed for line in used_lines)):
            continue
        columns = [100 * (b - a) / (edges[-1] - edges[0]) for a, b in zip(edges, edges[1:])]
        tables.append(dict(kind="table", bbox=tuple(r), x0=r.x0, pno=pno, box=(), size=0,
                           columns=columns, header=header, rows=[[cell_html(cell) for cell in row] for row in rows]))
        consumed.update(id(line) for line in used_lines)
    return tables, consumed


def read_corrections(path, digest):
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if data.get("pdf_sha256") != digest:
        raise ValueError(f"{path}: PDF SHA-256 mismatch")
    entries = data.get("correction")
    if set(data) != {"pdf_sha256", "correction"} or not isinstance(entries, list) or not entries:
        raise ValueError(f"{path}: expected pdf_sha256 and one or more [[correction]] entries")
    result = {}
    for n, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or entry.get("action") not in ("keep", "drop", "replace"):
            raise ValueError(f"correction {n}: expected action keep, drop or replace")
        keys = {"page", "id", "expected", "action"}
        if entry["action"] == "replace":
            keys.add("text")
        if (set(entry) != keys or type(entry["page"]) is not int or entry["page"] < 1
                or any(not isinstance(entry[k], str) or not entry[k].strip() for k in keys - {"page"})
                or not re.fullmatch(r"[a-f0-9]{24}", entry["id"])):
            raise ValueError(f"correction {n}: invalid fields, expected {sorted(keys)}")
        text = entry.get("text", "")
        if ((text and text.splitlines() != [text]) or any(ord(c) < 32 for c in text) or clean(text) != text
                or re.search(r"@@PAGE\d+@@|\{\{[<%]", text)):
            raise ValueError(f"correction {n}: expected one plain text line without template markers")
        edits = result.setdefault(entry["page"], {})
        if entry["id"] in edits:
            raise ValueError(f"duplicate correction {entry['id']}")
        edits[entry["id"]] = entry
    return result


def line_id(pno, line):
    # Identical text at different positions has different IDs. Coincident copies are ambiguous.
    spans = [{k: v for k, v in s.items() if k != "resolved_font"} for s in line["spans"]]
    key = json.dumps([pno, line["bbox"], line["dir"], spans], sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()[:24]


def terminal_region(block, regions):
    c = fitz.Rect(block["bbox"])
    return any(q.contains(fitz.Point((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2)) for q in regions)


def review_footer(page, pno, layout, edits, findings):
    """Inspect text after table and reference handling, before paragraphs are built."""
    blocks, _, _, regions = layout
    rows = []
    seen = set()
    for b in blocks:
        if b["type"] or terminal_region(b, regions):
            continue
        below = b["bbox"][1] >= FOOTER_Y
        normal = set() if below else {id(l) for l in body_text_lines(b["lines"])}
        selected = []
        changed = False
        for line in b["lines"]:
            spans = line["spans"]
            text = "".join(s["text"] for s in spans)
            box = line["bbox"]
            included = id(line) in normal
            number = (text.strip() == str(pno) and box[1] >= FOOTER_Y
                      and abs((box[0] + box[2] - page.p.rect.width) / 2) < 30)
            readable = clean(text).strip() and any(s["size"] >= 3 for s in spans)
            if box[3] < BODY_BOTTOM - 60 or number or not readable:
                if included:
                    selected.append(line)
                    if readable and not number:
                        rows.append(dict(text=text, included=True, bbox=box))
                continue
            uid = line_id(pno, line)
            baseline = min(s["origin"][1] for s in spans)
            guarded = included and baseline > BODY_BOTTOM + 0.1
            reason = ("block starts in footer" if below else "baseline rejected" if not included
                      else "guarded continuation" if guarded else "ordinary body line")
            edit = edits.get(uid)
            protected = (line["dir"] != (1, 0) or any(
                s.get("reference") or s["size"] < 3 or is_code(s)
                or font_name(s).startswith(TITLE_FONT) for s in spans))
            if edit:
                if uid in seen:
                    raise ValueError(f"page {pno}: ambiguous target {uid}")
                seen.add(uid)
                if text != edit["expected"]:
                    raise ValueError(f"page {pno}: expected text mismatch for {uid}")
                if protected or (edit["action"] == "replace" and len(spans) != 1):
                    raise ValueError(f"page {pno}: unsafe protected or mixed-span correction {uid}")
                if edit["action"] == "replace":
                    # Preserve the span's font, color and link hit box. inline() escapes text.
                    line = dict(line, spans=[dict(spans[0], text=edit["text"])])
                included = edit["action"] != "drop"
                changed = True
                reason += " → explicit " + edit["action"]
            if included:
                selected.append(line)
            rows.append(dict(page=pno, id=uid, text=text, bbox=box, baseline=baseline,
                             fonts=[[s["font"], s["size"]] for s in spans], included=included,
                             reason=reason, guarded=guarded, overlap=box[3] > BODY_BOTTOM,
                             protected=protected, edit=edit))
        if changed:
            b["selected"] = selected
    if missing := edits.keys() - seen:
        raise ValueError(f"page {pno}: missing or unused correction targets {sorted(missing)}")
    if findings is None:
        return
    rows.sort(key=lambda r: (r["bbox"][1], r["bbox"][0]))
    following = ""
    if any("id" in r for r in rows) and pno < len(page.p.parent):
        following = page.p.parent[pno].get_text(sort=True).strip()[:300]
    for i, row in enumerate(rows):
        if "id" not in row:
            continue
        text = row["text"]
        flags = []
        if row["guarded"]:
            flags.append("guarded admission")
        if not row["included"]:
            flags.append("excluded")
        if row["overlap"]:
            flags.append("box crosses footer")
        padding = re.search(r"\.{6,}", text)
        mixed = padding and any(c.isalnum() for c in text)
        if padding:
            flags.append("mixed dot padding" if mixed else "dot padding")
        if following and not any(x["included"] for x in rows[i+1:]):
            words = text.split()
            start = following.split()
            if any(words[-n:] == start[:n] for n in range(3, min(len(words), len(start)) + 1)):
                flags.append("possible next-page repetition")
        if row["edit"]:
            flags.append("editor override")
        if not flags:
            continue
        row.update(flags=flags, previous=next((x["text"] for x in reversed(rows[:i]) if x["included"]), ""),
                   following=rows[i+1]["text"] if i+1 < len(rows) else "", next_page=following,
                   review=bool(row["edit"] or row["guarded"] or mixed or "possible next-page repetition" in flags
                               or (not row["included"] and len(re.findall(r"\w", text)) >= 3)))
        findings.append(row)


def write_diagnostics(doc, directory, name, digest, findings, fonts):
    directory.mkdir(parents=True, exist_ok=True)
    count = sum(r["review"] for r in findings)
    report = [f"# {name} — PDF page endings", f"{count} review items, {len(findings)-count} observations.",
              "Coordinates are points from the top left. The footer begins at y = 762. "
              "Span boxes can cross it even when the extracted characters are correct. "
              "Inspect the rendered crops for clipping. Decisions describe admission to paragraph assembly.",
              "Text is shown as a JSON string. Previous means the preceding admitted source line. "
              "The next page excerpt is raw extraction. No spelling or visibility is inferred.",
              "For an approved override use this header once. Suggested entries preserve the decision. "
              "Use replace with editor-supplied text only for a single ordinary span.",
              f'```toml\npdf_sha256 = "{digest}"\n```']
    for r in findings:
        pno, uid = r["page"], r["id"]
        page = doc[pno-1]
        box = r["bbox"]
        clip = fitz.Rect(0, box[1]-45, page.rect.width, box[3]+30) & page.rect
        image = f"p{pno}-{uid}.png"
        page.get_pixmap(clip=clip, matrix=fitz.Matrix(2, 2)).save(directory / image)
        level = "Review" if r["review"] else "Info"
        report.extend([f"## {level} · page {pno} · {uid}", ", ".join(r["flags"]),
                       ("Included" if r["included"] else "Excluded") + " — " + r["reason"],
                       f"Box {[round(x, 2) for x in box]}, baseline {r['baseline']:.2f}, fonts {r['fonts']}",
                       f"![Page {pno} footer]({image})"])
        for label in ("previous", "text", "following", "next_page"):
            report.append(f"**{label}**\n\n    " + json.dumps(r[label], ensure_ascii=False))
        if r["protected"]:
            report.append("Protected layout. Manual investigation required.")
        elif r["review"]:
            entry = r["edit"] or dict(page=pno, id=uid, expected=r["text"],
                                      action="keep" if r["included"] else "drop")
            fields = "\n".join(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in entry.items())
            report.append("```toml\n[[correction]]\n" + fields.replace("\u200b", r"\u200b") + "\n```")
    data = dict(edition=name, pdf_sha256=digest, review=count, findings=findings)
    if fonts:
        data["type3_fonts"] = fonts
        report.append("## Article Type 3 fonts")
        report.append("Compare emphasis with the PDF. Italic descriptors may omit synthetic bold.")
        for number, mapping in fonts.items():
            report.append(f"Page {number} — " + ", ".join(f"{x} → {n}" for x, n in mapping.items()))
    (directory / "findings.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (directory / "report.md").write_text("\n\n".join(report) + "\n", encoding="utf-8")
    print(f"{directory}/report.md: {count} review, {len(findings)-count} informational")


def page_layout(page, pno, fonts=None):
    d = page.p.get_text("dict")
    resolved = resolve_fonts(page.p, d["blocks"], pno)
    if resolved and fonts is not None:
        fonts[pno] = resolved
    # Preflight keeps layouts until rendering. Images are rendered from the page itself.
    for block in d["blocks"]:
        if block["type"] == 1:
            block.pop("image", None)
            block.pop("mask", None)
    d["blocks"] = attach_inline_references(d["blocks"])
    images = [fitz.Rect(b["bbox"]) & page.p.rect for b in d["blocks"] if b["type"] == 1]
    tables, consumed = borderless_tables(d["blocks"], page, pno, images)
    if consumed:
        remaining = []
        for b in d["blocks"]:
            if b["type"] == 0 and any(id(line) in consumed for line in b["lines"]):
                lines = [line for line in b["lines"] if id(line) not in consumed]
                if not lines:
                    continue
                r = fitz.Rect(lines[0]["bbox"])
                for line in lines[1:]:
                    r |= fitz.Rect(line["bbox"])
                b = dict(b, lines=lines, bbox=tuple(r))
            remaining.append(b)
        d["blocks"] = remaining
    # Terminal output with box-drawing tables cannot be shown as text: render its frame as a picture.
    regions = []
    for b in d["blocks"]:
        if b["type"] or b["bbox"][1] >= FOOTER_Y:
            continue
        text = "".join(s["text"] for l in b["lines"] for s in l["spans"])
        mono = sum(len(s["text"]) for l in b["lines"] for s in l["spans"] if is_code(s))
        if re.search("[─-╿]", text) and mono > 0.3 * len(text):
            r = fitz.Rect(b["bbox"])
            for br, _, _ in page.boxes:
                if br.contains(fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)):
                    r = br
                    break
            for q in regions:
                if q.intersects(r):
                    q |= r
                    break
            else:
                regions.append(r + (-3, -3, 3, 3))
    return d["blocks"], images, tables, regions


def page_elements(page, pno, img_dir, img_url, counter, layout=None):
    blocks, images, els, regions = layout or page_layout(page, pno)
    for r in regions:
        counter[0] += 1
        src, rr = render_image(page.p, r, img_dir, img_url, "img", counter[0])
        els.append(dict(kind="img", src=src, bbox=tuple(rr), x0=rr.x0, pno=pno, box=(), size=0, term=True))
    for b in blocks:
        if (b["bbox"][1] >= FOOTER_Y and not b.get("selected")) or terminal_region(b, regions):
            continue
        if b["type"] == 1:
            counter[0] += 1
            res = render_image(page.p, b["bbox"], img_dir, img_url, "img", counter[0])
            if res:
                src, r = res
                els.append(dict(kind="img", src=src, bbox=tuple(r), x0=r.x0, pno=pno,
                                box=(), source_box=page.box_chain(r), size=0,
                                float_side=image_float_side(r, blocks)))
        else:
            els.extend(convert_block(b, page, pno, images))
    for r, color in page.separators:
        if any(r.intersects(fitz.Rect(b["bbox"])) for b in blocks) or any(r.intersects(q) for q in regions):
            continue
        els.append(dict(kind="separator", bbox=tuple(r), x0=r.x0, pno=pno,
                        box=page.box_chain(r), size=0, color=color))
    # Images that sit beside text come before that text (so they can float),
    # but must remain below any heading or separator physically above them.
    barriers = [e["bbox"] for e in els if e["kind"] in ("h1", "h2", "h3", "separator", "table")]

    def reading_order(e):
        top = e["bbox"][1]
        y = round(top)
        if e.get("float_side"):
            y -= 24
            y = max(y, max((round(b[1]) + 1 for b in barriers if b[3] <= top), default=y))
        return y, e["bbox"][0]

    els.sort(key=reading_order)
    return arrange_box_columns(arrange_image_text_rows(els, pno), pno)


def merge(els):
    """Join split paragraphs, continued list items, and adjacent code blocks."""
    out = []
    for e in els:
        prev = out[-1] if out else None
        if (prev and prev["kind"] == e["kind"] == "table" and prev["header"] == e["header"]
                and len(prev["columns"]) == len(e["columns"])
                and all(abs(a - b) < 1 for a, b in zip(prev["columns"], e["columns"]))
                and e["pno"] == prev.get("end_page", prev["pno"]) + 1
                and prev.get("end_y", prev["bbox"][3]) >= FOOTER_Y - 60 and e["bbox"][1] < 60):
            prev["rows"].extend(e["rows"])
            prev["end_page"], prev["end_y"] = e["pno"], e["bbox"][3]
            continue
        if prev and ((prev["kind"] == "p" and e["kind"] in ("p", "h3"))
                     or prev["kind"] == e["kind"] == "li") and prev["box"] == e["box"] \
                and abs(prev["size"] - e["size"]) < 0.3 and abs(prev["x0"] - e["x0"]) < 3 \
                and prev.get("image_text_row") == e.get("image_text_row") \
                and prev.get("align") == e.get("align"):
            last_page = prev.get("end_page", prev["pno"])
            same_page = e["pno"] == last_page
            gap = e["bbox"][1] - prev["y1"]
            full_line = prev["end_x"] >= prev.get("image_text_right", RIGHT) - 4
            tight_gap = same_page and 0 <= gap < prev["size"] / 2 and full_line
            page_boundary = (e["pno"] == last_page + 1 and prev["y1"] >= FOOTER_Y - 60
                             and e["bbox"][1] < 60)
            page_break = page_boundary and full_line
            content = e["text"] if e["kind"] == "h3" else e["html"]
            first = html.unescape(re.sub(r"<[^>]+>", "", content)).lstrip()[:1]
            if e["kind"] == "li":
                # Beacon repeats a bullet when continuing its text on a new page.
                continuation = page_boundary and bool(first) and not first.isupper()
            elif prev["end"].endswith(TERMINAL):
                continuation = False
            elif e["kind"] == "p":
                # At a page break, a full unfinished line can continue with a
                # proper name, number, or punctuation as well as a lowercase word.
                continuation = ((not same_page or gap < prev["size"]) and content[:1].islower()
                                or tight_gap or page_break)
            else:
                # A short bold phrase at the start of a page may be the end of a question.
                continuation = (page_break and prev["html"].startswith("<strong>")
                                and prev["html"].endswith("</strong>"))
            if continuation:
                end = prev["end"]
                space = "" if end.endswith(("-", "/")) and not end.endswith((" -", " /")) else " "
                prev["html"] += space + content
                prev["end"], prev["y1"], prev["end_x"] = e["end"], e["y1"], e["end_x"]
                prev["end_page"] = e["pno"]
                continue
        if prev and prev["kind"] == "code" and e["kind"] == "code" and prev["box"] == e["box"] \
                and prev.get("color") == e.get("color") and prev.get("align") == e.get("align") \
                and e["pno"] == prev["pno"] and e["bbox"][1] - prev["y1"] < 3 * prev["lh"]:
            gap = int((e["bbox"][1] - prev["y1"]) / prev["lh"])
            prev["lines"] += [""] * gap + e["lines"]
            prev["y1"] = e["y1"]
            continue
        out.append(e)
    # Resolve ordinary paragraphs first. A bullet's unmarked continuation
    # can itself consist of several PDF text blocks.
    joined = []
    for e in out:
        if joined and joined[-1]["kind"] == "li" and e["kind"] == "p":
            item = joined[-1]
            content = list_continuation(item, e)
            if content is not None:
                item.update(html=content, end=e["end"], y1=e["y1"], end_x=e["end_x"])
                continue
        joined.append(e)
    return joined


def list_right_edge(item):
    """Use the text cell or innermost PDF rectangle, never a layout wrapper."""
    if "image_text_right" in item:
        edge = item["image_text_right"]
        if type(edge) in (int, float) and math.isfinite(edge) and edge > item["x0"]:
            return edge
        return None
    if item.get("image_text_row"):
        return None  # The enclosing box can include the image.
    if not item["box"]:
        return None if item.get("column_row") else RIGHT

    box = item["box"][-1]
    # Page.box_chain() returns (x0, y0, x1, y1, fill, border).
    if (isinstance(box, (tuple, list)) and len(box) == 6
            and all(type(v) in (int, float) and math.isfinite(v) for v in box[:4])
            and box[0] < box[2] and box[1] < box[3] and item["x0"] < box[2]):
        return box[2]
    return None


def list_continuation(item, paragraph):
    """Join only an adjacent, tightly wrapped line in the same list column."""
    page = item["pno"]
    if (paragraph["pno"] != page or item.get("end_page", page) != page
            or paragraph.get("end_page", page) != page):
        return None
    if (item["box"] != paragraph["box"] or item.get("align") or paragraph.get("align")
            or item.get("column_row") != paragraph.get("column_row")
            or item.get("image_text_row") != paragraph.get("image_text_row")):
        return None
    edge = list_right_edge(item)
    if edge is None:
        return None
    gap = paragraph["bbox"][1] - item["y1"]
    if (abs(item["size"] - paragraph["size"]) >= 0.3 or abs(item["x0"] - paragraph["x0"]) >= 3
            or not 0 <= gap < item["size"] / 2
            or abs(item["end_x"] - edge) > 4):
        return None

    left, right = item["html"], paragraph["html"]
    # Preserve the hyphen and remove only the markup splitting one code token.
    if re.search(r"\w-</code>$", left) and re.match(r"<code>\w", right):
        return left.removesuffix("</code>") + right.removeprefix("<code>")
    if item["end"][-1:].isalnum() and (right[:1].islower() or re.match(r"<code>\w", right)):
        return left.rstrip(" ") + " " + right
    return None


def box_style(box):
    if box[0] == "columns":
        return "ew-columns", ""
    if box[0] == "image-text":
        _, _, _, side, width, gap, top_aligned, shared_cell = box
        image_width = "min(40%%, %.0fpx)" % (width * PX)
        columns = "%s minmax(0, 1fr)" % image_width if side == "left" else "minmax(0, 1fr) %s" % image_width
        cls = "ew-image-text ew-image-text-top" if top_aligned else "ew-image-text"
        style = "grid-template-columns:%s;column-gap:%.0fpx;" % (columns, gap * PX)
        if shared_cell:
            fill, padding = shared_cell
            style += "background:%s;padding:%s;" % (rgb_color(fill), " ".join("%.0fpx" % (v * PX) for v in padding))
        return cls, style
    if box[0] == "image-text-content":
        return "ew-image-text-content", ""
    x0, y0, x1, y1, fill, border = box
    rgb = rgb_color(fill) if fill else "transparent"
    small = (x1 - x0) < 260 and (y1 - y0) < 50
    dark = fill and sum(fill[:3]) < 1.5
    cls = "ew-btn" if small else "ew-box"
    style = "background:%s;%s" % (rgb, "color:#fff;" if dark else "")
    if border:
        width, color = border
        cls = "ew-box ew-quote"
        style += "border-left:%.2fpx solid %s;" % (width * PX, rgb_color(color))
        offset = (x0 - LEFT) * PX
        if offset > 1:
            style += "margin-left:%.0fpx;margin-right:%.0fpx;" % (offset, offset)
    return cls, style


def indent(e):
    left = LEFT
    if e.get("column_row"):
        left = e["box"][0][0] + 7.5
    if e["box"] and e["box"][-1][-1]:
        box = e["box"][-1]
        left = box[0] + box[-1][0]
    left = e.get("image_text_left", left)
    m = (e["x0"] - left) * PX
    return m if m > 8 else 0


def element_html(e, anchors):
    k = e["kind"]
    fs = "font-size:%.0fpx;" % (e["size"] * PX) if e.get("size") else ""
    if k == "separator":
        x0, y0, x1, y1 = e["bbox"]
        return '<hr class="ew-separator" style="width:%.0fpx;height:%.2fpx;background-color:%s">' % (
            (x1 - x0) * PX, (y1 - y0) * PX, rgb_color(e["color"]))
    if k == "img":
        x0, y0, x1, y1 = e["bbox"]
        w = (x1 - x0) * PX
        cls = "ew-img"
        if e.get("float_side"):
            cls += " ew-" + e["float_side"]
        style = "width:%.0fpx" % w
        if e.get("image_cell"):
            bx0, by0, bx1, by1, fill, _ = e["image_cell"]
            padding = (y0 - by0, bx1 - x1, by1 - y1, x0 - bx0)
            style = "width:%.0fpx;box-sizing:border-box;background:%s;padding:%s" % (
                (bx1 - bx0) * PX, rgb_color(fill), " ".join("%.0fpx" % (max(0, v) * PX) for v in padding))
        return '<img class="%s" src="%s" alt="" loading="lazy" style="%s">' % (cls, e["src"], style)
    if k == "code":
        lines = e["lines"]
        while lines and not lines[-1].strip():
            lines.pop()
        style = fs
        if e.get("color") is not None:
            style += "color:%s;" % hexcolor(e["color"])
        if e.get("align"):
            style += "text-align:%s;" % e["align"]
        return '<pre style="%s">%s</pre>' % (style, esc("\n".join(lines)))
    if k == "table":
        columns = "".join('<col style="width:%.2f%%">' % width for width in e["columns"])
        header = "".join('<th scope="col" style="font-size:%.0fpx">%s</th>' % (size * PX, content)
                         for size, content in e["header"])
        rows = ["<tr>" + "".join('<td style="font-size:%.0fpx">%s</td>' % (size * PX, content)
                                 for size, content in row) + "</tr>" for row in e["rows"]]
        return ('<div class="ew-table-wrap"><table class="ew-table"><colgroup>%s</colgroup>'
                '<thead><tr>%s</tr></thead><tbody>\n%s\n</tbody></table></div>') % (columns, header, "\n".join(rows))
    if k in ("h1", "h2", "h3"):
        aid = anchors(e)
        text = e.get("text", "")
        if e.get("navigation_only"):
            return '<%s id="%s" style="height:0;overflow:hidden;margin:0;padding:0;border:0;">%s</%s>' % (k, aid, text, k)
        style = fs + ("color:%s;" % TITLE_COLOR if k == "h1" else "")
        if e.get("align") == "center":
            style += "text-align:center;"
        if e.get("leading_images"):
            images = "\n".join(element_html(image, anchors) for image in e["leading_images"])
            return ('<div class="ew-article-start" id="%s">\n%s\n'
                    '<%s style="%s">%s</%s>\n</div>') % (aid, images, k, style, text, k)
        return '<%s id="%s" style="%s">%s</%s>' % (k, aid, style, text, k)
    style = fs
    if e.get("align"):
        style += "text-align:%s;" % e["align"]
    if k == "p" and e.get("align") not in ("center", "right") and indent(e):
        style += "margin-left:%.0fpx;" % indent(e)
    tag = "li" if k == "li" else "p"
    return '<%s style="%s">%s</%s>' % (tag, style, e["html"], tag)


def auto_full(doc, toc):
    """Pages shown as one picture: cover, contents, last page, adverts and greetings.
    These have light text on a dark background, or one picture over the whole page."""
    full = {1, len(doc)} | ({toc} if toc else set())
    for i, p in enumerate(doc, 1):
        area = p.rect.get_area()
        d = p.get_text("dict")["blocks"]
        img = sum((fitz.Rect(b["bbox"]) & p.rect).get_area() for b in d if b["type"] == 1)
        light_text = sum(len(s["text"].strip()) for b in d if b["type"] == 0
                         for l in b["lines"] for s in l["spans"] if s["color"] > 0xe0e0e0)
        if img > 0.95 * area or light_text > 60:
            full.add(i)
    return full


def build(args):
    diagnostics = getattr(args, "diagnostics", None)
    corrections = getattr(args, "corrections", None)
    if diagnostics or corrections:
        source = Path(args.pdf).read_bytes()
        digest = hashlib.sha256(source).hexdigest()
        doc = fitz.open(stream=source, filetype="pdf")
    else:
        doc = fitz.open(args.pdf)
    name = os.path.splitext(os.path.basename(args.pdf))[0]          # EmberWings-2025-02
    m = re.search(r"(\d{4})-0?(\d+)$", name)
    args.url = args.url or "/file/emberwings/%s.html" % name
    args.out = args.out or "site/content/extra/%s.html" % name.lower()
    args.img_url = args.img_url or "/file/emberwings/%s" % name
    args.img_dir = args.img_dir or "site/static" + args.img_url
    args.title = args.title or ("EmberWings %s/%s" % m.groups() if m else name)
    args.description = args.description or "%s: the quarterly magazine about Firebird" % args.title
    if not args.toc:
        links = [len([l for l in p.get_links() if l.get("page") is not None and not l.get("uri")]) for p in doc]
        args.toc = links.index(max(links)) + 1 if max(links) >= 5 else 0
    full = auto_full(doc, args.toc) if args.full == "auto" else {int(x) for x in args.full.split(",") if x}
    print("%s: contents page %s, pages as pictures %s" % (name, args.toc, sorted(full)))
    standard = Path(__file__).resolve().parent / "emberwings" / "corrections" / (name + ".toml")
    if standard.exists() and (not corrections or Path(corrections).resolve() != standard):
        raise ValueError(f"{name} requires --corrections {standard}")
    findings = [] if diagnostics else None
    prepared, fonts = {}, {}
    changes = read_corrections(Path(corrections), digest) if corrections else {}
    # Validate fonts and overrides before clearing the image directory.
    for number in changes:
        if number > len(doc) or number in full:
            raise ValueError(f"page {number}: missing or image-only page, unused corrections")
    for number, p in enumerate(doc, 1):
        if number in full:
            continue
        page = Page(p)
        layout = page_layout(page, number, fonts)
        if diagnostics or number in changes:
            review_footer(page, number, layout, changes.get(number, {}), findings)
        prepared[number] = page, layout
    if os.path.isdir(args.img_dir):
        for f in os.listdir(args.img_dir):
            os.remove(os.path.join(args.img_dir, f))
    os.makedirs(args.img_dir, exist_ok=True)
    toc = {}
    if args.toc:
        tp = doc[args.toc - 1]
        words = tp.get_text("words")
        for l in tp.get_links():
            if l.get("page") is None or l.get("uri"):
                continue
            r = fitz.Rect(l["from"])
            label = " ".join(w[4] for w in words if fitz.Rect(w[:4]).intersects(r) and
                             abs((w[1] + w[3]) / 2 - (r.y0 + r.y1) / 2) < 5)
            toc[l["page"]] = (toc.get(l["page"], "") + " " + clean(label)).strip()
    els, counter = [], [0]
    for i, p in enumerate(doc):
        pno = i + 1
        if pno in full:
            counter[0] += 1
            src, r = render_image(p, p.rect, args.img_dir, args.img_url, "page", pno)
            links = []
            for l in p.get_links():
                lr = fitz.Rect(l["from"])
                href = l.get("uri") or ("@@PAGE%d@@" % l["page"] if l.get("page") is not None else None)
                if href:
                    links.append((href, lr.x0 / r.width, lr.y0 / r.height, lr.width / r.width, lr.height / r.height))
            els.append(dict(kind="img", src=src, bbox=tuple(r), x0=0, pno=pno, box=(), size=0, full=True,
                            links=links))
            continue
        page, layout = prepared.pop(pno)
        pe = page_elements(page, pno, args.img_dir, args.img_url, counter, layout)
        # A big title in two text blocks is one title.
        k = 0
        while k < len(pe) - 1:
            a, b = pe[k], pe[k + 1]
            if a["kind"] == b["kind"] == "h1" and b["bbox"][1] - a["bbox"][3] < a["size"]:
                a["text"] += " " + b["text"]
                a["bbox"] = (a["bbox"][0], a["bbox"][1], b["bbox"][2], b["bbox"][3])
                del pe[k + 1]
            else:
                k += 1
        # With a contents page, only the articles it lists are top level; other big titles are sections.
        if toc:
            first = True
            for e in pe:
                if e["kind"] == "h1":
                    if i not in toc or not first:
                        e["kind"] = "h2"
                    first = False
        if i in toc and not any(e["kind"] == "h1" for e in pe):
            pe.insert(0, dict(kind="h1", text=esc(toc[i]), bbox=(LEFT, 0, RIGHT, 0), x0=LEFT,
                              pno=pno, box=(), size=24,
                              navigation_only=" ".join(toc[i].split()).casefold() == "wisdom of the elders"))
        # Keep the opening pictures above the title, with one TOC target for the group.
        k = 0
        while k < len(pe) and pe[k]["kind"] == "img" and not pe[k].get("float_side"):
            k += 1
        if 0 < k < len(pe) and pe[k]["kind"] == "h1":
            pe[k]["leading_images"] = pe[:k]
            del pe[:k]
        for e in pe:
            if e["kind"] == "h1" and i in toc:
                e["menu"] = toc[i]
        els.extend(pe)
    els = merge(els)

    used = {}

    def anchors(e):
        base = re.sub(r"<[^>]+>", "", e.get("text", ""))
        slug = re.sub(r"[^a-z0-9]+", "-", html.unescape(base).lower()).strip("-")[:50] or "s"
        used[slug] = used.get(slug, 0) + 1
        e["id"] = slug if used[slug] == 1 else "%s-%d" % (slug, used[slug])
        return e["id"]

    body, stack, in_list = [], [], False
    for e in els:
        chain = e.get("box", ())
        if e.get("image_text_row"):
            prefix = (e["image_text_row"],)
            if e["kind"] != "img":
                prefix += (("image-text-content",),)
            chain = chain + prefix
        if e.get("column_row"):
            chain = (e["column_row"],) + chain
        if e["kind"] != "li" and in_list:
            body.append("</ul>")
            in_list = False
        # close boxes that end, open new ones
        n = 0
        while n < len(stack) and n < len(chain) and stack[n] == chain[n]:
            n += 1
        if in_list and len(stack) != n:
            body.append("</ul>")
            in_list = False
        while len(stack) > n:
            stack.pop()
            body.append("</div>")
        for b in chain[n:]:
            cls, st = box_style(b)
            body.append('<div class="%s" style="%s">' % (cls, st))
            stack.append(b)
        if e["kind"] == "li" and not in_list:
            st = "margin-left:%.0fpx;" % indent(e) if indent(e) > 30 else ""
            if re.match(r"(<[^>]+>)*\s*(\d+|[a-z])[.)]\s", e["html"]):
                st += "list-style:none;"   # the text already has the number
            body.append('<ul style="%s">' % st)
            in_list = True
        if e.get("full"):
            body.append('<div class="ew-page"><img src="%s" alt="Page %d" loading="lazy">' % (e["src"], e["pno"]))
            for href, x, y, w, h in e["links"]:
                body.append('<a href="%s" style="left:%.2f%%;top:%.2f%%;width:%.2f%%;height:%.2f%%"></a>'
                            % (html.escape(magazine_url(href)), x * 100, y * 100, w * 100, h * 100))
            body.append("</div>")
        else:
            body.append(element_html(e, anchors))
    if in_list:
        body.append("</ul>")
    body.extend("</div>" for _ in stack)

    page_ids = {}
    for e in els:
        if e["kind"] == "h1" and "id" in e:
            page_ids.setdefault(e["pno"] - 1, e["id"])
    body = [re.sub(r"@@PAGE(\d+)@@", lambda m: "#" + page_ids.get(int(m.group(1)), ""), x) for x in body]

    # Menu: articles (h1) with their sections (h2).
    menu, open_sub = [], False
    for e in els:
        if e["kind"] == "h1":
            if open_sub:
                menu.append("</ul></li>")
            label = esc(e.get("menu") or html.unescape(re.sub(r"<[^>]+>", "", e["text"])))
            menu.append('<li class="ew-art"><a href="#%s">%s</a><ul>' % (e["id"], label))
            open_sub = True
        elif e["kind"] == "h2" and open_sub:
            label = html.unescape(re.sub(r"<[^>]+>", "", e["text"])).strip()
            label = esc(label if len(label) < 70 else label[:67] + "...")
            menu.append('<li><a href="#%s">%s</a></li>' % (e["id"], label))
    if open_sub:
        menu.append("</ul></li>")

    title = args.title
    pdf_url = args.url[:-5] + ".pdf"
    fm = "\n".join([
        "---",
        'title: "Firebird: %s"' % title,
        'html_title: "Firebird: %s"' % title,
        'description: "%s"' % args.description,
        'og_title: "%s"' % title,
        'og_site_name: "%s"' % title,
        'source_url: ""',
        'url: "%s"' % args.url,
        "---",
    ])
    page = TEMPLATE % dict(fm=fm, url=args.url, title=esc(title), pdf=pdf_url,
                           menu="\n".join(menu), body="\n".join(body))
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    for number, edits in changes.items():
        for uid, entry in edits.items():
            print(f"{name} page {number} {uid}: applied {entry['action']}")
    if diagnostics:
        write_diagnostics(doc, Path(diagnostics), name, digest, findings, fonts)
    print("wrote %s (%d bytes), %d images" % (args.out, len(page), len(os.listdir(args.img_dir))))


TEMPLATE = """%(fm)s
<!-- Generated by tools/pdf_magazine.py from %(pdf)s. Do not edit; run the tool again. -->
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bitter:wght@300;700&family=Lato:ital,wght@0,400;0,700;1,400&display=swap">
<link rel="stylesheet" href="/emberwings/magazine-v1.css">
<section class="ew ew-nojs">
<nav class="ew-nav" aria-label="Contents">
<p class="ew-issue">%(title)s</p>
<a class="ew-pdf" href="%(pdf)s">Download PDF</a>
<ul>
%(menu)s
</ul>
</nav>
<article class="ew-main">
%(body)s
</article>
</section>
<script defer src="/emberwings/magazine-v1.js"></script>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", nargs="+")
    ap.add_argument("--url", help="default /file/emberwings/<PDF name>.html")
    ap.add_argument("--out", help="default site/content/extra/<pdf name>.html")
    ap.add_argument("--img-dir", help="default site/static/file/emberwings/<PDF name>")
    ap.add_argument("--img-url", help="default /file/emberwings/<PDF name>")
    ap.add_argument("--full", default="auto", help="page numbers, or auto")
    ap.add_argument("--toc", type=int, default=0, help="contents page; default: the page with most links")
    ap.add_argument("--title", help="default EmberWings YYYY/N")
    ap.add_argument("--description")
    ap.add_argument("--diagnostics", type=Path, help="write a private page-ending report here")
    ap.add_argument("--corrections", type=Path, help="apply the editor's PDF-bound TOML file")
    a = ap.parse_args()
    if (a.diagnostics or a.corrections) and len(a.pdf) != 1:
        ap.error("diagnostics and corrections require exactly one input PDF")
    for pdf in a.pdf:
        try:
            build(argparse.Namespace(**dict(vars(a), pdf=pdf)))
        except (ValueError, OSError) as exc:
            ap.error(str(exc))
