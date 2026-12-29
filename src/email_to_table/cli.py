"""Command line: read emails, then write the spreadsheet."""

import argparse
import os
import sys
from imaplib import IMAP4
from pathlib import Path

from groq import GroqError

from . import export, mail
from .extract import DEFAULT_MODEL, GroqExtractor, RulesExtractor
from .pipeline import run
from .store import Store


def _setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Set {name} first. See the README.")
    return value


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="email-to-table", description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--folder", type=Path, help="folder of .eml files")
    source.add_argument("--mailbox", help="IMAP mailbox or Gmail label to read, such as Reports")
    parser.add_argument("--extractor", choices=["groq", "rules"], default="groq")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--db", type=Path, default=Path("reports.db"))
    parser.add_argument("--out", type=Path, default=Path("reports.xlsx"))
    args = parser.parse_args(argv)

    if args.folder:
        if not args.folder.is_dir():
            raise SystemExit(f"There is no folder called {args.folder}")
        messages = mail.from_folder(args.folder)
    else:
        messages = mail.from_imap(
            os.environ.get("IMAP_HOST", "imap.gmail.com"),
            _setting("IMAP_USER"),
            _setting("IMAP_PASSWORD"),
            args.mailbox,
        )
    if args.extractor == "groq":
        _setting("GROQ_API_KEY")
        extract = GroqExtractor(model=args.model)
    else:
        extract = RulesExtractor()

    store = Store(args.db)
    stopped = None
    try:
        counts = run(messages, extract, store)
        print(
            f"{counts['ok']} ready, {counts['review']} need a person, "
            f"{counts['failed']} failed, {counts['skipped']} done before"
        )
    except (GroqError, OSError, IMAP4.error, mail.MailboxError) as error:
        stopped = error
    try:
        # What was finished before a stop is saved, so it still belongs in the file.
        export.write(store, args.out)
        print(f"Wrote {args.out}")
    finally:
        store.close()
    if stopped:
        print(f"Stopped early: {stopped}\nRun it again to continue.", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
