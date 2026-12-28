"""Generated test pages are explicitly marked as samples and stay in a temporary folder."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from importlib.util import find_spec

SKILL = Path(__file__).resolve().parents[1] / "skills" / "travel-reimbursement-cn"
sys.path.insert(0, str(SKILL / "scripts"))
from claim import check


@unittest.skipUnless(find_spec("pymupdf") and find_spec("reportlab"), "Install optional PDF dependencies")
class PacketTests(unittest.TestCase):
    def setUp(self):
        import pymupdf as pdf
        from documents import build
        self.pdf = pdf
        self.build = build
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.input = self.root / "input"
        self.input.mkdir()
        self.data = json.loads((SKILL / "assets/example.json").read_text(encoding="utf-8"))
        self.rows = self.data["invoices"] = self.data["invoices"][:2]
        for i, row in enumerate(self.rows):
            with pdf.open() as doc:
                row["file"] = f"example{i}.pdf"
                for j in range(i + 1):
                    pg = doc.new_page(width=560 if i else 350, height=350 if i else 560)
                    pg.insert_text((40, 45), f"TEST ONLY / sample-{i}-{j}")
                doc.save(self.input / row["file"])

    def test_pages_and_totals(self):
        r = check(self.data)
        self.build(self.root, r, self.rows, self.input)
        self.assertEqual((r["count"], r["attachment_pages"], r["packet_sheets"]), (2, 3, 3))
        with self.pdf.open(self.root / "packet.pdf") as doc:
            self.assertEqual(len(doc), 3)
            self.assertNotIn("TEST ONLY", doc[0].get_text())
            self.assertIn("sample-0-0", doc[1].get_text())
            self.assertIn("sample-1-0", doc[1].get_text())
            self.assertIn("sample-1-1", doc[2].get_text())

    def test_same_input_different_name(self):
        (self.input / self.rows[1]["file"]).write_bytes((self.input / self.rows[0]["file"]).read_bytes())
        with self.assertRaisesRegex(ValueError, "内容相同"):
            self.build(self.root, check(self.data), self.rows, self.input)

    def test_traversal(self):
        for p in ("../outside.pdf", "/outside.pdf", "d:/outside.pdf", "dir/../../outside.pdf"):
            self.rows[0]["file"] = p
            with self.assertRaises(ValueError):
                check(self.data)

    def test_date_and_currency_uppercase(self):
        d = dict(self.data, start="2024-02-28", end="2024-03-01", rate="3220.01")
        report = check(d)
        self.assertEqual(report["days"], 3)
        self.assertEqual(report["uppercase"], "壹万零捌拾元零叁分")

    def test_number_mismatch(self):
        with self.pdf.open() as doc:
            page = doc.new_page()
            page.insert_text((20, 60), "TEST ONLY 29000000000000000001")
            doc.save(self.input / "mismatch.pdf")
        self.rows[0]["file"] = "mismatch.pdf"
        with self.assertRaisesRegex(ValueError, "票号"):
            self.build(self.root, check(self.data), self.rows, self.input)
