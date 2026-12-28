import json
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "travel-reimbursement-cn"
sys.path.insert(0, str(SKILL / "scripts"))
import claim


class ClaimTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((SKILL / "assets/example.json").read_text(encoding="utf-8"))
        self.rows = self.data["invoices"]
        self.hotel = next(row for row in self.rows if row["category"] == "住宿费")

    def test_example(self):
        report = claim.check(self.data)
        self.assertEqual((report["count"], report["days"], report["nights"]), (6, 3, 2))
        self.assertEqual(report["categories"]["车船费"], "420.00")
        self.assertEqual(report["subtotal"], "992.65")
        self.assertEqual(report["allowance"], "540.00")
        self.assertEqual(report["total"], "1532.65")
        self.assertEqual(report["uppercase"], "壹仟伍佰叁拾贰元陆角伍分")
        self.assertEqual(report["warnings"], [])

    def test_same_day_and_explicit_zero_rate(self):
        trip = dict(self.data, end=self.data["start"], invoices=self.rows[:1], rate="0")
        report = claim.check(trip)
        self.assertEqual(report["days"], 1)
        self.assertEqual(report["total"], "210.00")
        self.assertIsNone(report["nights"])
        self.assertEqual(claim.check(dict(trip, rate="9.01"))["total"], "219.01")

    def test_required_fields_have_no_fallback(self):
        for field in ("traveler", "start", "end", "rate", "invoices"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                claim.check({k: v for k, v in self.data.items() if k != field})
        for field in ("number", "amount", "category"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                claim.check(dict(self.data, invoices=[{k: v for k, v in self.rows[0].items() if k != field}]))

    def test_issue_date_and_unknown_field(self):
        self.assertTrue(claim.check(dict(self.data, issued="2026-05-09"))["warnings"])
        self.rows[0]["exclude"] = True
        with self.assertRaises(ValueError):
            claim.check(self.data)

    def test_invalid_dates(self):
        for end in ("2026-05-10", "2026-06-31", "2026-5-13"):
            with self.subTest(end=end), self.assertRaises(ValueError):
                claim.check(dict(self.data, end=end))
        self.rows[0]["date"] = "2026-02-29"
        with self.assertRaises(ValueError):
            claim.check(self.data)

    def test_outside_invoice_warns_and_counts(self):
        self.rows[0]["date"] = "2026-05-10"
        report = claim.check(self.data)
        self.assertTrue(report["warnings"])
        self.assertEqual(report["subtotal"], "992.65")

    def test_duplicate_number_or_file(self):
        self.rows[0].update(number="TEST-01", file="demo.pdf")
        self.rows[1]["number"] = "ｔｅｓｔ -０１"
        with self.assertRaisesRegex(ValueError, "票号重复"):
            claim.check(self.data)
        self.rows[1].update(number="TEST-02", file="./demo.pdf")
        with self.assertRaisesRegex(ValueError, "附件重复"):
            claim.check(self.data)

    def test_invalid_money(self):
        for value in ("-1", "0.001", "1,000", "1e2", None, True):
            with self.subTest(rate=value), self.assertRaises(ValueError):
                claim.check(dict(self.data, rate=value))
        for value in ("0", "-1", "0.001", "99999999.99"):
            self.rows[0]["amount"] = value
            with self.subTest(amount=value), self.assertRaises(ValueError):
                claim.check(self.data)

    def test_uppercase(self):
        for fen, expected in [(0, "零元整"), (5, "零元伍分"), (110, "壹元壹角整"),
                              (1000105, "壹万零壹元零伍分")]:
            with self.subTest(fen=fen):
                self.assertEqual(claim.upper(fen), expected)

    def test_partial_hotel_nights_are_not_inferred(self):
        self.rows.append(dict(self.hotel, number="HOTEL-2", nights=1))
        self.assertEqual(claim.check(self.data)["nights"], 3)
        del self.hotel["nights"]
        report = claim.check(self.data)
        self.assertIsNone(report["nights"])
        self.assertTrue(report["warnings"])
        for nights in (0, -1, True, 1.5):
            self.hotel["nights"] = nights
            with self.subTest(nights=nights), self.assertRaises(ValueError):
                claim.check(self.data)

    @unittest.skipUnless((SKILL / "scripts/documents.py").is_file() and
                         find_spec("pymupdf") and find_spec("reportlab"), "PDF support unavailable")
    def test_build(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result"
            subprocess.run([sys.executable, "-B", "scripts/claim.py", "build", "assets/example.json",
                            "--out", str(out)], cwd=SKILL, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(json.loads((out / "summary.json").read_text(encoding="utf-8")),
                             claim.check(self.data))
            with pymupdf.open(out / "form.pdf") as pdf:
                self.assertEqual(pdf.page_count, 1)
