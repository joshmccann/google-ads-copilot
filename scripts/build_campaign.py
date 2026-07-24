#!/usr/bin/env python3
"""
build_campaign.py — create a whole search campaign from a JSON spec:
budget -> campaign -> ad group(s) -> keywords + negatives -> responsive search ads.

SAFETY:
  * Dry run is the DEFAULT. Without --execute it validates the spec, checks limits
    (RSA needs >=3 headlines / >=2 descriptions, headline<=30, desc<=90 chars),
    and prints exactly what WOULD be created + projected monthly spend. No API call.
  * --execute creates it for real, but the campaign is created PAUSED unless the
    spec sets "start_paused": false. You enable it in the UI when ready.
  * It never touches existing campaigns, conversions, or billing.

Usage:
    python3 scripts/build_campaign.py --customer 1234567890 --spec my_spec.json
    python3 scripts/build_campaign.py --customer 1234567890 --spec my_spec.json --execute

Spec format: see templates/campaign_spec.example.json and references/build-ads.md
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gads  # noqa: E402

MATCH = {"EXACT", "PHRASE", "BROAD"}


def validate(spec):
    errs, warns = [], []
    c = spec.get("campaign", {})
    if not c.get("name"):
        errs.append("campaign.name is required")
    if not c.get("daily_budget"):
        errs.append("campaign.daily_budget is required")
    if c.get("channel", "SEARCH") != "SEARCH":
        warns.append("this builder is tuned for SEARCH campaigns")
    ags = spec.get("ad_groups", [])
    if not ags:
        errs.append("at least one ad_group is required")
    for gi, ag in enumerate(ags):
        tag = f"ad_groups[{gi}] '{ag.get('name', '?')}'"
        if not ag.get("name"):
            errs.append(f"{tag}: name required")
        kws = ag.get("keywords", [])
        if not kws:
            warns.append(f"{tag}: no keywords")
        for kw in kws:
            if kw.get("match", "BROAD").upper() not in MATCH:
                errs.append(f"{tag}: bad match '{kw.get('match')}'")
        ads = ag.get("ads", [])
        if not ads:
            errs.append(f"{tag}: needs at least one ad")
        for ai, ad in enumerate(ads):
            hs = ad.get("headlines", [])
            ds = ad.get("descriptions", [])
            if len(hs) < 3:
                errs.append(f"{tag} ad[{ai}]: RSA needs >=3 headlines (has {len(hs)})")
            if len(ds) < 2:
                errs.append(f"{tag} ad[{ai}]: RSA needs >=2 descriptions (has {len(ds)})")
            if len(hs) < 8:
                warns.append(f"{tag} ad[{ai}]: {len(hs)} headlines — aim for 12-15 for best Ad Strength")
            for h in hs:
                if len(h) > 30:
                    errs.append(f"{tag} ad[{ai}]: headline >30 chars: '{h}'")
            for d in ds:
                if len(d) > 90:
                    errs.append(f"{tag} ad[{ai}]: description >90 chars: '{d}'")
            if not ad.get("final_url"):
                errs.append(f"{tag} ad[{ai}]: final_url required")
    return errs, warns


def print_plan(spec):
    c = spec["campaign"]
    daily = float(c["daily_budget"])
    print(f"\n{'='*60}\n  PLAN (dry run) — nothing created\n{'='*60}")
    print(f"Campaign:   {c['name']}")
    print(f"Channel:    {c.get('channel', 'SEARCH')}")
    print(f"Bidding:    {c.get('bidding', 'MAXIMIZE_CONVERSIONS')}")
    print(f"Budget:     {daily:.2f}/day  (~{daily*30.4:,.0f}/month)")
    print(f"Status:     {'PAUSED' if c.get('start_paused', True) else 'ENABLED'}")
    for ag in spec["ad_groups"]:
        print(f"\n  Ad group: {ag['name']}  (cpc bid {ag.get('cpc_bid', '-')})")
        for kw in ag.get("keywords", []):
            print(f"     kw  [{kw['match'].upper()}] {kw['text']}")
        for neg in ag.get("negatives", []):
            print(f"     neg [{neg.get('match','BROAD').upper()}] {neg['text']}")
        for ad in ag.get("ads", []):
            print(f"     RSA -> {ad['final_url']}")
            print(f"        {len(ad['headlines'])} headlines / "
                  f"{len(ad['descriptions'])} descriptions")


def _enum(client, path, val):
    return getattr(getattr(client.enums, path), val)


def execute(client, cid, spec):
    c = spec["campaign"]
    # 1. Budget
    budget_svc = client.get_service("CampaignBudgetService")
    b_op = client.get_type("CampaignBudgetOperation")
    b = b_op.create
    b.name = f"{c['name']} budget"
    b.amount_micros = int(float(c["daily_budget"]) * 1_000_000)
    b.delivery_method = client.enums.BudgetDeliveryMethodEnum.STANDARD
    b.explicitly_shared = False
    budget_res = budget_svc.mutate_campaign_budgets(
        customer_id=cid, operations=[b_op]).results[0].resource_name
    print(f"  ✓ budget: {budget_res}")

    # 2. Campaign
    camp_svc = client.get_service("CampaignService")
    c_op = client.get_type("CampaignOperation")
    camp = c_op.create
    camp.name = c["name"]
    camp.campaign_budget = budget_res
    camp.advertising_channel_type = _enum(
        client, "AdvertisingChannelTypeEnum", c.get("channel", "SEARCH"))
    camp.status = (client.enums.CampaignStatusEnum.PAUSED
                   if c.get("start_paused", True)
                   else client.enums.CampaignStatusEnum.ENABLED)
    nets = c.get("networks", {})
    camp.network_settings.target_google_search = nets.get("search", True)
    camp.network_settings.target_search_network = nets.get("search_partners", False)
    camp.network_settings.target_content_network = nets.get("content", False)
    # Bidding strategy
    bidding = c.get("bidding", "MAXIMIZE_CONVERSIONS")
    if bidding == "MAXIMIZE_CONVERSIONS":
        camp.maximize_conversions.CopyFrom(client.get_type("MaximizeConversions"))
        if c.get("target_cpa"):
            camp.maximize_conversions.target_cpa_micros = int(
                float(c["target_cpa"]) * 1_000_000)
    elif bidding == "MAXIMIZE_CONVERSION_VALUE":
        camp.maximize_conversion_value.CopyFrom(
            client.get_type("MaximizeConversionValue"))
        if c.get("target_roas"):
            camp.maximize_conversion_value.target_roas = float(c["target_roas"])
    elif bidding == "MANUAL_CPC":
        camp.manual_cpc.CopyFrom(client.get_type("ManualCpc"))
    camp_res = camp_svc.mutate_campaigns(
        customer_id=cid, operations=[c_op]).results[0].resource_name
    print(f"  ✓ campaign: {camp_res}")

    # 3. Ad groups + keywords + ads
    ag_svc = client.get_service("AdGroupService")
    agc_svc = client.get_service("AdGroupCriterionService")
    aga_svc = client.get_service("AdGroupAdService")
    for ag in spec["ad_groups"]:
        ag_op = client.get_type("AdGroupOperation")
        g = ag_op.create
        g.name = ag["name"]
        g.campaign = camp_res
        g.type_ = client.enums.AdGroupTypeEnum.SEARCH_STANDARD
        g.status = client.enums.AdGroupStatusEnum.ENABLED
        if ag.get("cpc_bid"):
            g.cpc_bid_micros = int(float(ag["cpc_bid"]) * 1_000_000)
        ag_res = ag_svc.mutate_ad_groups(
            customer_id=cid, operations=[ag_op]).results[0].resource_name
        print(f"  ✓ ad group: {ag['name']}")

        crit_ops = []
        for kw in ag.get("keywords", []):
            op = client.get_type("AdGroupCriterionOperation")
            crit = op.create
            crit.ad_group = ag_res
            crit.status = client.enums.AdGroupCriterionStatusEnum.ENABLED
            crit.keyword.text = kw["text"]
            crit.keyword.match_type = _enum(
                client, "KeywordMatchTypeEnum", kw["match"].upper())
            crit_ops.append(op)
        for neg in ag.get("negatives", []):
            op = client.get_type("AdGroupCriterionOperation")
            crit = op.create
            crit.ad_group = ag_res
            crit.negative = True
            crit.keyword.text = neg["text"]
            crit.keyword.match_type = _enum(
                client, "KeywordMatchTypeEnum", neg.get("match", "BROAD").upper())
            crit_ops.append(op)
        if crit_ops:
            agc_svc.mutate_ad_group_criteria(customer_id=cid, operations=crit_ops)
            print(f"     ✓ {len(crit_ops)} keywords/negatives")

        for ad in ag.get("ads", []):
            op = client.get_type("AdGroupAdOperation")
            aga = op.create
            aga.ad_group = ag_res
            aga.status = client.enums.AdGroupAdStatusEnum.ENABLED
            aga.ad.final_urls.append(ad["final_url"])
            for h in ad["headlines"]:
                asset = client.get_type("AdTextAsset")
                asset.text = h
                aga.ad.responsive_search_ad.headlines.append(asset)
            for d in ad["descriptions"]:
                asset = client.get_type("AdTextAsset")
                asset.text = d
                aga.ad.responsive_search_ad.descriptions.append(asset)
            if ad.get("path1"):
                aga.ad.responsive_search_ad.path1 = ad["path1"]
            if ad.get("path2"):
                aga.ad.responsive_search_ad.path2 = ad["path2"]
            aga_svc.mutate_ad_group_ads(customer_id=cid, operations=[op])
            print(f"     ✓ RSA created")
    print(f"\n✅ Done. Campaign is "
          f"{'PAUSED — enable it in the UI when ready.' if c.get('start_paused', True) else 'ENABLED and spending.'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customer", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--login-customer")
    ap.add_argument("--execute", action="store_true",
                    help="actually create it (default is dry run)")
    ap.add_argument("--config")
    args = ap.parse_args()

    with open(args.spec) as f:
        spec = json.load(f)

    errs, warns = validate(spec)
    for w in warns:
        print(f"  ⚠ {w}")
    if errs:
        print("\n✗ Spec has blocking errors:")
        for e in errs:
            print(f"  ✗ {e}")
        sys.exit(1)

    print_plan(spec)

    if not args.execute:
        print("\nDRY RUN — nothing was created. Re-run with --execute to build it "
              "(only after the owner approves).")
        return

    client = gads.get_client(args.config)
    if args.login_customer:
        client.login_customer_id = args.login_customer.replace("-", "")
    cid = args.customer.replace("-", "")
    print(f"\nCreating in account {cid} ...")
    execute(client, cid, spec)


if __name__ == "__main__":
    main()
