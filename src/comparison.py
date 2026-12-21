"""
comparison.py  (Part 3 - comparing Python rules with AI judgement)
-------------------------------------------------------------------
Puts the Python classification and the AI classification side by side,
finds where they disagree, and gives a likely reason for each disagreement.
Also ranks the most critical issues by two methods.
"""

import csv

import config

PRIORITY_RANK = {"Low": 1, "Moderate": 2, "High": 3}


def explain_category_difference(record, ai_item):
    """Return a plain-English reason why Python and AI chose different categories."""
    scores = record["category_scores"]
    python_cat = record["python_category"]
    ai_cat = ai_item.get("category")
    ai_second = ai_item.get("secondary_category")

    if ai_second == python_cat:
        return (f"Complaint mentions two issues. AI picked '{ai_cat}' as the main one and "
                f"listed '{python_cat}' as secondary; Python picked the category with most keywords.")
    if scores.get(ai_cat, 0) == scores.get(python_cat, 0):
        return (f"Keyword tie ({scores[python_cat]} hits each); Python's tie-break kept the staff "
                f"category, while AI judged the meaning.")
    if scores.get(ai_cat, 0) == 0:
        return f"No '{ai_cat}' keywords in the text; AI inferred it from meaning, not words."
    if record["category_confidence"] == "Low":
        return "Python confidence was low (few or tied keyword hits)."
    return "Python counted more keywords for its category; AI weighed the context differently."


def explain_priority_difference(record, ai_item):
    """Return a plain-English reason why Python and AI chose different priorities."""
    python_rank = PRIORITY_RANK[record["python_priority"]]
    ai_rank = PRIORITY_RANK.get(ai_item.get("priority"), 0)
    reasons = ", ".join(record["priority_reasons"])
    if python_rank > ai_rank:
        return (f"Python scored it higher because of fixed keyword points ({reasons}); "
                f"AI read the whole sentence and judged the impact lower.")
    return (f"AI judged real impact (money, safety, security or repeated failure) "
            f"although Python found few urgent keywords ({reasons}).")


def compare(records, ai_by_customer, id_to_ref):
    """Build one comparison row per customer. Returns (rows, summary)."""
    rows = []
    category_agree = 0
    priority_agree = 0
    compared = 0

    for record in records:
        ai_item = ai_by_customer.get(record["customer_id"])
        if ai_item is None:
            rows.append({
                "customer_id": record["customer_id"],
                "ref": id_to_ref[record["customer_id"]],
                "stated_category": record["stated_category"],
                "python_category": record["python_category"],
                "ai_category": "(missing)",
                "category_match": False,
                "python_priority": record["python_priority"],
                "ai_priority": "(missing)",
                "priority_match": False,
                "reason": "AI did not return this record",
            })
            continue

        compared += 1
        category_match = record["python_category"] == ai_item.get("category")
        priority_match = record["python_priority"] == ai_item.get("priority")
        if category_match:
            category_agree += 1
        if priority_match:
            priority_agree += 1

        reasons = []
        if not category_match:
            reasons.append("Category: " + explain_category_difference(record, ai_item))
        if not priority_match:
            reasons.append("Priority: " + explain_priority_difference(record, ai_item))

        rows.append({
            "customer_id": record["customer_id"],
            "ref": id_to_ref[record["customer_id"]],
            "stated_category": record["stated_category"],
            "python_category": record["python_category"],
            "ai_category": ai_item.get("category"),
            "category_match": category_match,
            "python_priority": record["python_priority"],
            "ai_priority": ai_item.get("priority"),
            "priority_match": priority_match,
            "reason": " | ".join(reasons),
        })

    summary = {
        "compared": compared,
        "category_agree": category_agree,
        "priority_agree": priority_agree,
        "category_agree_pct": round(category_agree / compared * 100, 1) if compared else 0.0,
        "priority_agree_pct": round(priority_agree / compared * 100, 1) if compared else 0.0,
        "stated_vs_ai_agree": sum(
            1 for r in rows if r["stated_category"] == r["ai_category"]
        ),
    }
    return rows, summary


def save_comparison(rows, file_path=config.COMPARISON_FILE):
    fields = ["customer_id", "ref", "stated_category", "python_category", "ai_category",
              "category_match", "python_priority", "ai_priority", "priority_match", "reason"]
    with open(file_path, "w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def python_critical_ranking(records):
    """Rank categories by a 'criticality' number computed in Python:
    sum of priority scores of the High complaints + 1 point per complaint.
    Returns a list of (category, points, high_ids) sorted, most critical first."""
    ranking = []
    for category in config.CATEGORIES:
        in_category = [r for r in records if r["python_category"] == category]
        high = [r for r in in_category if r["python_priority"] == "High"]
        points = sum(r["priority_score"] for r in high) + len(in_category)
        ranking.append((category, points, [r["customer_id"] for r in high]))
    ranking.sort(key=lambda item: item[1], reverse=True)
    return ranking


def check_critical_issues(ai_data, records, ref_to_id):
    """Check each AI 'critical issue' against Python: are its complaints also
    High priority in Python? Returns a list of dicts with the check result."""
    python_priority = {r["customer_id"]: r["python_priority"] for r in records}
    checked = []
    for item in ai_data.get("critical_issues", []):
        ids = [ref_to_id.get(ref, "?") for ref in item.get("refs", [])]
        high_in_python = [cid for cid in ids if python_priority.get(cid) == "High"]
        checked.append({
            "rank": item.get("rank"),
            "issue": item.get("issue"),
            "customer_ids": ids,
            "why": item.get("why"),
            "python_high": len(high_in_python),
            "supported": len(high_in_python) == len(ids) and len(ids) > 0,
        })
    return checked


def agreement_with_threshold(records, ai_by_customer, moderate_threshold):
    """Re-classify every complaint's priority with a different Moderate
    threshold and count how many then agree with the AI. Used to show how the
    first version of the rules (threshold 3) compared with the AI."""
    from data_processing import classify_priority  # local import keeps file order simple
    import config as cfg
    original = cfg.MODERATE_THRESHOLD
    cfg.MODERATE_THRESHOLD = moderate_threshold
    agree = 0
    for record in records:
        ai_item = ai_by_customer.get(record["customer_id"], {})
        if classify_priority(record["priority_score"]) == ai_item.get("priority"):
            agree += 1
    cfg.MODERATE_THRESHOLD = original
    return agree


def stated_vs_ai(records, ai_by_customer):
    """Complaints where the category typed by staff differs from the AI's."""
    rows = []
    for record in records:
        ai_item = ai_by_customer.get(record["customer_id"], {})
        if ai_item and record["stated_category"] != ai_item.get("category"):
            rows.append((record["customer_id"], record["stated_category"],
                         record["python_category"], ai_item.get("category")))
    return rows


# Pairs of complaints that mean the same thing but use different words.
PARAPHRASE_PAIRS = [
    ("I was charged twice for my order.", "My card was billed two times for one order."),
    ("The kettle started giving off smoke. This is dangerous.", "Sparks came out of the kettle plug when I switched it on."),
    ("Order shows as delivered but I never received it.", "The parcel is marked as handed over but it never reached me."),
    ("Money was deducted but the order failed. Please refund ASAP.", "The amount left my account but no order was made. I need my money back right away."),
    ("I cannot log in, the OTP never arrives.", "The verification code is not coming so I cannot sign in."),
]


def classify_text(text, stated_priority="Moderate"):
    """Run the Python rules on a single piece of text (used by the tests)."""
    from data_processing import categorise_complaint, calculate_priority_score, classify_priority
    record = {"stated_priority": stated_priority, "complaint_lower": text.lower(), "rating": None}
    category, _, _ = categorise_complaint(record["complaint_lower"])
    score, _ = calculate_priority_score(record)
    return category, classify_priority(score)


def consistency_test():
    """1) Same text twice must give the same answer (repeatability).
    2) Paraphrases should ideally give the same answer (robustness).
    Returns (repeat_ok, rows) where rows describe each paraphrase pair."""
    repeat_ok = True
    rows = []
    for original, paraphrase in PARAPHRASE_PAIRS:
        first = classify_text(original)
        second = classify_text(original)
        if first != second:
            repeat_ok = False
        other = classify_text(paraphrase)
        rows.append({
            "original": original, "original_result": f"{first[0]} / {first[1]}",
            "paraphrase": paraphrase, "paraphrase_result": f"{other[0]} / {other[1]}",
            "same": first == other,
        })
    return repeat_ok, rows
