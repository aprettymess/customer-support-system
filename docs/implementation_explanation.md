# Brief Explanation of the Implementation

**AI Powered Customer Support and Issue Management System**  
Muhammad Ramish Saeed · Trainee ID TRN-2026-005135 · PSEB-FDE-General-01  
Repository: https://github.com/aprettymess/customer-support-system

## What was built

A Customer Support and Issue Management System for a Pakistani online store. It reads customer complaints, cleans and classifies them with Python, gets a second opinion and draft replies from an AI tool (Claude) using only anonymised data, checks the AI's work against the original complaints, compares the two approaches, and writes a management report.

## How Python was used

- **Dataset:** 25 self-created records in `data/customers_raw.csv` (24 valid + 1 deliberately broken). They are deliberately messy: extra spaces, lowercase names, priorities like `low`, ` Moderate `, `URGENT`, ratings like `3.0`, `five` and blank. That way the cleaning and exception handling actually have something to do.
- **Data structures:** each customer is a `dict`; all customers are a `list` of dicts; counts are `dict`s; keyword rules are `dict`s of `list`s.
- **Types and conversion:** ratings `str → float → int` (or `None`), priority text → clean label → `int` score, `bool` flags (`is_urgent`, `category_mismatch`), `float` percentages and averages.
- **Strings:** `strip`, `split`/`join`, `lower`, `capitalize`, `title`, `replace`, `find`, slicing, f-strings; masking phone/card/e-mail with a word loop.
- **Conditionals:** priority thresholds (`if/elif/else`), tie-breaks, confidence levels, validation.
- **Loops:** over every record, every keyword, every category; `while` loops for repeated punctuation and card digits; menu loop.
- **Functions:** one job each (`clean_name`, `convert_rating`, `categorise_complaint`, `calculate_priority_score`, `classify_priority`, `count_by_field`, `calculate_statistics`, …).
- **Exception handling:** missing file, bad CSV, invalid priority, invalid/out-of-range rating, unusable row, unexpected errors per row, file write errors, bad AI JSON, API failure (falls back to saved output), invalid menu input.
- **Outputs:** printed table and summary, `data/customers_processed.csv`, comparison CSV, report.

## How AI was used

- **Tools:** Claude, through **Claude Code**, for building the system and producing the main AI analysis and draft replies from the prompt files; and the **Claude API** with a project API key (`python src/main.py --live`) to run the same prompts from the program itself.
- **API usage (logged in `ai/outputs/api_usage_log.csv`):** 2 calls on `claude-haiku-5-5`, 4,183 input and 9,743 output tokens. The replies call succeeded (9 replies, 0 automatic problems). The analysis reply hit the 6,000-token cap and was rejected by Python, which fell back to the verified saved analysis. The cap was then raised to 12,000.
- **Cost limits:** cheapest model by default, token cap per reply, 2 calls per run, 6 per day, y/n confirmation; key kept in a git-ignored `.env` file.
- **Privacy first:** the AI only receives reference codes (R01…) and masked text. Python runs a privacy check before sharing.
- **Prompt refinement:** v1 (one-line prompt) gave free text with unsupported claims and no priorities. v2 added role, context, fixed categories, priority definitions, "no guessing", an evidence field and a JSON schema. v3 is a separate reply-writing prompt with strict no-promise rules.
- **What the AI produced:** per-complaint category, secondary issue, priority, nature, evidence and customer expectation; recurring issues; top-3 critical issues; response templates; improvement areas; recommendations; its own uncertainties; and 9 draft replies for the High priority complaints.

## How results were validated

1. **Automatic AI checks** (156 checks on the analysis): all complaints covered once, allowed labels only, evidence quotes exist in the original text, counts match.
2. **Automatic reply checks:** placeholder used, no promise words, ≤ 90 words.
3. **Python vs AI comparison:** category 23/24 agree (C117 is a two-issue complaint), priority 24/24 agree after fixing the first version of the Python rules (which had 16/24 and produced no Moderate complaints). The fix came from this comparison.
4. **Staff vs system:** two staff-entered categories differ from the text (C111, C117).
5. **Manual review** (`ai/verification_log.md`): v1 had 4 unsupported/inconsistent conclusions, all removed in v2. v2/v3 caveats (assumed return policy, replies that describe actions as done) are flagged for agents.
6. **Live API run:** the same prompts sent through the Claude API. Live replies passed all automatic checks; manual comparison with the saved replies found 3 small wording issues (`ai/verification_log.md`, Iteration 4). A truncated analysis reply was caught and rejected.
7. **Consistency test:** repeatable results; 3/5 paraphrases matched, and the 2 misses show missing keywords.
8. **Unit tests:** 16 tests (`python -m unittest discover tests`), including tests that prove the verifier catches invented evidence and risky replies.

## Limitations

- Small, self-created dataset (24 complaints); percentages are illustrative.
- Keyword rules miss synonyms; AI wording can vary between runs.
- The AI's recommendations are suggestions; costs and feasibility were not assessed.
