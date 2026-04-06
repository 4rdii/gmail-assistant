#!/usr/bin/env python3
"""
OAuth auth server — Desktop app flow with localhost redirect.

Works on any VPS without HTTPS or domain setup. Users sign in with Google,
get redirected to localhost (which won't load), then paste the URL back
into a form. The server extracts the code and saves the token.

Usage:
    python auth_server.py                # start on default port
    python auth_server.py --port 9000    # custom port
"""

import os
import json
import argparse
import logging
from pathlib import Path
from urllib.parse import urlencode, urlparse, parse_qs

os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

from flask import Flask, request, render_template_string
import requests as http_requests

from config import (
    ALL_SCOPES,
    AUTH_SERVER_PORT,
    AUTH_SERVER_HOST,
    TOKENS_DIR,
    REDIRECT_URI,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    get_token_path,
)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("auth_server")

# ─── HTML Templates ─────────────────────────────────────────────────

LANDING_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Gmail & Calendar Assistant — Connect</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, sans-serif;
               max-width: 600px; margin: 60px auto; padding: 20px;
               background: #f5f5f5; color: #333; }
        .card { background: white; border-radius: 12px; padding: 40px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1); text-align: center; }
        h1 { margin-top: 0; color: #1a73e8; }
        p { line-height: 1.6; color: #555; }
        .btn { display: inline-block; padding: 14px 32px; margin: 20px 0;
               background: #1a73e8; color: white; border-radius: 8px;
               text-decoration: none; font-size: 16px; font-weight: 500;
               cursor: pointer; border: none; }
        .btn:hover { background: #1557b0; }
        .scopes { text-align: left; background: #f8f9fa; padding: 16px;
                  border-radius: 8px; margin: 20px 0; font-size: 14px; }
        .scopes li { margin: 6px 0; }
        .step { background: #fff3cd; padding: 16px; border-radius: 8px;
                margin: 16px 0; text-align: left; font-size: 14px; }
        .step ol { margin: 8px 0; padding-left: 20px; }
        .step li { margin: 4px 0; }
        input[type="text"] { width: 100%; padding: 12px; margin: 12px 0;
               border: 2px solid #ddd; border-radius: 8px; font-size: 14px;
               box-sizing: border-box; }
        input[type="text"]:focus { border-color: #1a73e8; outline: none; }
        .hidden { display: none; }
        .error { color: #ea4335; margin: 8px 0; }
        .success { color: #34a853; }
    </style>
</head>
<body>
    <div class="card">
        <h1>Connect Gmail & Calendar</h1>
        <p>Link your Google account to give the assistant access to your
           Gmail and Calendar.</p>
        <div class="scopes">
            <ul>
                <li>Read, modify, and organize your email</li>
                <li>Manage your email labels</li>
                <li>View and manage your calendar events</li>
                <li>Read your email address (to identify your account)</li>
            </ul>
        </div>

        <!-- Step 1: Click to open Google auth -->
        <div id="step1">
            <a class="btn" href="{{ auth_url }}" target="_blank"
               onclick="document.getElementById('step1').classList.add('hidden');
                        document.getElementById('step2').classList.remove('hidden');">
                Connect with Google
            </a>
        </div>

        <!-- Step 2: Paste the redirect URL -->
        <div id="step2" class="hidden">
            <div class="step">
                <strong>Almost done!</strong>
                <ol>
                    <li>Sign in and authorize the app in the new tab</li>
                    <li>You'll be redirected to a page that won't load — that's normal</li>
                    <li>Copy the <strong>entire URL</strong> from your browser's address bar</li>
                    <li>Paste it below</li>
                </ol>
            </div>
            <form action="/exchange" method="POST">
                <input type="text" name="redirect_url"
                       placeholder="Paste the URL here (starts with http://localhost/?...)"
                       autocomplete="off" autofocus>
                <button type="submit" class="btn">Complete Setup</button>
            </form>
        </div>

        <p style="font-size: 13px; color: #999;">
            Your tokens are stored securely on the server.<br>
            This assistant can only create drafts — it will never send emails directly.
        </p>
    </div>
</body>
</html>
"""

SUCCESS_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Connected!</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, sans-serif;
               max-width: 600px; margin: 60px auto; padding: 20px;
               background: #f5f5f5; color: #333; }
        .card { background: white; border-radius: 12px; padding: 40px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1); text-align: center; }
        h1 { color: #34a853; margin-top: 0; }
        .email { background: #f0f7ff; padding: 12px 20px; border-radius: 8px;
                 font-size: 18px; margin: 16px 0; }
    </style>
</head>
<body>
    <div class="card">
        <h1>Successfully Connected!</h1>
        <p>Your Google account has been linked:</p>
        <div class="email">{{ email }}</div>
        <p>You can now close this window. The assistant has access to your
           Gmail and Calendar.</p>
    </div>
</body>
</html>
"""

ERROR_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Error</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, sans-serif;
               max-width: 600px; margin: 60px auto; padding: 20px;
               background: #f5f5f5; color: #333; }
        .card { background: white; border-radius: 12px; padding: 40px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1); text-align: center; }
        h1 { color: #ea4335; margin-top: 0; }
        pre { background: #f8f9fa; padding: 12px; border-radius: 8px;
              text-align: left; overflow: auto; font-size: 13px; }
    </style>
</head>
<body>
    <div class="card">
        <h1>Authentication Error</h1>
        <p>Something went wrong:</p>
        <pre>{{ error }}</pre>
        <p><a href="/">Try again</a></p>
    </div>
</body>
</html>
"""


# ─── Routes ──────────────────────────────────────────────────────────

@app.route("/")
def landing():
    """Show landing page with auth link."""
    # Build Google OAuth URL directly (no PKCE, no code_challenge)
    params = {
        "response_type": "code",
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": " ".join(ALL_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    }
    auth_url = f"https://accounts.google.com/o/oauth2/auth?{urlencode(params)}"
    return render_template_string(LANDING_PAGE, auth_url=auth_url)


@app.route("/exchange", methods=["POST"])
def exchange():
    """Extract code from pasted URL and exchange for token."""
    redirect_url = request.form.get("redirect_url", "").strip()

    if not redirect_url:
        return render_template_string(ERROR_PAGE, error="No URL provided"), 400

    # Extract the authorization code from the URL
    try:
        parsed = urlparse(redirect_url)
        code = parse_qs(parsed.query).get("code", [None])[0]
    except Exception:
        code = None

    if not code:
        return render_template_string(
            ERROR_PAGE,
            error="Could not find authorization code in the URL. "
                  "Make sure you copied the entire URL from the address bar."
        ), 400

    try:
        # Exchange code for token (direct HTTP, no PKCE)
        token_resp = http_requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
        token_resp.raise_for_status()
        token_data = token_resp.json()

        if "error" in token_data:
            return render_template_string(
                ERROR_PAGE, error=token_data.get("error_description", token_data["error"])
            ), 400

        # Get user's email
        email = _get_user_email(token_data["access_token"])
        if not email:
            return render_template_string(
                ERROR_PAGE, error="Could not determine your email address"
            ), 500

        # Save the token
        token_path = get_token_path(email)
        saved = {
            "token": token_data["access_token"],
            "refresh_token": token_data.get("refresh_token"),
            "token_uri": "https://oauth2.googleapis.com/token",
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "scopes": ALL_SCOPES,
            "email": email,
        }
        token_path.write_text(json.dumps(saved, indent=2))
        log.info(f"Token saved for {email} at {token_path}")

        return render_template_string(SUCCESS_PAGE, email=email)

    except http_requests.exceptions.HTTPError as e:
        error_body = e.response.text if e.response else str(e)
        log.exception("Token exchange failed")
        return render_template_string(ERROR_PAGE, error=f"Token exchange failed: {error_body}"), 500
    except Exception as e:
        log.exception("OAuth exchange failed")
        return render_template_string(ERROR_PAGE, error=str(e)), 500


@app.route("/status")
def status():
    """Show which users are authenticated."""
    users = []
    for f in TOKENS_DIR.glob("*.json"):
        try:
            data = json.loads(f.read_text())
            users.append(data.get("email", f.stem))
        except Exception:
            users.append(f.stem)
    return {"authenticated_users": users}


# ─── Helpers ─────────────────────────────────────────────────────────

def _get_user_email(access_token: str) -> str:
    """Fetch the authenticated user's email via the userinfo endpoint."""
    try:
        resp = http_requests.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json().get("email", "")
    except Exception as e:
        log.warning(f"Could not fetch user email: {e}")
        return ""


# ─── Main ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gmail/Calendar OAuth Server")
    parser.add_argument("--port", type=int, default=AUTH_SERVER_PORT)
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()

    print(f"Auth server starting on http://{args.host}:{args.port}")
    print(f"OAuth redirect URI: {REDIRECT_URI} (Desktop app flow)")
    print(f"Tokens dir: {TOKENS_DIR}")
    print()
    print(f"Share this link with users:")
    print(f"  http://{AUTH_SERVER_HOST}:{args.port}/")
    print()

    app.run(host=args.host, port=args.port, debug=False)
