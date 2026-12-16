"""V7 主营构成：校验同口径收入，生成 Obsidian 与离线 HTML 共用模块。"""
import argparse
import json
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from html import escape
from pathlib import Path

START = "<!-- 主营构成 -->"
END = "<!-- 主营构成结束 -->"
TITLE = "**主营构成｜收入从哪里来**"
RAW = "<!-- 主营原值:"
PALETTE = ("#526987", "#895f80", "#a27255", "#7b7093", "#637781", "#887b68")

def text(value):
    if not isinstance(value, str) or not value.strip() or any(c in value for c in "\n\r|<>[]"):
        raise ValueError("请用单行文本，勿用 Markdown 标记或 HTML")
    return value.strip()

def number(value):
    if value is None:
        return None
    try:
        d = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("金额须为十进制数字") from exc
    if not d.is_finite() or d < 0 or d.adjusted() > 14 or d.as_tuple().exponent < -10:
        raise ValueError("金额须为合理范围的非负有限值")
    return d

def normalized(data):
    period, basis, unit = (text(data[k]) for k in ("period", "basis", "unit"))
    label = text(data["source_label"])
    source = text(data["source"])
    if not re.fullmatch(r"https?://[^\s()<>\"]+", source):
        raise ValueError("来源需为可追溯的 HTTP(S) 公告链接")
    total = number(data["total"])
    rows = [(text(r["name"]), number(r["amount"]), text(r["note"]) if r.get("note") else "—")
            for r in data["items"]]
    if not rows or len({r[0] for r in rows}) != len(rows):
        raise ValueError("请提供至少一个公开业务口径，且不要重复")
    if total is not None and sum(x for _, x, _ in rows if x is not None) > total:
        raise ValueError("已列金额超过分母；检查口径、重叠、内部抵销或使用原披露精度")
    return period, basis, unit, label, source, total, rows

def amt(a):
    return "未单列" if a is None else format(a, "f")

def round_amt(a):
    if a is None:
        return amt(a)
    return "不足0.01" if 0 < a < Decimal(".01") else format(a.quantize(Decimal(".01"),rounding=ROUND_HALF_UP),"f").rstrip("0").rstrip(".")

def pct(a, total):
    return a / total * 100 if a is not None and total else None

def ratio(p, legacy=False):
    if p is None:
        return "—"
    if 0 < p < Decimal(".05"):
        return "不足0.1%"
    if Decimal("99.95") <= p < 100:
        return "逾99.9%"
    if legacy:
        return f"{p:.1f}%"
    return f"{p.quantize(Decimal('.1'),rounding=ROUND_HALF_UP)}%"

def coverage(rows, total, unit, display=round_amt, legacy=False):
    if total and any(a is not None for _, a, _ in rows):
        gap = total - sum(a for _, a, _ in rows if a is not None)
        if gap:
            return f"已列金额与分母相差 {display(gap)} {unit}（{ratio(pct(gap, total),legacy)}）；差额可能含未列业务或舍入，不替未单列业务分摊。"
    if not total or not any(a is not None for _, a, _ in rows):
        return "公司未提供可比的分业务收入占比，以下不作估算。"
    return "占比按同口径金额除以分母计算，四舍五入后合计或有尾差。"

def render_md(data, *, legacy=False):
    period, basis, unit, label, source, total, rows = normalized(data)
    display = amt if legacy else round_amt
    visible = [START, TITLE, "",
        f"期间：{period}｜分母口径：{basis}｜单位：{unit}｜分母金额：{display(total)}", ""]
    if total and any(a is not None for _, a, _ in rows):
        for n,a,_ in rows:
            p = pct(a,total)
            if p is not None:
                w = round(p / 5) if p else 0
                visible.append(f"- {n}　{chr(9608)*w}{chr(9617)*(20-w)}　{ratio(p,legacy)}")
        visible.append("")
    visible += ["| 业务 | 收入 | 占比 | 口径或补充 |",
                "| :-- | --: | --: | :-- |"]
    visible += [f"| {n} | {display(a)} | {ratio(pct(a,total),legacy)} | {note} |" for n,a,note in rows]
    visible += ["", coverage(rows,total,unit,display,legacy), "", f"来源：[{label}]({source})"]
    if not legacy:
        raw = dict(period=period,basis=basis,unit=unit,source_label=label,source=source,
                   total=None if total is None else amt(total),items=[
                       dict(name=n,amount=None if a is None else amt(a),note=note) for n,a,note in rows])
        visible += ["", RAW+json.dumps(raw,ensure_ascii=False,separators=(",",":"))+" -->"]
    visible.append(END)
    return "\n".join(visible)

def from_md(block):
    """新稿可见值按隐藏原值复算；旧稿继续按原精度表验证。"""
    lines = block.strip().splitlines()
    raw = [l for l in lines if l.startswith(RAW)]
    if raw:
        if len(raw)!=1 or raw[0]!=lines[-1] or not raw[0].endswith(" -->"):
            raise ValueError("主营原值标记必须唯一，位于来源之后")
        data=json.loads(raw[0][len(RAW):-4])
        if render_md(data).splitlines()[1:-1]!=lines:
            raise ValueError("主营构成显示与原值不一致；请用同一输入重新生成")
        return data
    summary = re.fullmatch(r"期间：(.+)｜分母口径：(.+)｜单位：(.+)｜分母金额：(.+)", lines[2])
    source = re.fullmatch(r"来源：\[([^\]]+)\]\(([^)]+)\)", lines[-1])
    if not summary or not source or lines[0] != TITLE:
        raise ValueError("主营构成缺期间、分母或公告来源")
    period, basis, unit, total = summary.groups()
    label, url = source.groups()
    head = lines.index("| :-- | --: | --: | :-- |")
    items = []
    for row in lines[head+1:]:
        if not row:
            break
        n,a,_,note = (x.strip() for x in row.split("|")[1:-1])
        items.append(dict(name=n, amount=None if a=="未单列" else a, note=note))
    data = dict(period=period,basis=basis,unit=unit,total=None if total=="未单列" else total,
                source_label=label,source=url,items=items)
    if render_md(data, legacy=True).splitlines()[1:-1] != lines:
        raise ValueError("主营构成图表不一致；请用同一份输入重新生成")
    return data

def html_amount(a, unit):
    """表格按阅读精度展示，精确金额保留为可复查的提示。"""
    if a is None:
        return amt(a)
    return f'<span title="原披露精度：{amt(a)} {escape(unit,quote=True)}">{round_amt(a)}</span>'


def render_html(data):
    period, basis, unit, label, source, total, rows = normalized(data)
    h = ['<section class="v7-business-mix" aria-label="主营构成">',
        '<div class="v7-mix-title">主营构成 <span>收入从哪里来</span></div>',
        f'<p class="v7-mix-period">{escape(period)} · {escape(basis)} · 分母 {html_amount(total,unit)} {escape(unit)}</p>']
    bars = []
    for i,(name,a,_) in enumerate(rows):
        p = pct(a,total)
        if p is not None:
            color = PALETTE[i % len(PALETTE)]
            bars.append(f'<li><span>{escape(name)}</span><svg aria-hidden="true" viewBox="0 0 100 8" preserveAspectRatio="none" width="100%" height="8"><rect width="100" height="8" fill="#928883" opacity=".18"/><rect width="{float(p):.8f}" height="8" fill="{color}"/></svg><strong>{ratio(p)}</strong></li>')
    if bars:
        h += ['<ul class="v7-mix-bars">',*bars,'</ul>']
    h += ['<div class="v7-mix-table"><table aria-label="各业务收入和占比"><thead><tr><th scope="col">业务</th><th scope="col">收入</th><th scope="col">占比</th><th scope="col">口径或补充</th></tr></thead><tbody>']
    for n,a,note in rows:
        h.append(f'<tr><th scope="row">{escape(n)}</th><td>{html_amount(a,unit)}</td><td>{ratio(pct(a,total))}</td><td>{escape(note)}</td></tr>')
    h += ['</tbody></table></div>',f'<p class="v7-mix-period">{escape(coverage(rows,total,unit))}</p>',
          f'<p class="v7-mix-period">来源：<span title="{escape(source,quote=True)}" data-source="{escape(source,quote=True)}">{escape(label)}</span></p>','</section>']
    return "\n".join(h)

CSS = """
.v7-business-mix{margin:20px 0;padding:15px 0 10px;border-block:1px solid var(--line,#d8cfc6);font-family:var(--sans,sans-serif)}
.v7-mix-title{font-weight:700;color:var(--brand,#415873);font-size:1.15em}
.v7-mix-title span{margin-left:.5em;font-weight:500}
.v7-mix-period{font-size:.82em;line-height:1.5;color:var(--muted,#6b625f);margin:.6em 0;overflow-wrap:anywhere}
.v7-mix-bars{padding:0;list-style:none;margin:.8em 0}
.v7-mix-bars li{display:grid;grid-template-columns:minmax(0,2fr) minmax(48px,3fr) minmax(4.5em,auto);gap:.6em;align-items:center;font-size:.88em;margin:.35em 0}
.v7-mix-bars li span{overflow-wrap:anywhere}
.v7-mix-bars li svg{display:block;width:100%;height:8px}
.v7-mix-bars li strong{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.v7-mix-table{overflow:auto}
.v7-mix-table table{width:100%;border-collapse:collapse;font-size:.87em}
.v7-mix-table :is(th,td){padding:.45em .35em;text-align:left;border-bottom:1px solid var(--line,#d8cfc6);overflow-wrap:anywhere}
.v7-mix-table :is(th,td):nth-child(2),.v7-mix-table :is(th,td):nth-child(3){text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--format", choices=("md","html"), default="md")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    print(render_md(data) if args.format=="md" else f"<style>{CSS}</style>\n"+render_html(data))

if __name__ == "__main__":
    main()
