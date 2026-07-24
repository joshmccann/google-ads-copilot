# Google Ads Copilot 🎯

**A full Google Ads strategist as a Claude skill.** Point it at any Google Ads
account and it audits everything, tells you exactly what to kill and what to
scale (with the money attached to every call), spies on your competitors' live
ads, mines rising keyword trends, and builds brand-new campaigns for you — with a
hard safety gate so nothing spends or changes without your explicit go.

It does the job an agency charges $2–5k/month for. You run it in Claude Code (or
any Claude that supports skills) for the cost of the API calls.

> Built by [**By Noon**](https://bynoon.ai) / monopolymccann. Free to use and share.

---

## What it does

| | |
|---|---|
| 🔍 **Deep audit** | Pulls campaigns, ad groups, ads, keywords, search terms, budgets, Quality Score, impression share, device/day splits — then computes ROAS, true CPA, profit and wasted spend. |
| ⚰️ **Kill list** | Flags unprofitable and underperforming keywords/ads/terms, ranked by money wasted — with statistical-significance guards so nothing dies on thin data. |
| 📈 **Scale list** | Finds profitable, budget-constrained winners and tells you exactly how much room they have to grow. |
| 🕵️ **Competitor spy** | Reads competitors' currently-running ads from the Google Ads Transparency Center + your in-account auction pressure. Tells you what to copy and what gap to attack. |
| 📊 **Trends & keywords** | Keyword Planner data with 12-month trend arrows — surfaces rising terms and cheap high-intent wins. |
| 🛠️ **Auto-build** | Drafts and creates whole campaigns (budget, ad groups, keywords, negatives, responsive search ads) from a spec. Dry-runs first; launches **paused**. |

## The safety model (important)

- **Reads run freely. Writes never do.** Anything that spends money or changes the
  account is proposed first, shown with projected spend, and only executed after
  you say "go" — for that specific change, in that conversation.
- **Dry run is the default** on every write script. `--execute` is opt-in.
- **New campaigns launch PAUSED.** Changes **pause**, never delete — all reversible.
- It never touches conversion tracking, account settings, or billing.

## Setup (one-time, ~15 min)

```bash
pip3 install -r requirements.txt
cp google-ads.yaml.example google-ads.yaml   # then fill it in
python3 scripts/gads.py --check              # verify
```

You'll need a Google Ads **developer token**, **OAuth credentials**, and a
**refresh token**. Full step-by-step: **[references/setup.md](references/setup.md)**.
There's a helper that mints the refresh token for you
(`scripts/generate_refresh_token.py`).

## Use it

In Claude, with this skill installed, just say:

- *"Audit my Google Ads account, customer 123-456-7890"*
- *"What should I kill and what should I scale?"*
- *"Spy on what {competitor} is running"*
- *"Find me rising keywords for {service} in the UK"*
- *"Build me a search campaign for {thing} on a £40/day budget"*

Claude drives the scripts, applies the judgement in the playbooks, and hands you a
money-ranked report + an approve-or-edit action plan.

Or run the scripts directly:

```bash
python3 scripts/pull_account.py   --customer 1234567890 --days 30
python3 scripts/audit.py          --customer 1234567890 --target-roas 3 --value-per-conv 120
python3 scripts/competitors.py    --advertiser "Competitor Brand" --region GB
python3 scripts/keyword_ideas.py  --customer 1234567890 --seed "your service" --region 2826
python3 scripts/build_campaign.py --customer 1234567890 --spec my_spec.json          # dry run
python3 scripts/build_campaign.py --customer 1234567890 --spec my_spec.json --execute # after approval
python3 scripts/apply_changes.py  --customer 1234567890 --plan changes.json           # dry run
```

## How it's built

```
SKILL.md                 The orchestration brain — how Claude runs each workflow.
scripts/
  gads.py                API client + auth + raw GAQL runner (--check, --query).
  generate_refresh_token.py  One-time OAuth helper.
  pull_account.py        Full account snapshot -> data/.
  audit.py               Derived metrics + KILL/SCALE/FIX/WATCH flagging.
  competitors.py         Transparency Center competitor ads (+ browser fallback).
  keyword_ideas.py       Keyword Planner trends & expansion.
  build_campaign.py      Create campaign/ad groups/keywords/RSAs (dry-run default).
  apply_changes.py       Pause/adjust existing entities (dry-run default).
references/              Setup, GAQL cookbook, audit playbook, competitor intel,
                         build guide, metrics glossary — the judgement lives here.
templates/               Report, campaign spec, change plan.
```

## What's honest about this

Google's API does **not** expose competitor spend or "Auction Insights" — so this
tool doesn't pretend to. Competitor intel comes from the public Transparency Center
(their real ads) plus your own impression-share pressure. Every number in a report
comes from the API or a script. Nothing is invented.

## Requirements

- Python 3.9+
- A Google Ads **manager account** with an API developer token (free; see setup).
- The `google-ads` Python library (`pip3 install -r requirements.txt`).

## License

MIT. Use it, fork it, share it with your community.

---

*Not affiliated with Google. "Google Ads" is a trademark of Google LLC.*
