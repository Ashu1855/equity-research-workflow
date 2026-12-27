# Equity Research Workflow

[中文](README.md) · [Walkthrough](文档/使用教程.md) · [Extended methods](文档/扩展研究.md) · [Sample report](examples/demo/深度分析.md) · [Apache-2.0](LICENSE)

<a href="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml/badge.svg?branch=main"></a>　Python 3.10+ · Optional models require Node.js 20+ · This guide follows main

**How can volume rise 20% while gross profit falls 20%?** A fictional filter maker sold 200,000 extra units. At the previous margin of CNY 3 each, that added CNY 600,000. The average price fell CNY 1 across 1.2 million units, wiping out the gain and another CNY 600,000.

![Gross profit in CNY millions. Prior year 3.00, volume +0.60, price −1.20, current year 2.40.](examples/demo/gross-profit.svg)

The [source table](examples/demo/原表.csv) establishes a lower average price. Did buyers demand a discount? A [second reader](examples/demo/opinion.json) points out that a shift toward cheaper models would also fit the data. The [revised thesis](examples/demo/case.json) specifies which matched orders and rebates would distinguish the explanations.

This toolkit helps analysts, independent researchers and AI assistants keep a record of what they knew, how they calculated it and what would change their minds. Markdown holds the argument. Python checks the numbers, references and timeline. Reports, instructions and most command output are in Chinese.

## Reproduce a change of mind

Download or clone **main** and run these read-only commands from the repository root. The Python standard library is enough. Use python3 if needed and keep the Chinese filenames intact.

```sh
python -X utf8 脚本/v7.py doctor
python -X utf8 脚本/demo.py
python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-03-31
python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-04-02
python -X utf8 脚本/case_review.py check examples/demo/evidence.json examples/demo/sealed.json examples/demo/case.json
```

Expect an empty `missing` list and a gross profit decline of CNY 600,000. Claim A1 appears under `due` on March 31 and `withdrawn` on April 2. The final command prints the narrower conclusion and the next test. Compare the [dated log](examples/demo/深度输入清单.md) with the [case materials](examples/demo/案例资料.md).

## Choose a research question

| Question | Starting point | What to check |
|---|---|---|
| How does the business earn cash? | [Eight stages](.agents/skills/stock-research/SKILL.md) · [Methods](文档/V7企业研究方法.md) | Buyer, product, competition and cash conversion |
| Which supplier could win the next order? | [Industry case](examples/demo/industry.json) · [Worksheet](模板/扩展研究底稿.md) | Qualification, substitutes and evidence against the industry thesis |
| What could overturn the thesis? | [Evidence](examples/demo/evidence.json) · [Frozen opinion](examples/demo/sealed.json) | Availability dates, disputed claims and triggers |
| What changed in ownership? | [Synthetic snapshots and tests](tests/test_chips.py) | Share counts, disclosed holders, financing and event windows |
| What is available to common shareholders? | [Forecast inputs](脚本/model/增长输入.json) · [Reconciliation](examples/demo/valuation.json) | Capacity, investment, cash adjustments and terminal assumptions |

```sh
python -X utf8 脚本/v7.py plan Demo --mode research --lens 制造
python -X utf8 脚本/v7.py plan Filters --mode industry
python -X utf8 脚本/v7.py plan Demo --mode full
```

The standard route covers fundamentals. An industry study can end with no qualifying companies. A full study tests industry assumptions against company evidence and adds ownership, growth and valuation where appropriate. A second reader records an independent view before comparing drafts. Review the forecast before pricing it. The planner lists work for humans or assistants to perform.

## Check a report

Start with the [report](模板/基本面研究稿.md) and [checklist](模板/深度输入清单模板.md) templates, or pass a new company name to `v7.py init` to create a directory under private/. Existing folders are preserved. The sample below includes 26 mandatory checks, nine prompts and 20 reading questions. Questions 15 and 19 still lack evidence.

```sh
python -X utf8 examples/demo/脚本/市场与竞争数据源.py
python -X utf8 脚本/check_depth_spec.py examples/demo/深度分析.md --json
python -X utf8 脚本/v7.py reading examples/demo/深度分析.md
python -X utf8 -m unittest discover -s tests -v
```

## Optional model exercise

A separate fictional company has three business lines. With Node.js 20+ installed, run both commands directly. No npm dependencies are needed.

```sh
python -X utf8 脚本/model.py forecast 脚本/model/增长输入.json
python -X utf8 脚本/model.py value 脚本/model/增长输入.json examples/demo/valuation.json
```

With base demand, on-time expansion and a 10% discount rate, changing the exit multiple from 10× to 14× moves the result from CNY 13.87 to 18.48 per share. Terminal value accounts for over 80% in both cases. This illustrates sensitivity in one scenario. See the [model guide](文档/扩展研究.md) for the demand and supply matrix and limitations.

## Upgrading from v1.0.0

Use main for the latest tools. Existing V7 commands, the [price and volume exercise](文档/V7研究演练.md), business mix charts and [policy worksheet](模板/政策影响专题模板.md) remain available. New research plans, evidence checks, independent review records, ownership analysis and scenario models are optional additions.

All examples are synthetic. Checks cannot authenticate a source, establish reviewer independence or validate an investment thesis. The project includes no live data, private archives, synchronization or trade execution. Keep source materials in private/ and outputs in outputs/. Review permissions and staged files using the [contribution guide](CONTRIBUTING.md).
