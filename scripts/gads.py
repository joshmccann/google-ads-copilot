#!/usr/bin/env python3
"""
gads.py — thin, shared Google Ads API client for the whole skill.

Every other script imports `get_client()` and `run_gaql()` from here so auth and
error handling live in one place.

Standalone uses:
    python3 scripts/gads.py --check
        Verify the connection and list the accounts your credentials can reach.
    python3 scripts/gads.py --customer 1234567890 --query "SELECT campaign.name FROM campaign LIMIT 5"
        Run any GAQL query and print the rows as JSON (great for debugging).

Config resolution order for google-ads.yaml:
    1. --config <path>
    2. GOOGLE_ADS_CONFIGURATION_FILE_PATH env var
    3. ./google-ads.yaml  (next to the skill)
    4. ~/google-ads.yaml
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)


def _fail(msg, hint=None):
    print(f"ERROR: {msg}", file=sys.stderr)
    if hint:
        print(f"\n  -> {hint}", file=sys.stderr)
    sys.exit(1)


def _import_lib():
    try:
        from google.ads.googleads.client import GoogleAdsClient  # noqa
        return GoogleAdsClient
    except ImportError:
        _fail(
            "The google-ads Python library isn't installed.",
            "Run:  pip3 install google-ads>=25.0.0\n"
            "     (see references/setup.md for the full one-time setup)",
        )


def find_config(explicit=None):
    candidates = [
        explicit,
        os.environ.get("GOOGLE_ADS_CONFIGURATION_FILE_PATH"),
        os.path.join(SKILL_ROOT, "google-ads.yaml"),
        os.path.expanduser("~/google-ads.yaml"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    _fail(
        "No google-ads.yaml found — the account isn't connected yet.",
        "Copy google-ads.yaml.example to google-ads.yaml and fill it in.\n"
        "     Full walkthrough: references/setup.md",
    )


def get_client(config_path=None):
    """Return an authenticated GoogleAdsClient."""
    GoogleAdsClient = _import_lib()
    path = find_config(config_path)
    try:
        return GoogleAdsClient.load_from_storage(path)
    except Exception as e:  # noqa
        _fail(f"Failed to load credentials from {path}: {e}",
              "Check the values in google-ads.yaml against references/setup.md")


def _clean_cid(cid):
    return (cid or "").replace("-", "").replace(" ", "").strip()


def run_gaql(client, customer_id, query):
    """Run a GAQL query, return a list of protobuf row objects.

    Uses search_stream so large accounts don't paginate by hand.
    Google Ads API errors are unwrapped into a clean, readable message.
    """
    from google.ads.googleads.errors import GoogleAdsException
    ga_service = client.get_service("GoogleAdsService")
    customer_id = _clean_cid(customer_id)
    rows = []
    try:
        stream = ga_service.search_stream(customer_id=customer_id, query=query)
        for batch in stream:
            rows.extend(batch.results)
    except GoogleAdsException as ex:
        errs = "; ".join(
            f"{e.error_code}: {e.message}" for e in ex.failure.errors
        )
        _fail(f"Google Ads API rejected the query.\n  Query: {query}\n  {errs}")
    return rows


def row_to_dict(client, row):
    """Serialize a protobuf row to a plain dict (for JSON snapshots)."""
    from google.protobuf.json_format import MessageToDict
    return MessageToDict(row._pb, preserving_proto_field_name=True)


def micros(v):
    """Google Ads reports money in micros. 1_000_000 micros = 1 unit of currency."""
    try:
        return round(int(v) / 1_000_000, 2)
    except (TypeError, ValueError):
        return 0.0


def list_accessible_accounts(client):
    svc = client.get_service("CustomerService")
    res = svc.list_accessible_customers()
    return [r.split("/")[-1] for r in res.resource_names]


def check(config_path=None):
    client = get_client(config_path)
    print("Credentials loaded OK.")
    try:
        ids = list_accessible_accounts(client)
    except Exception as e:  # noqa
        _fail(f"Auth worked but listing accounts failed: {e}")
    print(f"\nAccessible customer IDs ({len(ids)}):")
    for cid in ids:
        pretty = f"{cid[:3]}-{cid[3:6]}-{cid[6:]}" if len(cid) == 10 else cid
        print(f"  - {pretty}")
    print("\nConnection is healthy. Use one of these IDs with --customer "
          "(dashes optional).")


def main():
    ap = argparse.ArgumentParser(description="Google Ads API client / debugger")
    ap.add_argument("--config", help="path to google-ads.yaml")
    ap.add_argument("--check", action="store_true",
                    help="verify auth and list accessible accounts")
    ap.add_argument("--customer", help="customer ID (dashes optional)")
    ap.add_argument("--query", help="a raw GAQL query to run")
    args = ap.parse_args()

    if args.check:
        check(args.config)
        return
    if args.query:
        if not args.customer:
            _fail("--query needs --customer <id>")
        client = get_client(args.config)
        rows = run_gaql(client, args.customer, args.query)
        out = [row_to_dict(client, r) for r in rows]
        print(json.dumps(out, indent=2))
        print(f"\n{len(out)} rows", file=sys.stderr)
        return
    ap.print_help()


if __name__ == "__main__":
    main()
