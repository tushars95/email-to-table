"""Read, extract, check and save each email."""

from collections import Counter
from collections.abc import Iterable

from .checks import problems
from .extract import ExtractionError, Extractor
from .mail import parse
from .store import Store


def run(messages: Iterable[bytes], extract: Extractor, store: Store) -> Counter:
    counts = Counter()
    for raw in messages:
        email = parse(raw)
        if store.done(email.message_id):
            counts["skipped"] += 1
            continue
        try:
            report = extract(email)
        except ExtractionError as error:
            store.save(email, "failed", str(error))
            counts["failed"] += 1
            continue
        reasons = problems(report, email)
        status = "review" if reasons else "ok"
        store.save(email, status, "; ".join(reasons), report)
        counts[status] += 1
    return counts
