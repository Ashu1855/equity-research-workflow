import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/demo"
sys.path.insert(0, str(ROOT / "脚本"))
import check_depth_spec as depth
import demo
import v7
import v7_review as review


def run(script, *args, code=0):
    result = subprocess.run([sys.executable, "-X", "utf8", ROOT / "脚本" / script, *args],
                            cwd=DEMO, capture_output=True, encoding="utf8")
    if result.returncode != code:
        raise AssertionError(result.stderr or result.stdout)
    return result.stdout


class Workflow(unittest.TestCase):
    def test_init_preserves_existing_work(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            (root / "模板").mkdir()
            for src in v7.TEMPLATES:
                (root / src).write_bytes((ROOT / src).read_bytes())
            result = v7.init_company("练习厂 001", root)
            folder = root / "private/练习厂 001"
            self.assertEqual(result["directory"], "private/练习厂 001")
            for src, name in v7.TEMPLATES.items():
                self.assertEqual((folder / name).read_bytes(), (ROOT / src).read_bytes())
            draft = folder / "深度分析.md"
            draft.write_text("已撰写", "utf8")
            with self.assertRaises(ValueError):
                v7.init_company("练习厂 001", root)
            self.assertEqual(draft.read_text("utf8"), "已撰写")

    def test_init_rejects_paths(self):
        for name in ("", ".", "..", "../目录", r"..\目录", "C:目录", "nul.md", "公司."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                v7.init_company(name)

    def test_install(self):
        status = json.loads(run("v7.py", "doctor"))
        self.assertEqual(status["missing"], [])
        self.assertEqual(len(status["lenses"]), 8)

    def test_plan(self):
        plan = json.loads(run("v7.py", "plan", "练习厂", "--lens", "制造"))
        self.assertEqual(list(plan["questions"]), ["制造"])
        self.assertEqual(len(plan["steps"]), 8)
        run("v7.py", "plan", "练习厂", "--lens", "未知", code=2)

    def test_routes(self):
        for mode, ids in {"research": "1234578", "product": "13457", "audit": "17",
                          "replay": "1267", "valuation": "1267", "update": "123457", "qa": ""}.items():
            with self.subTest(mode=mode):
                plan = json.loads(run("v7.py", "plan", "练习厂", "--mode", mode))
                self.assertEqual(plan["steps"], [v7.skill(int(i)) for i in ids])
                self.assertEqual(bool(plan["questions"]), "5" in ids)
        run("v7.py", "plan", "练习厂", "--mode", "audit", "--lens", "制造", code=2)

    def test_example(self):
        self.assertEqual(run("demo.py").strip(), (DEMO / "专题研究.md").read_text("utf8").strip())
        self.assertIn("60.000", demo.render())

    def test_accounting(self):
        self.assertEqual(v7.reconcile(["0"], ["-10050"], "-1.01", scale=10000)["rounded"], "-1.01")
        with self.assertRaises(ValueError):
            v7.reconcile(["未知"], ["1"], "1")
        with self.assertRaises(ValueError):
            v7.reconcile(["1", "2"], ["1"], "1")

    def test_residual(self):
        out = run("v7.py", "reconcile", "--before", "1000", "--after", "1080",
                  "--reported", "80.000", "--effects", "200", "-110", code=1)
        self.assertEqual(json.loads(out)["residual"], "-10")

    def test_history(self):
        file = DEMO / "深度输入清单.md"
        first = review.history(file, "2026-03-31")
        self.assertEqual(first["due"], ["A1"])
        self.assertEqual(len(first["events"]), 1)
        last = json.loads(run("v7.py", "followup", file, "--as-of", "2026-04-02"))
        self.assertEqual(last["withdrawn"], ["A1"])
        self.assertEqual(last["active"], ["B1"])
        self.assertEqual(last["event_based"], ["B1"])
        self.assertFalse(first["event_based"])
        self.assertFalse(last["due"])

    def test_duplicate(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            file = Path(tmp) / "duplicate.md"
            file.write_text((DEMO / "深度输入清单.md").read_text("utf8") * 2, "utf8")
            with self.assertRaises(ValueError):
                review.history(file, "2026-04-03")

    def test_depth(self):
        # 单独测试没有配套市场模型的短稿，避免同目录完整案例影响 K7。
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            note = Path(tmp) / "专题研究.md"
            note.write_bytes((DEMO / note.name).read_bytes())
            result = json.loads(run("check_depth_spec.py", note, "--json", code=1))[0]
        self.assertEqual(len(result["hard_fail"]), 26)
        self.assertEqual(len(result["soft_warn"]), 9)
        expected = {f"{key}{i+1}" for key, n in zip("MFCK", (6,14,7,8)) for i in range(n)}
        self.assertEqual({x.split()[0] for x in result["hard_fail"] + result["soft_warn"]}, expected)
        self.assertIn("M1", depth.check_one(ROOT / "模板/基本面研究稿.md")["pass"])

    def test_company_report(self):
        report = DEMO / "深度分析.md"
        result = json.loads(run("check_depth_spec.py", report, "--json"))[0]
        self.assertEqual(len(result["pass"]), 35)
        reading = review.reading(report)
        self.assertEqual(reading["unmatched"], [])
        self.assertEqual(reading["unlocated"], [])
        self.assertEqual(reading["pending"], [15, 19])
        self.assertFalse(any(reading["presentation_lines"].values()))
        self.assertIn("K7", depth.check_one(DEMO / "专题研究.md")["pass"])

    def test_company_numbers(self):
        model = runpy.run_path(str(DEMO / "脚本/市场与竞争数据源.py"))
        years = model["self_test"]()
        self.assertEqual(years["2025"]["毛利"] - years["2024"]["毛利"], -60)
        self.assertEqual(years["2025"]["经营现金流"] - years["2024"]["经营现金流"], -55)
        self.assertEqual(model["market"](3.2)[1], 2880)
        self.assertEqual(model["market"]()[2]["练习厂"], (30, 30))
        lines = (DEMO / "深度分析.md").read_text("utf8").splitlines()
        for key in ("ROE", "净利率", "毛利率", "资产负债率", "总资产周转率", "权益乘数"):
            row = next(line for line in lines if line.startswith(f"| {key} |"))
            self.assertEqual([s.strip().rstrip("%") for s in row.split("|")[2:-1]],
                             [format(values.get(key, values.get(key + "%")), ".3f")
                              for values in years.values()])

    def test_links(self):
        for folder in (".agents", "文档", "模板", "examples", "."):
            for p in (ROOT / folder).glob("*.md" if folder == "." else "**/*.md"):
                for link in re.findall(r"\]\(([^)]+)\)", p.read_text("utf8")):
                    self.assertTrue((p.parent / link).is_file(), (p.name, link))

    def test_read(self):
        self.assertEqual(review.presentation_notes("开头\n空间广阔")["抽象措辞"], [2])

    def test_reading_versions(self):
        report = DEMO / "专题研究.md"
        result = json.loads(run("v7.py", "reading", report, "--draft"))
        self.assertEqual(result["pending"], [20])
        self.assertEqual(result["unlocated"], list(range(1, 19)))
        self.assertEqual(result["unmatched"], [])
        self.assertEqual(review.reading(report)["locations"], [])
        lines = report.read_text("utf8").splitlines()
        self.assertIn("客户拖欠", lines[result["locations"][0]["line"] - 1])

    def test_reading_quotes(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            report = Path(tmp) / "主稿.md"
            notes = Path(tmp) / "清单.md"
            report.write_text("---\ntitle: 采购\n---\n# 采购\n| 采购 |\n> 采购\n"
                              "<!--\n采购\n-->\n~~~\n采购\n~~~\n采购后验收，验收后付款。", "utf8")
            notes.write_text("|试读-主稿|5,6|已解释|采购|合同|\n"
                             "|试读-主稿|7|有边界|验收|合同|\n"
                             "|试读-主稿|8|待补证|退货|缺退货记录|", "utf8")
            result = json.loads(run("v7.py", "reading", report, "--checklist", notes))
            self.assertEqual(result["locations"], [dict(row=1, ids=[5, 6], state="已解释", line=13)])
            self.assertEqual([g["hits"] for g in result["unmatched"]], [[13, 13], []])
            self.assertEqual(result["pending"], [8])
            notes.write_text("|试读-主稿|21|已解释|采购|合同|", "utf8")
            run("v7.py", "reading", report, "--checklist", notes, code=2)
            report.write_text("---\nstatus: archived\n---\n采购", "utf8")
            with self.assertRaisesRegex(ValueError, "归档"):
                review.reading(report, notes)
            report.write_text("---\ndelivery_status: draft\n---\n采购", "utf8")
            with self.assertRaisesRegex(ValueError, "版本不一致"):
                review.reading(report, notes)
