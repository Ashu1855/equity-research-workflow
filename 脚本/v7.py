import argparse
from decimal import Decimal, ROUND_HALF_UP, localcontext
import json
from pathlib import Path
import re
import sys

import v7_review as review
from case_review import ROUTES as EXTENSIONS

SKILLS = ("research", "intake", "financials", "evidence", "business-products",
          "industry-competition", "model-valuation", "review", "delivery")
ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = {review.TEMPLATE: "深度输入清单.md", "模板/基本面研究稿.md": "深度分析.md"}
ROUTES = {
    "research": ("1234578", "完整基本面研究，交付本地稿，预测与估值另行处理"),
    "update": ("123457", "仅复核受影响的环节，追加判断并保留历史"),
    "product": ("13457", "仅研究指定产品，涉及金额时在取证前补第 2 步"),
    "valuation": ("1267", "单独记录估值假设与敏感性，保留基本面原稿"),
    "replay": ("1267", "锁定当时可得的材料，不倒填事前判断"),
    "audit": ("17", "只读审阅，列出证据、影响与待核项"),
    "qa": ("", "仅回答当前问题"),
}


def init_company(company, root=ROOT):
    """只创建新公司目录，已有底稿一律保留。"""
    if (not re.fullmatch(r"[\w（(][\w .()（）-]*", company)
            or company.endswith((" ", "."))
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]",
                            company.split(".")[0].rstrip(), re.I)):
        raise ValueError("请用公司简称或证券代码，不能使用路径或系统保留名")
    files = {name: (root / src).read_bytes() for src, name in TEMPLATES.items()}
    base = root / "private"
    if base.resolve() != root.resolve() / "private":
        raise ValueError("private 目录指向其他位置")
    folder = base / company
    try:
        folder.mkdir(parents=True)
    except FileExistsError:
        raise ValueError("公司目录已存在，请直接更新原稿或使用新版本目录名") from None
    for name, data in files.items():
        with (folder / name).open("xb") as stream:
            stream.write(data)
    return dict(directory=folder.relative_to(root).as_posix(), files=list(files))


def skill(i):
    return f".agents/skills/stock-{SKILLS[i]}/SKILL.md"


def plan(company, lenses, mode=None):
    if mode is None:
        return dict(company=company, guide=skill(0), optional="仅估值或复盘时使用第 6 步",
                    steps=list(map(skill, range(1, 9))), questions=review.questions(lenses))
    if mode in EXTENSIONS:
        if lenses and mode == "chips":
            raise ValueError("筹码任务不含行业问题")
        return dict(subject=company, guide="文档/扩展研究.md", mode=mode,
                    modules=EXTENSIONS[mode], questions=review.questions(lenses) if mode != "chips" else {},
                    scope={
                        "industry": "只列行业计划。允许无候选，不启动个股、预测或估值。",
                        "chips": "只列筹码计划。先核股类、股本和资料可用日。",
                        "growth": "只列增长计划。核对三档需求与供给约束，估值另行处理。",
                        "full": "只列计划。按授权核适用范围，反方先封存，增长核准后另算估值。",
                    }[mode])
    sequence, scope = ROUTES[mode]
    if lenses and "5" not in sequence:
        raise ValueError("当前任务不含行业竞争研究，请移除 --lens")
    return dict(company=company, guide=skill(0), mode=mode, scope=scope,
                steps=[skill(int(i)) for i in sequence],
                questions=review.questions(lenses) if "5" in sequence else {})


def reconcile(before, after, reported, effects=None, scale=1):
    """复算正文中的金额增量。只核算术，输入的来源和可比性须由人确认。"""
    def number(value):
        if not re.fullmatch(r"[+-]?[0-9]{1,24}(?:\.[0-9]{1,12})?", value):
            raise ValueError("请用不带千分位的十进制原值；未知数不能当作 0")
        return Decimal(value)

    if not before or len(before) != len(after) or effects == []:
        raise ValueError("两期科目必须按相同顺序成对输入；缺项请先查证")
    if scale not in (1, 10000, 100000000):
        raise ValueError("换算除数仅支持 1、10000、100000000")
    with localcontext() as ctx:
        ctx.prec = 64
        old, new = [list(map(number, seq)) for seq in (before, after)]
        stated = number(reported)
        delta = (sum(new) - sum(old)) / scale
        changes = [(y - x) / scale for x, y in zip(old, new)]
        if sum(changes) != delta:
            raise ValueError("分项和与总额差冲突，请查输入精度")
        rounded = delta.quantize(stated, rounding=ROUND_HALF_UP)
        result = dict(change=format(delta, "f"), by_item=[format(x, "f") for x in changes],
                      rounded=format(rounded, "f"), reported=reported, matches_reported=rounded == stated,
                      note="先按原值求差再换算，按正文位数四舍五入。算术相符不证明来源、范围或因果。")
        if effects is not None:
            signed = sum(map(number, effects)) / scale
            result.update(effect_sum=format(signed, "f"), residual=format(delta - signed, "f"),
                          effects_balance=delta == signed,
                          residual_note="两期差额减列示影响之和，含可能的舍入差。非零先核漏项、重叠和符号，不自动归因。")
        return result


def main():
    parser = argparse.ArgumentParser(description="V7 离线研究辅助工具")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="核对方法、模板、题库及阶段文件")
    init = sub.add_parser("init", help="在 private 下创建新公司清单和主稿，不覆盖已有目录")
    init.add_argument("company")
    route = sub.add_parser("plan", help="列出阶段与业务问题")
    route.add_argument("company")
    route.add_argument("--lens", action="append", default=[])
    route.add_argument("--mode", choices=tuple(ROUTES) + tuple(EXTENSIONS), help="省略时列出全部阶段供查阅")
    follow = sub.add_parser("followup", help="按日期回看判断")
    follow.add_argument("file", type=Path)
    follow.add_argument("--as-of", required=True)
    read = sub.add_parser("read", help="定位长段、宽表、内部用语和抽象措辞")
    read.add_argument("file", type=Path)
    reading = sub.add_parser("reading", help="核对清单中的二十问摘句与正文行号")
    reading.add_argument("file", type=Path)
    reading.add_argument("--checklist", type=Path, help="默认读取稿件同目录的深度输入清单.md")
    reading.add_argument("--draft", action="store_true", help="只核对试读-研究稿记录")
    c = sub.add_parser("reconcile", help="只读核对两期金额差、正文手录值及可选分项；不调用发布流程")
    c.add_argument("--before", nargs="+", required=True, help="上期原值，按同一科目顺序")
    c.add_argument("--after", nargs="+", required=True, help="本期原值，保留财务费用等的负号")
    c.add_argument("--reported", required=True, help="正文写出的增量，保留显示小数位")
    c.add_argument("--effects", nargs="+", help="解释总额差的有符号影响，单位与两期原值相同")
    c.add_argument("--scale", type=int, default=1, choices=(1, 10000, 100000000), help="从原值到正文单位的除数")
    args = parser.parse_args()
    ok = True
    try:
        if args.command == "doctor":
            files = ["文档/扩展研究.md", "脚本/筹码分析.py", "脚本/model.py",
                     "脚本/case_review.py", "脚本/model/增长.mjs", "脚本/model/估值.mjs",
                     "脚本/筹码核算.py", "脚本/model/测算.mjs", "模板/扩展研究底稿.md",
                     review.METHOD, review.WRITING, review.EXAMPLES, *TEMPLATES,
                     "脚本/demo.py", "examples/demo/原表.csv", "examples/demo/专题研究.md",
                     "examples/demo/深度输入清单.md",
                     "脚本/check_depth_spec.py", *map(skill, range(len(SKILLS)))]
            missing = [name for name in files if not (ROOT / name).is_file()]
            result = dict(missing=missing, lenses=list(review.questions([])) if not missing else [])
            ok = not missing
        elif args.command == "init":
            result = init_company(args.company)
        elif args.command == "plan":
            result = plan(args.company, args.lens, args.mode)
        elif args.command == "reading":
            result = review.reading(args.file, args.checklist, args.draft)
        elif args.command == "followup":
            result = review.history(args.file, args.as_of)
        elif args.command == "read":
            result = review.presentation_notes(args.file.read_text("utf-8-sig"))
        else:
            result = reconcile(args.before, args.after, args.reported, args.effects, args.scale)
            ok = result["matches_reported"] and result.get("effects_balance", True)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
