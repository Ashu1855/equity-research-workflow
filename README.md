# Equity Research Workflow

<a href="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml/badge.svg?branch=main"></a> · <a href="https://github.com/Ashu1855/equity-research-workflow/releases/latest">最新版本</a> · Python 3.10+ · [Apache-2.0](LICENSE)

[English](README.en.md) · [流程图与使用教程](文档/使用教程.md) · [完整公司案例](examples/demo/深度分析.md)

用 Python 和 Markdown 做可复核的上市公司基本面研究。研究者和 AI 助手可以从结论回查证据、复算财务变化，在下一份披露出现后复查当初的判断。

**8 个研究阶段** · **35 项主稿检查** · **20 个试读问题** · 核心工具只需 Python 标准库

**多卖了两成滤芯，为什么毛利少了两成？** 在[虚构案例](examples/demo/案例资料.md)中，练习厂每件毛利从 3 元降到 2 元。按旧毛利，多卖 20 万件能多赚 60 万元。但 120 万件每件少赚 1 元，又损失 120 万元。顺着[主稿](examples/demo/深度分析.md)可以复算这笔账，再看为什么仍无法断言是大客户压价。

![虚构案例，单位为百万元。上年毛利 3.00，销量贡献 0.60，价格影响负 1.20，本年毛利 2.40。](examples/demo/gross-profit.zh.svg)

| 想做什么 | 从这里开始 |
|---|---|
| 用五分钟复算图中差额 | [量价演练](文档/V7研究演练.md) · [原始数据](examples/demo/原表.csv) |
| 让 AI 助手按阶段研究 | [研究总控](.agents/skills/stock-research/SKILL.md) · [企业研究方法](文档/V7企业研究方法.md) |
| 检查一项判断何时被撤回 | [事前记录与试读清单](examples/demo/深度输入清单.md) |

## 从一笔生意开始

1. 选定产品和买方，说明谁决策、谁付款、谁承担库存风险。
2. 登记来源、报告期、原表位置、单位和合并范围。
3. 写出竞争性解释，说明什么证据会改变判断。
4. 将收入、利润和经营现金流的变化与业务事实对照。
5. 保留复查日期和事前判断。盈利预测与估值单独管理。

## 最新研究方法

- **拆清买卖方向**：区分上游采购、下游销售与终端选型、签约、付款。产品图下用[同口径收入构成](文档/V7公司研究写作.md)交代各业务分量。
- **竞品按产品比**：对齐实际供货、销售布局和买方验收条件；上市同行可用同日市值交代规模，不拿市值推份额。
- **券商研报和政策都要查**：记录原件及取舍，不硬凑引用；只在主稿写最重要的经营影响，需要跟踪再开[政策专题](模板/政策影响专题模板.md)。

## 五分钟离线演练

在仓库根目录运行，使用 Python 3.10 及以上版本的标准库。无需账户、联网、第三方包或其他仓库。部分系统使用 python3 命令。

    python -X utf8 脚本/v7.py doctor
    python -X utf8 脚本/v7.py plan 练习厂 --lens 制造
    python -X utf8 脚本/demo.py
    python -X utf8 -m unittest discover -s tests -v

第一条命令列出缺失文件和八类业务问题。第二条给出研究路径，可重复传入 --lens。第三条从虚构原表复算专题稿并打印到终端。练习厂销量增长，毛利却少了 60.000 万元。沿[演练](文档/V7研究演练.md)复算差额，再按日期查看原判断何时撤回。

## 从专题到完整研究

    python -X utf8 examples/demo/脚本/市场与竞争数据源.py
    python -X utf8 脚本/check_depth_spec.py examples/demo/深度分析.md --json
    python -X utf8 脚本/v7.py reading examples/demo/深度分析.md

第一条读取[年度原表](examples/demo/原表.csv)和[财务附表](examples/demo/财务附表.csv)，复算三年财务指标和市场份额。后两条分别检查主稿结构与[清单](examples/demo/深度输入清单.md)中的正文定位。20 问均有对应段落，第 15、19 问仍缺证据。完整过程见[使用教程](文档/使用教程.md)。

## 开始自己的研究

1. 让 AI 助手读[总控](.agents/skills/stock-research/SKILL.md)，或自行按[企业研究方法](文档/V7企业研究方法.md)选问题。命令行只提供辅助检查，取证和撰稿需由研究者或助手完成。
2. 将下方命令中的“公司名”换成简称或证券代码。首次运行会把[清单](模板/深度输入清单模板.md)和[主稿](模板/基本面研究稿.md)复制到仓库的 `private/公司名/`。目录已存在时命令会停止。更新时先保留历史版本，再按[写作指南](文档/V7公司研究写作.md)先讲客户和业务，再解释变化。

       python -X utf8 脚本/v7.py init 公司名

3. 按下列命令定位文字和结构问题。程序按中文二级标题识别章节，目录模式只查文件名含“深度分析”的 Markdown。K7 只检查报告旁的 脚本/市场与竞争数据源.py 是否存在，模型正确性需独立复算。

    python -X utf8 脚本/v7.py read private/公司名/深度分析.md
    python -X utf8 脚本/check_depth_spec.py private/公司名/深度分析.md --json

完整主稿有 26 项硬性检查和 9 项提示。存在硬性缺项返回 1，无输入文件返回 2。短篇示例只演示量价专题，不满足完整主稿标准。通过检查也不能证明证据真实、结论可靠。

文档中的 L1 指速览，L2 指财务底表，L3 指深度主稿，D 指动态追踪。市场测算中的【L0】至【L3】单独表示证据等级，使用前注明各级定义。配图和 HTML 为可选写作建议。

## 按任务选择步骤

`plan` 只显示计划。省略 `--mode` 时仍列出八个阶段。完整基本面研究可运行下列命令，数字对应[总控](.agents/skills/stock-research/SKILL.md)的阶段编号。

    python -X utf8 脚本/v7.py plan 练习厂 --mode research --lens 制造

| --mode | 范围 | 步骤 |
|---|---|---|
| research | 本地基本面研究 | 1–5、7、8 |
| update | 复核变化，保留历史 | 1–5、7 中受影响的环节 |
| product | 单项产品 | 1、3–5、7，涉及金额补 2 |
| valuation | 单独估值 | 1、2、6、7 |
| replay | 按原时点复盘 | 1、2、6、7 |
| audit | 只读审阅 | 1、7 |
| qa | 直接问答 | 无 |

交稿前用 `read` 查看文字提示，用 `reading` 核对清单中记录的正文摘句。默认匹配同目录清单里的“试读-主稿”。其他清单可用 `--checklist 文件路径` 指定。研究稿加 `--draft`，只选择对应记录，稿件路径由你指定。

    python -X utf8 脚本/v7.py reading private/公司名/深度分析.md
    python -X utf8 脚本/v7.py reading examples/demo/专题研究.md --draft

## 公开范围

此版本包含研究指引、模板、离线计算与复核工具。未包含真实研究库、数据下载、双仓登记、远程同步或网页发布。新增文件默认被 Git 忽略。提交前检查放行列表、暂存内容与作者信息。

项目采用 [Apache License 2.0](LICENSE)。详见[贡献与公开前检查](CONTRIBUTING.md)。在仓库根目录运行 `python -X utf8 脚本/check_public.py` 检查候选文件。暂存后加 `--index` 核对即将提交的内容。检查依赖 Git，离线研究示例仍只需要 Python。
