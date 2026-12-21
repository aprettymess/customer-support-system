"""
main.py - Customer Support and Issue Management System
=======================================================
Runs the full workflow:

    raw CSV -> clean + classify (Python) -> anonymise -> AI analysis
            -> verify AI -> compare Python vs AI -> management report

Usage (from the project folder):
    python src/main.py            run everything with the saved AI outputs
    python src/main.py --live     call the Claude API (key in .env, asks before spending)
    python src/main.py --live --yes   same, without the y/n question
    python src/main.py --menu     interactive menu
"""

import sys

import ai_analysis
import comparison
import config
import data_processing
import report


def confirm_live_run(auto_yes=False):
    """Show the limits and ask before spending API credit."""
    ai_analysis.load_env_file()
    used = ai_analysis.calls_made_today()
    model = __import__("os").environ.get("CLAUDE_MODEL", config.DEFAULT_MODEL)
    print(f"\n[LIVE] Model {model}, {config.MAX_CALLS_PER_RUN} API calls, max "
          f"{config.MAX_TOKENS_PER_CALL} reply tokens each. Used today: {used}/{config.MAX_CALLS_PER_DAY}.")
    if used + config.MAX_CALLS_PER_RUN > config.MAX_CALLS_PER_DAY:
        print("[LIVE] Daily limit would be exceeded - running with saved outputs instead.")
        return False
    if auto_yes:
        return True
    try:
        answer = input("Continue with the live API run? (y/n): ").strip().lower()
    except EOFError:
        answer = "n"
    return answer == "y"


def run_pipeline(live=False, show_table=True, auto_yes=False):
    """Run every step and return a dictionary with all results."""
    if live and not confirm_live_run(auto_yes):
        live = False
    print("\n[1/6] Loading and processing customer records with Python ...")
    records, stats, warnings = data_processing.run_part1(show_table=show_table)
    if not records:
        return None
    data_processing.print_summary(stats, warnings)

    print("\n[2/6] Preparing anonymised data for the AI tool ...")
    ref_to_id, id_to_ref = ai_analysis.make_reference_map(records)
    ai_rows = ai_analysis.build_ai_input(records, id_to_ref)
    privacy_problems = ai_analysis.privacy_check(ai_rows, records)
    if privacy_problems:
        print("[STOP] Sensitive data found in AI input - not sending it:")
        for problem in privacy_problems:
            print("   -", problem)
        return None
    ai_analysis.save_ai_input(ai_rows)
    selected_refs = [id_to_ref[cid] for cid in stats["urgent_ids"]]
    ai_analysis.write_prompt_files(ai_rows, selected_refs)
    print(f"    {len(ai_rows)} rows saved to {config.AI_INPUT_FILE} (privacy check passed)")

    print("\n[3/6] Getting AI analysis and suggested responses ...")
    ai_data, ai_source = ai_analysis.get_ai_output("prompt_v2_refined.md", config.AI_ANALYSIS_FILE,
                                        config.AI_LIVE_ANALYSIS_FILE, ai_rows, live=live)
    responses, _ = ai_analysis.get_ai_output("prompt_v3_responses.md", config.AI_RESPONSES_FILE,
                                          config.AI_LIVE_RESPONSES_FILE, ai_rows, live=live,
                                          selected_refs=selected_refs)
    if ai_data is None:
        print("[STOP] No AI analysis available.")
        return None
    if responses is None:
        responses = {"responses": []}

    print("\n[4/6] Verifying AI output against the original data ...")
    analysis_issues, checks = ai_analysis.verify_analysis(ai_data, ai_rows)
    response_issues = ai_analysis.verify_responses(responses, ai_rows)
    print(f"    {checks} checks run on the analysis, {len(analysis_issues)} problem(s)")
    for issue in analysis_issues:
        print("    -", issue)
    print(f"    {len(response_issues)} problem(s) in suggested replies")
    for issue in response_issues:
        print("    -", issue)

    print("\n[5/6] Comparing Python and AI classifications ...")
    ai_by_customer = ai_analysis.map_ai_to_customers(ai_data, ref_to_id)
    comparison_rows, comparison_summary = comparison.compare(records, ai_by_customer, id_to_ref)
    comparison.save_comparison(comparison_rows)
    python_ranking = comparison.python_critical_ranking(records)
    critical_checked = comparison.check_critical_issues(ai_data, records, ref_to_id)
    old_rules_agree = comparison.agreement_with_threshold(records, ai_by_customer, 3)
    staff_rows = comparison.stated_vs_ai(records, ai_by_customer)
    consistency = comparison.consistency_test()
    usage_log = ai_analysis.load_usage_log()
    live_responses = ai_analysis.load_json(config.AI_LIVE_RESPONSES_FILE) \
        if __import__("os").path.exists(config.AI_LIVE_RESPONSES_FILE) else None
    live_issues = ai_analysis.verify_responses(live_responses, ai_rows) if live_responses else []
    print(f"    Category agreement: {comparison_summary['category_agree_pct']}%   "
          f"Priority agreement: {comparison_summary['priority_agree_pct']}%")
    for row in comparison_rows:
        if not (row["category_match"] and row["priority_match"]):
            print(f"    - {row['customer_id']}: Python {row['python_category']}/{row['python_priority']}  "
                  f"vs AI {row['ai_category']}/{row['ai_priority']}")

    print("\n[6/6] Writing the management report ...")
    text = report.build_report(records, stats, warnings, ai_data, ai_by_customer, ref_to_id,
                               comparison_rows, comparison_summary, python_ranking, critical_checked,
                               responses, analysis_issues, response_issues, ai_source,
                               old_rules_agree, staff_rows, consistency,
                               usage_log, live_responses, live_issues)
    try:
        with open(config.REPORT_FILE, "w", encoding="utf-8") as f:
            f.write(text)
        with open(config.VERIFICATION_FILE, "w", encoding="utf-8") as f:
            f.write(report.build_verification_report(analysis_issues, checks, response_issues,
                                                     privacy_problems, ai_source))
        print(f"    Report saved to {config.REPORT_FILE}")
    except OSError as error:
        print(f"[ERROR] Could not write report: {error}")

    return {
        "records": records, "stats": stats, "warnings": warnings,
        "comparison_summary": comparison_summary, "critical": critical_checked,
    }


def search_by_id(records):
    """Small helper for the menu: look up one complaint, with input validation."""
    customer_id = input("Enter customer ID (e.g. C101): ").strip().upper()
    for record in records:
        if record["customer_id"] == customer_id:
            print(f"\n{record['customer_id']} | {record['customer_name']} | {record['city']}")
            print(f"Complaint : {record['complaint']}")
            print(f"Category  : {record['python_category']} (confidence {record['category_confidence']})")
            print(f"Priority  : {record['python_priority']} (score {record['priority_score']})")
            print(f"Reasons   : {', '.join(record['priority_reasons'])}")
            return
    print("No customer found with that ID.")


def menu():
    """Interactive text menu. Shows input validation with try/except."""
    results = None
    while True:
        print("\n===== Customer Support System =====")
        print("1. Run full pipeline (saved AI output)")
        print("2. Run full pipeline (live Claude API)")
        print("3. Look up a complaint by customer ID")
        print("4. Show high priority complaints")
        print("5. Exit")
        try:
            choice = int(input("Choose 1-5: "))
        except ValueError:
            print("Please enter a number from 1 to 5.")
            continue

        if choice == 1:
            results = run_pipeline(live=False)
        elif choice == 2:
            results = run_pipeline(live=True)
        elif choice in (3, 4):
            if results is None:
                results = run_pipeline(live=False, show_table=False)
            if results is None:
                continue
            if choice == 3:
                search_by_id(results["records"])
            else:
                for r in results["records"]:
                    if r["is_urgent"]:
                        print(f"  {r['customer_id']}  score {r['priority_score']:>2}  {r['python_category']:<17} "
                              f"{data_processing.shorten(r['complaint'], 60)}")
        elif choice == 5:
            print("Goodbye.")
            break
        else:
            print("Option must be between 1 and 5.")


if __name__ == "__main__":
    arguments = sys.argv[1:]
    try:
        if "--menu" in arguments:
            menu()
        else:
            run_pipeline(live="--live" in arguments, auto_yes="--yes" in arguments)
    except KeyboardInterrupt:
        print("\nStopped by user.")
