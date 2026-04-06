"""Central configuration — loads from .env or environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

DIR = Path(__file__).resolve().parent
load_dotenv(DIR / ".env")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
AUTH_SERVER_PORT = int(os.getenv("AUTH_SERVER_PORT", "8765"))
AUTH_SERVER_HOST = os.getenv("AUTH_SERVER_HOST", "localhost")
TOKENS_DIR = Path(os.getenv("TOKENS_DIR", str(DIR / "tokens")))

# Ensure tokens directory exists
TOKENS_DIR.mkdir(parents=True, exist_ok=True)

# All scopes needed for Gmail + Calendar in one auth flow
ALL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.labels",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/userinfo.email",
    "openid",
]


REDIRECT_URI = "http://localhost"


def get_client_config():
    """Build the OAuth client config dict for google-auth-oauthlib."""
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise ValueError(
            "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be set in .env"
        )
    return {
        "installed": {
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [REDIRECT_URI],
        }
    }


def get_token_path(user: str) -> Path:
    """Get the token file path for a user (email or identifier)."""
    # Sanitize the user string for use as filename
    safe = user.replace("@", "_at_").replace("/", "_").replace("\\", "_")
    return TOKENS_DIR / f"{safe}.json"


def list_users() -> list[str]:
    """List all authenticated users based on token files."""
    users = []
    for f in TOKENS_DIR.glob("*.json"):
        name = f.stem.replace("_at_", "@")
        users.append(name)
    return users
