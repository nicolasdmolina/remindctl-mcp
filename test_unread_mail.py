"""Synthetic Comail answers only; never reads real mail."""
import json
import unittest
from datetime import datetime, timezone
import unread_mail

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)


def thread(number, at, unread=1, who="Ana Test <ana@example.com>"):
    return {"thread_id": number, "last_message_at": at, "unread": unread, "participants": [who],
            "subject": f"Subject {number}", "snippet": "PRIVATE BODY", "account": "x"}


class FakeComail:
    def __init__(self, threads):
        self.threads, self.calls = threads, []

    def invoke(self, tool, args):
        self.calls.append((tool, args))
        if tool == "list_accounts":
            return [{"id": 1, "email": "me@example.com", "syncState": "idle"},
                    {"id": 2, "email": "old@example.com", "syncState": "needs_reauth"},
                    {"id": 3, "email": "two@example.com", "syncState": "syncing"}]
        return {"threads": self.threads.get(args["account_id"], [])}


class UnreadMailTests(unittest.TestCase):
    def read(self, threads, limit=10, days=7):
        self.fake = FakeComail(threads)
        return json.loads(unread_mail.unread(limit, days, self.fake, NOW))

    def test_merges_live_accounts_newest_first_without_message_text(self):
        got = self.read({1: [thread(1, "2026-12-30T01:00:00-05:00"), thread(2, "2026-12-29T01:00:00-05:00", 0),
                             thread(3, "2026-12-01T01:00:00-05:00")],
                         3: [thread(4, "2026-12-30T06:30:00+00:00")]})
        self.assertEqual([m["id"] for m in got["mails"]], [4, 1])
        self.assertEqual((got["unread"], got["more"], got["signed_out"]), (2, False, ["old@example.com"]))
        self.assertEqual(set(got["mails"][0]), {"id", "from", "subject", "at", "account"})
        self.assertNotIn("PRIVATE BODY", json.dumps(got))
        self.assertEqual({name for name, _ in self.fake.calls}, {"list_accounts", "list_threads"})
        self.assertNotIn(2, [a.get("account_id") for _, a in self.fake.calls])

    def test_limit_keeps_the_full_count(self):
        got = self.read({1: [thread(n, "2026-12-30T01:00:00-05:00") for n in range(5)]}, limit=2)
        self.assertEqual((len(got["mails"]), got["unread"]), (2, 5))

    def test_sender_names(self):
        own = {"me@example.com"}
        self.assertEqual(unread_mail._sender(['Me <me@example.com>', '"Ana, T" <a@example.com>'], own), "Ana, T")
        self.assertEqual(unread_mail._sender(["a@example.com"], own), "a@example.com")
        self.assertEqual(unread_mail._sender(["<a@example.com>"], own), "a@example.com")

    def test_bounds_and_errors_hide_remote_text(self):
        with self.assertRaises(ValueError):
            unread_mail.unread(500, 7, FakeComail({}), NOW)
        broken = FakeComail({})
        broken.invoke = lambda *_: (_ for _ in ()).throw(RuntimeError("PRIVATE BODY"))
        with self.assertRaises(RuntimeError) as caught:
            unread_mail.unread(5, 7, broken, NOW)
        self.assertNotIn("PRIVATE", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
