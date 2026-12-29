"""Read emails from a folder of .eml files or from one IMAP mailbox."""

import hashlib
import imaplib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path


class MailboxError(Exception):
    pass


@dataclass(frozen=True)
class Email:
    message_id: str
    subject: str
    sent_on: date | None
    text: str


class _TextFromHtml(HTMLParser):
    BREAKS = {"br", "p", "div", "li", "tr", "h1", "h2", "h3"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"style", "script"}:
            self._hidden += 1
        elif tag in self.BREAKS:
            self.parts.append("\n")
        elif tag in {"td", "th"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"style", "script"} and self._hidden:
            self._hidden -= 1

    def handle_data(self, data):
        if not self._hidden:
            self.parts.append(re.sub(r"\s+", " ", data))


def parse(raw: bytes) -> Email:
    message = BytesParser(policy=policy.default).parsebytes(raw)
    body = message.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    if body and body.get_content_type() == "text/html":
        reader = _TextFromHtml()
        reader.feed(text)
        reader.close()
        lines = "".join(reader.parts).splitlines()
        text = "\n".join(line.strip() for line in lines)
    sent = message["Date"].datetime if message["Date"] else None
    return Email(
        # Some senders leave the id out. A hash of the message still spots a repeat.
        message_id=str(message["Message-ID"] or f"sha256:{hashlib.sha256(raw).hexdigest()}"),
        subject=str(message["Subject"] or ""),
        sent_on=sent.date() if sent else None,
        text=text.strip(),
    )


def from_folder(folder: Path) -> Iterator[bytes]:
    for path in sorted(folder.glob("*.eml")):
        yield path.read_bytes()


def from_imap(host: str, user: str, password: str, mailbox: str) -> Iterator[bytes]:
    """Yield every message in one mailbox without changing anything in it."""
    with imaplib.IMAP4_SSL(host) as server:
        server.login(user, password)
        name = mailbox.replace("\\", "\\\\").replace('"', '\\"')
        status, _ = server.select(f'"{name}"', readonly=True)
        if status != "OK":
            raise MailboxError(f"There is no mailbox or label called {mailbox!r}")
        _, found = server.uid("SEARCH", "ALL")
        for uid in (found[0] or b"").split():
            _, data = server.uid("FETCH", uid, "(BODY.PEEK[])")
            for part in data:
                if isinstance(part, tuple):
                    yield part[1]
