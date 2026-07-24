# Setup — connect a Google Ads account (one-time, ~15 min)

You need four things: the Python library, a **developer token**, **OAuth credentials**, and a **refresh token**. Do it once, and the whole skill works forever.

## 0. Install the library

```
pip3 install -r requirements.txt
```

## 1. Developer token (from a Google Ads Manager account)

The API is gated behind a *manager* (MCC) account, even if you only run one account.

1. If you don't have one, create a free manager account at https://ads.google.com/home/tools/manager-accounts/ and link your ad account to it.
2. In the manager account: **Tools & Settings → Setup → API Center**.
3. Copy the **Developer token**.
   - New tokens start at **Test** access — they only work against *test* accounts. Click **Apply for Basic Access**, fill the short form (describe this as an internal reporting/management tool). Approval is usually same-day. Basic Access = up to 15,000 operations/day, plenty here.

## 2. OAuth2 client (from Google Cloud Console)

1. Go to https://console.cloud.google.com/ and create (or pick) a project.
2. **APIs & Services → Library →** search "Google Ads API" → **Enable**.
3. **APIs & Services → OAuth consent screen** → External → fill the basics → add your own Google account as a **Test user** (so you can authorize without app verification).
4. **APIs & Services → Credentials → Create Credentials → OAuth client ID → Application type: Desktop app**. Create.
5. Copy the **Client ID** and **Client secret**.

## 3. Refresh token

```
python3 scripts/generate_refresh_token.py \
    --client-id  YOUR_ID.apps.googleusercontent.com \
    --client-secret  YOUR_SECRET
```

A browser opens → sign in with the Google account that has access to the ad account → approve. The script prints your `refresh_token`. (If the browser flow won't open, add `--no-browser`.)

## 4. Fill in google-ads.yaml

```
cp google-ads.yaml.example google-ads.yaml
```

Paste in: `developer_token`, `client_id`, `client_secret`, `refresh_token`, and `login_customer_id` (your manager account's 10-digit ID with no dashes — delete the line if you're not going through a manager account).

## 5. Verify

```
python3 scripts/gads.py --check
```

You should see "Connection is healthy" and a list of accessible customer IDs. Use one of those with `--customer`. **You're done.**

---

### Common errors

| Message | Fix |
|---|---|
| `DEVELOPER_TOKEN_NOT_APPROVED` / `...PROHIBITED` | Your token is still Test-only. Apply for Basic Access (step 1). |
| `USER_PERMISSION_DENIED` | The authorizing Google account can't see that customer ID, or you need `login_customer_id` set to the manager account. |
| `CUSTOMER_NOT_ENABLED` | Account is cancelled/suspended, or it's a manager ID being used as `--customer` (use a child account ID there). |
| `invalid_grant` on refresh | Refresh token expired/revoked — re-run step 3. |
| `authentication error` | Client id/secret mismatch, or the OAuth client isn't a **Desktop app** type. |

### Security
`google-ads.yaml` is gitignored. It grants full control of the ad account — treat it like a password. Never commit it, never paste it into chat.
