# GAQL cookbook — ready-to-run queries

GAQL = Google Ads Query Language. Run any of these ad hoc with:

```
python3 scripts/gads.py --customer 1234567890 --query "SELECT ... FROM ..."
```

`pull_account.py` already runs the core set into a snapshot; reach for these when
you need something the snapshot doesn't cover, or to spot-check a number.

Notes: money fields end in `_micros` (÷1,000,000). Impression-share fields are
0–1 ratios (×100 for %). Date filters: `segments.date DURING LAST_30_DAYS` or
`BETWEEN '2026-01-01' AND '2026-01-31'`.

### Campaign performance
```
SELECT campaign.name, campaign.status, metrics.cost_micros, metrics.conversions,
       metrics.conversions_value, metrics.search_impression_share,
       metrics.search_budget_lost_impression_share,
       metrics.search_rank_lost_impression_share
FROM campaign WHERE segments.date DURING LAST_30_DAYS
ORDER BY metrics.cost_micros DESC
```

### Wasted spend — search terms, no conversions
```
SELECT search_term_view.search_term, metrics.cost_micros, metrics.clicks,
       metrics.conversions
FROM search_term_view
WHERE segments.date DURING LAST_30_DAYS AND metrics.conversions = 0
ORDER BY metrics.cost_micros DESC
```

### Keyword quality score audit
```
SELECT ad_group_criterion.keyword.text,
       ad_group_criterion.quality_info.quality_score,
       ad_group_criterion.quality_info.creative_quality_score,
       ad_group_criterion.quality_info.post_click_quality_score,
       ad_group_criterion.quality_info.search_predicted_ctr,
       metrics.cost_micros
FROM keyword_view
WHERE segments.date DURING LAST_30_DAYS
      AND ad_group_criterion.quality_info.quality_score <= 4
ORDER BY metrics.cost_micros DESC
```

### RSA ad strength + asset performance
```
SELECT ad_group.name, ad_group_ad.ad.id, ad_group_ad.ad_strength,
       ad_group_ad.ad.responsive_search_ad.headlines,
       metrics.conversions, metrics.cost_micros
FROM ad_group_ad
WHERE segments.date DURING LAST_30_DAYS
      AND ad_group_ad.ad.type = 'RESPONSIVE_SEARCH_AD'
ORDER BY metrics.cost_micros DESC
```

### Device split
```
SELECT campaign.name, segments.device, metrics.cost_micros,
       metrics.conversions, metrics.cost_per_conversion
FROM campaign WHERE segments.date DURING LAST_30_DAYS
```

### Hour-of-day / day-of-week (dayparting)
```
SELECT segments.day_of_week, segments.hour, metrics.cost_micros,
       metrics.conversions
FROM campaign WHERE segments.date DURING LAST_30_DAYS
```

### Geographic performance
```
SELECT campaign.name, geographic_view.country_criterion_id,
       segments.geo_target_region, metrics.cost_micros, metrics.conversions
FROM geographic_view WHERE segments.date DURING LAST_30_DAYS
```

### Conversion actions (what's being counted)
```
SELECT conversion_action.name, conversion_action.category,
       conversion_action.status, conversion_action.counting_type,
       conversion_action.include_in_conversions_metric
FROM conversion_action
```

### Change history (who changed what — great for "why did performance drop")
```
SELECT change_event.change_date_time, change_event.user_email,
       change_event.change_resource_type, change_event.client_type
FROM change_event
WHERE change_event.change_date_time DURING LAST_14_DAYS
ORDER BY change_event.change_date_time DESC LIMIT 200
```

### Auction/impression-share trend over time
```
SELECT campaign.name, segments.date, metrics.search_impression_share,
       metrics.search_absolute_top_impression_share
FROM campaign WHERE segments.date DURING LAST_30_DAYS
ORDER BY segments.date
```

### Budgets (find shared vs dedicated, and utilisation)
```
SELECT campaign_budget.name, campaign_budget.amount_micros,
       campaign_budget.explicitly_shared,
       campaign_budget.recommended_budget_amount_micros
FROM campaign_budget
```

> `campaign_budget.recommended_budget_amount_micros` is Google's own suggested
> budget — useful as a sanity check when proposing a scale, not gospel.

Full field reference: https://developers.google.com/google-ads/api/fields/v18/overview
