# Equity Research Workflow

<a href="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml/badge.svg?branch=main"></a> · <a href="https://github.com/Ashu1855/equity-research-workflow/releases/latest">Latest release</a> · Python 3.10+ · [Apache-2.0](LICENSE)

[中文](README.md) · [Worked example](examples/demo/深度分析.md) · [Workflow and tutorial](文档/使用教程.md)

A small, offline toolkit for analysts and AI assistants working with Chinese company reports. Trace a claim to its supporting evidence, check the arithmetic, then revisit the claim using only information recorded by a chosen date.

**Start with a puzzle.** A fictional filter manufacturer sold 20% more units. Gross profit fell from CNY 3 million to CNY 2.4 million. Each unit earned CNY 2 instead of CNY 3. Did a customer negotiate a discount, or did buyers shift toward cheaper models? The accounts show what changed. To distinguish the two explanations, compare prices for the same customer and model after rebates.

![Gross profit in CNY millions. Volume added 0.60 and lower prices cost 1.20, taking gross profit from 3.00 to 2.40.](examples/demo/gross-profit.svg)

| Goal | Start here |
|---|---|
| Reproduce the numbers | [Source data](examples/demo/原表.csv) · [Walkthrough](文档/V7研究演练.md) |
| Guide an AI assistant through eight stages | [Controller](.agents/skills/stock-research/SKILL.md) · [Research method](文档/V7企业研究方法.md) |
| See when a claim was withdrawn | [Decision history and reading checklist](examples/demo/深度输入清单.md) |

## What to check before writing

- Separate purchases from sales. Identify the buyer, the person choosing the product, the contracting party, and the payer. After showing the products, add a [comparable revenue mix](文档/V7公司研究写作.md).
- Compare alternatives for the same purchase using actual supply, sales footprint, and acceptance criteria. Same-date market cap describes listed peers' size, not product share.
- Look for relevant brokerage research and check material policies against primary sources. Record what you checked even when you do not cite it. Keep the largest operating effects in the main report and use the [policy note template](模板/政策影响专题模板.md) for detail.

## Run the example

Use Python 3.10 or later from the repository root. No account, package installation or network connection is required. Substitute python3 if needed. Keep the Chinese filenames and the manufacturing lens 制造 as written. The reports, skill instructions, headings recognized by the checker and most CLI output are in Chinese.

    python -X utf8 脚本/v7.py doctor
    python -X utf8 脚本/v7.py plan Demo --mode research --lens 制造
    python -X utf8 脚本/demo.py
    python -X utf8 examples/demo/脚本/市场与竞争数据源.py
    python -X utf8 脚本/check_depth_spec.py examples/demo/深度分析.md --json
    python -X utf8 -m unittest discover -s tests -v

Expect an empty missing list and eight business lenses. The demo prints the short note. The case script checks three years of accounts and prints turnover ratios and market shares. Amounts in the [source table](examples/demo/原表.csv) are in CNY 10,000, quantities in 10,000 units and unit prices in CNY. All people, transactions and financial data are synthetic.

## How a review works

```mermaid
flowchart LR
    A["1 Scope and date"] --> B["2 Accounts"]
    B --> C["3 Evidence"] --> D["4 Product and buyer"] --> E["5 Competition"]
    E --> G["7 Review"]
    B -.-> F["6 Valuation or replay on request"]
    F --> G
    G --> H["8 Local report"]
    G -->|Conflicting evidence| C
```

The [controller](.agents/skills/stock-research/SKILL.md) links to eight Markdown guides. An analyst or assistant gathers evidence and writes the report. The CLI prints plans and checks local files. Use research for a full business review, update for new information, product for a single product, audit for a read-only review and qa for a direct answer. Valuation and historical replay have separate modes, valuation and replay.

### Check a claim before and after new evidence

    python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-03-31
    python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-04-02
    python -X utf8 脚本/v7.py reading examples/demo/深度分析.md

On March 31, A1 is due. On April 2, A1 has been withdrawn and B1 awaits transaction data. Dates filter the recorded history. They cannot authenticate when a row was written. The reading command matches checklist excerpts to line numbers. Questions 15 and 19 still need evidence even though all twenty questions have locations.

### Start a local case

    python -X utf8 脚本/v7.py init MyCompany
    python -X utf8 脚本/v7.py read private/MyCompany/深度分析.md
    python -X utf8 脚本/v7.py reading private/MyCompany/深度分析.md
    python -X utf8 脚本/check_depth_spec.py private/MyCompany/深度分析.md --json

Only init creates the case folder and copies the templates. It refuses to overwrite an existing directory. Fill in the source ledger and report before interpreting the checks. A fresh template will fail the full review. The checker reports 26 required signals and nine advisory ones. Exit codes are 0 for no required omissions, 1 for required omissions and 2 for missing input. Passing cannot validate sources or prove a claim.

## Scope

The toolkit excludes private research, data acquisition, account integrations and publishing. Git ignores private/ and outputs/ by default. Review any files before sharing them.

## Contributing and license

See the [contribution guide](CONTRIBUTING.md) for local tests, privacy checks and the CI matrix. Run `python -X utf8 脚本/check_public.py` in a Git checkout to check candidate files. Add `--index` after staging to check the exact Git snapshot. The research demo works without Git.

Licensed under the [Apache License 2.0](LICENSE).
