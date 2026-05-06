"""Central configuration — loads from .env or environment variables."""

import os
import subprocess
from pathlib import Path
from dotenv import load_dotenv

DIR = Path(__file__).resolve().parent
_env_file = DIR / ".env"

# Try sops decrypt first; fall back to plain dotenv
if _env_file.exists():
    try:
        _raw = subprocess.run(
            ["sops", "-d", str(_env_file)],
            capture_output=True, text=True, timeout=5,
        )
        if _raw.returncode == 0:
            # Parse decrypted output and inject into env
            for line in _raw.stdout.splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
        else:
            # Not encrypted or sops unavailable — load as plain
            load_dotenv(_env_file)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        load_dotenv(_env_file)

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
AUTH_SERVER_PORT = int(os.getenv("AUTH_SERVER_PORT", "8765"))
AUTH_SERVER_HOST = os.getenv("AUTH_SERVER_HOST", "localhost")
TOKENS_DIR = Path(os.getenv("TOKENS_DIR", str(DIR / "tokens")))

# Ensure tokens directory exists
TOKENS_DIR.mkdir(parents=True, exist_ok=True)

# All scopes needed for Gmail + Calendar + Tasks + Sheets in one auth flow
ALL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.labels",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/tasks",
    "https://www.googleapis.com/auth/spreadsheets",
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
