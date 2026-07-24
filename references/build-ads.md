# Building campaigns & ads — the write path

This covers Lane D: drafting a spec and creating a real campaign. **Money moves
here.** Nothing executes without the owner's explicit go, and everything dry-runs
first.

## The flow

1. Draft a spec from `templates/campaign_spec.example.json`, filled with real
   intel: keywords from Lane C, angles from Lane B, structure from the audit.
2. Dry run — validates + prints the plan and projected monthly spend:
   ```
   python3 scripts/build_campaign.py --customer 1234567890 --spec my_spec.json
   ```
3. Show the owner the full plan + the monthly number. Get an explicit "yes".
4. Execute (creates it **PAUSED** by default):
   ```
   python3 scripts/build_campaign.py --customer 1234567890 --spec my_spec.json --execute
   ```
5. Tell them to review in the UI and flip it on when happy.

## Structure it well (this is where most accounts fail)

- **Tight ad groups (SKAG-ish / theme-based).** One clear intent per ad group so the
  keyword → ad copy → landing page all match. Tight themes = high Quality Score =
  cheaper clicks. Don't dump 50 unrelated keywords in one group.
- **Match types.** Start with **phrase** and **exact** for control; add broad only
  with Smart Bidding and a solid negative list. Every campaign gets negatives from
  day one (job seekers, "free", "cheap" if you're premium, competitor-repair terms, etc).
- **Budget.** State it daily *and* monthly (daily × 30.4). Don't propose a budget the
  owner hasn't agreed to. For a new campaign, start where it can gather ~15–30
  conversions/month so Smart Bidding can learn; too small and it never optimises.
- **Bidding.** New account/campaign with no conversion history → start Manual CPC or
  Maximize Conversions *without* a target, let it gather data, then switch to
  target CPA/ROAS once there's a baseline (~15+ conversions).

## Responsive search ads — write them properly

Each RSA needs **12–15 headlines** and **4 descriptions** for a "Good/Excellent" Ad
Strength. Hard limits the builder enforces: headline ≤ 30 chars, description ≤ 90,
min 3 headlines / 2 descriptions.

Make the headlines *varied* (Google mixes them, so don't write 15 near-duplicates):
- 3–4 with the **core keyword/service** ("Emergency Plumber London")
- 2–3 **benefit** ("Fixed Today or It's Free", "No Call-Out Fee")
- 2–3 **proof/trust** ("Rated 4.9 ★ by 800+", "Gas Safe Registered")
- 2–3 **offer/CTA** ("£50 Off First Job", "Get a Free Quote")
- 1–2 **urgency/differentiator** ("24/7, We Answer Fast")

Descriptions: expand the promise, add proof, end with a CTA. Write in the **owner's
voice** — pull their real differentiators, not generic filler. Use `path1`/`path2`
(the display URL bits, ≤15 chars) to reinforce relevance.

Pin sparingly — over-pinning kills Ad Strength. Only pin a headline if it must always
show (brand/legal). Otherwise let Google test combinations.

## After launch

- Give it a **2-week learning window** before judging; Smart Bidding is volatile early.
- Then run an audit against it like any other campaign.
- Scale winners with `apply_changes.py set_budget` (+15–25% steps), never a 2× jump.

## Editing existing stuff

Use `apply_changes.py` (see the audit playbook + `templates/changes.example.json`)
for pausing losers, adding negatives, adjusting budgets/bids. It pauses (never
deletes) so every move is reversible, and dry-runs by default.
