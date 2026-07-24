#!/usr/bin/env python3
"""
competitors.py — pull a competitor's live ads from the Google Ads Transparency
Center (adstransparency.google.com), which is public and free.

Google does NOT expose competitor creatives through the Ads API, so this is the
honest source for "what are my competitors actually running". The Transparency
Center is an internal RPC, undocumented and periodically changed by Google, so
this script is best-effort: it tries the endpoint, and if the shape has moved,
it prints the exact browser fallback instead of guessing.

Usage:
    python3 scripts/competitors.py --advertiser "Nike" --region GB
    python3 scripts/competitors.py --advertiser-id AR1234567890 --region US --limit 40

Regions are ISO country codes (GB, US, AU, ...). Long-running ads are the signal:
an ad that's been live for months is a proven winner worth studying.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request

BASE = "https://adstransparency.google.com/anji/_/rpc/SearchService"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def _post(endpoint, f_req):
    data = urllib.parse.urlencode({"f.req": json.dumps(f_req)}).encode()
    req = urllib.request.Request(
        f"{BASE}/{endpoint}", data=data,
        headers={"User-Agent": UA,
                 "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
                 "X-Same-Domain": "1"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read().decode("utf-8", "replace")
    # Responses sometimes prefix with )]}'
    raw = raw.lstrip(")]}'\n ")
    return json.loads(raw)


def _walk_strings(obj, out):
    """Collect human-readable strings and URLs from the nested RPC blob."""
    if isinstance(obj, str):
        s = obj.strip()
        if len(s) >= 3 and not re.fullmatch(r"[A-Z0-9_]{6,}", s):
            out.append(s)
    elif isinstance(obj, list):
        for x in obj:
            _walk_strings(x, out)
    elif isinstance(obj, dict):
        for x in obj.values():
            _walk_strings(x, out)


def resolve_advertiser(name, region):
    """Name -> advertiser id via the autocomplete/search RPC (best effort)."""
    f_req = [None, None, None, {"1": name, "2": region}, None, None, 10]
    try:
        res = _post("SearchAdvertisers", f_req)
    except Exception:
        return None
    ids = []
    def hunt(o):
        if isinstance(o, str) and re.fullmatch(r"AR\d{5,}", o):
            ids.append(o)
        elif isinstance(o, list):
            for x in o:
                hunt(x)
        elif isinstance(o, dict):
            for x in o.values():
                hunt(x)
    hunt(res)
    return ids[0] if ids else None


def fetch_creatives(advertiser_id, region, limit):
    f_req = {"2": limit, "3": {"8": region, "12": {"1": advertiser_id, "2": True}}}
    res = _post("SearchCreatives", f_req)
    creatives = []
    # The payload nests one entry per creative; walk each and pull text + urls.
    def find_creative_nodes(o, acc):
        if isinstance(o, list):
            # Heuristic: creative nodes contain an id like "CR\d+".
            joined = json.dumps(o)
            if re.search(r'"CR\d{6,}"', joined) and len(joined) < 20000:
                acc.append(o)
            else:
                for x in o:
                    find_creative_nodes(x, acc)
    nodes = []
    find_creative_nodes(res, nodes)
    seen = set()
    for node in nodes:
        strings = []
        _walk_strings(node, strings)
        urls = [s for s in strings if s.startswith("http")]
        text = [s for s in strings if not s.startswith("http")
                and " " in s][:8]
        cid = next((s for s in json.dumps(node).split('"')
                    if re.fullmatch(r"CR\d{6,}", s)), None)
        key = cid or json.dumps(text)
        if key in seen:
            continue
        seen.add(key)
        creatives.append({"creative_id": cid, "text_lines": text,
                          "landing_urls": list(dict.fromkeys(urls))[:3]})
    return creatives


def browser_fallback(advertiser, region):
    print("\n" + "=" * 62)
    print("  Transparency Center endpoint didn't return usable data.")
    print("  (Google changes this internal API often — not your setup.)")
    print("  Use the reliable BROWSER method instead:\n")
    print(f"   1. Open: https://adstransparency.google.com/")
    print(f"   2. Set region to: {region or 'your country'}")
    print(f"   3. Search advertiser: {advertiser or '<competitor name>'}")
    print("   4. Read their live ads: text, format (search/display/video),")
    print("      landing pages, and 'first shown' dates.")
    print("   5. Report back: their angles, offers, hooks, format mix, and")
    print("      which ads have run longest (= proven winners).")
    print("\n  If you have a browser tool available, drive that page directly.")
    print("=" * 62)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--advertiser", help="competitor name to search")
    ap.add_argument("--advertiser-id", help="known AR... id (skips name lookup)")
    ap.add_argument("--region", default="US", help="ISO country code, e.g. GB")
    ap.add_argument("--limit", type=int, default=30)
    args = ap.parse_args()

    if not args.advertiser and not args.advertiser_id:
        print("ERROR: pass --advertiser <name> or --advertiser-id AR...",
              file=sys.stderr)
        sys.exit(1)

    adv_id = args.advertiser_id
    if not adv_id:
        print(f"Resolving advertiser '{args.advertiser}' in {args.region} ...")
        adv_id = resolve_advertiser(args.advertiser, args.region)
        if not adv_id:
            browser_fallback(args.advertiser, args.region)
            return
        print(f"  -> {adv_id}")

    try:
        creatives = fetch_creatives(adv_id, args.region, args.limit)
    except Exception as e:  # noqa
        print(f"  fetch failed: {e}")
        browser_fallback(args.advertiser, args.region)
        return

    if not creatives:
        browser_fallback(args.advertiser, args.region)
        return

    print(f"\nFound {len(creatives)} creatives for {adv_id} ({args.region}):\n")
    for i, c in enumerate(creatives, 1):
        print(f"[{i}] {c['creative_id'] or ''}")
        for line in c["text_lines"]:
            print(f"     {line}")
        for u in c["landing_urls"]:
            print(f"     -> {u}")
        print()
    print("Now analyze: their angles, offers, hooks, format mix. Tell the owner "
          "what to copy and what gap to attack. See references/competitor-intel.md")


if __name__ == "__main__":
    main()
