"""读取研究方法、事前判断和试读定位。只读，不推断研究质量。"""
from datetime import date
from pathlib import Path
import re


WRITING = "文档/V7公司研究写作.md"
METHOD = "文档/V7企业研究方法.md"
EXAMPLES = "文档/V7研究演练.md"
TEMPLATE = "模板/深度输入清单模板.md"


def visible_lines(text, offset=0):
    """保留文件行号，跳过围栏代码和 HTML 注释。"""
    fence = None
    comment = False
    for n, raw in enumerate(text.splitlines(), 1 + offset):
        line = raw.strip()
        if fence:
            if line.startswith(fence):
                fence = None
            continue
        if not comment and line.startswith(("~~~", chr(96)*3)):
            fence = line[:3]
            continue
        if comment:
            if "-->" not in line:
                continue
            line = line.partition("-->")[2].strip()
            comment = False
        line = re.sub(r"<!--.*?-->", "", line)
        if "<!--" in line:
            comment = True
            line = line.partition("<!--")[0]
        if line.strip():
            yield n, line.strip()


def presentation_notes(text, offset=0):
    """只标位置供编辑复读，不复制原文，也不评分或直接改稿。"""
    hints = {"内部用语": [], "长段": [], "宽表": [], "抽象措辞": []}
    for n, line in visible_lines(text, offset):
        line = line.lstrip("> ").strip()
        if not line or line.startswith(("!", "[[", "<")):
            continue
        if re.search(r"门禁|脚手架|本轮补丁|执行线程|(?:HARD|SOFT|SKIP)\b|verify_all\.py", line):
            hints["内部用语"].append(n)
        if line.startswith("|"):
            if re.fullmatch(r"\|(?:\s*:?-+:?\s*\|){8,}", line):
                hints["宽表"].append(n - 1)
            continue
        if len(line)>220 and not line.startswith("#"):
            hints["长段"].append(n)
        if re.search("赋能|空间广阔|逻辑兑现|第二增长曲线|持续发力|确定性较强|打开成长空间", line):
            hints["抽象措辞"].append(n)
    return hints


def reading(path, checklist=None, draft=False):
    """逐条核对选定版本的摘句，缺口交给读者复查。"""
    src = checklist or path.with_name("深度输入清单.md")
    raw = path.read_text("utf-8-sig")
    meta = re.match(r"\A---[ \t]*\n(.*?)^---[ \t]*(?:\n|$)", raw, re.M | re.S)
    if meta and re.search(r"""(?m)^status:[ \t]*['"]?(archived|superseded)['"]?[ \t]*$""", meta[1]):
        raise ValueError("稿件已归档或失效")
    if meta:
        version = re.search(r"""(?m)^delivery_status:[ \t]*['"]?(draft|formal|final)['"]?[ \t]*$""", meta[1])
        if version and (version[1] == "draft") != draft:
            raise ValueError("稿件的 delivery_status 与选定的试读版本不一致，请核对 --draft")
    text = raw[meta.end():] if meta else raw
    offset = meta[0].count("\n") if meta else 0
    body = [(n, line) for n, line in visible_lines(text, offset)
            if not line.startswith(("#", "|", ">", "<", "![", "[["))]
    if not body:
        raise ValueError("缺少可供试读的正文")

    marker = "试读-研究稿" if draft else "试读-主稿"
    locations, unmatched = [], []
    found, pending = set(), set()
    for n, line in visible_lines(src.read_text("utf-8-sig")):
        if not re.match(r"^\|\s*" + marker + r"\s*\|", line):
            continue
        fields = [part.strip() for part in line.split("|")]
        if len(fields) != 7 or fields[-1]:
            raise ValueError(f"清单第 {n} 行应为五列试读记录")
        _, _, numbers, state, quote, evidence, _ = fields
        ids = [s.strip() for s in numbers.split(",")]
        if not all(re.fullmatch(r"[1-9]|1[0-9]|20", s) for s in ids):
            raise ValueError(f"清单第 {n} 行编号须为 1 至 20，用半角逗号分隔")
        ids = sorted(set(map(int, ids)))
        if state not in ("已解释", "有边界", "待补证") or any(
                value in ("", "-", "___") for value in (quote, evidence)):
            raise ValueError(f"清单第 {n} 行请核对状态、摘句和依据")
        if state == "待补证":
            pending.update(ids)
        hits = [i for i, paragraph in body for _ in range(paragraph.count(quote))]
        if len(hits) == 1:
            locations.append(dict(row=n, ids=ids, state=state, line=hits[0]))
            found.update(ids)
        else:
            unmatched.append(dict(row=n, ids=ids, hits=hits))
    return dict(report=path.name, marker=marker, locations=locations, unmatched=unmatched,
                unlocated=sorted(set(range(1, 21)) - found), pending=sorted(pending),
                presentation_lines=presentation_notes(text, offset),
                note="行号从 1 开始。未定位的题目需人工回读，摘句唯一也不能证明结论成立。")


def questions(lenses):
    # 题库跟随执行脚本版本，个股资料跟随本次工作区。
    book = Path(__file__).resolve().parents[1] / METHOD
    rows = {}
    table = book.read_text("utf-8-sig").partition("| 业务类型 |")[2].splitlines()[1:]
    for line in table:
        if not line.startswith("|"):
            break
        if line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 4 or not all(cells) or cells[0] in rows:
            raise ValueError(f"业务题库格式错误或重复，检查 {METHOD}")
        name, problem, crosscheck, contrary = cells
        rows[name] = dict(question=problem, evidence=crosscheck, contrary=contrary)
    if not rows:
        raise ValueError("缺业务题库")
    for name in lenses:
        if name not in rows:
            raise ValueError(f"未知业务类型 {name}，可选 " + "、".join(rows))
    return {name: rows[name] for name in lenses} if lenses else rows


def iso(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("日期须为 YYYY-MM-DD")
    return date.fromisoformat(value).isoformat()


def history(src, as_of):
    """根据本地清单重建判断链，不验证记录的真实写入时间。"""
    cutoff = iso(as_of)
    result = dict(as_of=cutoff, source=src.name, due=[], active=[], withdrawn=[], events=[], event_based=[],
                  note="按记录日期筛选，事件型需另核。")
    last = {}
    for n, line in enumerate(src.read_text("utf-8-sig").splitlines(), 1):
        if not re.match(r"^\s*\|\s*V7\s*\|", line):
            continue
        try:
            if not line.rstrip().endswith("|"):
                raise ValueError("缺表尾")
            _, marker, key, recorded, action, thesis, source, test, review, _ = (
                c.strip() for c in line.split("|"))
            if iso(recorded) > cutoff:
                continue
            if not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,31}", key):
                raise ValueError("编号须以大写字母开头")
            if action not in ("首记", "维持", "修正", "撤回", "待证"):
                raise ValueError("未知动作")
            old = last.get(key)
            if (old is None) != (action == "首记"):
                raise ValueError("首记缺失或重复")
            if old and (old["date"] > recorded or old["action"] == "撤回"):
                raise ValueError("记录倒序或编号已撤回")
            if any(x in ("", "-", "___") for x in [thesis, source, test]):
                raise ValueError("判断、依据或改判条件缺失")
            if action == "撤回":
                if review != "-":
                    raise ValueError("撤回后复核日填 -")
            elif review != "事件" and iso(review) <= recorded:
                raise ValueError("复核日须晚于记录日")
        except ValueError as exc:
            raise ValueError(f"深度输入清单第 {n} 行，核对 V7 八列记录及日期。{exc}") from exc
        event = dict(key=key, date=recorded, action=action, thesis=thesis,
                     source=source, test=test, review=review, line=n)
        last[key] = event
        result["events"].append(event)
    result["status"] = "有记录" if last else "截至该日无记录"
    for key, item in last.items():
        if item["action"] == "撤回":
            result["withdrawn"].append(key)
        else:
            result["active"].append(key)
            if item["review"] == "事件":
                result["event_based"].append(key)
            elif item["review"] <= cutoff:
                result["due"].append(key)
    return result
