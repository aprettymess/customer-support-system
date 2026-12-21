"""
config.py
---------
All the fixed settings of the system in one place.

Keeping keywords and rules here (instead of inside the functions) means:
  * the same complaint text always gets the same result (consistency), and
  * a support manager can tune the rules without touching the logic.
"""

import os

# ---------------------------------------------------------------------------
# File locations (built relative to the project folder so it runs anywhere)
# ---------------------------------------------------------------------------
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW_DATA_FILE = os.path.join(PROJECT_DIR, "data", "customers_raw.csv")
PROCESSED_DATA_FILE = os.path.join(PROJECT_DIR, "data", "customers_processed.csv")
AI_INPUT_FILE = os.path.join(PROJECT_DIR, "data", "ai_input_anonymised.csv")

AI_OUTPUT_DIR = os.path.join(PROJECT_DIR, "ai", "outputs")
AI_ANALYSIS_FILE = os.path.join(AI_OUTPUT_DIR, "output_v2_analysis.json")
AI_RESPONSES_FILE = os.path.join(AI_OUTPUT_DIR, "output_v3_responses.json")
AI_LIVE_ANALYSIS_FILE = os.path.join(AI_OUTPUT_DIR, "live_analysis.json")
AI_LIVE_RESPONSES_FILE = os.path.join(AI_OUTPUT_DIR, "live_responses.json")
PROMPT_DIR = os.path.join(PROJECT_DIR, "ai", "prompts")

REPORT_DIR = os.path.join(PROJECT_DIR, "reports")
REPORT_FILE = os.path.join(REPORT_DIR, "management_report.md")
VERIFICATION_FILE = os.path.join(REPORT_DIR, "ai_verification_results.md")
COMPARISON_FILE = os.path.join(REPORT_DIR, "python_vs_ai_comparison.csv")

# ---------------------------------------------------------------------------
# Categories and the keywords that point to each one
# ---------------------------------------------------------------------------
CATEGORIES = ["Payment", "Delivery", "Product Defect", "Customer Service", "Account"]

CATEGORY_KEYWORDS = {
    "Payment": [
        "charged", "refund", "deducted", "payment", "paid", "bill", "invoice",
        "receipt", "discount", "promo", "jazzcash", "card", "bank", "fee", "money",
    ],
    "Delivery": [
        "delivery", "delivered", "courier", "parcel", "tracking", "arrive",
        "late", "delayed", "rider", "redelivery", "warehouse", "slot", "not here",
    ],
    "Product Defect": [
        "broken", "defect", "stopped working", "leaking", "smoke", "damaged",
        "shattered", "warranty", "replacement", "colour", "different from the picture",
        "not working", "faulty",
    ],
    "Customer Service": [
        "agent", "helpline", "rude", "manager", "apology", "nobody picked up",
        "automated replies", "responded", "transfers", "support", "called your",
    ],
    "Account": [
        "log in", "login", "otp", "password", "account", "profile",
        "saved address", "block my account", "sign in",
    ],
}

# ---------------------------------------------------------------------------
# Priority rules
# ---------------------------------------------------------------------------
# The priority written in the raw data is messy ("low", " Moderate ", "URGENT").
# This table maps every spelling we accept to a clean label.
PRIORITY_ALIASES = {
    "high": "High",
    "urgent": "High",
    "critical": "High",
    "moderate": "Moderate",
    "medium": "Moderate",
    "normal": "Moderate",
    "low": "Low",
    "minor": "Low",
}

# Starting score for each clean priority label
PRIORITY_BASE_SCORE = {"High": 3, "Moderate": 2, "Low": 1}

# Words that make a complaint more urgent. Each one found adds to the score.
URGENT_KEYWORDS = {
    "urgent": 2,
    "urgently": 2,
    "immediately": 2,
    "asap": 2,
    "now!": 1,
    "dangerous": 3,
    "smoke": 3,
    "consumer court": 3,
    "did not make this order": 3,
    "changed the password": 3,
    "never received": 2,
    "charged twice": 2,
    "deducted": 1,
    "medicines": 2,
    "third time": 1,
    "rude": 1,
    "broken": 1,
}

# Words that suggest the customer is calm / issue is minor
CALM_KEYWORDS = ["not a big deal", "not a major issue", "just letting you know", "could be faster"]

# Final score thresholds (score >= value)
HIGH_THRESHOLD = 5
MODERATE_THRESHOLD = 2

# Ratings outside this range are treated as invalid
MIN_RATING = 1
MAX_RATING = 5

# ---------------------------------------------------------------------------
# Live AI (Claude API) settings and usage limits
# ---------------------------------------------------------------------------
# The API key is read from a file called ".env" in the project folder
# (never from the code, and .env is in .gitignore so it is never committed).
ENV_FILE = os.path.join(PROJECT_DIR, ".env")
API_USAGE_LOG = os.path.join(PROJECT_DIR, "ai", "outputs", "api_usage_log.csv")

DEFAULT_MODEL = "claude-haiku-5-5"   # cheapest model; change in .env with CLAUDE_MODEL=
MAX_TOKENS_PER_CALL = 12000          # hard cap per AI reply (6000 cut off the full analysis JSON)
MAX_CALLS_PER_RUN = 2                # one analysis call + one replies call
MAX_CALLS_PER_DAY = 6                # i.e. at most 3 live runs a day
