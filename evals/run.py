"""Compare an extractor with hand-written answers for the emails in samples/.

python -m evals.run                      # the rules baseline, free and offline
python -m evals.run --extractor groq     # calls the Groq API, needs GROQ_API_KEY
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from email_to_table.checks import problems
from email_to_table.extract import DEFAULT_MODEL, ExtractionError, GroqExtractor, RulesExtractor
from email_to_table.mail import parse
from email_to_table.models import Report

ROOT = Path(__file__).parent.parent


def load() -> dict[str, tuple[bytes, Report]]:
    expected = json.loads((ROOT / "evals/expected.json").read_text(encoding="utf-8"))
    return {
        name: ((ROOT / f"samples/{name}.eml").read_bytes(), Report.model_validate(answer))
        for name, answer in expected.items()
    }


def comparable(report: Report) -> dict:
    """Ignore differences that do not matter: letter case, phone spacing, order of people."""
    data = json.loads(report.model_dump_json().lower())
    for person in data["recipients"]:
        person["phone"] = re.sub(r"\D", "", person["phone"] or "")
    data["recipients"].sort(key=lambda person: (person["name"] or "", person["phone"]))
    return data


def evaluate(extract) -> tuple[Counter, list[str]]:
    counts, lines = Counter(), []
    for name, (raw, expected) in load().items():
        email = parse(raw)
        should_pass = not problems(expected, email)
        try:
            report = extract(email)
        except ExtractionError as error:
            counts["to a person"] += 1
            lines.append(f"{name:26} failed: {error}")
            continue
        correct = comparable(report) == comparable(expected)
        accepted = not problems(report, email)
        counts["read correctly"] += correct
        counts["accepted"] += accepted
        counts["to a person"] += not accepted
        counts["accepted but wrong"] += accepted and not correct
        counts["sent to a person without need"] += should_pass and not accepted
        lines.append(
            f"{name:26} {'correct' if correct else 'wrong':8}"
            f"{'accepted' if accepted else 'to a person'}"
        )
    return counts, lines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--extractor", choices=["rules", "groq"], default="rules")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    extract = RulesExtractor() if args.extractor == "rules" else GroqExtractor(model=args.model)
    counts, lines = evaluate(extract)
    print("\n".join(lines), f"\n{len(lines)} emails")
    for label in [
        "read correctly",
        "accepted",
        "accepted but wrong",
        "to a person",
        "sent to a person without need",
    ]:
        print(f"{label:32}{counts[label]}")


if __name__ == "__main__":
    main()
