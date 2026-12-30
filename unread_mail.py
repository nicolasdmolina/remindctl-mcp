"""Read-only unread mail summary from the local Comail app: sender, subject, time, account."""
import importlib.util
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

COMAIL_CLI = Path(__file__).resolve().parent.parent / "comail" / "comail_cli.py"
PAGE = 100
# Comail keeps showing old mail for an account that is signed out, so only trust live ones.
SIGNED_OUT = "needs_reauth"


def _client():
    spec = importlib.util.spec_from_file_location("comail_cli", COMAIL_CLI)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    client = module.Client()
    client.discover()
    return client


def _sender(participants: list, own: set) -> str:
    for person in participants:
        match = re.fullmatch(r'\s*"?(.*?)"?\s*<([^<>]*)>\s*', person)
        name, address = match.groups() if match else ("", person.strip())
        if address.lower() not in own:
            return name or address
    return "Me"


def unread(limit: int, days: int, client=None, now=None) -> str:
    if not 1 <= limit <= 50 or not 1 <= days <= 30:
        raise ValueError("limit must be 1 to 50 and days 1 to 30")
    try:
        client = client or _client()
        since = (now or datetime.now(timezone.utc)) - timedelta(days=days)
        accounts = client.invoke("list_accounts", {})
        own = {account["email"].lower() for account in accounts}
        mails, count, more = [], 0, False
        for account in accounts:
            if account["syncState"] == SIGNED_OUT:
                continue
            page = client.invoke("list_threads", {
                "account_id": account["id"], "view": "inbox", "tab": "important", "limit": PAGE})["threads"]
            recent = [t for t in page if datetime.fromisoformat(t["last_message_at"]) >= since]
            more = more or (len(page) == PAGE and len(recent) == PAGE)
            for thread in recent:
                if thread["unread"]:
                    count += 1
                    mails.append({"id": thread["thread_id"], "from": _sender(thread["participants"], own),
                                  "subject": thread["subject"], "at": thread["last_message_at"],
                                  "account": account["email"]})
    except Exception as exc:
        # Never pass on remote text: it could hold mail content.
        raise RuntimeError(f"Mail is unavailable: Comail did not answer ({type(exc).__name__}).") from None
    mails.sort(key=lambda mail: datetime.fromisoformat(mail["at"]), reverse=True)
    return json.dumps({"unread": count, "more": more, "mails": mails[:limit],
                       "signed_out": [a["email"] for a in accounts if a["syncState"] == SIGNED_OUT]},
                      ensure_ascii=False)
