"""
data_processing.py  (Part 1 - Python based data processing)
------------------------------------------------------------
Loads the raw customer CSV, cleans it, classifies every complaint by
category and priority using plain Python rules, and builds statistics.

Concepts shown in this file:
  variables, data types (str, int, float, bool, None, list, dict),
  type conversion (str -> int / float), string manipulation, operators,
  if / elif / else, for and while loops, functions, try / except.
"""

import csv

import config


# ---------------------------------------------------------------------------
# 1. Loading
# ---------------------------------------------------------------------------
def load_raw_records(file_path):
    """Read the CSV file and return a list of dictionaries (one per row).

    Every value comes out of a CSV file as a string, so conversion
    to proper types happens later in clean_record().
    """
    records = []
    try:
        with open(file_path, "r", encoding="utf-8", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            for row in reader:
                records.append(row)
    except FileNotFoundError:
        print(f"[ERROR] Data file not found: {file_path}")
    except csv.Error as error:
        print(f"[ERROR] The CSV file is badly formatted: {error}")
    return records


# ---------------------------------------------------------------------------
# 2. Cleaning helpers (string manipulation + type conversion)
# ---------------------------------------------------------------------------
def clean_name(raw_name):
    """'  usman tariq ' -> 'Usman Tariq'"""
    words = raw_name.strip().split()
    return " ".join(word.capitalize() for word in words)


def clean_text(raw_text):
    """Remove extra spaces and repeated punctuation from complaint text."""
    text = " ".join(raw_text.split())          # collapse many spaces into one
    while "!!" in text:                        # 'unacceptable!!' -> 'unacceptable!'
        text = text.replace("!!", "!")
    return text.strip()


def normalise_priority(raw_priority):
    """Turn messy priority text into 'High', 'Moderate' or 'Low'.

    Raises ValueError when the value cannot be understood, so the caller
    can decide what to do (we fall back to 'Moderate' and log a warning).
    """
    key = raw_priority.strip().lower()
    if key in config.PRIORITY_ALIASES:
        return config.PRIORITY_ALIASES[key]
    raise ValueError(f"unknown priority '{raw_priority}'")


def convert_rating(raw_rating):
    """Convert the rating text to an int between 1 and 5.

    '3'   -> 3
    '3.0' -> 3      (float first, then int)
    ''    -> None   (missing)
    'five'-> raises ValueError
    """
    text = raw_rating.strip()
    if text == "":
        return None
    rating = int(float(text))                  # may raise ValueError
    if rating < config.MIN_RATING or rating > config.MAX_RATING:
        raise ValueError(f"rating {rating} is outside 1-5")
    return rating


def mask_sensitive_text(text):
    """Hide phone numbers, card digits and e-mails inside the complaint text.

    Uses only string methods and a loop, word by word.
    A 'word' with 7 or more digits is treated as a phone/account number.
    """
    safe_words = []
    for word in text.split():
        digit_count = sum(1 for char in word if char.isdigit())
        # keep a full stop / comma that was stuck to the end of the word
        ending = word[-1] if word[-1] in ".,!?;:" else ""
        if "@" in word:
            safe_words.append("[EMAIL]" + ending)
        elif digit_count >= 7:
            safe_words.append("[PHONE]" + ending)
        else:
            safe_words.append(word)
    masked = " ".join(safe_words)
    # 'Card ending 4417' - the last 4 digits of a card are also sensitive
    lower = masked.lower()
    marker = "card ending "
    position = lower.find(marker)
    if position != -1:
        start = position + len(marker)
        end = start
        while end < len(masked) and masked[end].isdigit():
            end += 1
        masked = masked[:start] + "[CARD]" + masked[end:]
    return masked


# ---------------------------------------------------------------------------
# 3. Cleaning one record
# ---------------------------------------------------------------------------
def clean_record(raw, warnings):
    """Return a clean dictionary for one raw row, or None if it is unusable.

    'warnings' is a list; problems found are appended to it so they can be
    shown in the summary instead of crashing the program.
    """
    customer_id = raw.get("customer_id", "").strip().upper()
    complaint = clean_text(raw.get("complaint", ""))

    # A record without an ID or complaint text cannot be processed at all
    if customer_id == "" or complaint == "":
        warnings.append(f"{customer_id or '(no id)'}: skipped - missing customer ID or complaint text")
        return None

    try:
        priority = normalise_priority(raw.get("complaint_priority", ""))
    except ValueError as error:
        warnings.append(f"{customer_id}: {error}; using 'Moderate'")
        priority = "Moderate"

    try:
        rating = convert_rating(raw.get("rating", ""))
        if rating is None:
            warnings.append(f"{customer_id}: rating missing; stored as None")
    except ValueError as error:
        warnings.append(f"{customer_id}: invalid rating '{raw.get('rating')}' ({error}); stored as None")
        rating = None

    record = {
        "customer_id": customer_id,                                  # str
        "customer_name": clean_name(raw.get("customer_name", "")),  # str
        "email": raw.get("email", "").strip().lower(),              # str (sensitive)
        "phone": raw.get("phone", "").strip(),                      # str (sensitive)
        "city": raw.get("city", "").strip().title(),                # str
        "channel": raw.get("channel", "").strip().title(),          # str
        "stated_category": raw.get("query_category", "").strip().title(),
        "stated_priority": priority,                                 # str
        "rating": rating,                                            # int or None
        "complaint": complaint,                                      # str
        "complaint_lower": complaint.lower(),                        # for matching
        "word_count": len(complaint.split()),                        # int
    }
    return record


def load_and_clean(file_path=config.RAW_DATA_FILE):
    """Load the raw file and return (clean_records, warnings)."""
    raw_records = load_raw_records(file_path)
    clean_records = []
    warnings = []
    for raw in raw_records:                    # loop over every customer
        try:
            record = clean_record(raw, warnings)
            if record is not None:
                clean_records.append(record)
        except Exception as error:             # anything unexpected
            warnings.append(f"unexpected error in row {raw}: {error}")
    return clean_records, warnings


# ---------------------------------------------------------------------------
# 4. Classification (category + priority)
# ---------------------------------------------------------------------------
def score_categories(text_lower):
    """Count keyword hits for every category. Returns a dict {category: hits}."""
    scores = {}
    for category in config.CATEGORIES:
        hits = 0
        for keyword in config.CATEGORY_KEYWORDS[category]:
            if keyword in text_lower:
                hits += 1
        scores[category] = hits
    return scores


def categorise_complaint(text_lower, stated_category=""):
    """Pick the category with the most keyword hits.

    Tie-break: if two categories have the same top score and one of them is
    the category entered by staff, keep the staff category; otherwise keep the
    first one in config.CATEGORIES order. Returns (category, confidence, scores).
    """
    scores = score_categories(text_lower)
    best_score = max(scores.values())

    if best_score == 0:
        # No keyword matched - trust whatever staff entered, mark low confidence
        fallback = stated_category if stated_category in config.CATEGORIES else "Customer Service"
        return fallback, "Low", scores

    top_categories = [cat for cat in config.CATEGORIES if scores[cat] == best_score]
    if stated_category in top_categories:
        chosen = stated_category
    else:
        chosen = top_categories[0]

    # Confidence: how clearly the winner beats the runner-up
    sorted_scores = sorted(scores.values(), reverse=True)
    margin = sorted_scores[0] - sorted_scores[1]
    if margin >= 2:
        confidence = "High"
    elif margin == 1:
        confidence = "Medium"
    else:
        confidence = "Low"
    return chosen, confidence, scores


def calculate_priority_score(record):
    """Combine stated priority, urgent words and rating into one integer score."""
    score = config.PRIORITY_BASE_SCORE[record["stated_priority"]]
    text = record["complaint_lower"]
    reasons = [f"stated {record['stated_priority']} (+{score})"]

    for keyword, points in config.URGENT_KEYWORDS.items():
        if keyword in text:
            score += points
            reasons.append(f"'{keyword}' (+{points})")

    for phrase in config.CALM_KEYWORDS:
        if phrase in text:
            score -= 1
            reasons.append(f"'{phrase}' (-1)")

    rating = record["rating"]
    if rating is not None:
        if rating <= 1:
            score += 1
            reasons.append("rating 1 (+1)")
        elif rating >= 4:
            score -= 1
            reasons.append(f"rating {rating} (-1)")

    return score, reasons


def classify_priority(score):
    """Conditional statements that turn a score into a priority label."""
    if score >= config.HIGH_THRESHOLD:
        return "High"
    elif score >= config.MODERATE_THRESHOLD:
        return "Moderate"
    else:
        return "Low"


def process_records(records):
    """Add Python classification fields to every record (loop + functions)."""
    for record in records:
        category, confidence, scores = categorise_complaint(
            record["complaint_lower"], record["stated_category"]
        )
        score, reasons = calculate_priority_score(record)
        record["python_category"] = category
        record["category_confidence"] = confidence
        record["category_scores"] = scores
        record["priority_score"] = score
        record["python_priority"] = classify_priority(score)
        record["priority_reasons"] = reasons
        record["is_urgent"] = record["python_priority"] == "High"   # bool
        record["category_mismatch"] = category != record["stated_category"]
    return records


# ---------------------------------------------------------------------------
# 5. Statistics
# ---------------------------------------------------------------------------
def count_by_field(records, field_name):
    """Generic counter: how many records have each value of field_name."""
    counts = {}
    for record in records:
        value = record[field_name]
        counts[value] = counts.get(value, 0) + 1
    return counts


def calculate_statistics(records):
    """Build a dictionary of all the numbers management needs."""
    total = len(records)
    category_counts = {cat: 0 for cat in config.CATEGORIES}
    for record in records:
        category_counts[record["python_category"]] += 1

    priority_counts = {"High": 0, "Moderate": 0, "Low": 0}
    for record in records:
        priority_counts[record["python_priority"]] += 1

    ratings = [r["rating"] for r in records if r["rating"] is not None]
    average_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0.0

    # percentage of each category (float, 1 decimal)
    category_percent = {}
    for category, count in category_counts.items():
        category_percent[category] = round(count / total * 100, 1) if total > 0 else 0.0

    # average rating per category (shows where customers are least happy)
    category_rating = {}
    for category in config.CATEGORIES:
        values = [r["rating"] for r in records
                  if r["python_category"] == category and r["rating"] is not None]
        category_rating[category] = round(sum(values) / len(values), 2) if values else None

    stats = {
        "total": total,
        "category_counts": category_counts,
        "category_percent": category_percent,
        "priority_counts": priority_counts,
        "channel_counts": count_by_field(records, "channel"),
        "city_counts": count_by_field(records, "city"),
        "average_rating": average_rating,
        "ratings_missing": total - len(ratings),
        "category_rating": category_rating,
        "urgent_ids": [r["customer_id"] for r in records if r["is_urgent"]],
        "mismatch_ids": [r["customer_id"] for r in records if r["category_mismatch"]],
        "most_common_category": max(category_counts, key=category_counts.get),
    }
    return stats


# ---------------------------------------------------------------------------
# 6. Output: display, save, summary
# ---------------------------------------------------------------------------
def shorten(text, width):
    """Cut text to 'width' characters and add '...' when it was longer."""
    return text if len(text) <= width else text[: width - 3] + "..."


def display_records(records):
    """Print every record as an aligned table."""
    header = f"{'ID':<6}{'Name':<18}{'City':<12}{'Stated':<17}{'Python cat.':<17}{'Pri.':<9}{'Score':>5}  {'Rating':<6}  Complaint"
    print(header)
    print("-" * len(header) + "-" * 30)
    for r in records:
        rating_text = str(r["rating"]) if r["rating"] is not None else "-"
        print(
            f"{r['customer_id']:<6}{shorten(r['customer_name'], 17):<18}{r['city']:<12}"
            f"{r['stated_category']:<17}{r['python_category']:<17}{r['python_priority']:<9}"
            f"{r['priority_score']:>5}  {rating_text:<6}  {shorten(r['complaint'], 55)}"
        )


def save_processed(records, file_path=config.PROCESSED_DATA_FILE):
    """Save the processed records (without e-mail/phone) to a new CSV file."""
    fields = [
        "customer_id", "customer_name", "city", "channel", "stated_category",
        "python_category", "category_confidence", "category_mismatch",
        "stated_priority", "priority_score", "python_priority", "is_urgent",
        "rating", "word_count", "complaint_masked",
    ]
    try:
        with open(file_path, "w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=fields)
            writer.writeheader()
            for r in records:
                row = {field: r.get(field) for field in fields}
                row["complaint_masked"] = mask_sensitive_text(r["complaint"])
                row["rating"] = "" if r["rating"] is None else r["rating"]
                writer.writerow(row)
        return True
    except OSError as error:
        print(f"[ERROR] Could not save processed file: {error}")
        return False


def print_summary(stats, warnings):
    """Print the Part 1 summary to the screen."""
    print("\n=========== PART 1 SUMMARY ===========")
    print(f"Total valid complaints : {stats['total']}")
    print(f"Average rating         : {stats['average_rating']} / 5 "
          f"({stats['ratings_missing']} missing/invalid)")
    print("\nComplaints by category (Python rules):")
    for category, count in stats["category_counts"].items():
        bar = "#" * count
        print(f"  {category:<17}{count:>3}  ({stats['category_percent'][category]:>5}%)  {bar}")
    print("\nComplaints by priority (Python rules):")
    for priority, count in stats["priority_counts"].items():
        print(f"  {priority:<10}{count:>3}  {'#' * count}")
    print(f"\nUrgent (High) complaints : {', '.join(stats['urgent_ids'])}")
    print(f"Stated vs detected category differ for: {', '.join(stats['mismatch_ids']) or 'none'}")
    print(f"\nData quality warnings ({len(warnings)}):")
    for warning in warnings:
        print(f"  - {warning}")


def run_part1(show_table=True):
    """Run the full Part 1 pipeline and return (records, stats, warnings)."""
    records, warnings = load_and_clean()
    if not records:
        print("No valid records found - stopping.")
        return [], {}, warnings
    process_records(records)
    stats = calculate_statistics(records)
    if show_table:
        display_records(records)
    save_processed(records)
    return records, stats, warnings


if __name__ == "__main__":
    recs, statistics, warns = run_part1()
    print_summary(statistics, warns)
