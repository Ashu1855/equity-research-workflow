# Equity Research Workflow · 可复核的个股与行业研究

[English](README.en.md) · [使用教程](文档/使用教程.md) · [扩展研究](文档/扩展研究.md) · [虚构研究稿](examples/demo/深度分析.md) · [Apache-2.0](LICENSE)

<a href="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml/badge.svg?branch=main"></a>　Python 3.10+ · 增长与估值另需 Node.js 20+ · 当前指南适用 main

**销量增加 20%，毛利为什么反而减少 20%？** 虚构的练习厂多卖了 20 万件滤芯，按原来每件 3 元毛利，能多赚 60 万元。但平均售价下降了 1 元，按当年销量 120 万件计算，毛利少了 120 万元。毛利从 300 万元降到 240 万元。

![练习厂毛利变动，单位百万元。上年 3.00，销量增加 0.60，价格减少 1.20，本年 2.40。](examples/demo/gross-profit.zh.svg)

[原表](examples/demo/原表.csv)可以证明平均售价下降。要断言是客户压价，还缺同一客户、同一规格的净价。产品组合变化也能拉低均价。[独立反方](examples/demo/opinion.json)提出这个解释后，[综合判断](examples/demo/case.json)撤回了“原价扩量”，并列出下次要查的订单和返利明细。

这个仓库给独立研究者、分析师和协作写稿的 AI 助手使用。用 Markdown 记录判断和原件位置，用 Python 核对数字、正文与历史版本。下一份披露到来时，可以查清当时知道什么、后来哪项判断失效。

## 五分钟复现这次改判

下载 **main** 或克隆仓库，在根目录执行。以下命令只读，Python 标准库即可，离线可用。部分系统将 python 换成 python3。

```sh
python -X utf8 脚本/v7.py doctor
python -X utf8 脚本/demo.py
python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-03-31
python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-04-02
python -X utf8 脚本/case_review.py check examples/demo/evidence.json examples/demo/sealed.json examples/demo/case.json
```

预期看到 `missing` 为空，毛利减少 60 万元。判断 A1 在 3 月 31 日到期，4 月 2 日转入 `withdrawn`。最后一条打印定性结论、证伪条件和复核日期。对照[事前记录](examples/demo/深度输入清单.md)和[案例资料](examples/demo/案例资料.md)即可复查。

## 按问题选择工作流

| 研究问题 | 从哪里开始 | 能复查什么 |
|---|---|---|
| 公司靠什么赚钱 | [八阶段总控](.agents/skills/stock-research/SKILL.md) · [企业研究方法](文档/V7企业研究方法.md) | 买方、产品、竞品、财务和现金变化 |
| 采购会流向谁 | [行业推演示例](examples/demo/industry.json) · [扩展底稿](模板/扩展研究底稿.md) | 替代条件、验收门槛、空缺证据和企业反例 |
| 哪些结论站得住 | [证据表](examples/demo/evidence.json) · [反方封存](examples/demo/sealed.json) | 截止日、冲突、引用、缩窄后的判断和跟踪行动 |
| 持股变化能说明什么 | [筹码示例与测试](tests/test_chips.py) | 当时可见的股本、持股、两融、潜在供给和公告窗口 |
| 增长能否转成股东现金 | [增长输入](脚本/model/增长输入.json) · [估值桥表](examples/demo/valuation.json) | 产能约束、再投资、普通股现金、终值与折现率敏感性 |

```sh
python -X utf8 脚本/v7.py plan 练习厂 --mode research --lens 制造
python -X utf8 脚本/v7.py plan 滤芯行业 --mode industry
python -X utf8 脚本/v7.py plan 练习厂 --mode full
```

**普通深研**聚焦基本面。**独立行业**从真实交易推到采购、替代和机会，允许没有候选公司。**全面研究**再用企业证据反查行业判断，按授权加入筹码、增长和估值。独立反方先写初判，再与主稿对照。增长假设经复核后才进入估值。plan 只列计划，具体取证、撰稿和核准由研究者负责。

## 在已有研究上继续

从[主稿模板](模板/基本面研究稿.md)和[输入清单](模板/深度输入清单模板.md)起步，或用 `v7.py init` 加公司简称在 private/ 下建稿。已有目录会保留。下面用练习厂复算市场与财务数据，跑 26 项硬检查、9 项提示和 20 问正文定位。第 15、19 问仍有证据缺口。

```sh
python -X utf8 examples/demo/脚本/市场与竞争数据源.py
python -X utf8 脚本/check_depth_spec.py examples/demo/深度分析.md --json
python -X utf8 脚本/v7.py reading examples/demo/深度分析.md
python -X utf8 -m unittest discover -s tests -v
```

## 可选演练 · 从扩产到估值

另用一家虚构多业务企业，避免把练习厂的历史数据当成预测。安装 Node.js 20+ 后直接执行，无需 npm 安装。

```sh
python -X utf8 脚本/model.py forecast 脚本/model/增长输入.json
python -X utf8 脚本/model.py value 脚本/model/增长输入.json examples/demo/valuation.json
```

基准需求、按期投产、折现率 10% 时，退出市盈率从 10 倍换成 14 倍，每股试算值从 13.87 元升至 18.48 元。两种结果中终值占比都超过八成。先看哪种经营证据支持这个倍数，再看点估计。这里仅演示一个情景，完整比较和适用边界见[扩展指南](文档/扩展研究.md)。

## 从 v1.0.0 升级

使用 main 获取新增功能。保留 V7 原命令、业务构成图、[量价演练](文档/V7研究演练.md)和[政策专题](模板/政策影响专题模板.md)。在这些基础上新增研究范围选择、独立反方记录、行业与公司双向核对、筹码和情景模型。旧底稿可继续使用，新增台账按需另建。

所有示例均为虚构。结构检查和算术复算无法证明来源真实、独审实际发生或结论可靠。仓库不含真实研究库、数据下载、账户连接、远程同步或交易执行。真实资料放 private/，输出放 outputs/。公开前逐项核授权与暂存内容，见[贡献指南](CONTRIBUTING.md)。
