import json

import httpx
import pytest
from groq import AuthenticationError, Groq

from email_to_table.extract import DEFAULT_MODEL, ExtractionError, GroqExtractor
from email_to_table.mail import Email
from email_to_table.models import REPORT_SCHEMA, Recipient, Report

EMAIL = Email("<1>", "Report", None, "Met Erik")
ANSWER = {
    "volunteer_name": "Asha Nair",
    "volunteer_id": None,
    "centre": "Uppsala",
    "recipients": [{"name": "Erik Holm", "phone": None, "met_on": "2025-02-16"}],
}


def extractor(content="", status=200, finish_reason="stop", seen=None) -> GroqExtractor:
    """A real Groq client whose network is replaced, so the request itself is tested too."""

    def reply(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(json.loads(request.content))
        choice = {
            "index": 0,
            "finish_reason": finish_reason,
            "message": {"role": "assistant", "content": content},
        }
        body = {"id": "1", "object": "chat.completion", "created": 1, "model": "m"}
        return httpx.Response(status, json={**body, "choices": [choice]})

    http = httpx.Client(transport=httpx.MockTransport(reply))
    return GroqExtractor(Groq(api_key="test", http_client=http, max_retries=0))


def test_reads_the_answer_and_sends_a_strict_schema():
    seen = []
    assert extractor(json.dumps(ANSWER), seen=seen)(EMAIL) == Report.model_validate(ANSWER)
    assert seen[0]["model"] == DEFAULT_MODEL
    assert seen[0]["response_format"]["json_schema"]["strict"] is True
    # The email goes in the user message, never into the instructions.
    assert "Met Erik" in seen[0]["messages"][1]["content"]
    assert "Met Erik" not in seen[0]["messages"][0]["content"]


@pytest.mark.parametrize(
    "case",
    [
        {"content": "not json"},
        {"content": json.dumps({**ANSWER, "extra": 1})},
        {"content": json.dumps(ANSWER), "finish_reason": "length"},
        {"status": 400},
    ],
)
def test_a_bad_answer_fails_only_this_email(case):
    with pytest.raises(ExtractionError):
        extractor(**case)(EMAIL)


def test_a_bad_key_stops_the_run():
    with pytest.raises(AuthenticationError):
        extractor(status=401)(EMAIL)


def test_schema_and_model_have_the_same_fields():
    person = REPORT_SCHEMA["properties"]["recipients"]["items"]
    assert REPORT_SCHEMA["required"] == list(Report.model_fields)
    assert person["required"] == list(Recipient.model_fields)
    assert REPORT_SCHEMA["additionalProperties"] is person["additionalProperties"] is False
