"""Write the results to Excel: one sheet to use, one sheet to look at."""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from .models import Recipient
from .store import Store

COLUMNS = ["Volunteer", "Volunteer ID", "Centre", "Recipient", "Phone", "Date"]


def _add(sheet, values: list) -> None:
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        # Email text is untrusted. Without this, "=HYPERLINK(...)" would become a live formula.
        if cell.data_type == "f":
            cell.data_type = "s"


def write(store: Store, path: Path) -> None:
    book = Workbook()
    good = book.active
    good.title = "Reports"
    review = book.create_sheet("Needs review")
    good.append(COLUMNS)
    review.append(["Email subject", "Why", *COLUMNS])
    for status, subject, reason, report in store.rows():
        people = (report and report.recipients) or [Recipient(name=None, phone=None, met_on=None)]
        for person in people:
            volunteer = (
                [report.volunteer_name, report.volunteer_id, report.centre]
                if report
                else [None] * 3
            )
            values = [*volunteer, person.name, person.phone, person.met_on]
            if status == "ok":
                _add(good, values)
            else:
                _add(review, [subject, reason, *values])
    for sheet in book:
        sheet.freeze_panes = "A2"
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for column in sheet.columns:
            longest = max(len(str(cell.value or "")) for cell in column)
            sheet.column_dimensions[column[0].column_letter].width = min(longest + 2, 60)
    book.save(path)
