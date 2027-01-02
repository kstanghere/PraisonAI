"""The IMAP inbox listing shows each message's Message-ID.

read_email and reply_email take the id that list_emails shows, so a listing
without it leaves the agent nothing to pass on.
"""

import imaplib
from typing import ClassVar
from unittest import mock

import pytest

from praisonaiagents.tools import email_tools

RAW = (
    b"From: a@example.com\r\n"
    b"Subject: Hello\r\n"
    b"Message-ID: <abc123@example.com>\r\n"
    b"Date: Mon, 1 Jan 2024 00:00:00 +0000\r\n"
    b"\r\n"
    b"body\r\n"
)


class _FakeIMAP:
    searches: ClassVar[list] = []

    def __init__(self, host, port):
        pass

    def login(self, user, password):
        return "OK", [b""]

    def select(self, mailbox="INBOX", readonly=False):
        return "OK", [b"1"]

    def search(self, charset, *criteria):
        type(self).searches.append(criteria)
        return "OK", [b"1"]

    def fetch(self, uid, parts):
        return "OK", [(b"1 (RFC822 {1}", RAW)]

    def logout(self):
        return "BYE", [b""]


@pytest.fixture
def fake_imap(monkeypatch, tmp_path):
    monkeypatch.setenv("PRAISONAI_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENTMAIL_API_KEY", raising=False)
    monkeypatch.setenv("EMAIL_ADDRESS", "me@example.com")
    monkeypatch.setenv("EMAIL_PASSWORD", "secret")
    _FakeIMAP.searches = []
    with mock.patch.object(imaplib, "IMAP4_SSL", _FakeIMAP):
        yield _FakeIMAP


def test_imap_listing_shows_message_id(fake_imap):
    result = email_tools.list_emails(limit=5)
    assert "ID: <abc123@example.com>" in result


def test_listed_id_reads_the_message(fake_imap):
    listing = email_tools.smtp_read_inbox(limit=5)
    line = next(l for l in listing.splitlines() if l.strip().startswith("ID:"))
    message_id = line.split("ID:", 1)[1].strip()

    result = email_tools.read_email(message_id)

    assert fake_imap.searches[-1] == ("HEADER", "Message-ID", '"<abc123@example.com>"')
    assert "Subject: Hello" in result
