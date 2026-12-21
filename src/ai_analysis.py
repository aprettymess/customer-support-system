"""
ai_analysis.py  (Part 2 - AI based customer support analysis)
--------------------------------------------------------------
1. Prepares a privacy-safe copy of the data for the AI tool
   (no names, IDs, e-mails or phone numbers; numbers inside text masked).
2. Builds the final prompt from the prompt template.
3. Gets the AI output in one of two ways:
     * saved mode (default): reads the AI output that was produced in the
       Claude session in Claude Code and saved in ai/outputs/
     * live mode (optional): calls the Claude API if ANTHROPIC_API_KEY is set
4. Verifies the AI output against the original customer data.
"""

import csv
import datetime
import json
import os
import urllib.error
import urllib.request

import config
from data_processing import mask_sensitive_text

VALID_PRIORITIES = ["High", "Moderate", "Low"]

# Words that should never go to a customer without a human checking them,
# because they make promises the company may not be able to keep.
RISKY_PROMISE_WORDS = [
    "guarantee", "guaranteed", "100%", "within 24 hours", "today", "compensation",
    "free of cost", "we will refund", "legal",
]


# ---------------------------------------------------------------------------
# 1. Privacy-safe AI input
# ---------------------------------------------------------------------------
def make_reference_map(records):
    """Give every customer a neutral reference code R01, R02, ...

    Returns two dicts so we can translate both ways:
      ref_to_id  {'R01': 'C101'}   (kept only inside Python)
      id_to_ref  {'C101': 'R01'}
    """
    ref_to_id = {}
    id_to_ref = {}
    number = 1
    for record in records:
        ref = f"R{number:02d}"
        ref_to_id[ref] = record["customer_id"]
        id_to_ref[record["customer_id"]] = ref
        number += 1
    return ref_to_id, id_to_ref


def build_ai_input(records, id_to_ref):
    """Rows that are allowed to leave the company: ref, channel, stated
    category, stated priority, rating and masked complaint text only."""
    rows = []
    for record in records:
        rows.append({
            "ref": id_to_ref[record["customer_id"]],
            "channel": record["channel"],
            "stated_category": record["stated_category"],
            "stated_priority": record["stated_priority"],
            "rating": "" if record["rating"] is None else record["rating"],
            "complaint": mask_sensitive_text(record["complaint"]),
        })
    return rows


def save_ai_input(rows, file_path=config.AI_INPUT_FILE):
    fields = ["ref", "channel", "stated_category", "stated_priority", "rating", "complaint"]
    with open(file_path, "w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def privacy_check(rows, records):
    """Make sure no name, e-mail, phone or customer ID slipped into the AI input.
    Returns a list of problems (empty list = safe)."""
    problems = []
    ai_text = json.dumps(rows).lower()
    for record in records:
        sensitive_values = [
            record["customer_id"], record["customer_name"], record["email"], record["phone"],
        ]
        for value in sensitive_values:
            if value and value.lower() in ai_text:
                problems.append(f"sensitive value for {record['customer_id']} found in AI input")
    return problems


def rows_to_text(rows):
    """Turn the AI input rows into plain CSV text to paste into a prompt."""
    lines = ["ref,channel,stated_category,stated_priority,rating,complaint"]
    for row in rows:
        complaint = row["complaint"].replace('"', "'")
        lines.append(
            f'{row["ref"]},{row["channel"]},{row["stated_category"]},'
            f'{row["stated_priority"]},{row["rating"]},"{complaint}"'
        )
    return "\n".join(lines)


def build_prompt(template_file, rows, selected_refs=None):
    """Read a prompt template and insert the data where {{DATA}} appears
    (and the selected references where {{SELECTED}} appears)."""
    with open(os.path.join(config.PROMPT_DIR, template_file), "r", encoding="utf-8") as f:
        template = f.read()
    prompt = template.replace("{{DATA}}", rows_to_text(rows))
    if selected_refs is not None:
        prompt = prompt.replace("{{SELECTED}}", ", ".join(selected_refs))
    return prompt


# ---------------------------------------------------------------------------
# 2. Getting the AI output
# ---------------------------------------------------------------------------
def load_json(file_path):
    """Load a JSON file; return None (and print why) if it fails."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[WARN] AI output file not found: {file_path}")
    except json.JSONDecodeError as error:
        print(f"[WARN] AI output is not valid JSON ({file_path}): {error}")
    return None


def extract_json(text):
    """The model sometimes wraps JSON in ``` fences or adds a sentence.
    Keep only the part between the first '{' and the last '}'."""
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in AI reply")
    return json.loads(text[start:end + 1])


def load_env_file(file_path=config.ENV_FILE):
    """Read KEY=VALUE lines from the .env file into os.environ.
    Values already set in the environment are not overwritten.
    The key is never printed."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line == "" or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and value and key not in os.environ:
                    os.environ[key] = value
    except FileNotFoundError:
        pass


def calls_made_today(log_file=config.API_USAGE_LOG):
    """Count API calls already logged today (for the daily limit)."""
    today = datetime.date.today().isoformat()
    count = 0
    try:
        with open(log_file, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("date") == today:
                    count += 1
    except FileNotFoundError:
        pass
    return count


def log_api_usage(model, prompt_name, usage, log_file=config.API_USAGE_LOG):
    """Append one line per API call: date, time, model, prompt, tokens used."""
    new_file = not os.path.exists(log_file)
    with open(log_file, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["date", "time", "model", "prompt", "input_tokens", "output_tokens"])
        now = datetime.datetime.now()
        writer.writerow([now.date().isoformat(), now.strftime("%H:%M:%S"), model, prompt_name,
                         usage.get("input_tokens", 0), usage.get("output_tokens", 0)])


def call_claude(prompt, prompt_name="prompt", max_tokens=config.MAX_TOKENS_PER_CALL):
    """Send one prompt to the Claude API and return the reply text.

    Needs ANTHROPIC_API_KEY (from the .env file or the environment).
    Model: CLAUDE_MODEL in .env, default config.DEFAULT_MODEL (cheapest).
    Limits: max_tokens per reply, and config.MAX_CALLS_PER_DAY calls per day.
    (No temperature setting: newer models reject it; the fixed prompt,
    JSON schema and verification keep results consistent instead.)
    """
    load_env_file()
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if api_key == "" or "paste" in api_key.lower():
        raise RuntimeError("ANTHROPIC_API_KEY is not set - put it in the .env file")
    used_today = calls_made_today()
    if used_today >= config.MAX_CALLS_PER_DAY:
        raise RuntimeError(f"daily limit reached ({used_today}/{config.MAX_CALLS_PER_DAY} calls today)")
    model = os.environ.get("CLAUDE_MODEL", config.DEFAULT_MODEL)
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        reply = json.loads(response.read().decode("utf-8"))
    log_api_usage(model, prompt_name, reply.get("usage", {}))
    if reply.get("stop_reason") == "max_tokens":
        print(f"[AI] Warning: reply was cut off at {max_tokens} tokens")
    parts = [block.get("text", "") for block in reply.get("content", []) if block.get("type") == "text"]
    return "".join(parts)


def get_ai_output(prompt_file, saved_file, live_file, rows, live=False, selected_refs=None):
    """Return (ai_output_dict, source_text). Tries live mode when asked, and
    falls back to the saved output if the API call fails for any reason."""
    if live:
        try:
            print(f"[AI] Calling Claude API with {prompt_file} ...")
            reply_text = call_claude(build_prompt(prompt_file, rows, selected_refs), prompt_file)
            with open(live_file.replace(".json", "_raw.txt"), "w", encoding="utf-8") as f:
                f.write(reply_text)              # keep the exact reply for checking
            data = extract_json(reply_text)
            with open(live_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"[AI] Live output saved to {live_file}")
            return data, "Claude API (live run)"
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:300]
            print(f"[AI] API error {error.code}: {detail}; using saved output instead.")
        except (RuntimeError, ValueError, urllib.error.URLError, json.JSONDecodeError) as error:
            print(f"[AI] Live mode failed ({error}); using saved output instead.")
    data = load_json(saved_file)
    source = data.get("ai_tool", "saved AI output") + " - saved output" if data else "none"
    return data, source


# ---------------------------------------------------------------------------
# 3. Verification of AI output against the original data
# ---------------------------------------------------------------------------
def verify_analysis(ai_data, rows):
    """Check the AI analysis record by record. Returns (issues, checks_run).

    Checks:
      a) every ref in our data is analysed exactly once, and no unknown refs
      b) category and priority values are from the allowed lists
      c) the 'evidence' quote really appears in that complaint (no invention)
      d) recurring-issue counts match the number of refs listed
      e) every ref mentioned in recurring/critical issues exists
    """
    issues = []
    checks = 0
    complaints = {row["ref"]: row["complaint"].lower() for row in rows}
    ai_records = ai_data.get("records", [])

    seen = []
    for item in ai_records:
        ref = item.get("ref", "")
        checks += 1
        if ref not in complaints:
            issues.append(f"{ref}: AI returned a reference that is not in the data")
            continue
        if ref in seen:
            issues.append(f"{ref}: analysed more than once")
        seen.append(ref)

        checks += 1
        if item.get("category") not in config.CATEGORIES:
            issues.append(f"{ref}: category '{item.get('category')}' is not an allowed category")
        checks += 1
        if item.get("priority") not in VALID_PRIORITIES:
            issues.append(f"{ref}: priority '{item.get('priority')}' is not High/Moderate/Low")
        checks += 1
        evidence = str(item.get("evidence", "")).lower().strip(" .\"'")
        if evidence == "" or evidence not in complaints[ref]:
            issues.append(f"{ref}: evidence \"{item.get('evidence')}\" is NOT in the complaint text (unsupported)")

    for ref in complaints:
        checks += 1
        if ref not in seen:
            issues.append(f"{ref}: missing from AI analysis")

    for group_name in ["recurring_issues", "critical_issues"]:
        for group in ai_data.get(group_name, []):
            refs = group.get("refs", [])
            for ref in refs:
                checks += 1
                if ref not in complaints:
                    issues.append(f"{group_name} '{group.get('issue')}': unknown ref {ref}")
            if "count" in group:
                checks += 1
                if group["count"] != len(refs):
                    issues.append(
                        f"{group_name} '{group.get('issue')}': says count {group['count']} "
                        f"but lists {len(refs)} refs"
                    )
    return issues, checks


def verify_responses(response_data, rows):
    """Check AI-drafted replies before any human sends them."""
    issues = []
    known_refs = [row["ref"] for row in rows]
    for item in response_data.get("responses", []):
        ref = item.get("ref", "")
        text = item.get("response", "").lower()
        if ref not in known_refs:
            issues.append(f"{ref}: response for unknown reference")
        for word in RISKY_PROMISE_WORDS:
            if word in text:
                issues.append(f"{ref}: contains '{word}' - a promise that needs human approval")
        if "[customer_name]" not in text:
            issues.append(f"{ref}: no [CUSTOMER_NAME] placeholder - reply may not be personalised")
        word_total = len(text.split())
        if word_total > 90:
            issues.append(f"{ref}: reply is {word_total} words (limit 90)")
    return issues


def map_ai_to_customers(ai_data, ref_to_id):
    """Translate AI results keyed by ref back to customer IDs (inside Python only)."""
    by_customer = {}
    for item in ai_data.get("records", []):
        customer_id = ref_to_id.get(item.get("ref"))
        if customer_id:
            by_customer[customer_id] = item
    return by_customer


def write_prompt_files(rows, selected_refs):
    """Save the fully built prompts (with the data inserted) so the exact text
    sent to the AI tool is part of the submission."""
    for template in ["prompt_v1_basic.md", "prompt_v2_refined.md", "prompt_v3_responses.md"]:
        try:
            full_prompt = build_prompt(template, rows, selected_refs)
        except FileNotFoundError:
            continue
        name = template.replace(".md", "_FILLED.txt")
        with open(os.path.join(config.PROMPT_DIR, name), "w", encoding="utf-8") as f:
            f.write(full_prompt)


def load_usage_log(log_file=config.API_USAGE_LOG):
    """Return the logged API calls as a list of dicts (empty if no log)."""
    try:
        with open(log_file, "r", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []
