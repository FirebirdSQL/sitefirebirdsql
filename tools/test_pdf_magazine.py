"""Run with the converter's Python environment: python tools/test_pdf_magazine.py."""
import hashlib
import json
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pymupdf as fitz

from pdf_magazine import (RIGHT, Page, body_text_lines, build, line_id, magazine_url, merge,
                          page_layout, review_footer)

OUTER = (30, 20, 550, 690, None, None)
INNER = (40, 30, 280, 680, "#ffffff", None)
COLUMNS = ("columns", 1, INNER, (300, 30, 540, 680, "#ffffff", None))
GRID = ("image-text", 1, (380, 40, 500, 140), "right", 120, 10, False, False)


class FooterReviewTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pdf = self.root / "sample.pdf"
        self.report = self.root / "report"
        self.file = self.root / "edits.toml"
        with fitz.open() as doc:
            p = doc.new_page(width=612, height=792)
            p.insert_text((38, 730), "Previous paragraph.")
            p.insert_text((38, 761), "Clipped glyphs p g y ......", fontsize=12)
            p.insert_text((38, 779), "Hidden prose")
            p.insert_text((305, 782), "1")
            p.draw_rect((0, 762, 612, 792), fill=(1, 1, 1), color=None)
            p = doc.new_page(width=612, height=792)
            p.insert_text((38, 45), "continues here.")
            p.insert_text((38, 761), "check this repeated phrase")
            p = doc.new_page(width=612, height=792)
            p.insert_text((38, 45), "this repeated phrase starts again.")
            p.insert_text((38, 765), ".............")
            doc.save(self.pdf)
        self.header = f'pdf_sha256 = "{hashlib.sha256(self.pdf.read_bytes()).hexdigest()}"\n'
        self.original = self.convert()
        self.rows = json.loads((self.report / "findings.json").read_text())["findings"]

    def convert(self, corrections=None, diagnostics=True):
        out = self.root / "sample.html"
        with redirect_stdout(StringIO()):
            build(Namespace(pdf=str(self.pdf), out=str(out), img_dir=str(self.root / "images"),
                            url=None, img_url=None, title=None, description=None, toc=0, full="",
                            corrections=corrections, diagnostics=self.report if diagnostics else None))
        return out.read_text(encoding="utf-8")

    def entry(self, n, action, **fields):
        row = self.rows[n]
        values = dict(page=row["page"], id=row["id"], expected=row["text"], action=action)
        values.update(fields)
        return "[[correction]]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in values.items())

    def apply(self, entries):
        self.file.write_text(self.header + entries, encoding="utf-8")
        return self.convert(self.file)

    def test_findings_and_no_output_change(self):
        self.assertEqual(self.original, self.convert(diagnostics=False))
        mixed, hidden, repeated, dots = self.rows
        self.assertTrue(mixed["overlap"] and mixed["included"])
        self.assertIn("mixed dot padding", mixed["flags"])
        self.assertEqual(mixed["previous"], "Previous paragraph.")
        self.assertIn("block starts", hidden["reason"])
        self.assertFalse(hidden["included"])
        self.assertIn("possible next-page repetition", repeated["flags"])
        self.assertIn("dot padding", dots["flags"])
        self.assertFalse(dots["included"])
        self.assertEqual(len(list(self.report.glob("*.png"))), 4)

    def test_operations_before_page_join(self):
        self.assertIn("Hidden prose", self.apply(self.entry(1, "keep")))
        self.assertNotIn("Clipped glyphs", self.apply(self.entry(0, "drop")))
        text = self.apply(self.entry(1, "replace", text="A <b> & B"))
        self.assertIn("A &lt;b&gt; &amp; B continues here.", text)
        self.assertNotIn("Hidden prose", text)

    def test_preserve_link_and_style(self):
        with fitz.open() as doc:
            p = doc.new_page(width=612, height=792)
            p.insert_text((38, 761), "Linked text", fontname="heit")
            p.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(36, 745, 110, 766),
                           "uri": "https://firebirdsql.org/en/donate"})
            doc.save(self.pdf)
        self.header = f'pdf_sha256 = "{hashlib.sha256(self.pdf.read_bytes()).hexdigest()}"\n'
        self.convert()
        self.rows = json.loads((self.report / "findings.json").read_text())["findings"]
        text = self.apply(self.entry(0, "replace", text="New <title>"))
        self.assertIn('<a href="/en/donate/"><em>New &lt;title&gt;</em></a>', text)

    def test_registered_file_required(self):
        registered = self.root / "emberwings/corrections/sample.toml"
        registered.parent.mkdir(parents=True)
        registered.write_text(self.header + self.entry(1, "keep"), encoding="utf-8")
        with patch("pdf_magazine.__file__", str(self.root / "pdf_magazine.py")):
            with self.assertRaisesRegex(ValueError, "requires --corrections"):
                self.convert()
            self.assertIn("Hidden prose", self.convert(registered, diagnostics=False))

    def test_invalid_edits_preserve_existing_output(self):
        keep = self.entry(1, "keep")
        sentinel = self.root / "images" / "existing"
        sentinel.touch()
        for value in ("[invalid", "", keep + keep, keep + self.entry(1, "drop"),
                      self.entry(1, "unknown"), self.entry(1, "replace"), self.entry(1, "keep", text="x"),
                      self.entry(1, "drop", page=True), self.entry(1, "drop", page=99),
                      self.entry(1, "keep", expected="other"), self.entry(1, "keep", id="0"*24),
                      self.entry(0, "replace", text="@@PAGE1@@"), self.entry(0, "replace", text="a\nb")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.apply(value)
        self.header = 'pdf_sha256 = "' + "0"*64 + '"\n'
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.apply(keep)
        self.assertTrue(sentinel.exists())

    def test_ambiguous_and_protected_lines(self):
        with fitz.open(self.pdf) as doc:
            page = Page(doc[0])
            blocks, images, tables, regions = page_layout(page, 1)
            block = blocks[0]
            line = block["lines"][0]
            def attempt(lines):
                uid = line_id(1, lines[0])
                edit = dict(expected="".join(s["text"] for s in lines[0]["spans"]), action="replace", text="new")
                review_footer(page, 1, ([dict(block, lines=lines)], images, tables, regions), {uid: edit}, None)

            with self.assertRaisesRegex(ValueError, "ambiguous"):
                attempt([line, line])
            self.assertNotEqual(line_id(1, line), line_id(1, dict(line, bbox=(38, 720, 190, 735))))
            span = line["spans"][0]
            for spans in ([span, span], [dict(span, font="Courier")], [dict(span, reference=True)]):
                with self.assertRaisesRegex(ValueError, "unsafe"):
                    attempt([dict(line, spans=spans)])


class MagazineUrlTest(unittest.TestCase):
    def test_website_pages(self):
        for origin in ("http://www.firebirdsql.org", "https://firebirdsql.org",
                       "//firebirdsql.org", "HTTPS://WWW.FirebirdSQL.org"):
            for path, target in [
                ("", "/"), ("/", "/"), ("/en/start/", "/"), ("/en/", "/"),
                ("/donate", "/en/donate/"), ("/en/donate", "/en/donate/"),
                ("/shop", "/en/shop/"), ("/certification", "/en/certification/"),
                ("/firebird-foundation/", "/en/firebird-foundation/"),
                ("/en/jdbc-driver/", "/en/jdbc-driver/"),
                ("/en/firebird-4-0", "/en/firebird-4-0/"),
                ("/en/news/new-release", "/en/news/new-release/"),
                ("/en/community-news/beta/", "/en/community-news/beta/"),
                ("/writing-custom-providers-for-firebird", "/writing-custom-providers-for-firebird/"),
                ("/en/donate?a=%2F&b=2#A?B", "/en/donate/?a=%2F&b=2#A?B"),
                ("/en/donate?#", "/en/donate/?#"),
            ]:
                with self.subTest(origin=origin, path=path):
                    self.assertEqual(magazine_url(origin + path), target)
                    self.assertEqual(magazine_url(target), target)

    def test_preserved_links(self):
        for uri in [
            "#part", "/en/donate/", "/donate", "relative/path", "mailto:user@firebirdsql.org",
            "ftp://firebirdsql.org/en/donate", "//store.firebirdsql.org/en/donate",
            "https://example.org/en/donate", "https://firebirdsql.org.example.org/en/donate",
            "//notfirebirdsql.org/", "//firebirdsql.org@other.org/", "//user@firebirdsql.org/",
            "//firebirdsql.org:8080/", "https://[broken/", "//firebirdsql.org//other.org/",
            "//firebirdsql.org/file/documentation/html/en/manual.html#part",
            "//firebirdsql.org/file/emberwings/issue.pdf", "//firebirdsql.org/img/example.jpg",
            "//firebirdsql.org/en/news/archive.zip", "//firebirdsql.org/downloads/file",
            "//firebirdsql.org/unknown", "//firebirdsql.org/en/unknown",
            "https://firebirdsql.org/migrating-from-firebird-to-postgresql-what-can-go-wrong",
            "https://firebirdsql.org/migration-von-firebird-zu-postgresql-was-kann-schiefgehen",
            "https://firebirdsql.org/pt/migrating-from-firebird-to-postgresql-what-can-go-wrong",
        ]:
            with self.subTest(uri=uri):
                self.assertEqual(magazine_url(uri), uri)

    def test_inline_and_overlay(self):
        with TemporaryDirectory() as tmp:
            pdf = Path(tmp, "sample.pdf")
            out = pdf.with_suffix(".html")
            with fitz.open() as doc:
                for _ in range(2):
                    page = doc.new_page(width=400, height=400)
                    page.insert_text((40, 65), "Support")
                    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(40, 40, 120, 80),
                                      "uri": "https://firebirdsql.org/donate?a=1&b=2#top"})
                doc.save(pdf)
            build(Namespace(pdf=str(pdf), out=str(out), img_dir=str(Path(tmp, "images")),
                            url=None, img_url=None, title=None, description=None, toc=0, full="1"))
            text = out.read_text(encoding="utf-8")
            link = '<a href="/en/donate/?a=1&amp;b=2#top"'
            self.assertIn(link + '>Support</a>', text)
            self.assertIn(link + ' style="left:10.00%;top:10.00%;width:20.00%;height:10.00%"></a>', text)


class FooterLineTest(unittest.TestCase):
    @staticmethod
    def line(y, text="continued prose", left=37.5, right=574.5, size=11.25):
        return dict(dir=(1, 0), bbox=(left, y - 0.987 * size, right, y + 0.213 * size),
                    spans=[dict(origin=(left, y), size=size, text=text)])

    def test_wrapped_line_overlapping_footer(self):
        first = self.line(747)
        last = self.line(762.75)
        self.assertEqual(body_text_lines([first, last]), [first, last])

    def test_baseline_limits(self):
        for y in (700, 762.1, 762.11, 764, 764.01):
            with self.subTest(y=y):
                last = self.line(y)
                first = self.line(y - 15.75)
                self.assertEqual(body_text_lines([last]), [last] if y <= 762.1 else [])
                self.assertEqual(body_text_lines([first, last]), [first, last] if y <= 764 else [first])

    def test_footer_and_detached_fragments(self):
        for line in (self.line(782.25, "27", 301, 311), self.line(773.25, "(", 118, 123),
                     self.line(771, "i", 69, 73), self.line(771, "b l", 64, 85),
                     self.line(774, "$", 68, 77), self.line(762.75)):
            with self.subTest(line=line):
                self.assertEqual(body_text_lines([line]), [])

    def test_only_justified_continuations_get_extra_room(self):
        first = self.line(747)
        for last in (self.line(763.5, "." * 81, right=295, size=15),
                     self.line(762.75, "." * 150), self.line(762.75, "b l", right=58),
                     self.line(762.75, left=60), self.line(762.75, size=12),
                     dict(self.line(762.75), dir=(0, 1))):
            with self.subTest(last=last):
                self.assertEqual(body_text_lines([first, last]), [first])
        for prev in (self.line(730), self.line(747, right=300)):
            self.assertEqual(body_text_lines([prev, self.line(762.75)]), [prev])


class ListContinuationTest(unittest.TestCase):
    def check_join(self, expected, end_x, box=(), **layout):
        common = dict(pno=1, box=box, x0=52, size=15, **layout)
        item = dict(common, kind="li", html="Some", end="Some", y1=80, end_x=end_x)
        paragraph = dict(common, kind="p", html="text.", end="text.", y1=103,
                         end_x=90, bbox=(52, 84, 90, 103))
        result = merge([item, paragraph])
        self.assertEqual([(e["kind"], e["html"]) for e in result],
                         [("li", "Some text.")] if expected else [("li", "Some"), ("p", "text.")])

    def test_page_and_innermost_box(self):
        for offset in (-5, -4, 0, 4, 5):
            with self.subTest(offset=offset):
                self.check_join(abs(offset) <= 4, RIGHT + offset)
                self.check_join(abs(offset) <= 4, 280 + offset, (OUTER, INNER))
        self.check_join(False, 550, (OUTER, INNER))
        self.check_join(True, 280, (INNER,), column_row=COLUMNS)
        self.check_join(False, RIGHT, column_row=COLUMNS)

    def test_layout_wrappers(self):
        for wrapper in (("columns",), ("image-text-content",), COLUMNS, GRID):
            with self.subTest(wrapper=wrapper):
                self.check_join(False, RIGHT, (wrapper,))
                self.check_join(False, 550, (OUTER, wrapper))
                self.check_join(True, 370, (wrapper,), image_text_right=370)
                self.check_join(False, RIGHT, (wrapper,), image_text_right=370)
        self.check_join(True, 280, (COLUMNS, INNER))

    def test_grid_requires_text_boundary(self):
        self.check_join(True, 370, (OUTER,), image_text_row=GRID, image_text_right=370)
        self.check_join(False, 550, (OUTER,), image_text_row=GRID, image_text_right=370)
        self.check_join(False, 550, (OUTER,), image_text_row=GRID)
        self.check_join(False, RIGHT, image_text_row=GRID)
        self.check_join(True, 370, (GRID, ("image-text-content",)), image_text_right=370)

    def test_unreliable_geometry(self):
        for edge in (None, "550", float("nan"), float("inf"), 52):
            with self.subTest(edge=edge):
                self.check_join(False, 550, (OUTER,), image_text_right=edge)
        for box in ((), ("unknown", 1, 550, 690, None, None),
                    (550, 20, 550, 690, None, None), (30, 690, 550, 20, None, None)):
            with self.subTest(box=box):
                self.check_join(False, 550, (box,))


if __name__ == "__main__":
    unittest.main()
