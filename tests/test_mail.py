from datetime import date
from pathlib import Path

import pytest

from email_to_table import mail

SAMPLES = Path(__file__).parent.parent / "samples"


def sample(name: str) -> mail.Email:
    return mail.parse((SAMPLES / f"{name}.eml").read_bytes())


def test_reads_the_text_next_to_an_attachment():
    email = sample("06-attachment")
    assert email.message_id == "<06-attachment@example.org>"
    assert email.sent_on == date(2025, 2, 17)
    assert "Eva Ros" in email.text and "<p>" not in email.text


def test_reads_html_without_tags_or_styles():
    text = sample("05-html-table").text
    assert "Centre: Malmö" in text.splitlines()
    assert "color" not in text and "<" not in text
    assert "Ivar Lund 070-174 06 41 2025-02-10" in text.splitlines()


def test_an_email_without_id_or_date_still_gets_a_stable_id():
    raw = b"Subject: hi\n\nhello"
    assert mail.parse(raw).message_id == mail.parse(raw).message_id
    assert mail.parse(raw).message_id != mail.parse(raw + b"!").message_id
    assert mail.parse(raw).sent_on is None


class FakeServer:
    def __init__(self, status="OK"):
        self.status, self.calls = status, []

    def __call__(self, host):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def login(self, *_):
        pass

    def select(self, name, readonly=False):
        self.calls.append((name, readonly))
        return self.status, [b""]

    def uid(self, command, *args):
        self.calls.append((command, *args))
        return ("OK", [b"7 9"]) if command == "SEARCH" else ("OK", [(b"head", b"raw"), b")"])


def test_the_mailbox_is_opened_read_only(monkeypatch):
    server = FakeServer()
    monkeypatch.setattr(mail.imaplib, "IMAP4_SSL", server)
    assert list(mail.from_imap("host", "me", "secret", "My reports")) == [b"raw", b"raw"]
    assert server.calls[0] == ('"My reports"', True)
    assert ("FETCH", b"7", "(BODY.PEEK[])") in server.calls


def test_a_wrong_mailbox_name_is_explained(monkeypatch):
    monkeypatch.setattr(mail.imaplib, "IMAP4_SSL", FakeServer("NO"))
    with pytest.raises(mail.MailboxError, match="Nope"):
        list(mail.from_imap("host", "me", "secret", "Nope"))
