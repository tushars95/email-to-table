from pathlib import Path

import pytest
from openpyxl import load_workbook

from email_to_table import cli, export
from email_to_table.extract import ExtractionError, RulesExtractor
from email_to_table.mail import from_folder, parse
from email_to_table.pipeline import run
from email_to_table.store import Store
from evals.run import evaluate, load

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture
def store():
    store = Store(":memory:")
    yield store
    store.close()


def test_one_bad_email_does_not_lose_the_others_and_is_tried_again(store):
    broken = True

    def extract(email):
        if broken and email.subject == "Report week 7":
            raise ExtractionError("no luck")
        return RulesExtractor()(email)

    first = run(from_folder(SAMPLES), extract, store)
    assert first["failed"] == 1 and first["ok"] > 0
    broken = False
    second = run(from_folder(SAMPLES), extract, store)
    assert second["ok"] == 1 and second["skipped"] == 11 and second["failed"] == 0


def test_an_outage_keeps_what_was_finished(store):
    calls = 0

    def extract(email):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise ConnectionError("down")
        return RulesExtractor()(email)

    with pytest.raises(ConnectionError):
        run(from_folder(SAMPLES), extract, store)
    assert len(store.rows()) == 2


def test_text_from_an_email_never_becomes_a_formula(store, tmp_path):
    raw = (
        b"Message-ID: <x>\nSubject: r\nDate: Mon, 17 Feb 2025 09:00:00 +0000\n\n"
        b"Volunteer: =1+1\nID: V1\nCentre: Lund\nMet: Ida Frost, 070-174 06 65, 2025-02-13\n"
    )
    run([raw], RulesExtractor(), store)
    export.write(store, tmp_path / "out.xlsx")
    cell = load_workbook(tmp_path / "out.xlsx")["Reports"]["A2"]
    assert (cell.value, cell.data_type) == ("=1+1", "s")


def test_command_line_end_to_end(tmp_path, capsys):
    args = ["--folder", str(SAMPLES), "--extractor", "rules"]
    args += ["--db", str(tmp_path / "a.db"), "--out", str(tmp_path / "a.xlsx")]
    cli.main(args)
    assert "4 ready, 8 need a person, 0 failed, 0 done before" in capsys.readouterr().out
    book = load_workbook(tmp_path / "a.xlsx")
    assert [row[3].value for row in book["Reports"].iter_rows(min_row=2)] == [
        "Erik Holm", "Sara Lind", "Omar Said", "Li Chen", "Eva Ros", "Ida Frost",
    ]  # fmt: skip
    assert book["Needs review"].max_row == 9
    cli.main(args)
    assert "12 done before" in capsys.readouterr().out


def test_a_missing_key_is_explained(monkeypatch, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="GROQ_API_KEY"):
        cli.main(["--folder", str(SAMPLES), "--db", str(tmp_path / "a.db")])


def test_the_evaluation_can_tell_good_from_bad():
    answers = {parse(raw).message_id: answer for raw, answer in load().values()}
    perfect, _ = evaluate(lambda email: answers[email.message_id])
    assert perfect["read correctly"] == 12
    assert perfect["accepted but wrong"] == perfect["sent to a person without need"] == 0

    def swaps_the_number(email):
        """Uses a number that is in the email, but belongs to someone else."""
        report = answers[email.message_id].model_copy(deep=True)
        if email.subject == "Met one person":
            report.recipients[0].phone = "070-174 06 73"
        return report

    assert evaluate(swaps_the_number)[0]["accepted but wrong"] == 1
