# CLAUDE.md

## Project Overview

Multi-user Gmail & Calendar assistant with web-based OAuth. Designed to run on a VPS alongside Claude Code, allowing users to connect their Google accounts through a simple auth flow.

## Architecture

- **auth_server.py** — Flask web server handling OAuth. Uses Desktop app client type with localhost redirect. Users paste the redirect URL back into a form. Tokens saved per-user in `tokens/`.
- **gmail.py** — Multi-user Gmail CLI. All commands require `--user email@gmail.com`. Supports: search, read, unread, labels, label, archive, mark-read, draft, reply.
- **calendar_tool.py** — Multi-user Calendar CLI. Supports: today, upcoming, create, quick-meet. Timezone configurable via `--tz`.
- **config.py** — Loads `.env` via python-dotenv. Exports Google client config, scopes, token path helpers.

## Email Safety Rule

**CRITICAL: NEVER send an email directly. Only create drafts.** Even if the user explicitly asks to send, create a draft instead. This is a hard safety rule with no exceptions.

## Commands

```bash
# Start the auth server
python3 auth_server.py

# Gmail operations (always specify --user)
python3 gmail.py --user user@gmail.com search "query"
python3 gmail.py --user user@gmail.com read <message_id>
python3 gmail.py --user user@gmail.com unread [--category primary|social|promotions|updates] [--max 20]
python3 gmail.py --user user@gmail.com labels
python3 gmail.py --user user@gmail.com label add|remove <message_id> <label_id>
python3 gmail.py --user user@gmail.com archive <message_id>
python3 gmail.py --user user@gmail.com mark-read <message_id>
python3 gmail.py --user user@gmail.com draft --to "email" --subject "subj" --body "body" [--html] [--cc "email"] [--thread-id "id"]
python3 gmail.py --user user@gmail.com reply <message_id> --body "body" [--html]
python3 gmail.py users

# Calendar operations (always specify --user)
python3 calendar_tool.py --user user@gmail.com today
python3 calendar_tool.py --user user@gmail.com upcoming [--max 10]
python3 calendar_tool.py --user user@gmail.com create --title "Title" --start "2026-04-07T09:00:00" --end "2026-04-07T10:00:00" [--meet] [--attendees "a@b.com,c@d.com"]
python3 calendar_tool.py --user user@gmail.com quick-meet "Meeting name"
python3 calendar_tool.py --user user@gmail.com --tz "Europe/Istanbul" today
python3 calendar_tool.py users
```

## Key Behaviors

- All operations are per-user via `--user` flag
- Token files stored in `tokens/<email>.json` (with @ replaced by _at_)
- OAuth uses Desktop app client type — no HTTPS or domain needed
- Auth server generates OAuth URLs without PKCE (no code_challenge) to avoid code_verifier mismatch issues
- The `users` command on both gmail.py and calendar_tool.py lists all connected accounts

## Environment Variables (.env)

- `GOOGLE_CLIENT_ID` — Required. Desktop app OAuth client ID.
- `GOOGLE_CLIENT_SECRET` — Required. OAuth client secret.
- `AUTH_SERVER_HOST` — Required. Public IP/hostname of VPS.
- `AUTH_SERVER_PORT` — Optional. Default 8765.
- `TOKENS_DIR` — Optional. Default ./tokens/
