from types import SimpleNamespace

import pytest

from pii_pipeline.__main__ import main
from pii_pipeline.dlp import Templates, build_request, deidentify_columns
from pii_pipeline.preview import PreviewDlpClient, redact

T = Templates("projects/p/locations/global", "projects/p/locations/global/inspectTemplates/i", "d")


class RecordingClient(PreviewDlpClient):
    def __init__(self):
        self.requests = []

    def deidentify_content(self, request):
        self.requests.append(request)
        return super().deidentify_content(request)


def test_request_shape_matches_dlp_api():
    req = build_request(T, "notes", ["a", None])
    assert req["parent"] == T.parent
    assert req["inspect_template_name"].endswith("/inspectTemplates/i")
    table = req["item"]["table"]
    assert table["headers"] == [{"name": "notes"}]
    assert [r["values"][0]["string_value"] for r in table["rows"]] == ["a", ""]


def test_batches_preserve_order_and_only_touch_requested_columns():
    rows = [
        {"id": str(i), "notes": f"mail user{i}@example.com", "email": f"u{i}@example.com"} for i in range(7)
    ]
    client = RecordingClient()
    out = deidentify_columns(rows, ["notes"], client, T, batch_rows=3)

    assert len(client.requests) == 3  # 3 + 3 + 1
    assert [r["id"] for r in out] == [str(i) for i in range(7)]
    assert all(r["notes"] == "mail [EMAIL_ADDRESS]" for r in out)
    assert out[0]["email"] == "u0@example.com"  # structured column untouched: policy tags mask it
    assert rows[0]["notes"].startswith("mail user0")  # input not mutated


def test_null_stays_null():
    out = deidentify_columns([{"notes": None}], ["notes"], PreviewDlpClient(), T)
    assert out[0]["notes"] is None


def test_row_count_mismatch_aborts():
    class DroppingClient:
        def deidentify_content(self, request):
            row = SimpleNamespace(values=[SimpleNamespace(string_value="x")])
            return SimpleNamespace(item=SimpleNamespace(table=SimpleNamespace(rows=[row])))

    with pytest.raises(RuntimeError, match="returned 1 rows for a batch of 2"):
        deidentify_columns([{"n": "a"}, {"n": "b"}], ["n"], DroppingClient(), T)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("email me at jo.ann+x@mail.example.co.uk.", "email me at [EMAIL_ADDRESS]."),
        ("SSN 967-46-2199 verified", "SSN [US_SOCIAL_SECURITY_NUMBER] verified"),
        ("card 4000 1234 5678 9010", "card [CREDIT_CARD_NUMBER]"),
        ("call (555) 882-6343", "call [PHONE_NUMBER]"),
        ("no pii here", "no pii here"),
    ],
)
def test_preview_redaction(text, expected):
    assert redact(text) == expected


def test_cli_preview(tmp_path):
    src = tmp_path / "in.csv"
    src.write_text("customer_id,support_notes\nC1,reach me at a@b.com\n")
    dst = tmp_path / "out.csv"
    assert main([str(src), str(dst), "--preview"]) == 0
    assert "reach me at [EMAIL_ADDRESS]" in dst.read_text()
