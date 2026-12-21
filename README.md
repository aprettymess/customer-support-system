# AI Powered Customer Support and Issue Management System

PSEB FDE Track: Technical Readiness Assessment
**Muhammad Ramish Saeed** · Trainee ID TRN-2026-005135 · Cohort PSEB-FDE-General-01  
Repository: https://github.com/aprettymess/customer-support-system

A Python system that processes customer complaints for an online store, classifies them by category and priority, uses an AI tool (Claude) on anonymised data for deeper analysis and draft replies, verifies the AI's output against the original data, compares the two approaches, and produces a management report.

Pure Python standard library. No packages to install.

## Quick start

```bash
python src/main.py            # full pipeline using the saved, verified AI outputs
python src/main.py --menu     # interactive menu (look up a complaint, list urgent ones)
python src/data_processing.py # Part 1 only
python -m unittest discover tests

# optional: re-run the AI live through the Claude API
#   1. copy .env.example to .env and paste your key after ANTHROPIC_API_KEY=
#   2. run (asks y/n before spending; falls back to saved outputs on any error)
python src/main.py --live
```

**Live API limits (in `src/config.py`):** cheapest model by default (`claude-haiku-5-5`), max 6,000 reply tokens per call, 2 calls per run, max 6 calls per day. Every call's token usage is logged to `ai/outputs/api_usage_log.csv`. The key lives only in `.env`, which git ignores.

Requires Python 3.8+.

## Project structure

```
customer-support-system/
├── data/
│   ├── customers_raw.csv            # self-created dataset (25 rows, messy on purpose)
│   ├── customers_processed.csv      # generated: cleaned + classified, no e-mail/phone
│   └── ai_input_anonymised.csv      # generated: the ONLY data shared with the AI
├── src/
│   ├── config.py                    # categories, keywords, priority rules, file paths
│   ├── data_processing.py           # Part 1: load, clean, classify, statistics
│   ├── ai_analysis.py               # Part 2: anonymise, prompts, AI call, verification
│   ├── comparison.py                # Part 3: Python vs AI, critical issues, consistency
│   ├── report.py                    # Part 3: management report + action plan
│   └── main.py                      # runs the whole workflow / menu
├── ai/
│   ├── prompts/                     # v1 basic → v2 refined → v3 replies (+ filled versions)
│   ├── outputs/                     # AI outputs for each prompt
│   └── verification_log.md          # prompt refinement + manual verification
├── reports/
│   ├── management_report.md         # generated final report
│   ├── Management_Report.docx/.pdf  # submission copies
│   ├── python_vs_ai_comparison.csv
│   └── ai_verification_results.md
├── docs/
│   ├── workflow.md                  # data → AI → report workflow diagram
│   ├── reliability_and_risks.md     # consistency, checking, risks, AI assistant expansion
│   └── implementation_explanation.md
└── tests/test_system.py             # 16 unit tests
```

## Results at a glance

| | |
|---|---|
| Valid complaints | 24 (1 unusable row skipped, 2 bad/missing ratings handled) |
| Categories | Delivery 7 · Payment 6 · Product Defect 4 · Customer Service 4 · Account 3 |
| Priority | High 9 · Moderate 8 · Low 7 |
| Python vs AI agreement | Category 23/24 · Priority 24/24 |
| AI verification | 156 automatic checks, 0 failures; v1 output rejected (4 unsupported claims) |
| Live Claude API run | 2 calls (claude-haiku-5-5, 4,183 in / 9,743 out tokens); replies verified, 0 problems |
| Top 3 critical issues | 1) Payment errors & overdue refunds 2) Safety & account-security risks 3) Lost / repeatedly delayed deliveries |

## Submission checklist

| Requirement | Where |
|---|---|
| Complete Python source code | `src/` |
| Self-created dataset + processed version | `data/customers_raw.csv`, `data/customers_processed.csv` |
| AI prompts and corresponding outputs | `ai/prompts/`, `ai/outputs/` |
| Documentation of the Python and AI workflow | `docs/workflow.md`, `docs/reliability_and_risks.md` |
| Final management report | `reports/management_report.md` (+ `.docx` / `.pdf`) |
| Brief explanation, incl. validation | `docs/implementation_explanation.md`, `ai/verification_log.md` |

## Assessment requirement map

| Part | Requirement | Implementation |
|---|---|---|
| 1 | Load & organise into data structures | `load_raw_records`, list of dicts |
| 1 | Display records | `display_records` |
| 1 | Data types / numeric conversion | `clean_record`, `convert_rating`, `calculate_priority_score` |
| 1 | Clean text with string methods | `clean_name`, `clean_text`, `mask_sensitive_text` |
| 1 | Identify categories | `categorise_complaint` (keyword scoring) |
| 1 | Classify urgent/moderate/low | `classify_priority` (if/elif/else) |
| 1 | Loops, counts, functions | `process_records`, `count_by_field`, `calculate_statistics` |
| 1 | Exception handling | file, CSV, priority, rating, row, write, JSON, API, menu input |
| 1 | Summary | `print_summary` |
| 2 | Structured + refined prompts | `ai/prompts/` v1 → v2 → v3 |
| 2 | Context given, sensitive data protected | `build_ai_input`, `privacy_check` |
| 2 | Verify AI vs original data, flag unsupported claims | `verify_analysis`, `verify_responses`, `ai/verification_log.md` |
| 3 | Compare Python vs AI, explain discrepancies | `comparison.compare`, report §8 |
| 3 | Three most critical issues | report §6 |
| 3 | AI suggested responses | report §9 |
| 3 | Action plan | report §10 |
| 3 | Management report contents | report §1–5, §7, §11 |
| 3 | Workflow, consistency, checking, risks, assistant | `docs/workflow.md`, `docs/reliability_and_risks.md` |
