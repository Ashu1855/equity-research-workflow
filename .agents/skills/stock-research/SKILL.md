---
name: stock-research
description: 个股基本面研究 V7。组织上市公司研究、更新与复核。
---

# 组织上市公司研究、更新与复核

先看[企业研究方法](../../../文档/V7企业研究方法.md)与[深度输入清单](../../../模板/深度输入清单模板.md)。完整基本面走 1–5、7、8。问答直接回答，专题限于指定范围，复盘只使用当时可得材料。

1. [确认主体、时点与研究范围](../stock-intake/SKILL.md)
2. [核对报表、现金与资本回报](../stock-financials/SKILL.md)
3. [登记证据、冲突与反例](../stock-evidence/SKILL.md)
4. [还原客户交易和产品经济性](../stock-business-products/SKILL.md)
5. [界定市场、竞争与替代](../stock-industry-competition/SKILL.md)
6. [单独处理估值或复盘](../stock-model-valuation/SKILL.md)
7. [独立复算和试读](../stock-review/SKILL.md)
8. [交付本地研究稿](../stock-delivery/SKILL.md)

在仓库根目录运行 `python -X utf8 脚本/v7.py plan 公司名 --mode research` 查看基本面路径。专题、更新和复盘按 [任务类型](../../../README.md) 选步骤。首次建稿用 `init 公司名`，更新前用 `followup` 按截止日重读旧判断。第 7 步用 `reading` 核对清单摘句，再回到原始依据复算。

交稿前按[写作指南](../../../文档/V7公司研究写作.md)检查第一段。保留竞争解释和改判条件。缺资料时指出影响，不虚构来源或声称通过验收。

普通深研按原基本面步骤。明确委托全面研究时先读[扩展指南](../../../文档/扩展研究.md)，用 plan 的 full 模式列出适用模块。行业单独用 industry，允许无候选。增长、筹码、估值均须在委托范围内，先核取材、反方初判和增长复核状态。
