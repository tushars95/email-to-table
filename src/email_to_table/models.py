"""The data taken from one email."""

from datetime import date

from pydantic import BaseModel, ConfigDict


class Recipient(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None
    phone: str | None
    met_on: date | None


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    volunteer_name: str | None
    volunteer_id: str | None
    centre: str | None
    recipients: list[Recipient]


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_TEXT = {"type": ["string", "null"]}

# Written by hand because strict mode accepts only part of JSON Schema.
# A test checks that it has the same fields as Report.
REPORT_SCHEMA = _object(
    {
        "volunteer_name": _TEXT,
        "volunteer_id": _TEXT,
        "centre": _TEXT,
        "recipients": {
            "type": "array",
            "items": _object({"name": _TEXT, "phone": _TEXT, "met_on": _TEXT}),
        },
    }
)
