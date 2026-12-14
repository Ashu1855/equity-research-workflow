"""只演示固定的虚构案例，输出 Markdown 到标准输出。"""
import csv
from decimal import Decimal
from pathlib import Path

from v7 import reconcile

SOURCE = Path(__file__).resolve().parents[1] / "examples/demo/原表.csv"


def render():
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        if Decimal(row["销量万件"]) * Decimal(row["单价元"]) != Decimal(row["收入万元"]):
            raise ValueError("量价与收入不符")
    old, new = rows[-2:]

    def change(key):
        return Decimal(new[key]) - Decimal(old[key])

    volume = change("销量万件") * Decimal(old["单价元"])
    price = change("单价元") * Decimal(new["销量万件"])
    result = reconcile([old["收入万元"]], [new["收入万元"]], "80.000", [str(volume), str(price)])
    gross = change("收入万元") - change("成本万元")
    cash = change("经营现金净额万元")
    if not (result["matches_reported"] and result["effects_balance"] and volume > 0 > price
            and gross < 0 and cash < 0):
        raise ValueError("输入已偏离虚构案例，需重审文字")
    return f"""# 练习厂卖出更多滤芯，毛利为何下降？

> 虚构教学案例 · 2026-04-02 · 金额单位为万元

练习厂的收入全部来自向设备厂直销滤芯。客户验收后，练习厂按件确认收入。
2025 年销量从 {old['销量万件']} 万件升至 {new['销量万件']} 万件，每件均价从 {old['单价元']} 元降至 {new['单价元']} 元。

## 新增销量带来多少收入

沿用上年单价，多卖的滤芯可增加收入 {volume:.3f}。按本年销量计算，降价抵消了 {-price:.3f}。
收入净增 {result['rounded']}，同期成本增加 {change('成本万元'):.3f}，毛利减少 {-gross:.3f}。
经营现金净额减少 {-cash:.3f}。缺少收款和备货明细，尚不能把现金变化归因于客户拖欠。

## 为什么撤回原判断

前两年均价持平，今年已经无法维持原价扩量。大客户压价和低价客户占比上升都可能拉低均价。
下次核对同客户、同规格、扣除返利后的成交价。若价格稳定，优先检查客户组合。

复算依据见原表.csv 的年度行，判断变化见深度输入清单.md 的 A1 和 B1。"""


if __name__ == "__main__":
    print(render())
