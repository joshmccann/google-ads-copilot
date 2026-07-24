# Audit playbook — how to judge, kill, and scale

`audit.py` flags *candidates*. This file is how **you** turn candidates into
defensible recommendations. Read it every audit. The whole value of this skill is
good judgement here, not just pulling numbers.

## The one rule that prevents disasters: significance first

Never kill or scale on thin data. A keyword with 4 clicks and 0 conversions is
**not** a loser — it's *unknown*. Defaults in `audit.py`: a verdict needs
**≥30 clicks OR ≥ (kill-spend) in cost**. Adjust with `--min-clicks` / `--min-cost`
to match the account's conversion rate and price point:

- **High price / low volume** (e.g. £5k service, 2% CVR): you need more spend per
  verdict. A keyword must spend ~1–2× your target CPA with no conversion before
  it's a kill. Raise `--kill-spend` and `--min-cost`.
- **Low price / high volume** (e.g. £20 product): 30 clicks is plenty; defaults are fine.

Rule of thumb: to trust "this converts at X%", you want to have seen roughly
`1 / expected_CVR` clicks. 2% expected CVR → ~50 clicks minimum before "0 conv" means anything.

## Feed it the economics

The audit is far sharper when it knows the money. Pass whatever the owner can give:

- `--value-per-conv` — if the account counts conversions but not revenue (leads),
  give the average value of a conversion (lead value, or AOV × close rate).
- `--margin` — gross margin (0.6 = 60%), so the tool weighs **profit**, not revenue.
- `--target-roas` — break-even is `1 / margin` (60% margin → 1.67x break-even). Target should sit above that.
- `--target-cpa` — max you'll pay for a conversion and still profit.

Without these it falls back to "0 conversions = waste" and raw ROAS, which is a
blunter but still useful cut.

## KILL — cut the losers (money-ranked)

Pause, don't delete. In priority order:

1. **Search terms with spend + 0 conversions** (`wasted_search_terms`). Fastest ROI
   fix in most accounts. Add them as **negative keywords**. Sum the wasted spend —
   that's your headline "money saved" number.
2. **Keywords** over kill-spend with 0 conv, or ROAS < 60% of target / CPA > 1.5× target.
3. **Ads** (RSAs) inside a good ad group that badly underperform siblings — pause
   the weak one so budget flows to the winner. Keep ≥2 ads per group.
4. **Ad groups / campaigns** losing money as a whole *after* you've cut the terms
   and keywords inside them (fix the parts before killing the whole).

For each kill, state: **entity, spend, what it returned, why it's a kill.**

## SCALE — grow the winners

A winner = significant volume, converting, ROAS ≥ 1.2× target (or CPA ≤ 0.8× target),
**and** constrained (so there's room to grow). Check the constraint before scaling:

- **`search_budget_lost_impression_share` > 10%** → it's budget-capped. Raising the
  budget captures more of the same profitable traffic. Best scale lever.
- **High impression share already (>80%)** → little room in this campaign; scale by
  *expanding* (new keywords from Lane C, new ad groups, new geos), not just budget.
- **`search_rank_lost_impression_share` high** → raise bids / improve Ad Strength to
  win more auctions.

Scale moves: raise budget 15–25% at a time (not 2×; Smart Bidding needs to relearn),
raise target ROAS/CPA gradually, add the winning search terms as exact-match keywords,
duplicate the winning ad group into new themes.

## FIX — structural problems (no kill/scale, but bleeding value)

- **Ad Strength "Poor"/"Average" RSAs** → add headlines to reach 12–15 and 4
  descriptions. Higher Ad Strength → better rank at the same bid.
- **Quality Score ≤ 4 keywords** → relevance problem. Tighten ad-group theme so the
  keyword, ad copy, and landing page match. Low QS = you pay more per click.
- **Budget lost impression share on a profitable campaign** → raise budget (also a scale).
- **Ad groups with 1 RSA** → add a second for testing.
- **No/weak negative keyword list** → the wasted search terms prove the leak.
- **Device/day skew** (from `device` / `day_hour`) → if mobile CPA is 3× desktop,
  recommend a device bid adjustment; if weekends waste money, a schedule.

## WATCH — not yet

Converting-but-marginal, or too little data. Say so plainly: "give it another
2 weeks / £X of spend before deciding." Don't pad the report with these.

## Writing the recommendation

Turn flags into an approved-or-not change plan (`templates/changes.example.json`)
so the owner can green-light it and you run `apply_changes.py`. Every line ties a
change to a number. Lead the report with the single biggest money lever.
