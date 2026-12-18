"""Offline PREVIEW of DLP-style replacement, for running the demo without GCP.

This is a handful of regexes, not a PII detector. Real runs use Cloud DLP (pii_pipeline.dlp).
"""

from __future__ import annotations

import re
from types import SimpleNamespace

PATTERNS = [
    ("EMAIL_ADDRESS", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("US_SOCIAL_SECURITY_NUMBER", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("CREDIT_CARD_NUMBER", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("PHONE_NUMBER", re.compile(r"(?:\+1[ -]?)?\(?\d{3}\)?[ -]?\d{3}-\d{4}\b")),
]


def redact(text: str) -> str:
    for info_type, pattern in PATTERNS:
        text = pattern.sub(f"[{info_type}]", text)
    return text


class PreviewDlpClient:
    """Mimics DlpServiceClient.deidentify_content for one-column tables."""

    def deidentify_content(self, request: dict):
        rows = request["item"]["table"]["rows"]
        out = [
            SimpleNamespace(values=[SimpleNamespace(string_value=redact(r["values"][0]["string_value"]))])
            for r in rows
        ]
        return SimpleNamespace(item=SimpleNamespace(table=SimpleNamespace(rows=out)))
