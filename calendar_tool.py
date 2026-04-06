#!/usr/bin/env python3
"""
Multi-user Google Calendar assistant — view events, create events & Meet links.

Usage:
    python calendar_tool.py --user user@gmail.com today
    python calendar_tool.py --user user@gmail.com upcoming
    python calendar_tool.py --user user@gmail.com create --title "Meeting" --start ... --end ...
    python calendar_tool.py --user user@gmail.com quick-meet "Standup"
"""

import sys
import json
import argparse
from datetime import datetime, timedelta
from pathlib import Path

from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from config import get_token_path, list_users

# Default timezone; can be overridden per-user via TIMEZONE env or --tz flag
DEFAULT_TIMEZONE = "UTC"


def authenticate(user: str):
    """Load and refresh credentials for a specific user."""
    token_path = get_token_path(user)
    if not token_path.exists():
        print(f"ERROR: No token found for '{user}'.")
        print(f"  Available users: {', '.join(list_users()) or '(none)'}")
        print(f"  Run the auth server and have the user connect first.")
        sys.exit(1)

    data = json.loads(token_path.read_text())
    creds = Credentials(
        token=data.get("token"),
        refresh_token=data.get("refresh_token"),
        token_uri=data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=data.get("client_id"),
        client_secret=data.get("client_secret"),
        scopes=data.get("scopes"),
    )

    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            data["token"] = creds.token
            token_path.write_text(json.dumps(data, indent=2))
        else:
            print(f"ERROR: Token for '{user}' is invalid and cannot be refreshed.")
            print(f"  Have the user re-authenticate via the auth server.")
            sys.exit(1)

    return creds


def get_service(user: str):
    return build("calendar", "v3", credentials=authenticate(user))


# ─── Commands ───────────────────────────────────────────────────────

def cmd_today(args):
    """Show today's events."""
    service = get_service(args.user)
    now = datetime.utcnow()
    start = now.replace(hour=0, minute=0, second=0).isoformat() + "Z"
    end = now.replace(hour=23, minute=59, second=59).isoformat() + "Z"

    events = service.events().list(
        calendarId="primary", timeMin=start, timeMax=end,
        singleEvents=True, orderBy="startTime", maxResults=20
    ).execute().get("items", [])

    if not events:
        print("No events today.")
        return

    for e in events:
        start_time = e["start"].get("dateTime", e["start"].get("date", ""))
        end_time = e["end"].get("dateTime", e["end"].get("date", ""))
        summary = e.get("summary", "(no title)")
        meet_link = e.get("hangoutLink", "")
        print(f"  {start_time} - {end_time}")
        print(f"    {summary}")
        if meet_link:
            print(f"    Meet: {meet_link}")
        print()


def cmd_upcoming(args):
    """Show upcoming events."""
    service = get_service(args.user)
    now = datetime.utcnow().isoformat() + "Z"

    events = service.events().list(
        calendarId="primary", timeMin=now,
        singleEvents=True, orderBy="startTime", maxResults=args.max
    ).execute().get("items", [])

    if not events:
        print("No upcoming events.")
        return

    for e in events:
        start_time = e["start"].get("dateTime", e["start"].get("date", ""))
        summary = e.get("summary", "(no title)")
        meet_link = e.get("hangoutLink", "")
        print(f"  {start_time}  {summary}")
        if meet_link:
            print(f"    Meet: {meet_link}")


def cmd_create(args):
    """Create a calendar event, optionally with Google Meet."""
    service = get_service(args.user)
    tz = args.tz or DEFAULT_TIMEZONE

    event = {
        "summary": args.title,
        "start": {"dateTime": args.start, "timeZone": tz},
        "end": {"dateTime": args.end, "timeZone": tz},
    }

    if args.description:
        event["description"] = args.description

    if args.attendees:
        event["attendees"] = [{"email": e.strip()} for e in args.attendees.split(",")]

    if args.meet:
        event["conferenceData"] = {
            "createRequest": {
                "requestId": f"meet-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        }

    created = service.events().insert(
        calendarId="primary", body=event,
        conferenceDataVersion=1 if args.meet else 0
    ).execute()

    print(f"Event created: {created.get('summary')}")
    print(f"  ID: {created['id']}")
    print(f"  Link: {created.get('htmlLink', '')}")
    meet_link = created.get("hangoutLink", "")
    if meet_link:
        print(f"  Meet: {meet_link}")


def cmd_quick_meet(args):
    """Create a quick meeting with Google Meet link."""
    service = get_service(args.user)
    tz = args.tz or DEFAULT_TIMEZONE

    now = datetime.now()
    start = now.strftime("%Y-%m-%dT%H:%M:%S")
    end = (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")

    event = {
        "summary": args.title or "Quick Meeting",
        "start": {"dateTime": start, "timeZone": tz},
        "end": {"dateTime": end, "timeZone": tz},
        "conferenceData": {
            "createRequest": {
                "requestId": f"qm-{now.strftime('%Y%m%d%H%M%S')}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }

    if args.attendees:
        event["attendees"] = [{"email": e.strip()} for e in args.attendees.split(",")]

    created = service.events().insert(
        calendarId="primary", body=event, conferenceDataVersion=1
    ).execute()

    meet_link = created.get("hangoutLink", "")
    print(f"MEET_LINK={meet_link}")
    print(f"Event: {created.get('summary')}")
    print(f"ID: {created['id']}")


def cmd_users(args):
    """List authenticated users."""
    users = list_users()
    if not users:
        print("No authenticated users. Run the auth server and have users connect.")
    else:
        print(f"Authenticated users ({len(users)}):")
        for u in users:
            print(f"  {u}")


# ─── CLI ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Multi-user Google Calendar Assistant")
    parser.add_argument("--user", help="User email (required for most commands)")
    parser.add_argument("--tz", help=f"Timezone (default: {DEFAULT_TIMEZONE})")
    sub = parser.add_subparsers(dest="command", required=True)

    # users
    p = sub.add_parser("users", help="List authenticated users")
    p.set_defaults(func=cmd_users)

    # today
    p = sub.add_parser("today", help="Show today's events")
    p.set_defaults(func=cmd_today)

    # upcoming
    p = sub.add_parser("upcoming", help="Show upcoming events")
    p.add_argument("--max", type=int, default=10)
    p.set_defaults(func=cmd_upcoming)

    # create
    p = sub.add_parser("create", help="Create an event")
    p.add_argument("--title", required=True)
    p.add_argument("--start", required=True, help="ISO datetime e.g. 2026-04-06T14:00:00")
    p.add_argument("--end", required=True, help="ISO datetime")
    p.add_argument("--description")
    p.add_argument("--attendees", help="Comma-separated emails")
    p.add_argument("--meet", action="store_true", help="Add Google Meet link")
    p.set_defaults(func=cmd_create)

    # quick-meet
    p = sub.add_parser("quick-meet", help="Create instant meeting with Meet link")
    p.add_argument("title", nargs="?", default="Quick Meeting")
    p.add_argument("--attendees", help="Comma-separated emails")
    p.set_defaults(func=cmd_quick_meet)

    args = parser.parse_args()

    needs_user = args.command not in ("users",)
    if needs_user and not args.user:
        parser.error(f"--user is required for the '{args.command}' command")

    args.func(args)
