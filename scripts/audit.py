#!/usr/bin/env python3
"""
audit.py — turn a raw snapshot into ranked, money-weighted recommendations.

Reads data/snapshot_<customer>.json, computes derived metrics the API doesn't
give you directly (ROAS, true CPA, wasted spend, IS lost to budget vs rank),
and sorts every entity into four buckets: KILL, SCALE, FIX, WATCH.

It only *flags candidates* against defensible thresholds. You (the model) make
the final call using references/audit-playbook.md — especially the statistical
significance rules, so nothing gets killed on 3 clicks of data.

Usage:
    python3 scripts/audit.py --customer 1234567890
    python3 scripts/audit.py --customer 1234567890 --target-roas 3 \
        --target-cpa 40 --value-per-conv 120

Economics inputs (optional but make it far sharper):
    --value-per-conv N   revenue per conversion if the account has no value
    --margin 0.6         gross margin, so profit not just revenue is used
    --target-roas 3      your break-even/target ROAS
    --target-cpa 40      your max acceptable cost per acquisition
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(SKILL_ROOT, "data")


def micros(v):
    try:
        return int(v) / 1_000_000
    except (TypeError, ValueError):
        return 0.0


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def m(row):
    return row.get("metrics", {})


def derive(row, econ):
    """Attach cost/conv/value/roas/cpa/profit to any metrics-bearing row."""
    mm = m(row)
    cost = micros(mm.get("cost_micros", 0))
    clicks = num(mm.get("clicks", 0))
    conv = num(mm.get("conversions", 0))
    value = num(mm.get("conversions_value", 0))
    # If the account tracks no revenue, synthesize it from value-per-conv.
    if value == 0 and econ["value_per_conv"]:
        value = conv * econ["value_per_conv"]
    profit = value * econ["margin"] - cost
    roas = (value / cost) if cost else 0.0
    cpa = (cost / conv) if conv else None
    return {
        "cost": round(cost, 2), "clicks": int(clicks), "conv": round(conv, 2),
        "value": round(value, 2), "roas": round(roas, 2),
        "cpa": round(cpa, 2) if cpa is not None else None,
        "profit": round(profit, 2),
        "ctr": round(num(mm.get("ctr", 0)) * 100, 2),
    }


def significant(d, min_clicks, min_cost):
    """Enough traffic to trust a verdict?"""
    return d["clicks"] >= min_clicks or d["cost"] >= min_cost


def classify(d, econ, sig):
    """Return (bucket, reason) or (None, None)."""
    has_conv = d["conv"] > 0
    # SCALE: profitable and clearing the ROAS/CPA bar with room to grow.
    if sig and has_conv:
        if econ["target_roas"] and d["roas"] >= econ["target_roas"] * 1.2:
            return "SCALE", (f"ROAS {d['roas']}x beats target "
                             f"{econ['target_roas']}x with real volume")
        if econ["target_cpa"] and d["cpa"] and d["cpa"] <= econ["target_cpa"] * 0.8:
            return "SCALE", (f"CPA {d['cpa']} is well under target "
                             f"{econ['target_cpa']}")
        if not econ["target_roas"] and not econ["target_cpa"] and d["profit"] > 0:
            return "SCALE", f"Profitable (+{d['profit']}) at scale-worthy volume"
    # KILL: enough spend, zero or clearly unprofitable return.
    if sig and not has_conv and d["cost"] >= econ["kill_spend"]:
        return "KILL", (f"Spent {d['cost']} with 0 conversions "
                        f"({d['clicks']} clicks)")
    if sig and has_conv:
        if econ["target_roas"] and d["roas"] < econ["target_roas"] * 0.6:
            return "KILL", (f"ROAS {d['roas']}x far below target "
                            f"{econ['target_roas']}x")
        if econ["target_cpa"] and d["cpa"] and d["cpa"] > econ["target_cpa"] * 1.5:
            return "KILL", (f"CPA {d['cpa']} is 1.5x over target "
                            f"{econ['target_cpa']}")
        if d["profit"] < 0 and d["cost"] >= econ["kill_spend"]:
            return "KILL", f"Losing money (profit {d['profit']})"
    # WATCH: converting but marginal, or not enough data yet.
    if not sig and d["cost"] >= econ["kill_spend"] / 2:
        return "WATCH", "Not enough clicks to judge — let it gather data"
    if has_conv:
        return "WATCH", "Converting but not a clear win or loss"
    return None, None


def audit_section(rows, label_fn, econ):
    out = []
    for row in rows:
        d = derive(row, econ)
        if d["cost"] == 0 and d["clicks"] == 0:
            continue
        sig = significant(d, econ["min_clicks"], econ["min_cost"])
        bucket, reason = classify(d, econ, sig)
        if not bucket:
            continue
        out.append({"label": label_fn(row), **d, "bucket": bucket,
                    "reason": reason})
    return out


def campaign_impression_share(campaigns):
    """Surface where competitors are eating impression share."""
    flags = []
    for c in campaigns:
        mm = m(c)
        name = c.get("campaign", {}).get("name", "?")
        rank_lost = num(mm.get("search_rank_lost_impression_share", 0))
        budget_lost = num(mm.get("search_budget_lost_impression_share", 0))
        is_share = num(mm.get("search_impression_share", 0))
        cost = micros(mm.get("cost_micros", 0))
        if rank_lost >= 0.30:
            flags.append({"campaign": name, "issue": "lost_to_rank",
                          "value": round(rank_lost * 100, 1), "cost": round(cost, 2),
                          "note": ("Competitors are out-ranking you here "
                                   "(bid/quality). Raise bids or improve QS/RSAs.")})
        if budget_lost >= 0.10:
            flags.append({"campaign": name, "issue": "lost_to_budget",
                          "value": round(budget_lost * 100, 1), "cost": round(cost, 2),
                          "note": ("Budget-capped — you're leaving impressions on "
                                   "the table. Raise budget if it's profitable.")})
        if is_share and is_share < 0.50 and cost > 0:
            flags.append({"campaign": name, "issue": "low_impression_share",
                          "value": round(is_share * 100, 1), "cost": round(cost, 2),
                          "note": "Under 50% impression share — headroom to grow."})
    return flags


def wasted_search_terms(terms, econ):
    """Search terms burning money with no conversions = negative-keyword targets."""
    out = []
    for t in terms:
        d = derive(t, econ)
        term = t.get("search_term_view", {}).get("search_term", "?")
        if d["conv"] == 0 and d["cost"] >= econ["kill_spend"] / 2:
            out.append({"term": term, "cost": d["cost"], "clicks": d["clicks"],
                        "action": "add as negative keyword"})
    return sorted(out, key=lambda x: -x["cost"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customer", required=True)
    ap.add_argument("--value-per-conv", type=float, default=0.0)
    ap.add_argument("--margin", type=float, default=1.0)
    ap.add_argument("--target-roas", type=float, default=0.0)
    ap.add_argument("--target-cpa", type=float, default=0.0)
    ap.add_argument("--min-clicks", type=int, default=30,
                    help="min clicks to trust a verdict (significance)")
    ap.add_argument("--min-cost", type=float, default=50.0,
                    help="OR min spend to trust a verdict")
    ap.add_argument("--kill-spend", type=float, default=50.0,
                    help="spend with 0 conv above which something is a kill")
    args = ap.parse_args()

    cid = args.customer.replace("-", "")
    snap_path = os.path.join(DATA_DIR, f"snapshot_{cid}.json")
    if not os.path.exists(snap_path):
        print(f"ERROR: no snapshot at {snap_path}. Run pull_account.py first.",
              file=sys.stderr)
        sys.exit(1)
    with open(snap_path) as f:
        snap = json.load(f)
    S = snap["sections"]

    econ = {
        "value_per_conv": args.value_per_conv, "margin": args.margin,
        "target_roas": args.target_roas, "target_cpa": args.target_cpa,
        "min_clicks": args.min_clicks, "min_cost": args.min_cost,
        "kill_spend": args.kill_spend,
    }

    def cname(r): return r.get("campaign", {}).get("name", "?")
    def agname(r): return f"{cname(r)} > {r.get('ad_group', {}).get('name', '?')}"
    def kwname(r):
        kw = r.get("ad_group_criterion", {}).get("keyword", {})
        return (f"{agname(r)} > [{kw.get('text', '?')}] "
                f"({kw.get('match_type', '?')})")
    def adname(r):
        return (f"{agname(r)} > ad "
                f"{r.get('ad_group_ad', {}).get('ad', {}).get('id', '?')}")

    result = {
        "customer_id": cid, "window": snap.get("window"), "economics": econ,
        "campaigns": audit_section(S.get("campaigns", []), cname, econ),
        "ad_groups": audit_section(S.get("ad_groups", []), agname, econ),
        "keywords": audit_section(S.get("keywords", []), kwname, econ),
        "ads": audit_section(S.get("ads", []), adname, econ),
        "impression_share_flags": campaign_impression_share(S.get("campaigns", [])),
        "wasted_search_terms": wasted_search_terms(S.get("search_terms", []), econ),
    }

    out_path = os.path.join(DATA_DIR, f"audit_{cid}.json")
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)

    # Console summary, money-ranked.
    def bucket(items, name):
        picks = sorted([i for i in items if i["bucket"] == name],
                       key=lambda x: -x["cost"])
        return picks

    print(f"\n{'='*60}\n  AUDIT — {cid} — {snap.get('window')}\n{'='*60}")
    for level in ("keywords", "ads", "ad_groups", "campaigns"):
        for b in ("KILL", "SCALE", "FIX", "WATCH"):
            picks = bucket(result[level], b)
            if not picks:
                continue
            print(f"\n[{b}] {level} ({len(picks)}):")
            for p in picks[:8]:
                extra = f"ROAS {p['roas']}x" if p['roas'] else \
                        (f"CPA {p['cpa']}" if p['cpa'] else "0 conv")
                print(f"  • {p['cost']:>8.2f}  {extra:<12} {p['label']}")
                print(f"           ↳ {p['reason']}")

    waste = result["wasted_search_terms"]
    if waste:
        total = sum(w["cost"] for w in waste)
        print(f"\n[WASTE] {len(waste)} search terms, {total:,.2f} with 0 conv "
              f"— add as negatives. Top:")
        for w in waste[:8]:
            print(f"  • {w['cost']:>8.2f}  {w['term']}")

    if result["impression_share_flags"]:
        print(f"\n[COMPETITION] impression-share pressure:")
        for fl in result["impression_share_flags"][:8]:
            print(f"  • {fl['campaign']}: {fl['issue']} {fl['value']}% — {fl['note']}")

    print(f"\nFull detail -> {out_path}")
    print("Now read the audit JSON + references/audit-playbook.md and write the "
          "report. Apply judgement before recommending any change.")


if __name__ == "__main__":
    main()
