# 个股与行业研究工作流

面向分析师和 AI 助手的离线工具。把公司披露和行业线索整理成**可复核的研究稿和跟踪清单**。

[English](README.en.md)　·　[入门教程](文档/使用教程.md)　·　[扩展指南](文档/扩展研究.md)　·　<a href="https://github.com/Ashu1855/equity-research-workflow/releases/tag/v1.1.0">v1.1.0 更新说明</a>

![三条研究路径的虚构成果示例。个股基本面拆解收入，毛利从 300 降至 240 万元。独立行业区分第二供应商已交付和可清洗滤芯待验证。全面研究经独立复核后撤回原价扩量判断，跟踪同规格净价。可选分析展示股本结构、三种投产进度的收入预测与复核后的每股估值。](assets/workflow.zh.svg)

## 选一条研究路径

| 研究入口 | 重点核对 | 成果与模板 |
| --- | --- | --- |
| **个股基本面** `research` | 客户、产品、利润与现金流 | [公司研究稿](模板/基本面研究稿.md)与[研究清单](模板/深度输入清单模板.md) |
| **独立行业** `industry` | 采购决策、替代方案与验收门槛 | [行业底稿](模板/扩展研究底稿.md)与候选筛选依据 |
| **全面研究** `full` | 订单、交付和回款能否支持行业假设 | [综合判断与跟踪项](examples/demo/case.json)，含证伪条件 |

[证据表](examples/demo/evidence.json)把判断连到原件位置和可用日期。复核者先读原件，独立写下[反方意见](examples/demo/opinion.json)，再对照主稿。分歧没有解决时，先缩小结论范围或补查材料。

## 用两条命令试跑

<a href="https://github.com/Ashu1855/equity-research-workflow/archive/refs/tags/v1.1.0.zip">下载源码 ZIP</a> 并解压，或克隆本仓库。在根目录使用 Python 3.10+，无需安装第三方包。

```sh
python -X utf8 脚本/v7.py doctor
python -X utf8 脚本/v7.py plan 示例公司 --mode full
```

第一条应显示 `"missing": []`。第二条列出研究模块和问题，不写文件。将 `full` 换成 `research` 或 `industry` 即可查看其他路径。实际取证、写稿与核准由研究者负责。

**开始自己的研究**　按[企业研究方法](文档/V7企业研究方法.md)选择问题，或让 AI 助手从[研究总控](.agents/skills/stock-research/SKILL.md)开始。用 `v7.py init` 加公司简称，在 `private/` 新建清单和主稿，已有目录不会覆盖。

## 按需增加分析

- **筹码结构**　用[持股快照示例](tests/test_chips.py)核对截止日可见的股本、持股披露、两融和公告窗口。适用范围限于股本能勾稽的单一普通 A 股。
- **增长预测与估值**　从[分部经营假设](脚本/model/增长输入.json)推到产能和现金流，按[普通股口径](examples/demo/valuation.json)调整利润与现金，复核后再比较估值。仅这组模型另需 Node.js 20+，无需 npm 包。

<details>
<summary>可选演练 · 一项判断如何被新证据推翻</summary>

对照虚构公司的[原表](examples/demo/原表.csv)、[研究稿](examples/demo/深度分析.md)和[事前记录](examples/demo/深度输入清单.md)。下列命令复算量价影响，再按日期回看撤回的判断 `A1`。

```sh
python -X utf8 脚本/demo.py
python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-04-02
```

[行业推演示例](examples/demo/industry.json)另列替代路线与验证条件。增长和估值使用另一家虚构企业。

</details>

---

示例均为虚构。程序检查结构、引用和算术，无法鉴定原件或确认复核者身份。仓库不含实时取数或交易执行。V7 原命令继续可用。

[贡献与隐私检查](CONTRIBUTING.md)　·　[Apache-2.0](LICENSE)　·　<a href="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml">自动测试</a>
