"""检查中文基本面主稿的 35 项文本信号。仅供人工复核定位。

退出码 0 表示没有硬性缺项，1 表示有硬性缺项，2 表示没有输入文件。
"""
from __future__ import annotations

import json
import os
import re
import sys
from decimal import Decimal

if __name__ == "__main__" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H2 = re.compile(r"^##\s+(.+?)\s*$", re.M)
TITLE_NO = re.compile(r"^\d+(?:\.\d+)?\s*")


def strip_no(title: str) -> str:
    return TITLE_NO.sub("", title).strip()


def split_sections(text: str) -> list[tuple[str, str]]:
    """按 ## 二级标题切分，返回 [(标题, 正文), ...]。"""
    matches = list(H2.finditer(text))
    if not matches:
        return []
    out = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out.append((m.group(1).strip(), text[m.end():end]))
    return out


def pick(sections: list[tuple[str, str]], *keywords: str) -> tuple[str, list[str]]:
    """按标题关键词找章节；命中多个时拼接正文（如竞争章 + 护城河章）。"""
    parts, found = [], []
    for title, body in sections:
        t = strip_no(title)
        if any(k in t for k in keywords):
            parts.append(body)
            found.append(t)
    return "\n".join(parts), found


def table_rows(text: str) -> int:
    """有效表格数据行数（排除表头与 |---| 分隔行）。"""
    n = 0
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|") or s.count("|") < 3:
            continue
        if re.fullmatch(r"[|\-:\s]+", s):
            continue
        n += 1
    return max(0, n - 1)  # 减去表头


def uniq_years(text: str) -> int:
    return len(set(re.findall(r"20\d{2}", text)))


def money_hits(text: str) -> int:
    return len(re.findall(r"\d+(?:\.\d+)?\s*(?:亿美元|亿元|亿|万美元|万元|万|%)", text))


# 占位符：这些不是真实数字，不能算作"逐项拆解"的证据
PLACEHOLDERS = ("未披露", "待补", "待填", "n/a", "N/A", "NA", "—", "-", "无数据", "不适用")


def numeric_cells_in_rows(text: str, keywords: tuple[str, ...],
                          unit: str = "%") -> tuple[int, int, int]:
    """F5/F6 专用：只在表格行内数真实数字，堵住"空表含关键词"的假通过。

    返回 (命中关键词且含真实数字的行数, 真实数字单元格总数, 章节跨期年份数)。
    判定口径（2026-11-19 定，替代旧的全文数关键词）：
      - 只扫以 | 开头的表格数据行；行须命中 keywords 之一
      - 单元格须是"数字+指定单位"（默认 %），且不含占位符（未披露/n/a/待补…）
      - 判定：≥3 个这样的行 且 ≥6 个真实数字单元格 且 章节跨期 ≥3 年
    这样：全"未披露"表 / `n/a` 表 + 正文无关百分数 都无法骗过；
    真表 `| 销售费用率 | 6.210% | 5.154% | 4.796% |` 能正常通过。
    """
    unit_pat = re.compile(rf"^[-+]?\d[\d,]*\.?\d*\s*{re.escape(unit)}$")
    good_rows = 0
    cells = 0
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|") or s.count("|") < 3:
            continue
        if re.fullmatch(r"[|\-:\s]+", s):          # |---|---| 分隔行
            continue
        if not any(k in s for k in keywords):       # 行未命中科目 → 跳过
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        row_cells = 0
        for c in cols:
            if any(p in c for p in PLACEHOLDERS):
                continue
            if unit_pat.match(c):
                row_cells += 1
        if row_cells:
            good_rows += 1
            cells += row_cells
    return good_rows, cells, uniq_years(text)


# F10–F14 专用：金额（亿/万元）与次数/天数/倍数都算真实数字占位
_NUM_UNIT = re.compile(r"^[-+]?\d[\d,]*\.?\d*\s*(?:%|天|次|亿元|亿|万元|万|倍|元)?$")


def listed_advance_with_blank_row(text: str) -> bool:
    """原表预收款项为空时，仍须有同表三行、跨三年和可勾稽的两行金额。"""
    if not re.search(r"空列.{0,35}(?:不计入合计|仅计|不纳入合计)", text):
        return False
    amount = re.compile(r"([-+]?\d[\d,]*(?:\.\d+)?)\s*(亿元|万元|亿|万|元)?")
    enrolled = {"亿元": 10**8, "亿": 10**8, "万元": 10**4, "万": 10**4, "元": 1, None: 1}

    def money(cell: str):
        m = amount.fullmatch(cell)
        if not m:
            return None
        return Decimal(m[1].replace(",", "")) * enrolled[m[2]], m[2] is None

    for table in re.finditer(r"(?m)(?:^[ \t]*\|[^\n]*\n?){4,}", text):
        cells = [[col.strip() for col in line.strip().strip("|").split("|")]
                 for line in table[0].splitlines()]
        header = cells[0]
        if uniq_years(" ".join(header)) < 3:
            continue
        required = {"合同负债", "预收款项", "预收合计"}
        matches = [row for row in cells[1:] if row[0] in required]
        if len(matches) != 3 or {row[0] for row in matches} != required:
            continue
        rows = {row[0]: row[1:] for row in matches}
        if any(len(row) != len(header)-1 for row in rows.values()):
            continue
        if not all(cell in {"—", "–", "报表空列"} for cell in rows["预收款项"]):
            continue
        liability, total = ([money(c) for c in rows[k]] for k in ("合同负债", "预收合计"))
        if liability == total and all(value is not None for value in liability):
            return True
    return False


def _advance_kind(label: str) -> str:
    """只认合并余额及明确的两项合计；不把比率、变动额或订单说明当金额。"""
    name = re.sub(r"[\s*]|[（(][^()（）]*[）)]", "", label).replace("＋", "+")
    name = re.sub(r"(?:亿元|万元|元)$", "", name)
    if name in {"合同负债", "合同负债余额", "流动合同负债"}:
        return "合同负债"
    if name in {"预收款项", "预收账款"}:
        return "预收款项"
    if re.fullmatch(r"(?:披露的)?预收合计|(?:流动)?(?:预收(?:款项|账款)\+合同负债|合同负债\+预收(?:款项|账款))(?:合计|合并口径)?", name):
        return "预收合计"
    return ""


def advance_totals_issue(text: str) -> str:
    """F11：已明确列示两项之和时，在同一张表按期核算。原来没有小计的披露不代填。"""
    units = {"亿元": 10**8, "亿": 10**8, "万元": 10**4, "万": 10**4, "元": 1}
    blank = {"—", "–", "报表空列", "未列金额", "未单列金额", "原表未列数", "无单列",
             "未分列", "空白未披露", "未列", "未单列", "原表未列", "原表列横线", "—（报表）"}

    def unit(label):
        found = re.search(r"亿元|万元|元|亿|万", label)
        return units[found[0]] if found else None

    def amount(cell, default):
        m = re.fullmatch(r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(亿元|万元|亿|万|元)?",
                         cell.replace("−", "-").replace("＋", "+"))
        if not m:
            return None
        x = Decimal(m[1].replace(",", ""))
        scale = units.get(m[2], default)
        # 原始分项与合计分别按末位舍入，允许三者显示精度的半个单位之和。
        delta = Decimal(1).scaleb(x.as_tuple().exponent) / 2 if "." in m[1] else Decimal(0)
        return x * (scale or 1), delta * (scale or 1), scale is None

    for table in re.finditer(r"(?m)(?:^[ \t]*\|[^\n]*\n?){3,}", text):
        rows = [[c.strip().strip("*").strip() for c in line.strip().strip("|").split("|")]
                for line in table[0].splitlines() if not re.fullmatch(r"[|\s:-]+", line)]
        if not rows:
            continue
        if any(_advance_kind(c) == "预收合计" for c in rows[0][1:]):
            if any(len(row) != len(rows[0]) for row in rows):
                return "预收合计所在表格列数不齐"
            rows = list(zip(*rows))  # 年份为行时转置，统一逐期处理。
        fields = [(_advance_kind(row[0]), row) for row in rows[1:] if _advance_kind(row[0])]
        data = dict(fields)
        if "预收合计" not in data:
            continue
        if len(fields) != 3 or len(data) != 3:
            return "预收合计须与合同负债、预收款项在同一表，各一行/列"
        header = rows[0]
        periods = [i for i, label in enumerate(header) if i and uniq_years(label)]
        if not periods or any(len(row) != len(header) for row in data.values()):
            return "预收合计缺同表报告期或各期列数不齐"
        for i in periods:
            values = []
            for name in ("合同负债", "预收款项", "预收合计"):
                row = data[name]
                if name == "预收款项" and row[i] in blank:
                    continue  # 仅勾稽列报金额；不把未披露改写为零。
                item = amount(row[i], unit(row[0]) or unit(header[i]) or unit(header[0]))
                if item is None:
                    return f"{header[i]} {name}金额无法校验"
                values.append(item)
            total, tol, bare = values.pop()
            if any(v[2] != bare for v in values):
                return f"{header[i]} 预收合计与分项单位不明"
            if abs(sum(v[0] for v in values) - total) > tol + sum(v[1] for v in values):
                return f"{header[i]} 预收合计与合同负债、单列预收款项不符（已含显示舍入容差）"
    return ""


def numeric_rows_any(text: str, keywords: tuple[str, ...]) -> tuple[int, int]:
    """F10–F14 用：表格行内数真实数字，单位不限（金额/次数/天数/比率）。

    与 numeric_cells_in_rows 的区别：后者只认单一指定单位（%/天），
    本函数接受纯数字或带常见单位，覆盖资本开支/合同负债/存货金额表与周转率表。
    仍排除「未披露 / 待补 / n/a / —」等占位符，堵住空表骗过。
    """
    good_rows, cells = 0, 0
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if not lines[i].strip().startswith("|"):
            i += 1
            continue
        # 收一个连续表格块（表头通常是块内第一行）
        block = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            block.append(lines[i].strip())
            i += 1
        parsed = [[c.strip() for c in ln.strip("|").split("|")] for ln in block
                  if not re.fullmatch(r"[|\-:\s]+", ln)]
        if len(parsed) < 2:
            continue
        header = parsed[0]
        # 两种版式都支持：① 科目在列（年度为行，规范推荐）② 科目在行首（F5/F6 旧版式）
        kw_cols = {j for j, c in enumerate(header) if any(k in c for k in keywords)}
        if kw_cols:
            for row in parsed[1:]:
                row_cells = 0
                for j in kw_cols:
                    if j >= len(row):
                        continue
                    c = row[j]
                    if any(p in c for p in PLACEHOLDERS):
                        continue
                    if _NUM_UNIT.match(c):
                        row_cells += 1
                if row_cells:
                    good_rows += 1
                    cells += row_cells
        else:
            for row in parsed[1:]:
                if not any(kw in c for c in row for kw in keywords):
                    continue
                row_cells = sum(1 for c in row
                                if not any(p in c for p in PLACEHOLDERS)
                                and _NUM_UNIT.match(c))
                if row_cells:
                    good_rows += 1
                    cells += row_cells
    return good_rows, cells


def chart_blocks(text: str) -> list[str]:
    """抽取 ```chart ... ``` 块（chartwork YAML）。"""
    return re.findall(r"```chart[\s\S]*?```", text)


def named_people(text: str) -> set[str]:
    roles = (r"董事长|副董事长|总经理|副总经理|财务总监|董秘|董事会秘书|"
             r"独立董事|独董|CEO|CFO|总裁|创始人")
    # 排除"上海同时任总经理"这类把状语吞进姓名的误识别
    bad = ("公司", "报告", "本次", "目前", "现任", "历任", "曾任", "同时",
           "先生", "女士", "等", "及", "与", "和", "在", "为", "的", "该", "其")
    out = set()
    for pattern in (rf"([\u4e00-\u9fa5]{{2,3}})[（(]?\s*(?:{roles})",
                    rf"(?:{roles})\s*([\u4e00-\u9fa5]{{2,3}})"):
        for m in re.finditer(pattern, text):
            name = m.group(1)
            if 2 <= len(name) <= 3 and not any(b in name for b in bad):
                out.add(name)
    return out


def hit(text: str, words: tuple[str, ...], minimum: int = 1) -> bool:
    return sum(1 for w in words if w in text) >= minimum


def check_one(path: str) -> dict:
    with open(path, "r", encoding="utf-8-sig") as f:
        text = f.read()
    secs = split_sections(text)
    res = {"file": os.path.basename(path), "hard_fail": [], "soft_warn": [], "pass": []}

    def add(level: str, code: str, ok: bool, desc: str):
        if ok:
            res["pass"].append(code)
        else:
            (res["hard_fail"] if level == "HARD" else res["soft_warn"]).append(f"{code} {desc}")

    # ── 管理层：§12.0 独立专节 ─────────────────────────────────
    mgmt, mgmt_titles = pick(secs, "管理层评估", "管理层")
    add("HARD", "M1", bool(mgmt_titles) and "管理层" in "".join(mgmt_titles),
        "缺独立「管理层评估」专节（治理与关联交易≠管理层评估）")
    # 缺专节时回退到治理章取样，让 M2–M6 反映真实缺口而非连带空值
    if not mgmt:
        mgmt, _ = pick(secs, "治理", "股权", "关联交易")
    add("HARD", "M2", hit(mgmt, ("承诺", "目标", "计划")) and
        hit(mgmt, ("兑现", "达成", "实现", "未完成", "落空", "实际", "对比", "对照")) and
        table_rows(mgmt) >= 3,
        "缺「历史承诺 → 实际兑现」对照表（≥3 行）")
    add("HARD", "M3", len(named_people(mgmt)) >= 3,
        f"具名高管不足 3 人（识别到 {sorted(named_people(mgmt))}）")
    add("SOFT", "M4", hit(mgmt, ("持股", "薪酬", "年薪", "激励", "授予", "减持", "增持")) and
        money_hits(mgmt) >= 2, "缺持股/薪酬/激励/增减持的量化数据")
    add("SOFT", "M5", hit(mgmt, ("并购", "扩产", "分红", "回购", "再融资", "资本配置")) and
        hit(mgmt, ("回报", "效果", "结果", "收益率", "溢价", "商誉")),
        "缺资本配置记录及事后回报判断")
    add("SOFT", "M6", hit(mgmt, ("关键人物", "核心人物", "接班", "继任", "离职", "依赖")) or
        hit(mgmt, ("言行", "一致性", "印证", "打脸", "口径与")),
        "缺关键人物风险/言行一致性检验")

    # ── 财务：§9 ───────────────────────────────────────────────
    fin, fin_titles = pick(secs, "财务质量", "财务分析", "财务深度")
    add("HARD", "F1", bool(fin_titles), "缺财务章节")
    add("HARD", "F2", uniq_years(fin) >= 3 and table_rows(fin) >= 12,
        f"跨期不足 3 年或表格不足（年份 {uniq_years(fin)} / 有效表行 {table_rows(fin)}）")
    add("HARD", "F3", hit(fin, ("ROE", "杜邦", "净利率", "周转率", "权益乘数"), 3),
        "缺杜邦/ROE 拆解")
    add("HARD", "F4", hit(fin, ("经营现金流", "收现", "现金转化", "CFO")) and
        money_hits(fin) >= 3, "缺现金转化跨期量化")
    # F5/F6：行内真实数字口径（2026-11-19 修复"空表骗过"漏洞）
    # 旧口径 hit(keywords) 只数关键词，"全未披露"表含表头即通过 → 假深度。
    f5_rows, f5_cells, f5_years = numeric_cells_in_rows(
        fin, ("销售费用率", "管理费用率", "研发费用率", "财务费用率"), "%")
    add("HARD", "F5", f5_rows >= 3 and f5_cells >= 6 and f5_years >= 3,
        f"费用率缺逐项真实数字（有效行{f5_rows}/真实单元格{f5_cells}/跨期{f5_years}；"
        f"要求≥3行≥6格≥3年，空表或'n/a'不算）")
    f6_rows, f6_cells, f6_years = numeric_cells_in_rows(
        fin, ("应收账款周转", "存货周转", "应付账款周转", "净营业周期", "营业周期"), "天")
    add("HARD", "F6", f6_rows >= 2 and f6_cells >= 4 and f6_years >= 3,
        f"营运资本缺真实周转天数（有效行{f6_rows}/真实单元格{f6_cells}/跨期{f6_years}；"
        f"要求≥2行≥4格≥3年）")
    add("SOFT", "F7", hit(fin, ("ROIC", "投入资本", "增量回报", "资本回报", "增量资本")),
        "缺 ROIC 或增量资本回报")
    add("SOFT", "F8", hit(fin, ("有息负债", "利息保障", "汇率敞口", "汇兑", "资产负债率")),
        "缺财务风险敞口量化")
    add("SOFT", "F9", hit(fin, ("还原口径", "调整后", "口径陷阱", "非现金")),
        "缺口径陷阱识别（还原/调整后 vs 法定报表）")

    # ── 财务补充 F10–F14（2026-11-26，只扩财务维度）──────────────
    # 判定仍用"行内真实数字"口径，空表 / 全"未披露" / n/a 不算通过。
    f10_rows, f10_cells = numeric_rows_any(
        fin, ("资本开支", "Capex", "购建固定资产", "在建工程", "固定资产", "折旧摊销"))
    f10_reason = hit(fin, ("转固", "折旧", "项目", "募投", "扩产", "产能",
                          "原因", "主要因", "由于", "驱动", "对应"), 2)
    add("HARD", "F10", f10_rows >= 3 and f10_cells >= 6 and
        uniq_years(fin) >= 3 and f10_reason,
        f"资本开支缺跨期真实数字或变动原因（有效行{f10_rows}/真实单元格{f10_cells}；"
        f"要求≥3行≥6格≥3年，且含项目/转固/折旧等归因）")

    f11_rows, f11_cells = numeric_rows_any(
        fin, ("合同负债", "预收款项", "预收账款", "预收合计"))
    f11_dual = ("合同负债" in fin) and ("预收款项" in fin or "预收账款" in fin)
    f11_reason = hit(fin, ("订单", "履约", "结算", "验收", "准则", "前瞻", "下一期"), 1)
    f11_issue = advance_totals_issue(fin)
    add("HARD", "F11", not f11_issue and ((f11_rows >= 3 and f11_cells >= 6) or listed_advance_with_blank_row(fin)) and
        uniq_years(fin) >= 3 and f11_dual and f11_reason,
        f11_issue or f"预收/合同负债缺合并口径跨期表或订单前瞻说明（有效行{f11_rows}/真实单元格{f11_cells}；"
        f"须同时出现「合同负债」与「预收款项/预收账款」，禁只看单一科目下结论）")

    f12_rows, f12_cells = numeric_rows_any(
        fin, ("存货", "原材料", "在产品", "库存商品", "发出商品", "跌价准备"))
    f12_reason = hit(fin, ("备货", "在制", "未验收", "滞销", "跌价", "计提", "结构"), 1) and \
        hit(fin, ("原因", "主要", "由于", "驱动", "对应", "归类", "分类"), 1)
    add("HARD", "F12", f12_rows >= 3 and f12_cells >= 6 and
        uniq_years(fin) >= 3 and f12_reason,
        f"存货缺跨期结构表或变动原因归类（有效行{f12_rows}/真实单元格{f12_cells}；"
        f"要求≥3行≥6格≥3年，且归入备货/在制未验收/滞销并给证据）")

    f13_rows, f13_cells = numeric_rows_any(
        fin, ("毛利率", "净利率", "ROE", "ROA", "ROIC", "周转率", "权益乘数",
              "资产负债率", "流动比率", "速动比率", "利息保障", "有息负债",
              "CFO", "收现比", "自由现金流", "EPS"))
    f13_cats = hit(fin, ("盈利能力", "盈利"), 1) and hit(fin, ("营运能力", "营运"), 1) and \
        hit(fin, ("偿债能力", "偿债"), 1) and hit(fin, ("现金流",), 1)
    f13_attr = hit(fin, ("贡献", "主导", "归因", "替代", "主因", "拉动", "拖累"), 1)
    add("HARD", "F13", f13_rows >= 4 and f13_cells >= 8 and
        uniq_years(fin) >= 3 and f13_cats and f13_attr,
        f"杜邦总括/四类核心指标不闭环（有效行{f13_rows}/真实单元格{f13_cells}；"
        f"须覆盖盈利/营运/偿债/现金流四类且 ROE 变动有量化归因）")

    blocks = chart_blocks(fin)
    chart_text = "\n".join(blocks)
    f14_cover = all(k in chart_text for k in
                    ("存货周转", "应收账款周转", "总资产周转"))
    f14_line = "type: line" in chart_text
    f14_labels = False
    for blk in blocks:
        m = re.search(r"^labels:\s*\[([^\]]*)\]", blk, re.M)
        if m and len([x for x in m.group(1).split(",") if x.strip()]) >= 3:
            f14_labels = True
            break
    f14_read = hit(fin, ("读图", "趋势", "异常", "业务含义"), 3)
    add("HARD", "F14", f14_cover and f14_line and f14_labels and f14_read,
        "缺周转率历史曲线三件套：chartwork line 块覆盖存货/应收/总资产周转率、"
        "labels≥3 期，且配「读图」结论（趋势/异常/业务含义）")

    # ── 竞争：§4 + §5 + §6 ─────────────────────────────────────
    comp, comp_titles = pick(secs, "竞争格局", "行业格局", "护城河", "核心竞争力",
                             "客户与供应商")
    add("HARD", "C1", bool(comp_titles), "缺竞争/护城河章节")
    add("HARD", "C2", len(set(re.findall(r"\d{6}\.(?:SH|SZ|HK|BJ)", comp))) >= 2 or
        hit(comp, ("竞品", "对手", "同行"), 2) and table_rows(comp) >= 8,
        "缺竞品对照表（≥3 家、含 ≥2 个证券代码或完整对照行）")
    add("HARD", "C3", money_hits(comp) >= 3,
        f"竞品章节财务数字不足（仅 {money_hits(comp)} 处带单位数字）")
    add("HARD", "C4", hit(comp, ("份额", "市占率", "口径")) and
        hit(comp, ("金额", "出货量", "销量", "客户口径", "终端", "零售额"), 2),
        "缺份额多口径并列（金额/出货量/客户/终端 ≥2 类）")
    add("HARD", "C5", hit(comp, ("壁垒", "护城河")) and
        hit(comp, ("反证", "侵蚀", "反例", "失效", "成立条件"), 2),
        "护城河缺「成立条件 + 侵蚀因素 + 反例」")
    add("SOFT", "C6", hit(comp, ("成本曲线", "单位成本", "自供", "成本优势", "毛利率差")),
        "缺可验证的成本优势指标")
    add("SOFT", "C7", hit(comp, ("进入者", "退出", "扩产", "价格战", "新增产能")) and
        uniq_years(comp) >= 2, "缺竞争格局变化的带日期证据")

    # ── 市场规模：§3 ───────────────────────────────────────────
    # 市场边界五项落在 §0.6 产品—市场映射表，需一并纳入
    market, market_titles = pick(secs, "行业空间", "市场规模", "市场空间", "产品—市场映射")
    add("HARD", "K1", bool(market_titles), "缺行业空间/市场规模章节")
    add("HARD", "K2", money_hits(market) >= 2, "市场规模缺带单位的量化数字（≥2 处）")
    add("HARD", "K3", ("自上而下" in market and "自下而上" in market) or
        "双向对账" in market, "缺自上而下 ↔ 自下而上双向对账")
    add("HARD", "K4", len(re.findall(r"【L[0-3]", market)) >= 3,
        f"证据等级标注不足（仅 {len(re.findall(r'【L[0-3]', market))} 处，要求 ≥3）")
    add("HARD", "K5", hit(market, ("区间", "分歧", "假设", "保守", "乐观"), 3),
        "缺区间结论/分歧根源/假设标注")
    add("HARD", "K6", hit(market, ("scope_in", "scope_out", "市场边界", "替代品", "币种")),
        "缺市场边界五项（产品/地理/期间/币种/替代品）")
    parent = os.path.dirname(os.path.abspath(path))
    script_dir = os.path.join(parent, "脚本")
    add("HARD", "K7", os.path.isfile(os.path.join(script_dir, "市场与竞争数据源.py")),
        "缺 `脚本/市场与竞争数据源.py`（自建模型 + self_test）")
    add("SOFT", "K8", hit(market, ("敏感性", "渗透率", "单机价值", "出货量")),
        "缺敏感性矩阵或自下而上输入（渗透率 × 单机价值 × 出货量）")
    return res


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--json"]
    as_json = "--json" in argv
    files: list[str] = []
    for p in args:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = [d for d in dirs if d not in ("原始资料", "产品图", "__pycache__")]
                files += [os.path.join(root, n) for n in names
                          if "深度分析" in n and n.endswith(".md")]
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("用法: python check_depth_spec.py <L3 md 文件或目录> [--json]")
        return 2

    results = [check_one(f) for f in sorted(set(files))]
    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"\n=== {r['file']}")
            for level, key in (("HARD", "hard_fail"), ("SOFT", "soft_warn")):
                for item in r[key]:
                    print(f"  [{level}] {item}")
            print(f"  → HARD 失败 {len(r['hard_fail'])} / SOFT 警告 {len(r['soft_warn'])} / 通过 {len(r['pass'])}"
                  f"  {'不通过' if r['hard_fail'] else '通过'}")
        total = sum(len(r["hard_fail"]) for r in results)
        soft_total = sum(len(r["soft_warn"]) for r in results)
        print(f"\n深度体检汇总：{len(results)} 篇，HARD 失败合计 {total}，SOFT 警告 {soft_total}")
    return 1 if any(r["hard_fail"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
