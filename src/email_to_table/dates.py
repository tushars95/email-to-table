"""Find the dates written in a text."""

import re
from datetime import date

_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})([/.-])(\d{1,2})\2(\d{4})(?!\d)")
_DAY_FIRST = re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MONTH}(?:,?\s+(\d{{4}}))?", re.I)
_MONTH_FIRST = re.compile(
    rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?!\d)(?:,?\s+(\d{{4}}))?", re.I
)


def _date(year, month, day) -> date | None:
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def find_dates(text: str, sent_on: date | None = None) -> tuple[set[date], set[date]]:
    """Return (certain, ambiguous) dates.

    3/2/2025 can be 3 February or 2 March, so both readings are ambiguous. A date without a year
    takes the year from the day the email was sent.
    """
    certain, ambiguous = set(), set()
    for match in _ISO.finditer(text):
        certain.add(_date(*match.groups()))
    for match in _NUMERIC.finditer(text):
        first, _, second, year = match.groups()
        readings = {_date(year, second, first), _date(year, first, second)} - {None}
        (certain if len(readings) == 1 else ambiguous).update(readings)
    spelled = [(m[1], m[2], m[3]) for m in _DAY_FIRST.finditer(text)]
    spelled += [(m[2], m[1], m[3]) for m in _MONTH_FIRST.finditer(text)]
    for day, month, year in spelled:
        year = year or (sent_on.year if sent_on else None)
        if year:
            certain.add(_date(year, _MONTHS.index(month[:3].lower()) + 1, day))
    certain.discard(None)
    return certain, ambiguous - certain
