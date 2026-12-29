"""Decide whether a report can go in the table without a person looking at it.

The main rule: every value must be written in the email. A model can return tidy, valid JSON with a
phone number that nobody wrote, and a schema cannot catch that.
"""

import re

from .dates import find_dates
from .mail import Email
from .models import Report


def _written(value: str, text: str) -> bool:
    words = r"\s+".join(re.escape(word) for word in value.split())
    return bool(words) and re.search(rf"(?<!\w){words}(?!\w)", text, re.I) is not None


def _phone_written(phone: str, text: str) -> bool:
    # Same digits in the same order, whatever spaces or dashes are between them, and no extra
    # digit at either end. A number that lost its last digit must not pass.
    digits = re.sub(r"\D", "", phone)
    return re.search(rf"(?<!\d){r'[ ()-]*'.join(digits)}(?!\d)", text) is not None


def problems(report: Report, email: Email) -> list[str]:
    """Return the reasons a person should look at this report. An empty list means it is fine."""
    text = f"{email.subject}\n{email.text}"
    found = []

    def check(label: str, value: str | None) -> None:
        if not value:
            found.append(f"{label} is missing")
        elif not _written(value, text):
            found.append(f"{label} {value!r} is not in the email")

    check("volunteer name", report.volunteer_name)
    check("volunteer id", report.volunteer_id)
    check("centre", report.centre)
    if not report.recipients:
        found.append("no recipients")

    certain, ambiguous = find_dates(text, email.sent_on)
    for number, person in enumerate(report.recipients, 1):
        who = person.name or f"recipient {number}"
        check(f"name of recipient {number}", person.name)
        if not person.phone:
            found.append(f"phone of {who} is missing")
        elif not 7 <= len(re.sub(r"\D", "", person.phone)) <= 15:
            found.append(f"phone of {who} has the wrong length")
        elif not _phone_written(person.phone, text):
            found.append(f"phone of {who} is not in the email")
        if not person.met_on:
            found.append(f"date for {who} is missing")
        elif person.met_on in ambiguous:
            found.append(f"date for {who} can be read as day/month or month/day")
        elif person.met_on not in certain:
            found.append(f"date for {who} is not in the email")
        elif email.sent_on and person.met_on > email.sent_on:
            found.append(f"date for {who} is after the email was sent")
    return found
