# Equity Research Workflow

An offline toolkit for analysts and AI assistants. Turn company filings and industry evidence into a **research report you can audit** and a list of signals that would change your view.

[中文](README.md) · [Walkthrough](文档/使用教程.md) · [Extended methods](文档/扩展研究.md) · <a href="https://github.com/Ashu1855/equity-research-workflow/releases/tag/v1.1.0">v1.1.0 release notes</a>

![Synthetic outputs by scope. Company research shows gross profit falling from CNY 3.0m to 2.4m. Industry research distinguishes deliveries from an untested substitute. Independent review drops the flat-price assumption and calls for matched prices. Optional examples cover share structure, three capacity scenarios and per-share values after forecast review.](assets/workflow.en.svg)

## Choose a research path

| Scope | Question | What you keep |
| --- | --- | --- |
| **Company**<br>`research` | How do sales turn into cash? | [Report template](模板/基本面研究稿.md) and [research checklist](模板/深度输入清单模板.md) |
| **Industry**<br>`industry` | Which substitutes can buyers use? | [Worksheet](模板/扩展研究底稿.md) for candidates and evidence gaps |
| **Combined**<br>`full` | Do orders support the industry thesis? | [Thesis and follow-up record](examples/demo/case.json) with review dates and tests |

The [evidence log](examples/demo/evidence.json) records where each claim came from and when the information became available. A second reader studies the sources and records a [counterargument](examples/demo/opinion.json) before reading the draft. Narrow disputed claims or gather more evidence.

## Try it with two commands

<a href="https://github.com/Ashu1855/equity-research-workflow/archive/refs/tags/v1.1.0.zip">Download and extract the source ZIP</a> or clone this repository. Run from the root with Python 3.10+ and the standard library. Keep the Chinese filenames intact. Most output, guides and templates are in Chinese.

```sh
python -X utf8 脚本/v7.py doctor
python -X utf8 脚本/v7.py plan Demo --mode full
```

Expect `"missing": []` followed by a plan and research questions. Try `research` or `industry` in place of `full`. These commands only display information. Researchers gather evidence, write the report and approve assumptions.

**Start your own project** with the [research method](文档/V7企业研究方法.md) or give an AI assistant the [workflow instructions](.agents/skills/stock-research/SKILL.md). Pass a company name to `v7.py init` to create a checklist and report under `private/`. Existing directories are preserved.

## Optional analysis

- **Ownership** · Use the [snapshot examples](tests/test_chips.py) to check share counts, disclosed holders, margin financing and event windows as of a cutoff date. The tool covers a single class of ordinary A shares with reconcilable share counts.
- **Forecasts and valuation** · Translate [segment assumptions](脚本/model/增长输入.json) into capacity needs and cash flows. [Reconcile earnings and cash](examples/demo/valuation.json) for common shareholders before reviewing the forecast and testing valuations. Only these models require Node.js 20+. No npm packages are needed.

<details>
<summary>Optional exercise · Revisit a thesis after new evidence</summary>

Compare a fictional company’s [source table](examples/demo/原表.csv), [report](examples/demo/深度分析.md) and [dated log](examples/demo/深度输入清单.md). Recalculate the price and volume effects, then look for claim `A1` under `withdrawn`.

```sh
python -X utf8 脚本/demo.py
python -X utf8 脚本/v7.py followup examples/demo/深度输入清单.md --as-of 2026-04-02
```

The [industry example](examples/demo/industry.json) examines substitution and qualification. The forecasting and valuation examples use a different fictional company.

</details>

---

All examples are synthetic. Checks cover structure, references and arithmetic. Researchers must verify sources and reviewer independence. The toolkit includes no live data feeds or order execution. Existing V7 commands remain available.

[Contributing and privacy](CONTRIBUTING.md) · [Apache-2.0](LICENSE) · <a href="https://github.com/Ashu1855/equity-research-workflow/actions/workflows/ci.yml">Automated tests</a>
