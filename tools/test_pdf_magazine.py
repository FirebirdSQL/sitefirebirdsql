"""Run with the converter's Python environment: python tools/test_pdf_magazine.py."""
import unittest

from pdf_magazine import RIGHT, merge

OUTER = (30, 20, 550, 690, None, None)
INNER = (40, 30, 280, 680, "#ffffff", None)
COLUMNS = ("columns", 1, INNER, (300, 30, 540, 680, "#ffffff", None))
GRID = ("image-text", 1, (380, 40, 500, 140), "right", 120, 10, False, False)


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
