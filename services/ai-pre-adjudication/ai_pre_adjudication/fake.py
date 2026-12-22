"""Prepared answers for the files in tests/samples/, found by their SHA-256. Free, and the same every time.

scripts/generate_sample_documents.py writes fake_answers.json together with the samples.
"""

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from ai_pre_adjudication.documents import Document
from ai_pre_adjudication.facts import Reading, Seen

ANSWERS: dict[str, dict[str, Any]] = json.loads(Path(__file__).with_name("fake_answers.json").read_text("utf-8"))


def _nothing(confidence: float, notes: str) -> Seen:
    return Seen(
        invoice_count=0,
        provider_name=None,
        service_date=None,
        line_items=[],
        invoice_total=None,
        currency=None,
        suspicious_content=False,
        confidence=confidence,
        notes=notes,
    )


class FakeReader:
    model = "fake"
    prompt_version = "none"

    async def read(self, claim_type: str, documents: list[Document], deadline: float) -> Reading:
        return Reading(self._look_up(documents))

    def _look_up(self, documents: list[Document]) -> Seen:
        known = {key: ANSWERS.get(key) for key in (sha256(d.data).hexdigest() for d in documents)}
        if None in known.values():
            return _nothing(0, "The fake reader knows only the sample files, and this is another one.")
        invoices = [Seen.model_validate(answer["seen"]) for answer in known.values() if answer and answer["seen"]]
        if not invoices:
            return _nothing(0.95, "There is no invoice.")
        return invoices[0].model_copy(update={"invoice_count": len(invoices)})
