#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "=== Gmail & Calendar Assistant — Setup ==="
echo

# 1. Install Python dependencies
echo "[1/3] Installing Python dependencies..."
pip install -r requirements.txt
echo

# 2. Create .env template if it doesn't exist
if [ ! -f .env ]; then
    echo "[2/3] Creating .env template..."
    cat > .env <<'ENVEOF'
# Google OAuth credentials (from Google Cloud Console)
# Create a "Web application" OAuth 2.0 Client ID and paste values here.
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

# The public hostname or IP of this VPS (users will be redirected here)
AUTH_SERVER_HOST=your-vps-ip-or-domain

# Port for the auth server (default: 8765)
AUTH_SERVER_PORT=8765

# Where to store user tokens (default: ./tokens/)
# TOKENS_DIR=./tokens/
ENVEOF
    echo "  Created .env — edit it with your Google Cloud credentials."
else
    echo "[2/3] .env already exists, skipping."
fi
echo

# 3. Create tokens directory
echo "[3/3] Creating tokens directory..."
mkdir -p tokens
echo

echo "=== Setup complete ==="
echo
echo "Next steps:"
echo
echo "  1. Go to Google Cloud Console -> APIs & Services -> Credentials"
echo "     https://console.cloud.google.com/apis/credentials"
echo
echo "  2. Create an OAuth 2.0 Client ID:"
echo "     - Application type: Web application"
echo "     - Name: Gmail Calendar Assistant (or anything)"
echo "     - Authorized redirect URIs: http://<your-vps>:8765/callback"
echo
echo "  3. Copy the Client ID and Client Secret into .env"
echo
echo "  4. Enable these APIs in Google Cloud Console:"
echo "     - Gmail API"
echo "     - Google Calendar API"
echo
echo "  5. Configure OAuth consent screen:"
echo "     - Add your test users (their Gmail addresses)"
echo "     - Or publish the app for open access"
echo
echo "  6. Start the auth server:"
echo "     python auth_server.py"
echo
echo "  7. Share the link with users:"
echo "     http://<your-vps>:8765/"
echo
echo "  8. Once users connect, use the CLI tools:"
echo "     python gmail.py --user user@gmail.com unread"
echo "     python calendar_tool.py --user user@gmail.com today"
echo
