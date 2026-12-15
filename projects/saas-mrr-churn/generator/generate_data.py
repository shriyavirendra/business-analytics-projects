"""Generate a synthetic, Billing-style dataset for a fictional B2B SaaS company (Tallybook).

Writes customers.csv, plans.csv, subscriptions.csv and invoices.csv to data/raw/.
Amounts are integers in euro cents. No real company or customer data is used.
Run from the project folder:  python generator/generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
FIRST_MONTH, LAST_MONTH = "2024-01", "2026-11"
BASE_SIGNUPS_PER_MONTH = 70
SIGNUP_GROWTH_PER_MONTH = 0.015

SEGMENTS = {"SMB": 0.70, "Mid-market": 0.25, "Enterprise": 0.05}
SEATS = {"SMB": (1, 10), "Mid-market": (10, 80), "Enterprise": (80, 400)}
PLAN_MIX = {"SMB": [0.70, 0.27, 0.03], "Mid-market": [0.20, 0.60, 0.20], "Enterprise": [0.0, 0.30, 0.70]}
ANNUAL_SHARE = {"SMB": 0.10, "Mid-market": 0.30, "Enterprise": 0.60}
CHANNELS = {"organic": 0.45, "paid_search": 0.30, "partner": 0.25}
COUNTRIES = {"IE": 0.20, "GB": 0.25, "DE": 0.20, "FR": 0.15, "NL": 0.10, "ES": 0.10}

PLANS = [("starter", 1500), ("growth", 3500), ("scale", 6000)]
ANNUAL_MONTHS_CHARGED = 10

MONTHLY_CHURN = {"SMB": 0.030, "Mid-market": 0.012, "Enterprise": 0.004}
ANNUAL_RENEWAL_CHURN = {"SMB": 0.25, "Mid-market": 0.12, "Enterprise": 0.06}
SEAT_EXPAND_PROB = {"SMB": 0.03, "Mid-market": 0.07, "Enterprise": 0.06}
SEAT_CONTRACT_PROB = {"SMB": 0.02, "Mid-market": 0.03, "Enterprise": 0.02}
PLAN_UPGRADE_PROB, PLAN_DOWNGRADE_PROB = 0.010, 0.004

PROMO_MONTHS = ("2026-02", "2026-04")
PROMO_EXTRA_SIGNUPS = 120
PROMO_DISCOUNT, PROMO_DISCOUNT_MONTHS = 0.50, 3
PROMO_CHURN_AFTER_DISCOUNT = 0.22

CARD_SHARE = {"SMB": 0.85, "Mid-market": 0.55, "Enterprise": 0.20}
FIRST_ATTEMPT_FAIL = {"card": 0.07, "sepa_debit": 0.03}
RETRY_RECOVERY_PROB = 0.40
RETRIES_BEFORE, RETRIES_AFTER, RETRY_CHANGE_MONTH = 3, 0, "2026-06"

TEST_SHARE, DUPLICATE_INVOICE_SHARE, MISSING_COUNTRY_SHARE, MESSY_SEGMENT_SHARE = 0.008, 0.004, 0.02, 0.01

rng = np.random.default_rng(SEED)
months = pd.period_range(FIRST_MONTH, LAST_MONTH, freq="M")
out = Path(__file__).resolve().parents[1] / "data" / "raw"
out.mkdir(parents=True, exist_ok=True)


def pick(options):
    return rng.choice(list(options), p=list(options.values()))


def collect(invoice_month, sub, seats, plan, discount):
    unit = PLANS[plan][1] * (ANNUAL_MONTHS_CHARGED if sub["interval"] == "year" else 1)
    subtotal = unit * seats
    discount_cents = int(round(subtotal * discount))
    retries = RETRIES_BEFORE if str(invoice_month) < RETRY_CHANGE_MONTH else RETRIES_AFTER
    attempts, paid = 1, rng.random() > FIRST_ATTEMPT_FAIL[sub["pm"]]
    while not paid and attempts <= retries:
        attempts += 1
        paid = rng.random() < RETRY_RECOVERY_PROB
    start = invoice_month.to_timestamp()
    length = 12 if sub["interval"] == "year" else 1
    invoices.append({
        "invoice_id": f"in_{len(invoices) + 1:07d}", "customer_id": sub["customer_id"],
        "subscription_id": sub["subscription_id"], "plan_id": f"{PLANS[plan][0]}_{sub['interval']}ly",
        "period_start": start.date(), "period_end": (invoice_month + length).to_timestamp().date(),
        "seats": seats, "subtotal_cents": subtotal, "discount_cents": discount_cents,
        "total_cents": subtotal - discount_cents, "status": "paid" if paid else "uncollectible",
        "attempt_count": attempts, "payment_method_type": sub["pm"], "livemode": sub["livemode"],
    })
    return paid


customers, subscriptions, invoices = [], [], []
for i, signup in enumerate(months):
    n = rng.poisson(BASE_SIGNUPS_PER_MONTH * (1 + SIGNUP_GROWTH_PER_MONTH) ** i)
    promo = PROMO_MONTHS[0] <= str(signup) <= PROMO_MONTHS[1]
    n_promo = rng.poisson(PROMO_EXTRA_SIGNUPS) if promo else 0
    for j in range(n + n_promo):
        is_promo = j >= n
        segment = "SMB" if is_promo else pick(SEGMENTS)
        cid = f"cus_{len(customers) + 1:06d}"
        livemode = rng.random() > TEST_SHARE
        customers.append({
            "customer_id": cid, "created_at": (signup.to_timestamp() + pd.Timedelta(days=int(rng.integers(0, 28)))).date(),
            "country": pick(COUNTRIES), "segment": segment,
            "acquisition_channel": "paid_social_promo" if is_promo else pick(CHANNELS), "livemode": livemode,
        })
        sub = {"subscription_id": f"sub_{len(subscriptions) + 1:06d}", "customer_id": cid, "livemode": livemode,
               "interval": "month" if is_promo or rng.random() > ANNUAL_SHARE[segment] else "year",
               "pm": "card" if rng.random() < CARD_SHARE[segment] else "sepa_debit"}
        plan = int(rng.choice(3, p=PLAN_MIX[segment]))
        seats = int(rng.integers(*SEATS[segment]))
        canceled_at, reason = None, None
        for k, m in enumerate(months[months >= signup]):
            if sub["interval"] == "year" and k % 12:
                continue
            if k > 0:
                if sub["interval"] == "year":
                    churn = ANNUAL_RENEWAL_CHURN[segment]
                else:
                    churn = PROMO_CHURN_AFTER_DISCOUNT if is_promo and k == PROMO_DISCOUNT_MONTHS else MONTHLY_CHURN[segment]
                if rng.random() < churn:
                    canceled_at, reason = m.to_timestamp().date(), "customer_request"
                    break
                if sub["interval"] == "month":
                    if rng.random() < SEAT_EXPAND_PROB[segment]:
                        seats += max(1, int(seats * rng.uniform(0.1, 0.3)))
                    elif rng.random() < SEAT_CONTRACT_PROB[segment]:
                        seats = max(1, seats - max(1, int(seats * rng.uniform(0.1, 0.3))))
                    if plan < 2 and rng.random() < PLAN_UPGRADE_PROB:
                        plan += 1
                    elif plan > 0 and rng.random() < PLAN_DOWNGRADE_PROB:
                        plan -= 1
            discount = PROMO_DISCOUNT if is_promo and k < PROMO_DISCOUNT_MONTHS else 0.0
            if not collect(m, sub, seats, plan, discount):
                canceled_at, reason = m.to_timestamp().date(), "payment_failed"
                break
        subscriptions.append({
            "subscription_id": sub["subscription_id"], "customer_id": cid,
            "plan_id": f"{PLANS[plan][0]}_{sub['interval']}ly", "start_date": customers[-1]["created_at"],
            "status": "canceled" if canceled_at else "active", "canceled_at": canceled_at,
            "cancellation_reason": reason,
        })

plans = pd.DataFrame([{"plan_id": f"{name}_{iv}ly", "product": name.title(), "billing_interval": iv,
                       "unit_amount_cents": cents * (ANNUAL_MONTHS_CHARGED if iv == "year" else 1)}
                      for name, cents in PLANS for iv in ("month", "year")])
cust = pd.DataFrame(customers)
cust.loc[cust.sample(frac=MISSING_COUNTRY_SHARE, random_state=SEED).index, "country"] = None
messy = cust.sample(frac=MESSY_SEGMENT_SHARE, random_state=SEED + 1).index
cust.loc[messy, "segment"] = cust.loc[messy, "segment"].str.lower() + " "
inv = pd.DataFrame(invoices)
inv = pd.concat([inv, inv.sample(frac=DUPLICATE_INVOICE_SHARE, random_state=SEED)]).sort_values(["period_start", "invoice_id"])

cust.to_csv(out / "customers.csv", index=False)
plans.to_csv(out / "plans.csv", index=False)
pd.DataFrame(subscriptions).to_csv(out / "subscriptions.csv", index=False)
inv.to_csv(out / "invoices.csv", index=False)
print(f"{len(cust)} customers, {len(subscriptions)} subscriptions, {len(inv)} invoice rows -> {out}")
