"""复算虚构案例。市场参数来自案例资料 M，财务输入来自两张 CSV。"""
import csv
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return {r["年度"]: {k: D(v) for k, v in r.items() if k != "年度" and v}
                for r in csv.DictReader(f)}


def market(replacements=4):
    # 年度验收量（万件）和金额（万元），乙厂金额取未舍入值。
    vendors = {"练习厂": (120, 1080), "甲厂": (160, 1280), "乙厂": (120, 1240)}
    size = 6000 * D("0.60")
    volume = sum(q for q, _ in vendors.values())
    if sum(v for _, v in vendors.values()) != size:
        raise ValueError("供应商金额与采购统计不符")
    return size, 100 * D(str(replacements)) * 9, {
        name: (D(q) / volume * 100, v / size * 100) for name, (q, v) in vendors.items()}


def balance(r):
    inv = sum(r[k] for k in ("原材料", "在产品", "库存商品"))
    assets = r["现金"] + r["应收账款"] + inv + r["固定资产"]
    debt = r["应付账款"] + r["合同负债"] + r["预收款项"]
    if assets != debt + r["权益"]:
        raise ValueError("资产负债表不平")
    return inv, assets, debt


def financials():
    sales, accounts = rows("原表.csv"), rows("财务附表.csv")
    if set(sales) != {"2023", "2024", "2025"} or set(accounts) != set(sales) | {"2022"}:
        raise ValueError("请核对年份")
    prev = accounts["2022"]
    for year in sorted(sales):
        s, r = sales[year], accounts[year]
        inv, assets, debt = balance(r)
        inv0, assets0, debt0 = balance(prev)
        rev, cost = s["收入万元"], s["成本万元"]
        gross = rev - cost
        profit = gross - sum(r[k] for k in ("销售费用", "管理费用", "研发费用", "所得税"))
        wc = inv - inv0 + r["应收账款"] - prev["应收账款"] - (debt - debt0)
        cfo = profit + r["折旧"] - wc
        checks = {
            "量价": rev == s["销量万件"] * s["单价元"],
            "经营现金": cfo == s["经营现金净额万元"],
            "现金": prev["现金"] + cfo - r["资本开支"] - r["分红"] == r["现金"],
            "权益": prev["权益"] + profit - r["分红"] == r["权益"],
            "固定资产": prev["固定资产"] + r["资本开支"] - r["折旧"] == r["固定资产"],
        }
        for key, ok in checks.items():
            if not ok:
                raise ValueError(f"{year} {key}不符")
        ar_turn = 2 * rev / (r["应收账款"] + prev["应收账款"])
        inv_turn = 2 * cost / (inv + inv0)
        equity = (r["权益"] + prev["权益"]) / 2
        yield year, {"毛利": gross, "净利润": profit, "营运资金增加": wc, "经营现金流": cfo,
                     "总资产": assets, "毛利率%": gross / rev * 100, "净利率%": profit / rev * 100,
                     "ROE%": profit / equity * 100, "资产负债率%": debt / assets * 100,
                     "应收账款周转率": ar_turn, "存货周转率": inv_turn,
                     "总资产周转率": 2 * rev / (assets + assets0),
                     "权益乘数": (assets + assets0) / 2 / equity,
                     "应收天数": 365 / ar_turn, "存货天数": 365 / inv_turn}
        prev = r


def self_test():
    top, bottom, shares = market()
    if top != bottom or market(3)[1] != 2700 or market(5)[1] != 4500:
        raise ValueError("核对基准与替换频次")
    last = rows("原表.csv")["2025"]
    if (last["销量万件"], last["收入万元"]) != (120, 1080):
        raise ValueError("核对调查与原表")
    return dict(financials())


if __name__ == "__main__":
    for year, values in self_test().items():
        print(year, " ".join(f"{k}={v:.3f}" for k, v in values.items()))
    top, bottom, shares = market()
    print(f"自上而下 {top:.3f} 万元，自下而上 {bottom:.3f} 万元")
    for name, (volume, value) in shares.items():
        print(f"{name} 数量份额 {volume:.3f}% 金额份额 {value:.3f}%")
