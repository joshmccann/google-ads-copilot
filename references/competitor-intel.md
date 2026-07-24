# Competitor intelligence — the honest sources

Be straight with the owner about what's knowable. There are exactly two real
sources of competitor data for Google Ads. "Auction Insights" (the report in the
Google Ads UI) is **not** available through the API, so anyone claiming to pull
competitor spend/ROAS via API is guessing. Here's what's actually true.

## Source 1 — In-account auction pressure (from your snapshot)

You can't see *who* is bidding, but you can see *how hard* you're being pushed and
*where*. `audit.py` surfaces this in `impression_share_flags`. Interpret it:

- **`search_rank_lost_impression_share` high (>30%)** — competitors are beating you
  on Ad Rank (bid × quality). You're losing auctions you enter. Levers: raise bids,
  raise Ad Strength, improve Quality Score / landing page.
- **`search_budget_lost_impression_share` high (>10%)** — you're leaving auctions on
  the table because the budget runs out, not because of competitors. If it's
  profitable, this is a *scale* signal, not a competitor problem.
- **`search_impression_share` low + `search_absolute_top_impression_share` low** —
  competitors own the top of the page for your terms. Decide: fight for the top
  (cost) or win on offer/landing page instead.
- Compare across campaigns: where rank-lost IS is worst is where a competitor is
  most aggressive. That's where creative/offer differentiation matters most.

## Source 2 — Competitor creatives (Google Ads Transparency Center)

Since 2023 Google publishes **every advertiser's currently-running ads** at
https://adstransparency.google.com — free, public, no login. This is the real
goldmine for *what* competitors say, not just how hard they bid.

### Automated pull
```
python3 scripts/competitors.py --advertiser "Competitor Brand" --region GB
```
Region is an ISO country code. It resolves the advertiser and lists their live
creatives: text, landing pages, and (where present) format.

The Transparency Center is an **undocumented internal endpoint** Google changes
periodically. If the script can't parse it, it prints the browser fallback — that's
expected, not a bug in your setup.

### Browser method (always works — the reliable path)
1. Open https://adstransparency.google.com/
2. Set the region (top right) to the market you care about.
3. Search the competitor's brand/domain. Click their advertiser.
4. Filter by format (Search / Display / Video) and read the live ads.
5. Note the **"first shown"** date on each ad.

If you have a browser tool in this session, drive that page directly and read the
ads off it — that's usually faster and more complete than the RPC.

### What to actually extract (this is the analysis, not the scrape)
For each competitor, answer:
- **Offer** — price, discount, guarantee, free trial, financing? What's their hook?
- **Angle / positioning** — speed, price, quality, trust, local, premium?
- **Format mix** — mostly search text? Heavy on video/PMax? Tells you where they invest.
- **Longevity** — ads running for **months are proven winners**. Study those hardest;
  they've survived the competitor's own optimisation. New ads = experiments.
- **Landing pages** — where do they send traffic? Dedicated pages or homepage?
- **Volume** — 3 ads vs 200 ads signals how mature/serious the account is.

### Turn it into moves
- **Copy what works, don't clone.** Take proven *angles* and make them yours.
- **Find the gap.** If all three competitors scream "cheapest", win on "done-for-you"
  or "fastest". If they all look corporate, be the human one.
- **Match table stakes.** If everyone offers a free quote/guarantee and you don't,
  you're starting behind — add it.
- Feed the strongest angles into the RSA headlines in your campaign spec (Lane D).

Deliver a short competitor teardown: per rival — their offer, their best (longest-
running) ad, and the one thing to steal or the one gap to attack.
