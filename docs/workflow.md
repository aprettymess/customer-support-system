# Workflow: from raw complaints to the management report

## 1. Flow diagram

```mermaid
flowchart TD
    A[data/customers_raw.csv<br/>25 rows, messy] --> B[Load CSV<br/>load_raw_records]
    B --> C[Clean + convert types<br/>clean_record]
    C -->|unusable row| W[Warnings list<br/>shown in report]
    C --> D[Classify with Python rules<br/>categorise_complaint + priority score]
    D --> E[Statistics<br/>calculate_statistics]
    D --> P[data/customers_processed.csv]
    D --> F[Anonymise<br/>R01..R24, mask phone/card/email]
    F --> G{privacy_check<br/>any name/ID/email/phone?}
    G -->|yes| STOP[Stop, nothing sent]
    G -->|no| H[data/ai_input_anonymised.csv<br/>+ filled prompts]
    H --> I[AI tool: Claude via Claude Code<br/>+ Claude API live run<br/>v2 analysis prompt, v3 reply prompt]
    I --> J[Saved JSON outputs<br/>ai/outputs/]
    J --> K[verify_analysis + verify_responses<br/>evidence, labels, counts, risky promises]
    K --> L[Map R-codes back to customer IDs<br/>inside Python only]
    L --> M[Compare Python vs AI<br/>discrepancies + reasons]
    E --> N[Management report]
    M --> N
    K --> N
    N --> O[reports/management_report.md<br/>+ .docx / .pdf]
    N --> Q[Human review<br/>agent approves replies before sending]
```

## 2. Step by step

| Step | What happens | File / function | Output |
|---|---|---|---|
| 1 | Read raw CSV into a list of dictionaries | `data_processing.load_raw_records` | list of dicts (all strings) |
| 2 | Clean names/text, normalise priority, convert rating `str → float → int`, skip unusable rows | `clean_record`, `convert_rating`, `normalise_priority` | clean records + warnings |
| 3 | Category = most keyword hits (tie → staff category); priority score = stated base + urgent words ± rating; label by thresholds | `categorise_complaint`, `calculate_priority_score`, `classify_priority` | `python_category`, `python_priority` |
| 4 | Counts per category/priority/channel, averages, urgent list | `calculate_statistics` | stats dict |
| 5 | Save processed dataset (no e-mail/phone, masked text) | `save_processed` | `data/customers_processed.csv` |
| 6 | Replace IDs with R-codes, mask numbers, check nothing personal remains | `ai_analysis.build_ai_input`, `privacy_check` | `data/ai_input_anonymised.csv` |
| 7 | Insert data into prompt templates; get AI output (saved, or live API with `--live`) | `build_prompt`, `get_ai_output`, `call_claude` | JSON analysis + replies |
| 8 | Verify AI output against original data | `verify_analysis`, `verify_responses` | issues list |
| 9 | Compare Python vs AI, rank critical issues, consistency test | `comparison.py` | `reports/python_vs_ai_comparison.csv` |
| 10 | Build report | `report.build_report` | `reports/management_report.md` |

## 3. Where Python ends and AI begins

| Python does (deterministic, repeatable) | AI does (judgement, language) | Human does |
|---|---|---|
| Loading, cleaning, type conversion | Reads meaning of each complaint | Approves every customer reply |
| Keyword category + priority score | Second-opinion category/priority + secondary issue | Decides when Python and AI disagree |
| Counting and statistics | Groups recurring issues across categories | Confirms actions (refund, lock account) really happened |
| Privacy masking + privacy check | Drafts replies and recommendations | Updates keywords/rules from misses |
| Verifying AI output, comparing results | Lists its own uncertainties | Owns the action plan |
