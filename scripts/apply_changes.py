#!/usr/bin/env python3
"""
apply_changes.py — execute a batch of kill/scale/fix changes from a plan file.

Supported actions (all reversible, none destructive):
  * pause_keyword    {ad_group_id, criterion_id}
  * pause_ad         {ad_group_id, ad_id}
  * pause_ad_group   {ad_group_id}
  * pause_campaign   {campaign_id}
  * set_budget       {campaign_id, daily_budget}          # scale winners
  * set_keyword_bid  {ad_group_id, criterion_id, cpc_bid}
  * add_negative     {campaign_id | ad_group_id, text, match}  # cut wasted spend

SAFETY: dry run is the DEFAULT. It prints the diff and touches nothing. It never
deletes, never removes, never edits conversions/billing. Pausing is used instead
of removal so everything can be switched back on.

Usage:
    python3 scripts/apply_changes.py --customer 1234567890 --plan changes.json
    python3 scripts/apply_changes.py --customer 1234567890 --plan changes.json --execute

Plan format: see templates/changes.example.json and references/audit-playbook.md
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gads  # noqa: E402

REQUIRED = {
    "pause_keyword": ["ad_group_id", "criterion_id"],
    "pause_ad": ["ad_group_id", "ad_id"],
    "pause_ad_group": ["ad_group_id"],
    "pause_campaign": ["campaign_id"],
    "set_budget": ["campaign_id", "daily_budget"],
    "set_keyword_bid": ["ad_group_id", "criterion_id", "cpc_bid"],
    "add_negative": ["text"],
}


def validate(plan):
    errs = []
    for i, ch in enumerate(plan.get("changes", [])):
        a = ch.get("action")
        if a not in REQUIRED:
            errs.append(f"[{i}] unknown action '{a}'")
            continue
        for field in REQUIRED[a]:
            if field not in ch:
                errs.append(f"[{i}] {a} missing '{field}'")
        if a == "add_negative" and not (ch.get("campaign_id") or ch.get("ad_group_id")):
            errs.append(f"[{i}] add_negative needs campaign_id or ad_group_id")
    return errs


def describe(ch):
    a = ch["action"]
    note = f"  ({ch['note']})" if ch.get("note") else ""
    if a == "pause_keyword":
        return f"PAUSE keyword crit {ch['criterion_id']} in ag {ch['ad_group_id']}{note}"
    if a == "pause_ad":
        return f"PAUSE ad {ch['ad_id']} in ag {ch['ad_group_id']}{note}"
    if a == "pause_ad_group":
        return f"PAUSE ad group {ch['ad_group_id']}{note}"
    if a == "pause_campaign":
        return f"PAUSE campaign {ch['campaign_id']}{note}"
    if a == "set_budget":
        return f"SET budget campaign {ch['campaign_id']} -> {ch['daily_budget']}/day{note}"
    if a == "set_keyword_bid":
        return f"SET cpc bid crit {ch['criterion_id']} -> {ch['cpc_bid']}{note}"
    if a == "add_negative":
        scope = f"campaign {ch['campaign_id']}" if ch.get("campaign_id") else f"ag {ch['ad_group_id']}"
        return f"ADD negative [{ch.get('match','BROAD')}] '{ch['text']}' to {scope}{note}"
    return a


def apply_one(client, cid, ch):
    a = ch["action"]
    if a == "pause_keyword":
        svc = client.get_service("AdGroupCriterionService")
        op = client.get_type("AdGroupCriterionOperation")
        op.update.resource_name = svc.ad_group_criterion_path(
            cid, ch["ad_group_id"], ch["criterion_id"])
        op.update.status = client.enums.AdGroupCriterionStatusEnum.PAUSED
        client.copy_from(op.update_mask,
                         _mask(client, ["status"]))
        svc.mutate_ad_group_criteria(customer_id=cid, operations=[op])
    elif a == "pause_ad":
        svc = client.get_service("AdGroupAdService")
        op = client.get_type("AdGroupAdOperation")
        op.update.resource_name = svc.ad_group_ad_path(
            cid, ch["ad_group_id"], ch["ad_id"])
        op.update.status = client.enums.AdGroupAdStatusEnum.PAUSED
        client.copy_from(op.update_mask, _mask(client, ["status"]))
        svc.mutate_ad_group_ads(customer_id=cid, operations=[op])
    elif a == "pause_ad_group":
        svc = client.get_service("AdGroupService")
        op = client.get_type("AdGroupOperation")
        op.update.resource_name = svc.ad_group_path(cid, ch["ad_group_id"])
        op.update.status = client.enums.AdGroupStatusEnum.PAUSED
        client.copy_from(op.update_mask, _mask(client, ["status"]))
        svc.mutate_ad_groups(customer_id=cid, operations=[op])
    elif a == "pause_campaign":
        svc = client.get_service("CampaignService")
        op = client.get_type("CampaignOperation")
        op.update.resource_name = svc.campaign_path(cid, ch["campaign_id"])
        op.update.status = client.enums.CampaignStatusEnum.PAUSED
        client.copy_from(op.update_mask, _mask(client, ["status"]))
        svc.mutate_campaigns(customer_id=cid, operations=[op])
    elif a == "set_keyword_bid":
        svc = client.get_service("AdGroupCriterionService")
        op = client.get_type("AdGroupCriterionOperation")
        op.update.resource_name = svc.ad_group_criterion_path(
            cid, ch["ad_group_id"], ch["criterion_id"])
        op.update.cpc_bid_micros = int(float(ch["cpc_bid"]) * 1_000_000)
        client.copy_from(op.update_mask, _mask(client, ["cpc_bid_micros"]))
        svc.mutate_ad_group_criteria(customer_id=cid, operations=[op])
    elif a == "set_budget":
        # Find the budget resource name for the campaign, then update it.
        rows = gads.run_gaql(client, cid,
            f"SELECT campaign_budget.resource_name FROM campaign "
            f"WHERE campaign.id = {ch['campaign_id']}")
        if not rows:
            raise RuntimeError(f"campaign {ch['campaign_id']} not found")
        budget_res = rows[0].campaign_budget.resource_name
        svc = client.get_service("CampaignBudgetService")
        op = client.get_type("CampaignBudgetOperation")
        op.update.resource_name = budget_res
        op.update.amount_micros = int(float(ch["daily_budget"]) * 1_000_000)
        client.copy_from(op.update_mask, _mask(client, ["amount_micros"]))
        svc.mutate_campaign_budgets(customer_id=cid, operations=[op])
    elif a == "add_negative":
        match = _match(client, ch.get("match", "BROAD"))
        if ch.get("campaign_id"):
            svc = client.get_service("CampaignCriterionService")
            op = client.get_type("CampaignCriterionOperation")
            crit = op.create
            crit.campaign = client.get_service("CampaignService").campaign_path(
                cid, ch["campaign_id"])
            crit.negative = True
            crit.keyword.text = ch["text"]
            crit.keyword.match_type = match
            svc.mutate_campaign_criteria(customer_id=cid, operations=[op])
        else:
            svc = client.get_service("AdGroupCriterionService")
            op = client.get_type("AdGroupCriterionOperation")
            crit = op.create
            crit.ad_group = client.get_service("AdGroupService").ad_group_path(
                cid, ch["ad_group_id"])
            crit.negative = True
            crit.keyword.text = ch["text"]
            crit.keyword.match_type = match
            svc.mutate_ad_group_criteria(customer_id=cid, operations=[op])


def _mask(client, fields):
    from google.protobuf import field_mask_pb2
    return field_mask_pb2.FieldMask(paths=fields)


def _match(client, val):
    return getattr(client.enums.KeywordMatchTypeEnum, val.upper())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customer", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--login-customer")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--config")
    args = ap.parse_args()

    with open(args.plan) as f:
        plan = json.load(f)

    errs = validate(plan)
    if errs:
        print("✗ Plan has errors:")
        for e in errs:
            print(f"  ✗ {e}")
        sys.exit(1)

    changes = plan.get("changes", [])
    print(f"\n{'='*60}\n  CHANGE PLAN ({len(changes)} actions)\n{'='*60}")
    for i, ch in enumerate(changes):
        print(f"  {i+1:>2}. {describe(ch)}")

    if not args.execute:
        print("\nDRY RUN — nothing changed. Re-run with --execute after the owner "
              "approves these specific changes.")
        return

    client = gads.get_client(args.config)
    if args.login_customer:
        client.login_customer_id = args.login_customer.replace("-", "")
    cid = args.customer.replace("-", "")
    print(f"\nApplying to {cid} ...")
    ok, fail = 0, 0
    for i, ch in enumerate(changes):
        try:
            apply_one(client, cid, ch)
            print(f"  ✓ {i+1}. {describe(ch)}")
            ok += 1
        except Exception as e:  # noqa
            print(f"  ✗ {i+1}. FAILED: {e}")
            fail += 1
    print(f"\nDone. {ok} applied, {fail} failed.")


if __name__ == "__main__":
    main()
