#!/usr/bin/env python3
"""
pull_account.py — take a full snapshot of a Google Ads account.

Runs a battery of GAQL reports and writes everything to
data/snapshot_<customer>.json for the analyzer (and you) to read.

Usage:
    python3 scripts/pull_account.py --customer 1234567890 --days 30
    python3 scripts/pull_account.py --customer 1234567890 --days 90 \
        --login-customer 9876543210   # if under an MCC/manager account

Date window is any Google Ads preset via --days (7/14/30/90) which maps to
LAST_7_DAYS / LAST_14_DAYS / LAST_30_DAYS / LAST_90_DAYS, or pass
--since YYYY-MM-DD --until YYYY-MM-DD for a custom range.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gads  # noqa: E402

DATA_DIR = os.path.join(SKILL_ROOT, "data")

PRESETS = {7: "LAST_7_DAYS", 14: "LAST_14_DAYS", 30: "LAST_30_DAYS",
           90: "LAST_90_DAYS"}


def date_clause(args):
    if args.since and args.until:
        return f"segments.date BETWEEN '{args.since}' AND '{args.until}'"
    preset = PRESETS.get(args.days, "LAST_30_DAYS")
    return f"segments.date DURING {preset}"


# Each query is (key, gaql). Metrics chosen to power the whole audit.
def build_queries(dc):
    return [
        ("account", f"""
            SELECT customer.id, customer.descriptive_name,
                   customer.currency_code, customer.time_zone,
                   metrics.cost_micros, metrics.conversions,
                   metrics.conversions_value, metrics.clicks,
                   metrics.impressions
            FROM customer WHERE {dc}
        """),
        ("campaigns", f"""
            SELECT campaign.id, campaign.name, campaign.status,
                   campaign.advertising_channel_type,
                   campaign.bidding_strategy_type,
                   campaign_budget.amount_micros,
                   campaign_budget.name,
                   metrics.cost_micros, metrics.clicks, metrics.impressions,
                   metrics.conversions, metrics.conversions_value,
                   metrics.ctr, metrics.average_cpc, metrics.cost_per_conversion,
                   metrics.search_impression_share,
                   metrics.search_budget_lost_impression_share,
                   metrics.search_rank_lost_impression_share,
                   metrics.search_top_impression_share,
                   metrics.search_absolute_top_impression_share
            FROM campaign
            WHERE {dc} AND campaign.status != 'REMOVED'
            ORDER BY metrics.cost_micros DESC
        """),
        ("ad_groups", f"""
            SELECT campaign.id, campaign.name, ad_group.id, ad_group.name,
                   ad_group.status, ad_group.type,
                   metrics.cost_micros, metrics.clicks, metrics.impressions,
                   metrics.conversions, metrics.conversions_value,
                   metrics.ctr, metrics.average_cpc, metrics.cost_per_conversion
            FROM ad_group
            WHERE {dc} AND ad_group.status != 'REMOVED'
            ORDER BY metrics.cost_micros DESC
        """),
        ("ads", f"""
            SELECT campaign.name, ad_group.name,
                   ad_group_ad.ad.id, ad_group_ad.status,
                   ad_group_ad.ad.type,
                   ad_group_ad.ad.responsive_search_ad.headlines,
                   ad_group_ad.ad.responsive_search_ad.descriptions,
                   ad_group_ad.ad.final_urls,
                   ad_group_ad.ad_strength,
                   metrics.cost_micros, metrics.clicks, metrics.impressions,
                   metrics.conversions, metrics.conversions_value,
                   metrics.ctr, metrics.cost_per_conversion
            FROM ad_group_ad
            WHERE {dc} AND ad_group_ad.status != 'REMOVED'
            ORDER BY metrics.cost_micros DESC
        """),
        ("keywords", f"""
            SELECT campaign.name, ad_group.name,
                   ad_group_criterion.criterion_id,
                   ad_group_criterion.keyword.text,
                   ad_group_criterion.keyword.match_type,
                   ad_group_criterion.status,
                   ad_group_criterion.quality_info.quality_score,
                   metrics.cost_micros, metrics.clicks, metrics.impressions,
                   metrics.conversions, metrics.conversions_value,
                   metrics.ctr, metrics.average_cpc, metrics.cost_per_conversion,
                   metrics.search_impression_share
            FROM keyword_view
            WHERE {dc} AND ad_group_criterion.status != 'REMOVED'
            ORDER BY metrics.cost_micros DESC
        """),
        ("search_terms", f"""
            SELECT campaign.name, ad_group.name,
                   search_term_view.search_term,
                   search_term_view.status,
                   metrics.cost_micros, metrics.clicks, metrics.impressions,
                   metrics.conversions, metrics.conversions_value,
                   metrics.ctr, metrics.cost_per_conversion
            FROM search_term_view
            WHERE {dc}
            ORDER BY metrics.cost_micros DESC
            LIMIT 500
        """),
        ("negatives", """
            SELECT campaign.name,
                   ad_group_criterion.keyword.text,
                   ad_group_criterion.keyword.match_type,
                   ad_group_criterion.negative
            FROM ad_group_criterion
            WHERE ad_group_criterion.negative = true
            LIMIT 500
        """),
        ("device", f"""
            SELECT campaign.name, segments.device,
                   metrics.cost_micros, metrics.clicks, metrics.conversions,
                   metrics.conversions_value, metrics.cost_per_conversion
            FROM campaign WHERE {dc}
        """),
        ("day_hour", f"""
            SELECT campaign.name, segments.day_of_week,
                   metrics.cost_micros, metrics.clicks, metrics.conversions,
                   metrics.conversions_value
            FROM campaign WHERE {dc}
        """),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customer", required=True)
    ap.add_argument("--login-customer", help="MCC/manager id if applicable")
    ap.add_argument("--days", type=int, default=30, choices=[7, 14, 30, 90])
    ap.add_argument("--since", help="custom range start YYYY-MM-DD")
    ap.add_argument("--until", help="custom range end YYYY-MM-DD")
    ap.add_argument("--config")
    args = ap.parse_args()

    client = gads.get_client(args.config)
    if args.login_customer:
        client.login_customer_id = args.login_customer.replace("-", "")

    cid = args.customer.replace("-", "")
    dc = date_clause(args)
    window = (f"{args.since}..{args.until}" if args.since and args.until
              else PRESETS.get(args.days))

    snapshot = {"customer_id": cid, "window": window, "sections": {}}
    print(f"Pulling account {cid} for {window} ...\n")

    for key, query in build_queries(dc):
        rows = gads.run_gaql(client, cid, " ".join(query.split()))
        snapshot["sections"][key] = [gads.row_to_dict(client, r) for r in rows]
        print(f"  {key:<14} {len(rows):>5} rows")

    os.makedirs(DATA_DIR, exist_ok=True)
    out = os.path.join(DATA_DIR, f"snapshot_{cid}.json")
    with open(out, "w") as f:
        json.dump(snapshot, f, indent=2)

    # Headline numbers so the operator gets an instant read.
    acct = snapshot["sections"]["account"]
    if acct:
        m = acct[0].get("metrics", {})
        cost = gads.micros(m.get("cost_micros", 0))
        conv = float(m.get("conversions", 0) or 0)
        val = float(m.get("conversions_value", 0) or 0)
        cur = acct[0].get("customer", {}).get("currency_code", "")
        print(f"\n{'='*46}")
        print(f"  Spend:       {cost:,.2f} {cur}")
        print(f"  Conversions: {conv:,.1f}")
        print(f"  Conv value:  {val:,.2f} {cur}")
        if cost:
            print(f"  ROAS:        {val / cost:.2f}x" if val else
                  f"  Cost/conv:   {cost / conv:,.2f} {cur}" if conv else "")
    print(f"\nSaved -> {out}")
    print("Next: python3 scripts/audit.py --customer", cid)


if __name__ == "__main__":
    main()
