"""Cloud DLP de-identification for free-text columns, batched.

Structured PII columns (email, phone, account number...) stay as-is in the file and are
masked at query time by BigQuery policy tags. Free text is different: a support note can
contain an email or card number anywhere, so those columns go through DLP *before* load.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

# DLP caps a content request at 0.5 MB; 500 short notes per call stays well under it.
DEFAULT_BATCH_ROWS = 500


class DlpClient(Protocol):
    def deidentify_content(self, request: dict) -> Any: ...


@dataclass(frozen=True)
class Templates:
    parent: str  # "projects/<project>/locations/global"
    inspect: str  # full template name
    deidentify: str  # full template name


def build_table_item(column: str, values: Sequence[str | None]) -> dict:
    """DLP `ContentItem` holding a one-column table."""
    return {
        "table": {
            "headers": [{"name": column}],
            "rows": [{"values": [{"string_value": v or ""}]} for v in values],
        }
    }


def build_request(templates: Templates, column: str, values: Sequence[str | None]) -> dict:
    return {
        "parent": templates.parent,
        "inspect_template_name": templates.inspect,
        "deidentify_template_name": templates.deidentify,
        "item": build_table_item(column, values),
    }


def _batches(items: Sequence[dict], size: int) -> Iterator[Sequence[dict]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _values_from_response(response: Any) -> list[str]:
    rows = response.item.table.rows
    return [row.values[0].string_value for row in rows]


def deidentify_columns(
    rows: list[dict],
    columns: Sequence[str],
    client: DlpClient,
    templates: Templates,
    batch_rows: int = DEFAULT_BATCH_ROWS,
) -> list[dict]:
    """Return copies of `rows` with each of `columns` passed through DLP.

    Order is preserved and every batch is checked: if DLP returns a different number of
    rows than it was sent, we stop instead of shifting notes onto the wrong customers.
    """
    if batch_rows <= 0:
        raise ValueError("batch_rows must be positive")

    out = [dict(r) for r in rows]
    for column in columns:
        for batch in _batches(out, batch_rows):
            originals = [r.get(column) for r in batch]
            response = client.deidentify_content(request=build_request(templates, column, originals))
            cleaned = _values_from_response(response)
            if len(cleaned) != len(batch):
                raise RuntimeError(
                    f"DLP returned {len(cleaned)} rows for a batch of {len(batch)} ({column}); aborting"
                )
            for row, original, value in zip(batch, originals, cleaned, strict=True):
                row[column] = None if original is None else value
    return out


def make_client():  # pragma: no cover - needs GCP credentials
    from google.cloud import dlp_v2

    return dlp_v2.DlpServiceClient()
