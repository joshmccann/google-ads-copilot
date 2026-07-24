#!/usr/bin/env python3
"""
keyword_ideas.py — mine new keyword angles and trends via the Google Ads
Keyword Planner (KeywordPlanIdeaService).

For every idea it returns:
  - avg monthly searches (12-mo average)
  - the 12-month volume trend (so you can spot RISING terms)
  - competition level + index
  - top-of-page bid range (low/high) so you know what a click costs

Usage:
    python3 scripts/keyword_ideas.py --customer 1234567890 \
        --seed "kitchen fitters" --seed "kitchen renovation" \
        --url https://example.com --region 2826 --language 1000

--region is a Google geo target constant (2826 = United Kingdom, 2840 = US,
2036 = Australia). --language 1000 = English. See references/metrics-glossary.md.
Pass seeds, a URL, or both. Sorted by search volume; trend arrow flags momentum.
"""
import argparse
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gads  # noqa: E402

COMPETITION = {0: "UNSPECIFIED", 1: "UNKNOWN", 2: "LOW", 3: "MEDIUM", 4: "HIGH"}


def trend_arrow(monthly):
    """Compare the last 3 months to the prior 3 months -> momentum arrow."""
    vals = [int(x.monthly_searches or 0) for x in monthly]
    if len(vals) < 6:
        return "", 0.0
    recent = statistics.mean(vals[-3:])
    prior = statistics.mean(vals[-6:-3]) or 1
    change = (recent - prior) / prior
    if change >= 0.25:
        return "RISING ↑", round(change * 100, 0)
    if change <= -0.25:
        return "falling ↓", round(change * 100, 0)
    return "flat →", round(change * 100, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customer", required=True)
    ap.add_argument("--seed", action="append", default=[],
                    help="seed keyword (repeatable)")
    ap.add_argument("--url", help="a page URL to seed ideas from")
    ap.add_argument("--region", default="2840",
                    help="geo target constant (2826=UK, 2840=US, 2036=AU)")
    ap.add_argument("--language", default="1000", help="1000 = English")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--config")
    args = ap.parse_args()

    if not args.seed and not args.url:
        print("ERROR: pass at least one --seed or a --url", file=sys.stderr)
        sys.exit(1)

    client = gads.get_client(args.config)
    svc = client.get_service("KeywordPlanIdeaService")
    cid = args.customer.replace("-", "")

    req = client.get_type("GenerateKeywordIdeasRequest")
    req.customer_id = cid
    req.language = f"languageConstants/{args.language}"
    req.geo_target_constants.append(f"geoTargetConstants/{args.region}")
    req.include_adult_keywords = False
    req.keyword_plan_network = (
        client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH)

    if args.seed and args.url:
        req.keyword_and_url_seed.url = args.url
        req.keyword_and_url_seed.keywords.extend(args.seed)
    elif args.seed:
        req.keyword_seed.keywords.extend(args.seed)
    else:
        req.url_seed.url = args.url

    try:
        response = svc.generate_keyword_ideas(request=req)
    except Exception as e:  # noqa
        gads._fail(f"Keyword Planner request failed: {e}",
                   "Confirm the customer id is a standard (non-manager) account "
                   "and the geo/language constants are valid.")

    ideas = []
    for r in response:
        met = r.keyword_idea_metrics
        if not met:
            continue
        arrow, pct = trend_arrow(met.monthly_search_volumes)
        ideas.append({
            "keyword": r.text,
            "avg_monthly_searches": int(met.avg_monthly_searches or 0),
            "competition": COMPETITION.get(int(met.competition), "?"),
            "competition_index": int(met.competition_index or 0),
            "low_bid": gads.micros(met.low_top_of_page_bid_micros),
            "high_bid": gads.micros(met.high_top_of_page_bid_micros),
            "trend": arrow, "trend_pct": pct,
        })

    ideas.sort(key=lambda x: -x["avg_monthly_searches"])
    ideas = ideas[:args.limit]

    print(f"\n{len(ideas)} keyword ideas (region {args.region}):\n")
    print(f"{'searches':>9}  {'comp':<7} {'bid range':<16} {'trend':<10} keyword")
    print("-" * 78)
    for k in ideas:
        bids = f"{k['low_bid']:.2f}-{k['high_bid']:.2f}"
        print(f"{k['avg_monthly_searches']:>9,}  {k['competition']:<7} "
              f"{bids:<16} {k['trend']:<10} {k['keyword']}")

    rising = [k for k in ideas if "RISING" in k["trend"]]
    cheap = sorted([k for k in ideas if k["competition"] == "LOW"
                    and k["avg_monthly_searches"] > 100],
                   key=lambda x: x["high_bid"])[:8]
    print("\nRISING terms (momentum, grab early):")
    for k in rising[:10]:
        print(f"  ↑ {k['keyword']}  ({k['avg_monthly_searches']:,}/mo, "
              f"+{k['trend_pct']:.0f}%)")
    print("\nLOW-competition, decent volume (cheap wins):")
    for k in cheap:
        print(f"  • {k['keyword']}  ({k['avg_monthly_searches']:,}/mo, "
              f"bid ~{k['high_bid']:.2f})")
    print("\nFeed the best of these into a campaign spec (Lane D).")


if __name__ == "__main__":
    main()
