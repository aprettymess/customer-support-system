# AI Prompt History and Verification Log

This file records every prompt sent to the AI tool, what came back, how it was checked against the original customer data, and what was changed as a result.

- **AI tool used:** Claude, through Claude Code. The analysis and draft replies in `ai/outputs/output_v*` were produced with Claude in Claude Code from these exact prompt files. The same prompts were then run through the Claude API with a project API key (`python src/main.py --live`); see "Iteration 4" below.
- **Data shared with the AI:** only `data/ai_input_anonymised.csv`: reference code (R01–R24), channel, staff category, staff priority, rating and complaint text with phone/card/e-mail values masked. **No** customer IDs, names, e-mails or phone numbers. Python runs `privacy_check()` before anything is shared and stops if any sensitive value is found.
- **Mapping back:** the `R01 → C101` table exists only inside Python (`make_reference_map`). It is never sent to the AI.

---

## Iteration 1: basic prompt (`prompts/prompt_v1_basic.md`)

**Prompt:** one line ("Analyse them and tell me the main problems and what we should do") + the data.
**Output:** `outputs/output_v1_basic.md` (free text).

### v1 review: checked against the original data

| # | AI statement | Check against data | Verdict |
|---|---|---|---|
| 1 | "Billing and delivery are your biggest problem areas" | Python: Delivery 7, Payment 6 of 24 | ✔ Supported |
| 2 | "Average rating is around 2 out of 5" | Python: 2.18 (22 valid ratings) | ✔ Supported |
| 3 | "Most customers are quite unhappy" | 14 of 22 ratings are 1 or 2 (64%) | ✔ Supported |
| 4 | "Your courier partner seems to be the weak point … consider switching couriers" | Only 3 complaints blame the courier/rider directly (R12, R16, R17). No complaint says *why* parcels are late | ✘ **Unsupported cause**: a guess presented as a finding |
| 5 | "Recall the kettle model if needed" | One complaint (R03) about one kettle | ⚠ Over-reach: one case is not evidence for a recall. Changed to "hold and inspect the batch" |
| 6 | "Offer compensation vouchers to unhappy customers" | Nothing in the data about vouchers; it is a financial commitment | ✘ **Unsupported**, and risky to promise |
| 7 | "Hire more support agents" | 4 support complaints; data does not show staffing levels | ✘ Unsupported conclusion. The data shows *symptoms* (no answer, automated replies), not the cause |
| 8 | "Add two-factor security" | R05 shows the store **already uses OTP** | ✘ **Inconsistent with the data** |
| 9 | Called R18 "a possible hacked account" under Account | R18 says password changed **and an order was placed with the saved card** | ⚠ Severity understated, no priority given |
| 10 | Category names "Billing and refunds", "Shipping problems", "Product quality" | Our categories are Payment / Delivery / Product Defect / Customer Service / Account | ✘ Labels don't match, can't be compared with Python |
| 11 | No priority for any complaint | Assessment needs High/Moderate/Low for each | ✘ Missing |

### What was wrong with the prompt, and the fix

| Problem in v1 output | Cause in the prompt | Fix in v2 |
|---|---|---|
| Free text, cannot be checked by code | No output format | Exact **JSON schema** required |
| Own category names | Categories not given | Fixed list of 5 categories + definition of "Account" |
| No priorities | Not asked | Priority list with **definitions** of High / Moderate / Low |
| Guessed causes (courier, staffing) | No rule against guessing | "Use only the information in the data … put guesses under *uncertainties*" |
| Claims can't be traced | No evidence asked for | **`evidence`** field: a phrase copied word for word from the complaint (Python checks it exists) |
| Some rows only mentioned in groups | Not asked to cover all | "Analyse all rows; do not skip any" + Python checks every ref is present |
| Staff labels taken at face value | Not told they may be wrong | "stated_category … may be wrong. Judge from the complaint text" |
| No role/context | – | ROLE + CONTEXT sections; told the data is anonymised and not to guess masked values |

---

## Iteration 2: refined analysis prompt (`prompts/prompt_v2_refined.md`)

**Output:** `outputs/output_v2_analysis.json` (used by the system).

### Automatic checks (run by `verify_analysis()` every time the program runs)

| Check | Result |
|---|---|
| Every one of the 24 refs analysed exactly once, no unknown refs | ✔ |
| Category always one of the 5 allowed values | ✔ |
| Priority always High / Moderate / Low | ✔ |
| `evidence` phrase really appears in that complaint (detects invented quotes) | ✔ 24 / 24 |
| Recurring-issue and critical-issue refs exist and counts equal the number of refs | ✔ |
| **Total** | 156 checks, 0 problems (see `reports/ai_verification_results.md`) |

### Manual checks (claims the code cannot verify)

| AI claim | Check | Verdict |
|---|---|---|
| Critical #1 "lowest ratings (1/5)" for R01, R06, R14 | All three have rating 1 | ✔ |
| Critical #1 "one customer threatens consumer court" | R06: "I will go to consumer court" | ✔ |
| Critical #3 "medicine order delayed three times" | R22: "third time my order is delayed. I ordered medicines" | ✔ |
| R11 is Payment, not Customer Service as staff entered | Text is about a promo discount not applied to the bill | ✔ AI corrected a staff error (Python agrees) |
| R17 primary = Product Defect, secondary = Delivery | Item broken **and** rider issue; Python chose Delivery (keyword tie) | ⚠ Both defensible. Logged as a discrepancy, AI flagged it itself under *uncertainties* |
| Recurring issue "Delayed, stuck or missing deliveries" includes R07 | R07 was one day late and only feedback | ⚠ Technically correct but inflates the issue slightly; noted |
| Response templates refer to "our return policy" | No return policy was given to the AI | ⚠ **Assumption**: agent must check the real policy before using the template |
| Recommendation "Investigate the kettle and blender batches" | R03 (kettle) and R21 (blender), one complaint each | ✔ Reasonable as an *investigation*, not a conclusion |

**Decision:** v2 output accepted as the AI analysis, with the three ⚠ notes above carried into the report as caveats.

---

## Iteration 3: suggested responses (`prompts/prompt_v3_responses.md`)

**Why a separate prompt:** keeping reply-writing apart from analysis gives shorter, focused prompts and lets us add strict reply rules (no invented names/amounts/dates, no promises, safety first, 90-word limit).
**Selected complaints:** the 9 complaints Python marked High priority (R01, R03, R06, R09, R12, R14, R17, R18, R22).
**Output:** `outputs/output_v3_responses.json`.

### Automatic checks (`verify_responses()`)

| Check | Result |
|---|---|
| Reply belongs to a known ref | ✔ 9 / 9 |
| Uses `[CUSTOMER_NAME]` placeholder (name added locally by Python) | ✔ 9 / 9 |
| No risky promise words (guarantee, 100%, within 24 hours, today, compensation, legal, "we will refund" …) | ✔ none found |
| Within 90 words | ✔ |

### Manual checks (things a keyword check cannot catch)

| Ref | Finding | Action |
|---|---|---|
| R18 | Reply says "We have asked our security team to lock your account and stop the order". This states an action **as already done** | Agent must actually lock the account **before** sending |
| R03 | "the product batch is being reviewed": promises an internal action | Send only if Quality has opened the review |
| R12 | "We have opened an investigation with our courier partner" | Same: true only after the ticket is raised |
| R06 | Does not repeat the legal threat or promise a date | ✔ Good (avoids legal commitments) |
| All | No amounts, dates or order numbers invented; `[ORDER_ID]` used | ✔ |

**Lesson:** automated checks catch format and banned words, but only a human can confirm that the actions a reply describes have really happened. That is why every reply in the report is marked "ready for agent review", never "ready to send".

---

## Iteration 4: live Claude API run (`python src/main.py --live`)

**Purpose:** prove the workflow runs end to end against the API and compare a second, independent run with the main results.
**Setup:** API key in `.env` (git-ignored); model `claude-haiku-5-5`; limits: 2 calls per run, 6 per day, token cap per reply, y/n confirmation; usage logged to `outputs/api_usage_log.csv`.

| Attempt | What happened | Action |
|---|---|---|
| 1 | Both calls rejected: HTTP 400 "`temperature` is deprecated for this model" | Removed the `temperature` setting from `call_claude`. No tokens billed |
| 2: analysis (v2) | 2,374 input / 6,000 output tokens; reply **cut off at the 6,000-token cap**, JSON incomplete → rejected by Python | Fell back to the verified saved analysis. Cap raised to 12,000; raw reply now saved to `live_*_raw.txt` |
| 2: replies (v3) | 1,809 input / 3,743 output tokens; **succeeded** → `outputs/live_responses.json` | Verified (below) |

**Automatic checks on the live replies:** 9/9 refs known, placeholder used, no risky promise words, all 58–69 words. **0 problems.**

**Manual comparison: live vs saved replies**

| Ref | Finding |
|---|---|
| All | Live categories are free text ("Product Defect - Safety", "Account Security - Fraud"), not our five categories. The v3 prompt does not force the list; acceptable for replies but noted |
| R12 | Live reply asks the customer to "check with household members or neighbours" first, which may feel like deflecting the blame for a Rs 15,000 lost item |
| R18 | Live reply says "We have asked our team to secure your account" (an action stated as done, same caveat as saved) and **omits advice to contact the bank** about the saved card |
| R03, R17 | Both versions give the safety instruction first ("stop using", "do not use") ✔ |

**Decision:** the saved replies stay the final drafts; the live run confirms the prompts give the same structure and safety behaviour on a second run, with small wording differences that a human reviewer would catch.

---

## Summary of what verification caught

- **v1:** 4 unsupported or inconsistent conclusions (courier blame, vouchers, more staff, 2FA already exists), 1 over-reach (recall), 1 understated severity (R18), unusable format.
- **v2:** 0 automatic failures; 3 caveats (R17 category choice, R07 inflating delays, assumed return policy).
- **v3:** 0 automatic failures; 3 replies describe actions that must be completed before sending.
- **Live API run:** 1 rejected request (deprecated setting), 1 truncated reply safely rejected, 1 successful set of 9 replies with 0 automatic problems and 3 manual notes.
- **Python rules:** comparing with the AI exposed a bug in the first version of the Python priority rules (threshold 3 gave **no Moderate complaints**; 16/24 agreement). Threshold changed to 2 → 24/24.
