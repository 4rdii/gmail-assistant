#!/usr/bin/env python3
"""
Multi-user Gmail assistant — read, search, organize, and draft emails.

CRITICAL: This tool NEVER sends emails directly. Only creates drafts.

Usage:
    python gmail.py --user user@gmail.com search "query"
    python gmail.py --user user@gmail.com read <message_id>
    python gmail.py --user user@gmail.com unread
    python gmail.py --user user@gmail.com labels
    python gmail.py --user user@gmail.com archive <message_id>
    python gmail.py --user user@gmail.com mark-read <message_id>
    python gmail.py --user user@gmail.com draft --to "email" --subject "subj" --body "body"
    python gmail.py --user user@gmail.com reply <message_id> --body "body"
"""

import sys
import json
import base64
import argparse
from email.mime.text import MIMEText
from pathlib import Path

from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from config import get_token_path, list_users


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
            # Update the stored token
            data["token"] = creds.token
            token_path.write_text(json.dumps(data, indent=2))
        else:
            print(f"ERROR: Token for '{user}' is invalid and cannot be refreshed.")
            print(f"  Have the user re-authenticate via the auth server.")
            sys.exit(1)

    return creds


def get_service(user: str):
    return build("gmail", "v1", credentials=authenticate(user))


def get_header(headers, name):
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def decode_body(part):
    data = part.get("body", {}).get("data", "")
    if data:
        return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
    return ""


def extract_text(payload):
    mime = payload.get("mimeType", "")
    parts = payload.get("parts", [])
    if mime == "text/plain" and not parts:
        return decode_body(payload), "plain"
    if mime == "text/html" and not parts:
        return decode_body(payload), "html"
    plain = html = ""
    for part in parts:
        text, kind = extract_text(part)
        if kind == "plain" and not plain:
            plain = text
        elif kind == "html" and not html:
            html = text
    if plain:
        return plain, "plain"
    if html:
        return html, "html"
    return "", "none"


def list_attachments(payload):
    attachments = []
    for part in payload.get("parts", []):
        filename = part.get("filename", "")
        att_id = part.get("body", {}).get("attachmentId", "")
        if filename and att_id:
            attachments.append({
                "filename": filename,
                "attachmentId": att_id,
                "mimeType": part.get("mimeType", ""),
            })
        attachments.extend(list_attachments(part))
    return attachments


# ─── Commands ───────────────────────────────────────────────────────

def cmd_search(args):
    """Search for emails."""
    service = get_service(args.user)
    query = args.query or "is:unread"
    print(f"Query: {query}\n")

    results = service.users().messages().list(
        userId="me", q=query, maxResults=args.max
    ).execute()

    messages = results.get("messages", [])
    if not messages:
        print("No messages found.")
        return

    for msg_info in messages:
        msg = service.users().messages().get(
            userId="me", id=msg_info["id"], format="metadata",
            metadataHeaders=["From", "To", "Subject", "Date"]
        ).execute()
        headers = msg.get("payload", {}).get("headers", [])
        subject = get_header(headers, "Subject")
        from_addr = get_header(headers, "From")
        date = get_header(headers, "Date")
        labels = msg.get("labelIds", [])
        unread = "UNREAD" in labels
        starred = "STARRED" in labels
        marker = ""
        if unread:
            marker += " [UNREAD]"
        if starred:
            marker += " [*]"
        print(f"ID: {msg_info['id']}{marker}")
        print(f"  Thread: {msg.get('threadId', '')}")
        print(f"  From:    {from_addr}")
        print(f"  Date:    {date}")
        print(f"  Subject: {subject}")
        print()


def cmd_read(args):
    """Read a specific email."""
    service = get_service(args.user)
    msg = service.users().messages().get(
        userId="me", id=args.message_id, format="full"
    ).execute()

    headers = msg.get("payload", {}).get("headers", [])
    print(f"From:    {get_header(headers, 'From')}")
    print(f"To:      {get_header(headers, 'To')}")
    print(f"CC:      {get_header(headers, 'Cc')}")
    print(f"Date:    {get_header(headers, 'Date')}")
    print(f"Subject: {get_header(headers, 'Subject')}")
    print(f"Thread:  {msg.get('threadId', '')}")
    print(f"Labels:  {', '.join(msg.get('labelIds', []))}")
    print()

    payload = msg["payload"]
    text, kind = extract_text(payload)
    if text:
        print(f"--- Body ({kind}) ---")
        print(text[:3000])
        if len(text) > 3000:
            print(f"\n... (truncated, {len(text)} chars total)")
    else:
        print("(no text body found)")

    attachments = list_attachments(payload)
    if attachments:
        print(f"\n--- Attachments ({len(attachments)}) ---")
        for att in attachments:
            print(f"  {att['filename']} ({att['mimeType']})")


def cmd_unread(args):
    """Show unread email summary."""
    service = get_service(args.user)
    query = "is:unread"
    if args.category:
        query += f" category:{args.category}"

    results = service.users().messages().list(
        userId="me", q=query, maxResults=args.max
    ).execute()

    messages = results.get("messages", [])
    if not messages:
        print("No unread messages.")
        return

    print(f"Found {len(messages)} unread message(s):\n")
    for msg_info in messages:
        msg = service.users().messages().get(
            userId="me", id=msg_info["id"], format="metadata",
            metadataHeaders=["From", "Subject", "Date"]
        ).execute()
        headers = msg.get("payload", {}).get("headers", [])
        subject = get_header(headers, "Subject")
        from_addr = get_header(headers, "From")
        date = get_header(headers, "Date")
        snippet = msg.get("snippet", "")[:100]
        print(f"  {msg_info['id']}  {from_addr[:40]}")
        print(f"    {subject}")
        print(f"    {date} -- {snippet}")
        print()


def cmd_labels(args):
    """List all Gmail labels."""
    service = get_service(args.user)
    results = service.users().labels().list(userId="me").execute()
    labels = results.get("labels", [])
    for label in sorted(labels, key=lambda l: l["name"]):
        ltype = label.get("type", "")
        print(f"  {label['id']:30s}  {label['name']:40s}  ({ltype})")


def cmd_label(args):
    """Add or remove a label from a message."""
    service = get_service(args.user)
    body = {}
    if args.action == "add":
        body["addLabelIds"] = [args.label_id]
    else:
        body["removeLabelIds"] = [args.label_id]

    service.users().messages().modify(
        userId="me", id=args.message_id, body=body
    ).execute()
    print(f"Label {args.action}ed: {args.label_id} on {args.message_id}")


def cmd_archive(args):
    """Archive a message (remove INBOX label)."""
    service = get_service(args.user)
    service.users().messages().modify(
        userId="me", id=args.message_id,
        body={"removeLabelIds": ["INBOX"]}
    ).execute()
    print(f"Archived: {args.message_id}")


def cmd_mark_read(args):
    """Mark a message as read."""
    service = get_service(args.user)
    service.users().messages().modify(
        userId="me", id=args.message_id,
        body={"removeLabelIds": ["UNREAD"]}
    ).execute()
    print(f"Marked as read: {args.message_id}")


def cmd_draft(args):
    """Create a draft email. NEVER sends directly."""
    service = get_service(args.user)
    message = MIMEText(args.body, "html" if args.html else "plain")
    message["to"] = args.to
    message["subject"] = args.subject
    if args.cc:
        message["cc"] = args.cc

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft_body = {"message": {"raw": raw}}
    if args.thread_id:
        draft_body["message"]["threadId"] = args.thread_id

    draft = service.users().drafts().create(userId="me", body=draft_body).execute()
    print(f"Draft created (id: {draft['id']})")


def cmd_reply(args):
    """Create a draft reply to an existing message. NEVER sends directly."""
    service = get_service(args.user)

    # Get original message for threading
    orig = service.users().messages().get(
        userId="me", id=args.message_id, format="metadata",
        metadataHeaders=["From", "Subject", "Message-ID"]
    ).execute()
    headers = orig.get("payload", {}).get("headers", [])
    orig_from = get_header(headers, "From")
    orig_subject = get_header(headers, "Subject")
    orig_msg_id = get_header(headers, "Message-ID")
    thread_id = orig.get("threadId", "")

    subject = orig_subject if orig_subject.startswith("Re:") else f"Re: {orig_subject}"

    message = MIMEText(args.body, "html" if args.html else "plain")
    message["to"] = orig_from
    message["subject"] = subject
    if orig_msg_id:
        message["In-Reply-To"] = orig_msg_id
        message["References"] = orig_msg_id

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft_body = {"message": {"raw": raw, "threadId": thread_id}}

    draft = service.users().drafts().create(userId="me", body=draft_body).execute()
    print(f"Draft reply created (id: {draft['id']}) in thread {thread_id}")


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
    parser = argparse.ArgumentParser(description="Multi-user Gmail Assistant")
    parser.add_argument("--user", help="User email (required for most commands)")
    sub = parser.add_subparsers(dest="command", required=True)

    # users
    p = sub.add_parser("users", help="List authenticated users")
    p.set_defaults(func=cmd_users)

    # search
    p = sub.add_parser("search", help="Search emails")
    p.add_argument("query", nargs="?", help="Gmail search query (default: is:unread)")
    p.add_argument("--max", type=int, default=15, help="Max results")
    p.set_defaults(func=cmd_search)

    # read
    p = sub.add_parser("read", help="Read a specific email")
    p.add_argument("message_id")
    p.set_defaults(func=cmd_read)

    # unread
    p = sub.add_parser("unread", help="Show unread email summary")
    p.add_argument("--category", help="Filter by category")
    p.add_argument("--max", type=int, default=20, help="Max results")
    p.set_defaults(func=cmd_unread)

    # labels
    p = sub.add_parser("labels", help="List all labels")
    p.set_defaults(func=cmd_labels)

    # label
    p = sub.add_parser("label", help="Add/remove label")
    p.add_argument("action", choices=["add", "remove"])
    p.add_argument("message_id")
    p.add_argument("label_id")
    p.set_defaults(func=cmd_label)

    # archive
    p = sub.add_parser("archive", help="Archive a message")
    p.add_argument("message_id")
    p.set_defaults(func=cmd_archive)

    # mark-read
    p = sub.add_parser("mark-read", help="Mark as read")
    p.add_argument("message_id")
    p.set_defaults(func=cmd_mark_read)

    # draft
    p = sub.add_parser("draft", help="Create a draft (NEVER sends)")
    p.add_argument("--to", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--cc")
    p.add_argument("--thread-id")
    p.add_argument("--html", action="store_true")
    p.set_defaults(func=cmd_draft)

    # reply
    p = sub.add_parser("reply", help="Draft a reply (NEVER sends)")
    p.add_argument("message_id", help="Original message ID to reply to")
    p.add_argument("--body", required=True)
    p.add_argument("--html", action="store_true")
    p.set_defaults(func=cmd_reply)

    args = parser.parse_args()

    # Require --user for commands that need it
    needs_user = args.command not in ("users",)
    if needs_user and not args.user:
        parser.error(f"--user is required for the '{args.command}' command")

    args.func(args)
