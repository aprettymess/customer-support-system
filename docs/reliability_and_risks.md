# AI Workflow Reliability, Risks and Future Expansion

## 1. How the system produces consistent results for similar queries

1. **Python is the baseline.** Category and priority always come from the same rules in `src/config.py` (keyword lists, priority aliases, score points, thresholds). Same text in means same result out. The consistency test in the report proves repeatability every run.
2. **One shared definition of priority.** The Python score rules and the AI prompt use the same meaning of High / Moderate / Low (money, safety, security, legal threat, repeated failure = High). This is why agreement went from 16/24 to 24/24 after the rules were aligned.
3. **Fixed, versioned prompts.** Prompts are files in `ai/prompts/` (v1, v2, v3). Nobody types an ad-hoc prompt; the exact filled prompt is saved (`*_FILLED.txt`).
4. **Fixed output format.** The AI must return JSON with a fixed list of allowed categories and priorities, so answers can be compared run to run.
5. **No sampling settings to rely on.** The live API run showed the current model rejects a `temperature` setting, so consistency comes from the fixed prompt, the JSON schema and Python verification instead.
6. **Saved outputs.** The verified AI output is stored and reused; the report does not change unless someone deliberately re-runs the AI.
7. **Disagreement = signal, not noise.** When Python and AI differ, the case goes to a human, and the outcome becomes a new keyword or rule (e.g. "sparks" from the consistency test).

**Known limit:** keyword rules miss synonyms (2 of 5 paraphrases failed in the test), and the AI can give different wording between runs. That's why both are used together and neither is trusted alone.

## 2. How AI responses are checked before reaching customers

| Layer | Check | Where |
|---|---|---|
| 1. Automatic: structure | Every complaint answered once; labels from allowed list | `verify_analysis` |
| 2. Automatic: grounding | `evidence` phrase must exist word-for-word in the complaint, so invented reasons are caught | `verify_analysis` |
| 3. Automatic: counts | Recurring-issue counts must equal listed complaints; refs must exist | `verify_analysis` |
| 4. Automatic: reply safety | No promise words (guarantee, today, compensation, legal, "we will refund"…), placeholder used, ≤ 90 words | `verify_responses` |
| 5. Cross-check | AI critical issues must also be High priority under Python rules | `check_critical_issues` |
| 6. Human: facts | Agent confirms any action the reply claims (account locked, investigation opened) has really happened | review step, `ai/verification_log.md` |
| 7. Human: personalisation | Name and order ID inserted from company records, never by the AI | `report.py` fills `[CUSTOMER_NAME]` |
| 8. Human: approval | Replies are marked "ready for agent review", never auto-sent | report section 9 |

## 3. Risks of using AI in customer support

| Risk | Example | Mitigation in this system |
|---|---|---|
| **Incorrect or invented answers (hallucination)** | v1 blamed the courier and suggested 2FA although OTP already exists | Evidence field + Python verification + "uncertainties" section + human review |
| **Exposure of sensitive information** | Sending names, phones, card digits to an external AI service | Only anonymised R-codes and masked text are shared; `privacy_check` blocks the run if anything leaks; e-mail/phone removed from processed file |
| **Unauthorised promises** | AI promising a refund "today" or compensation | Prompt forbids promises; `verify_responses` flags promise words; human approval |
| **Wrong priority → urgent case missed** | Safety complaint labelled Low | Python rules run first and independently; any High from either side is treated as High |
| **Inconsistency between runs** | Same complaint gets a different category next time | Saved outputs, fixed prompts, JSON schema, Python baseline |
| **Bias / tone problems** | Cold or defensive replies to angry customers | Tone rules in prompt v3; agent edits before sending |
| **Over-reliance by staff** | Agents stop reading complaints | Report shows disagreements and uncertainties explicitly; AI labelled "second opinion" |
| **Prompt injection** | A complaint containing "ignore previous instructions…" | Complaints are inserted as data under a DATA heading; output must match the JSON schema and pass verification, otherwise it is rejected |
| **Service outage / API failure** | No internet, no API key, a rejected request or a cut-off reply | Live mode falls back to the verified saved outputs; the Python part works fully offline. Seen in practice: the first live run was rejected (deprecated `temperature` setting) and the analysis reply was cut off at the 6,000-token cap. Both times the system fell back safely |
| **Uncontrolled API cost** | Repeated or runaway calls | Cheapest model by default, token cap per reply, 2 calls per run, 6 calls per day, y/n confirmation, token usage log; key kept in `.env` (not in git) |
| **Legal/compliance** | Data protection rules for customer data | Data minimisation (only what is needed), masking, no customer identity shared |

## 4. Expanding into an AI assistant for support employees

**Goal:** help agents, not replace them. The assistant sits inside the ticket screen.

1. **Live triage:** each new ticket is classified by the Python rules instantly, then by the AI; disagreements are highlighted for the agent.
2. **Priority queue:** High tickets (money, safety, fraud, legal, repeat failures) jump to a senior queue with an alert.
3. **Reply co-pilot:** the agent clicks "Draft reply"; the assistant uses the v3 rules plus the **real company policies** (return policy, refund timelines) as context, and the agent edits and approves.
4. **Similar-case helper:** search past resolved tickets with the same category/keywords and show how they were solved.
5. **Action checklist:** for each category, show required steps (e.g. Account takeover → lock account, cancel order, tell customer to call bank) so replies never claim actions not done.
6. **Daily / weekly digest:** this management report generated automatically each morning, with trends over time.
7. **Learning loop:** every agent correction (category changed, reply edited) is logged; misses become new keywords in `config.py` and examples in the prompt.
8. **Integrations:** connect to the order and payment systems (read-only) so the assistant can check order status itself instead of asking the customer.
9. **Guardrails stay:** anonymisation before AI, verification after AI, human approval before anything reaches a customer, and an audit log of every AI suggestion.

Possible build path: keep the current Python modules as a service → add a simple web dashboard → connect to the help-desk tool (e.g. via its API) → pilot with a few agents and track the KPIs from the action plan.
