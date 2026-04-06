# Gmail & Calendar Assistant

AI-powered Gmail and Google Calendar assistant with an easy OAuth setup that works on any VPS. Multi-user support — each person connects their own Google account through a simple web-based flow.

## Features

- **Gmail**: Search, read, organize, label, archive, and draft emails
- **Calendar**: View events, create events, generate instant Google Meet links
- **Multi-user**: Each user gets their own token — supports unlimited accounts
- **Easy OAuth**: Web-based auth flow using Google's Desktop app client — no HTTPS or domain needed
- **Draft-only policy**: The assistant never sends emails directly, only creates drafts

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/4rdii/gmail-assistant.git
cd gmail-assistant

# 2. Run setup
chmod +x setup.sh
./setup.sh

# 3. Configure .env with your Google Cloud credentials
nano .env

# 4. Start the auth server
python3 auth_server.py

# 5. Share the link with users
# http://your-vps-ip:8765/
```

## Google Cloud Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Create a new project (or use existing)
3. Enable these APIs:
   - [Gmail API](https://console.cloud.google.com/apis/api/gmail.googleapis.com)
   - [Google Calendar API](https://console.cloud.google.com/apis/api/calendar-json.googleapis.com)
4. Configure OAuth Consent Screen:
   - Add scopes for Gmail and Calendar
   - Add test users (or publish for open access)
5. Create Credentials → OAuth 2.0 Client ID:
   - Application type: **Desktop app**
   - Copy the Client ID and Client Secret into your `.env`

## Auth Flow

The auth server runs on your VPS and provides a simple web page for users to connect their Google accounts:

1. User visits `http://your-vps:8765/`
2. Clicks "Connect with Google" → opens Google sign-in in a new tab
3. After authorizing, they're redirected to `localhost` (page won't load — that's expected)
4. They copy the URL from the address bar and paste it back into the form
5. The server extracts the auth code, exchanges it for tokens, and saves them

This uses Google's Desktop app OAuth client type, so **no HTTPS or domain configuration is needed**.

## Usage

### Gmail

```bash
# List unread emails
python3 gmail.py --user user@gmail.com unread

# Search emails
python3 gmail.py --user user@gmail.com search "from:boss subject:urgent"

# Read a specific email
python3 gmail.py --user user@gmail.com read <message_id>

# Create a draft
python3 gmail.py --user user@gmail.com draft \
  --to "someone@example.com" \
  --subject "Hello" \
  --body "Draft body here"

# Draft a reply
python3 gmail.py --user user@gmail.com reply <message_id> --body "Thanks!"

# Archive a message
python3 gmail.py --user user@gmail.com archive <message_id>

# Mark as read
python3 gmail.py --user user@gmail.com mark-read <message_id>

# List labels
python3 gmail.py --user user@gmail.com labels

# Add/remove labels
python3 gmail.py --user user@gmail.com label add <message_id> <label_id>

# List connected users
python3 gmail.py users
```

### Calendar

```bash
# Today's events
python3 calendar_tool.py --user user@gmail.com today

# Upcoming events
python3 calendar_tool.py --user user@gmail.com upcoming --max 20

# Create an event
python3 calendar_tool.py --user user@gmail.com create \
  --title "Team Standup" \
  --start "2026-04-07T09:00:00" \
  --end "2026-04-07T09:30:00" \
  --meet  # adds Google Meet link

# Create instant meeting with Meet link
python3 calendar_tool.py --user user@gmail.com quick-meet "Quick sync"

# Set timezone
python3 calendar_tool.py --user user@gmail.com --tz "Europe/Istanbul" today

# List connected users
python3 calendar_tool.py users
```

### Auth Server

```bash
# Start on default port (8765)
python3 auth_server.py

# Custom port
python3 auth_server.py --port 9000

# Check connected users
curl http://localhost:8765/status
```

## Project Structure

```
gmail-assistant/
├── auth_server.py      # OAuth web server for user authentication
├── gmail.py            # Multi-user Gmail CLI
├── calendar_tool.py    # Multi-user Calendar CLI
├── config.py           # Central configuration (loads .env)
├── setup.sh            # One-click setup script
├── requirements.txt    # Python dependencies
├── .env.example        # Template for environment variables
├── .gitignore          # Ignores tokens/, .env, __pycache__/
└── tokens/             # Per-user OAuth tokens (gitignored)
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GOOGLE_CLIENT_ID` | Yes | — | OAuth client ID from Google Cloud |
| `GOOGLE_CLIENT_SECRET` | Yes | — | OAuth client secret |
| `AUTH_SERVER_HOST` | Yes | `localhost` | Public IP or domain of your VPS |
| `AUTH_SERVER_PORT` | No | `8765` | Port for the auth server |
| `TOKENS_DIR` | No | `./tokens/` | Directory for user token storage |

## Security Notes

- Tokens are stored locally in `tokens/` — keep this directory secure
- The assistant **never sends emails** — it can only create drafts
- Each user explicitly authorizes their own account via Google's OAuth
- The OAuth client credentials identify the app, not individual users
- For production use, consider adding HTTPS via nginx + certbot

## Integration with Claude Code

This project is designed to work as a tool for [Claude Code](https://claude.ai/code) or any AI assistant running on a VPS. The CLI tools can be called directly from the assistant to manage users' emails and calendars.

## License

MIT
