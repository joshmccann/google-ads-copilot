#!/usr/bin/env python3
"""
generate_refresh_token.py — one-time helper to mint a Google Ads OAuth2
refresh token for your desktop-app client credentials.

It opens a browser, you approve access to your own Google Ads account, and it
prints the refresh_token to paste into google-ads.yaml.

Usage:
    python3 scripts/generate_refresh_token.py \
        --client-id XXXX.apps.googleusercontent.com \
        --client-secret YYYY

Requires:  pip3 install google-auth-oauthlib
Scope:     https://www.googleapis.com/auth/adwords
"""
import argparse
import sys

SCOPE = ["https://www.googleapis.com/auth/adwords"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--client-id", required=True)
    ap.add_argument("--client-secret", required=True)
    ap.add_argument("--no-browser", action="store_true",
                    help="use console flow (paste the code) instead of a browser")
    args = ap.parse_args()

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Install the helper first:  pip3 install google-auth-oauthlib",
              file=sys.stderr)
        sys.exit(1)

    client_config = {
        "installed": {
            "client_id": args.client_id,
            "client_secret": args.client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, scopes=SCOPE)

    if args.no_browser:
        flow.run_console()  # older lib versions
    else:
        creds = flow.run_local_server(port=0, prompt="consent")
        print("\n" + "=" * 60)
        print("SUCCESS. Paste this into google-ads.yaml as refresh_token:\n")
        print(f"refresh_token: {creds.refresh_token}")
        print("=" * 60)


if __name__ == "__main__":
    main()
