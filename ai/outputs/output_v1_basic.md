# AI output — Prompt v1 (basic)

- **AI tool:** Claude (via Claude Code)
- **Prompt:** `ai/prompts/prompt_v1_basic.md` (filled version: `prompt_v1_basic_FILLED.txt`)
- **Date:** 21 Dec 2026
- **Input:** anonymised data (`data/ai_input_anonymised.csv`), 24 rows

---

## Reply (copied as received)

Looking through these 24 complaints, a few clear themes come out.

**1. Billing and refunds**
Several customers were charged incorrectly or are waiting for money back — a double charge (R01), a refund that is weeks late (R06), money deducted for a failed order (R14), a delivery fee that should have been free (R24), a promo code not applied (R11) and a missing invoice (R20). These are the most damaging complaints because customers have lost money, and one customer is threatening consumer court.

**2. Shipping problems**
Late or missing orders come up a lot: R02 (6 days, no tracking), R12 (marked delivered but not received), R16 (held at warehouse), R22 (third delay, medicines) and R07 (one day late). R19 is just a request to change the time slot. Your courier partner seems to be the weak point here, so it may be worth reviewing or switching couriers.

**3. Product quality**
Defective items: the kettle that smoked (R03 — this is a safety issue), earbuds failing (R08), a leaking blender (R21) and a microwave that arrived broken (R17). R13 is a minor colour difference.

**4. Customer support**
Customers struggle to reach a human: unanswered helpline (R04), only automated email replies (R15), a rude agent (R09) and too many transfers (R23).

**5. Account issues**
Login/OTP not working (R05), changing a saved address (R10) and a possible hacked account (R18).

### What you should do
- Fix the payment system so double charges and failed-order deductions are refunded automatically.
- Review your courier partner and improve tracking updates.
- Tighten quality checks on electrical products and recall the kettle model if needed.
- Hire more support agents and train them on politeness.
- Offer compensation vouchers to unhappy customers to win back loyalty.
- Improve OTP delivery and add two-factor security.

Overall, billing and delivery are your biggest problem areas, and most customers are quite unhappy (average rating is around 2 out of 5).

---

## Why this output was NOT used as the final analysis

See `ai/verification_log.md` (section "v1 review"). In short: no per-complaint labels or priorities, category names that do not match our five categories, some advice not supported by the data, and nothing machine-readable for Python to compare against. This led to prompt v2.
