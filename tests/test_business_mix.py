import json
import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.fspath(ROOT / "脚本"))
import render_business_mix as mix


class RevenueMixTests(unittest.TestCase):
    def setUp(self):
        self.sample = json.loads((ROOT / "examples/demo/business-mix.json").read_text("utf8"))

    def test_example_reconciles_with_synthetic_company(self):
        import csv
        with (ROOT / "examples/demo/原表.csv").open(encoding="utf-8-sig", newline="") as f:
            latest = list(csv.DictReader(f))[-1]
        self.assertEqual(Decimal(self.sample["total"]), Decimal(latest["收入万元"]))
        md = mix.render_md(self.sample)
        self.assertIn("100.0%", md)
        self.assertIn("未单列", md)
        self.assertEqual(mix.from_md("\n".join(md.splitlines()[1:-1]))["items"][1]["amount"], None)

    def test_display_precision_and_tamper_detection(self):
        d = dict(self.sample, total="100.125", items=[
            {"name": "滤芯", "amount": "99.123499"},
            {"name": "小额", "amount": "0.0002018349"},
        ])
        md = mix.render_md(d)
        self.assertIn("99.12", md)
        self.assertIn("不足0.01", md)
        self.assertIn("99.123499", md)
        with self.assertRaises(ValueError):
            mix.from_md("\n".join(md.splitlines()[1:-1]).replace("99.12 |", "99.13 |"))
        self.assertIn("原披露精度：99.123499", mix.render_html(d))

    def test_overlap_invalid_source_and_missing_denominator(self):
        with self.assertRaises(ValueError):
            mix.render_md(dict(self.sample, total="100"))
        with self.assertRaises(ValueError):
            mix.render_md(dict(self.sample, source="file:///dummy"))
        missing = dict(self.sample, total=None)
        self.assertNotIn("<svg", mix.render_html(missing))
        self.assertIn("不作估算", mix.render_md(missing))

    def test_readme_graphics_share_numbers_and_have_no_external_content(self):
        for file in ("gross-profit.svg", "gross-profit.zh.svg"):
            root = ET.parse(ROOT / "examples/demo" / file).getroot()
            strings = " ".join(root.itertext())
            for amount in ("3.00", "+0.60", "−1.20", "2.40", "−20%"):
                self.assertIn(amount, strings)
            self.assertIn("title desc", root.attrib["aria-labelledby"])
            for node in root.iter():
                self.assertNotIn(node.tag.split("}")[-1], {"script", "image", "foreignObject"})
                self.assertNotIn("href", node.attrib)


if __name__ == "__main__":
    unittest.main()
