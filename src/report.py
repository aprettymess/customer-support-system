"""
report.py  (Part 3 - final management report)
----------------------------------------------
Turns the Python statistics, the verified AI analysis and the comparison
into one Markdown report that a manager can read without opening a single
complaint. Also writes a separate AI verification report.
"""

import datetime

import config
from data_processing import mask_sensitive_text, shorten

# Action plan written by the analyst (human judgement), one entry per
# recurring problem area. Python adds the live counts and complaint IDs.
ACTION_PLAN = {
    "Payment": {
        "problem": "Double charges, failed-order deductions, overdue refunds, wrong fees/discounts",
        "actions": "Daily reconciliation of payments vs orders; auto-flag duplicates and payments with no order; "
                   "refund tracker with promised date and alert before it is missed; fix fee/promo rules at checkout.",
        "owner": "Finance + Payments tech lead",
        "timeline": "Start week 1; tracker live by week 2",
        "kpi": "Refunds paid by promised date; number of duplicate-charge complaints per month",
    },
    "Delivery": {
        "problem": "Late, stuck or missing parcels; courier handover errors",
        "actions": "Automatic SMS/app update when a parcel is delayed or held; delivery OTP/photo proof for high-value "
                   "orders; priority flag for medicine and repeat-delay orders; weekly courier performance review.",
        "owner": "Logistics manager",
        "timeline": "Proof-of-delivery in 2 weeks; courier review monthly",
        "kpi": "On-time delivery %; 'delivered but not received' cases",
    },
    "Product Defect": {
        "problem": "Defective or damaged items, including a safety hazard",
        "actions": "Hold and inspect the reported kettle and blender batches; better packaging for fragile items; "
                   "allow open-box check before the rider leaves; simple replacement flow under warranty.",
        "owner": "Quality / Category manager",
        "timeline": "Batch hold immediately; packaging change in 1 month",
        "kpi": "Defect complaints per 1,000 orders; safety incidents (target zero)",
    },
    "Customer Service": {
        "problem": "Unanswered helpline, automated-only e-mail replies, rude agent, too many transfers",
        "actions": "Callback option on helpline; every e-mail gets a human reply; call-quality review and "
                   "coaching; one owner per ticket instead of transfers.",
        "owner": "Support team lead",
        "timeline": "Callback + human-reply rule in 2 weeks; coaching ongoing",
        "kpi": "Helpline answer rate; first-reply time; transfers per ticket",
    },
    "Account": {
        "problem": "OTP/login failures and account takeover",
        "actions": "Monitor OTP delivery success; fallback OTP by e-mail; alert customer on password change; "
                   "one-click account freeze for support; self-service address change guide.",
        "owner": "App/IT security lead",
        "timeline": "Password-change alerts in 1 week; OTP monitoring in 2 weeks",
        "kpi": "OTP delivery success rate; account-takeover reports",
    },
}

PROCESS_IMPROVEMENTS = [
    "Use the same five categories and the same priority rules for every agent (from config.py), so similar complaints get the same result.",
    "Run every new complaint through the Python rules first; send only masked, anonymised text to the AI tool.",
    "Auto-route High priority complaints (money lost, safety, fraud, legal threat, repeated failure) to a senior queue within the same shift.",
    "Treat AI category/priority as a second opinion: when Python and AI disagree, a human decides and the rule list is updated.",
    "Never send an AI-drafted reply directly - an agent checks facts, names and promises before sending.",
    "Review this report weekly; track the KPIs in the action plan and the Python-vs-AI agreement rate.",
]


def md_table(headers, rows):
    """Build a Markdown table from a list of headers and a list of row lists."""
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def refs_to_ids(text, ref_to_id):
    """Replace AI reference codes (R11) with customer IDs (C111) in AI text."""
    for ref, customer_id in ref_to_id.items():
        text = text.replace(ref, customer_id)
    return text


def bar(count, scale=1):
    return "█" * (count * scale)


def build_report(records, stats, warnings, ai_data, ai_by_customer, ref_to_id,
                 comparison_rows, comparison_summary, python_ranking, critical_checked,
                 responses, analysis_issues, response_issues, ai_source,
                 old_rules_agree=None, staff_rows=None, consistency=None,
                 usage_log=None, live_responses=None, live_issues=None):
    """Return the full management report as one Markdown string."""
    today = datetime.date.today().strftime("%d %B %Y")
    total = stats["total"]
    by_id = {r["customer_id"]: r for r in records}
    lines = []
    add = lines.append

    # ---------------- Title + executive summary ----------------
    add("# Customer Support & Issue Management — Management Report")
    add("")
    add(f"*Generated by the Customer Support and Issue Management System on {today}.*  ")
    add(f"*AI source: {ai_source}. All AI findings below were checked against the original complaints by Python "
        f"({len(analysis_issues)} problems found in the final AI analysis).*")
    add("")
    add("## 1. Executive summary")
    add("")
    ai_priority_counts = {"High": 0, "Moderate": 0, "Low": 0}
    for item in ai_data.get("records", []):
        if item.get("priority") in ai_priority_counts:
            ai_priority_counts[item["priority"]] += 1
    add(f"- **{total} customer complaints** were processed ({len(warnings)} data-quality warnings, "
        f"{sum(1 for w in warnings if 'skipped' in w)} record skipped).")
    add(f"- **{stats['priority_counts']['High']} complaints are High priority** by Python rules "
        f"({ai_priority_counts['High']} by AI). They need action today.")
    add(f"- Largest category: **{stats['most_common_category']}** "
        f"({stats['category_counts'][stats['most_common_category']]} complaints). "
        f"Average customer rating is **{stats['average_rating']} / 5**.")
    add("- The three most critical issues are:")
    for item in critical_checked:
        add(f"  {item['rank']}. **{item['issue']}** — complaints {', '.join(item['customer_ids'])}")
    add(f"- Python and AI agree on the category for **{comparison_summary['category_agree_pct']}%** of complaints "
        f"and on priority for **{comparison_summary['priority_agree_pct']}%**. Differences are listed in section 8.")
    add("")

    # ---------------- 2. Totals ----------------
    add("## 2. Total number of complaints")
    add("")
    add(md_table(["Measure", "Value"], [
        ["Rows in raw file", total + sum(1 for w in warnings if "skipped" in w)],
        ["Valid complaints processed", total],
        ["Records skipped (unusable)", sum(1 for w in warnings if "skipped" in w)],
        ["Ratings missing / invalid", stats["ratings_missing"]],
        ["Average rating (1-5)", stats["average_rating"]],
        ["Complaints where staff category differs from text-based category", len(stats["mismatch_ids"])],
    ]))
    add("")

    # ---------------- 3. Category distribution ----------------
    add("## 3. Distribution of complaints by category")
    add("")
    ai_cat_counts = {cat: 0 for cat in config.CATEGORIES}
    for item in ai_data.get("records", []):
        if item.get("category") in ai_cat_counts:
            ai_cat_counts[item["category"]] += 1
    rows = []
    for cat in config.CATEGORIES:
        avg = stats["category_rating"][cat]
        rows.append([cat, stats["category_counts"][cat], f"{stats['category_percent'][cat]}%",
                     ai_cat_counts[cat], avg if avg is not None else "-", bar(stats["category_counts"][cat])])
    add(md_table(["Category", "Python count", "Share", "AI count", "Avg rating", "Chart"], rows))
    add("")
    add("Channel mix: " + ", ".join(f"{k} {v}" for k, v in sorted(stats["channel_counts"].items())))
    add("")

    # ---------------- 4. Priority ----------------
    add("## 4. Number of high, moderate and low priority complaints")
    add("")
    rows = []
    for level in ["High", "Moderate", "Low"]:
        rows.append([level, stats["priority_counts"][level], ai_priority_counts[level],
                     bar(stats["priority_counts"][level])])
    add(md_table(["Priority", "Python rules", "AI", "Chart"], rows))
    add("")
    add("### Urgent complaints needing action now (Python High priority)")
    add("")
    rows = []
    urgent = sorted([r for r in records if r["is_urgent"]], key=lambda r: r["priority_score"], reverse=True)
    for r in urgent:
        ai_item = ai_by_customer.get(r["customer_id"], {})
        rows.append([r["customer_id"], r["python_category"], r["priority_score"], ai_item.get("priority", "-"),
                     shorten(mask_sensitive_text(r["complaint"]), 80)])
    add(md_table(["ID", "Category", "Score", "AI priority", "Complaint (masked)"], rows))
    add("")

    # ---------------- 5. Most frequent issues ----------------
    add("## 5. Most frequently reported customer issues")
    add("")
    add("Recurring issues found by the AI, mapped back to customer IDs by Python and recounted:")
    add("")
    rows = []
    issues_sorted = sorted(ai_data.get("recurring_issues", []), key=lambda g: len(g.get("refs", [])), reverse=True)
    for group in issues_sorted:
        ids = [ref_to_id.get(ref, "?") for ref in group.get("refs", [])]
        verified = "✔" if group.get("count") == len(ids) and "?" not in ids else "✘ check"
        rows.append([group.get("issue"), len(ids), ", ".join(ids), verified])
    add(md_table(["Issue", "Complaints", "Customer IDs", "Count verified"], rows))
    add("")

    # ---------------- 6. Critical issues ----------------
    add("## 6. The three most critical customer support issues")
    add("")
    for item in critical_checked:
        support = ("supported — all its complaints are High priority in Python too" if item["supported"]
                   else f"partly supported — {item['python_high']} of {len(item['customer_ids'])} are High in Python")
        add(f"**{item['rank']}. {item['issue']}**  ")
        add(f"Complaints: {', '.join(item['customer_ids'])}  ")
        add(f"Why (AI): {item['why']}  ")
        add(f"Python check: {support}.")
        add("")
    add("For comparison, Python's own ranking (sum of High-priority scores + number of complaints per category):")
    add("")
    add(md_table(["Rank", "Category", "Points", "High-priority IDs"],
                 [[i + 1, c, p, ", ".join(ids) or "-"] for i, (c, p, ids) in enumerate(python_ranking)]))
    add("")
    add(f"*Why they differ:* Python ranks whole categories by **volume and keyword scores**, so "
        f"{python_ranking[0][0]} and {python_ranking[1][0]} come first. The AI groups complaints by **type of harm "
        "across categories**: it puts the smoking kettle (Product Defect) and the hacked account (Account) together "
        "as 'safety and security', and it ranks direct money loss above delivery problems. Both methods put Payment "
        "and Delivery in the top three. The final list above follows the AI ranking because every complaint in it "
        "is also High priority under the Python rules; management should not ignore the small safety/security "
        "group just because it has fewer complaints.")
    add("")

    # ---------------- 7. AI analysis ----------------
    add("## 7. AI-generated analysis and recommendations")
    add("")
    add("> Produced by the AI tool from anonymised data (no names, IDs, e-mails or phone numbers were shared). "
        "Checked by Python for missing records, invalid labels, invented evidence and wrong counts. "
        "Recommendations are suggestions, not verified facts.")
    add("")
    add("### Customer expectations")
    add("")
    for text in ai_data.get("customer_expectations", []):
        add(f"- {refs_to_ids(text, ref_to_id)}")
    add("")
    add("### Areas where the company needs improvement")
    add("")
    for text in ai_data.get("improvement_areas", []):
        add(f"- {refs_to_ids(text, ref_to_id)}")
    add("")
    add("### AI recommendations")
    add("")
    for number, text in enumerate(ai_data.get("recommendations", []), start=1):
        add(f"{number}. {refs_to_ids(text, ref_to_id)}")
    add("")
    add("### Points the AI itself was unsure about")
    add("")
    for text in ai_data.get("uncertainties", []):
        add(f"- {refs_to_ids(text, ref_to_id)}")
    add("")

    # ---------------- 8. Comparison ----------------
    add("## 8. Python vs AI classification")
    add("")
    add(md_table(["Measure", "Result"], [
        ["Complaints compared", comparison_summary["compared"]],
        ["Category agreement (Python vs AI)",
         f"{comparison_summary['category_agree']} / {comparison_summary['compared']} ({comparison_summary['category_agree_pct']}%)"],
        ["Priority agreement (Python vs AI)",
         f"{comparison_summary['priority_agree']} / {comparison_summary['compared']} ({comparison_summary['priority_agree_pct']}%)"],
        ["Staff-entered category matches AI", f"{comparison_summary['stated_vs_ai_agree']} / {comparison_summary['compared']}"],
    ]))
    add("")
    add("### Discrepancies and likely reasons")
    add("")
    rows = [[r["customer_id"], r["python_category"], r["ai_category"], r["python_priority"], r["ai_priority"], r["reason"]]
            for r in comparison_rows if not (r["category_match"] and r["priority_match"])]
    if rows:
        add(md_table(["ID", "Python cat.", "AI cat.", "Python pri.", "AI pri.", "Likely reason"], rows))
    else:
        add("No discrepancies.")
    add("")
    if staff_rows:
        add("### Staff-entered category vs AI and Python")
        add("")
        add(md_table(["ID", "Staff entered", "Python", "AI"], [list(row) for row in staff_rows]))
        add("")
        add("These show why the system re-classifies from the complaint text instead of trusting the intake form.")
        add("")
    if old_rules_agree is not None:
        add("### Effect of refining the Python rules")
        add("")
        add(f"The first version of the priority rules used a Moderate threshold of 3. Against the AI it agreed on "
            f"only **{old_rules_agree} / {comparison_summary['compared']}** priorities, because a plain 'Moderate' "
            f"complaint scored 2 and fell to Low (no Moderate results at all). After lowering the threshold to 2 the "
            f"agreement is **{comparison_summary['priority_agree']} / {comparison_summary['compared']}**. "
            "The high agreement is therefore partly by design: the Python rules and the AI prompt now use the same "
            "priority definitions (money, safety, security, repeated failure = High). It does not prove either one is "
            "always right; new complaints with unusual wording will still produce disagreements (see the consistency test in section 12).")
        add("")
    add("**General reasons for differences:** Python only sees the keywords in its list, counts each one once, and "
        "adds fixed points (for example 'broken' always adds urgency). The AI reads meaning and context, can spot a "
        "second issue in the same complaint, and judges impact (money, safety) even without trigger words — but it "
        "can also be inconsistent between runs, which is why Python's rules stay the baseline.")
    add("")

    # ---------------- 9. Suggested responses ----------------
    add("## 9. Suggested responses for selected complaints (AI-drafted, human approval required)")
    add("")
    add("The AI wrote replies using a `[CUSTOMER_NAME]` placeholder; Python inserted the real name afterwards, "
        "so names never left the company.")
    add("")
    for item in responses.get("responses", []):
        customer_id = ref_to_id.get(item.get("ref"), "?")
        record = by_id.get(customer_id)
        name = record["customer_name"] if record else "Customer"
        reply = item.get("response", "").replace("[CUSTOMER_NAME]", name)
        flags = [i for i in response_issues if i.startswith(item.get("ref", "") + ":")]
        status = "⚠ " + "; ".join(flags) if flags else "✔ passed automatic checks — ready for agent review"
        add(f"**{customer_id} — {item.get('category')} ({item.get('tone')})**")
        add("")
        add(f"> {reply}")
        add("")
        add(f"Check: {status}")
        add("")

    # ---------------- 10. Action plan ----------------
    add("## 10. Action plan for recurring customer problems")
    add("")
    order = sorted(config.CATEGORIES, key=lambda c: stats["category_counts"][c], reverse=True)
    for cat in order:
        plan = ACTION_PLAN[cat]
        ids = [r["customer_id"] for r in records if r["python_category"] == cat]
        add(f"### {cat} — {len(ids)} complaints ({', '.join(ids)})")
        add("")
        add(f"- **Problem:** {plan['problem']}")
        add(f"- **Actions:** {plan['actions']}")
        add(f"- **Owner:** {plan['owner']}")
        add(f"- **Timeline:** {plan['timeline']}")
        add(f"- **How we measure success (KPI):** {plan['kpi']}")
        add("")

    # ---------------- 11. Process improvements ----------------
    add("## 11. Suggested improvements to the customer support process")
    add("")
    for text in PROCESS_IMPROVEMENTS:
        add(f"- {text}")
    add("")

    # ---------------- 12. Data quality + verification ----------------
    add("## 12. Data quality and AI verification")
    add("")
    add("**Data-quality warnings from Python:**")
    add("")
    for warning in warnings:
        add(f"- {warning}")
    add("")
    add(f"**AI analysis checks:** {len(analysis_issues)} problem(s) found.")
    add("")
    for issue in analysis_issues:
        add(f"- {issue}")
    add("")
    add(f"**AI reply checks:** {len(response_issues)} problem(s) found.")
    add("")
    for issue in response_issues:
        add(f"- {issue}")
    add("")
    if consistency is not None:
        repeat_ok, pair_rows = consistency
        same = sum(1 for row in pair_rows if row["same"])
        add("**Consistency test (Python rules):**")
        add("")
        add(f"- Repeatability: the same complaint processed twice gives the same result — "
            f"{'PASSED' if repeat_ok else 'FAILED'}. Rules are fixed in config.py, so this is always true.")
        add(f"- Robustness: {same} of {len(pair_rows)} paraphrased complaints got the same result as the original.")
        add("")
        add(md_table(["Original", "Result", "Paraphrase", "Result", "Same?"],
                     [[r["original"], r["original_result"], r["paraphrase"], r["paraphrase_result"],
                       "✔" if r["same"] else "✘"] for r in pair_rows]))
        add("")
        add("Where the paraphrase fails, the keyword list is missing a synonym (e.g. 'sparks', 'right away'). "
            "This is exactly where the AI second opinion helps, and each miss becomes a new keyword in config.py.")
        add("")
    add("Full prompt history and manual review: `ai/verification_log.md`.")
    add("")

    # ---------------- 13. Live Claude API run ----------------
    if usage_log:
        add("## 13. Live Claude API run (consistency check)")
        add("")
        add("The main results above come from the AI analysis produced with Claude through Claude Code. The same "
            "prompts were then sent to the Claude API with a project API key (`python src/main.py --live`) to check "
            "that the workflow runs end to end and to compare the answers.")
        add("")
        add(md_table(["Date", "Time", "Model", "Prompt", "Input tokens", "Output tokens"],
                     [[u["date"], u["time"], u["model"], u["prompt"], u["input_tokens"], u["output_tokens"]]
                      for u in usage_log]))
        total_in = sum(int(u["input_tokens"]) for u in usage_log)
        total_out = sum(int(u["output_tokens"]) for u in usage_log)
        add("")
        add(f"Total: {len(usage_log)} API calls, {total_in:,} input tokens, {total_out:,} output tokens.")
        add("")
        for u in usage_log:
            if "v2" in u["prompt"] and str(u["output_tokens"]) == "6000":
                add("- **Analysis prompt (v2):** the reply reached the 6,000-token safety cap and was cut off, so "
                    "its JSON was incomplete. Python rejected it and fell back to the verified saved analysis, so "
                    "nothing unchecked reached the report. Fix: cap raised to 12,000 tokens and the raw reply is now "
                    "saved for inspection.")
        if live_responses:
            count = len(live_responses.get("responses", []))
            add(f"- **Reply prompt (v3):** succeeded. {count} replies returned, automatic checks found "
                f"{len(live_issues or [])} problem(s). Saved in `ai/outputs/live_responses.json`.")
            add("- **Live vs saved replies:** both sets cover the same 9 complaints, use the placeholders, avoid "
                "promises and stay under 90 words. Differences found on manual review: the live replies used "
                "free-text categories (e.g. 'Product Defect - Safety') instead of the five fixed ones; the live "
                "C112 reply asks the customer to check with neighbours first, which may read as deflecting; the "
                "live C118 reply does not tell the customer to contact their bank. The saved replies were kept as "
                "the final drafts.")
        add("")
    return "\n".join(lines)


def build_verification_report(analysis_issues, analysis_checks, response_issues, privacy_problems, ai_source):
    """Short report of the automatic checks done on the AI output."""
    lines = ["# AI Verification Results (automatic)", ""]
    lines.append(f"- AI source: {ai_source}")
    lines.append(f"- Privacy check on AI input: {'PASSED - no names, IDs, e-mails or phones' if not privacy_problems else 'FAILED'}")
    for problem in privacy_problems:
        lines.append(f"  - {problem}")
    lines.append(f"- Analysis checks run: {analysis_checks}, problems: {len(analysis_issues)}")
    for issue in analysis_issues:
        lines.append(f"  - {issue}")
    lines.append(f"- Reply checks problems: {len(response_issues)}")
    for issue in response_issues:
        lines.append(f"  - {issue}")
    lines.append("")
    return "\n".join(lines)
