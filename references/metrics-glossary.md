# Metrics & constants glossary

Quick reference so numbers and IDs are never a mystery.

## Money & core metrics

| Metric | Means | Watch for |
|---|---|---|
| `cost_micros` | Spend in micros. ÷1,000,000 for currency. | — |
| `conversions` | Counted conversions (can be fractional). | Make sure the right actions are counted — see conversion_action query. |
| `conversions_value` | Revenue attributed. 0 if no value tracking. | If 0, feed `--value-per-conv` to the audit. |
| **ROAS** | `conversions_value / cost`. 3.0 = £3 back per £1. | Compare to break-even = `1 / margin`. |
| **CPA** | `cost / conversions`. Cost per acquisition. | Compare to `--target-cpa`. |
| CTR | clicks ÷ impressions. Relevance signal. | Low CTR on search = weak copy/targeting. |
| `average_cpc` | Avg cost per click. | Rising CPC + flat conv = margin squeeze. |

## Impression share (all 0–1 ratios, ×100 = %)

| Field | Means |
|---|---|
| `search_impression_share` | % of available impressions you got. Low = room to grow. |
| `search_absolute_top_impression_share` | % of times you were the very first ad. |
| `search_top_impression_share` | % of times you were above the organic results. |
| `search_budget_lost_impression_share` | Impressions missed because **budget** ran out → scale signal. |
| `search_rank_lost_impression_share` | Impressions missed because **Ad Rank** was too low → competitors/quality. |

Sanity check: `impression_share + budget_lost + rank_lost ≈ 100%`.

## Quality Score (1–10, per keyword)

`ad_group_criterion.quality_info.quality_score`, built from three sub-scores:
- `creative_quality_score` — expected CTR of your ad
- `post_click_quality_score` — landing page experience
- `search_predicted_ctr` — predicted CTR vs competitors

QS ≤ 4 = you overpay per click. Fix by tightening ad-group theme + landing page match.

## Ad Strength (RSAs)

`ad_group_ad.ad_strength`: POOR → AVERAGE → GOOD → EXCELLENT. Driven mostly by
number + diversity of headlines/descriptions and low pinning. Higher = better rank
at the same bid. Aim GOOD or EXCELLENT.

## Common geo target constants (`--region` in keyword_ideas.py)

| Constant | Country |
|---|---|
| 2840 | United States |
| 2826 | United Kingdom |
| 2036 | Australia |
| 2124 | Canada |
| 2372 | Ireland |
| 2554 | New Zealand |
| 2276 | Germany |
| 2250 | France |

Full list: https://developers.google.com/google-ads/api/data/geotargets
(sub-national targeting — cities/regions — uses different constants; look them up there.)

## Language constants (`--language`)

1000 = English, 1003 = German, 1002 = French, 1005 = Spanish, 1010 = Italian.

## Date presets (`--days`)

7 → LAST_7_DAYS, 14 → LAST_14_DAYS, 30 → LAST_30_DAYS, 90 → LAST_90_DAYS.
Custom: `--since 2026-01-01 --until 2026-01-31`.

## Bidding strategies (in campaign spec `"bidding"`)

| Value | Use when |
|---|---|
| `MAXIMIZE_CONVERSIONS` | You want more conversions; add `target_cpa` once you have history. |
| `MAXIMIZE_CONVERSION_VALUE` | E-commerce/value tracking; add `target_roas`. |
| `MANUAL_CPC` | Brand new, no conversion history — gather data first. |
