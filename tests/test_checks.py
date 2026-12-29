from datetime import date

import pytest

from email_to_table.checks import problems
from email_to_table.dates import find_dates
from email_to_table.mail import Email
from email_to_table.models import Report

TEXT = "Asha Nair, VOL019, Uppsala. Met Erik Holm on 16 February 2025, 070-174 06 05."
EMAIL = Email("<1>", "Report", date(2025, 2, 17), TEXT)


def report(**changes) -> Report:
    person = {"name": "Erik Holm", "phone": "070-174 06 05", "met_on": "2025-02-16"}
    top = {"volunteer_name": "Asha Nair", "volunteer_id": "VOL019", "centre": "Uppsala"}
    for key, value in changes.items():
        (person if key in person else top)[key] = value
    return Report.model_validate({**top, "recipients": [person]})


def test_a_report_copied_from_the_email_passes():
    assert problems(report(), EMAIL) == []


@pytest.mark.parametrize("phone", ["0701740605", "070 174 0605", "(070) 174-06-05"])
def test_phone_spacing_does_not_matter(phone):
    assert problems(report(phone=phone), EMAIL) == []


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"phone": "070-174 06 06"}, "phone of Erik Holm is not in the email"),
        ({"phone": "070-174 06 0"}, "phone of Erik Holm is not in the email"),
        ({"phone": "0605"}, "wrong length"),
        ({"phone": None}, "phone of Erik Holm is missing"),
        ({"phone": "ask him"}, "wrong length"),
        ({"name": "Erik Holmberg"}, "name of recipient 1 'Erik Holmberg' is not in the email"),
        ({"name": "Erik Hol"}, "is not in the email"),
        ({"volunteer_id": "VOL01"}, "volunteer id 'VOL01' is not in the email"),
        ({"centre": None}, "centre is missing"),
        ({"met_on": "2025-02-15"}, "date for Erik Holm is not in the email"),
        ({"met_on": None}, "date for Erik Holm is missing"),
    ],
)
def test_anything_else_goes_to_a_person(changes, reason):
    found = problems(report(**changes), EMAIL)
    assert len(found) == 1 and reason in found[0]


def test_a_report_without_recipients_goes_to_a_person():
    empty = report().model_copy(update={"recipients": []})
    assert problems(empty, EMAIL) == ["no recipients"]


def test_a_date_after_the_email_was_sent_is_suspicious():
    early = Email("<1>", "", date(2025, 2, 1), TEXT)
    assert problems(report(), early) == ["date for Erik Holm is after the email was sent"]


def test_a_date_with_two_readings_goes_to_a_person():
    email = Email("<1>", "", date(2025, 3, 10), TEXT.replace("16 February 2025", "3/2/2025"))
    for reading in ("2025-02-03", "2025-03-02"):
        assert "day/month or month/day" in problems(report(met_on=reading), email)[0]


@pytest.mark.parametrize(
    "text",
    ["2025-02-16", "16/2/2025", "2/16/2025", "16.02.2025", "16 Feb 2025", "February 16th, 2025",
     "16 February", "Feb 16"],
)  # fmt: skip
def test_date_formats(text):
    assert find_dates(text, date(2025, 2, 17)) == ({date(2025, 2, 16)}, set())


@pytest.mark.parametrize("text", ["2025-02-31", "phone 070-174 06 05", "call me", "in Feb 2025"])
def test_not_dates(text):
    assert find_dates(text, date(2025, 2, 17)) == (set(), set())
