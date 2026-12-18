"""Static checks on the Terraform (CI also runs `terraform validate`)."""

from pathlib import Path

import hcl2

TF = Path(__file__).resolve().parents[1] / "terraform"
VALID_MASKS = {
    "SHA256",
    "ALWAYS_NULL",
    "DEFAULT_MASKING_VALUE",
    "LAST_FOUR_CHARACTERS",
    "FIRST_FOUR_CHARACTERS",
    "EMAIL_MASK",
    "DATE_YEAR_MASK",
}


def _unquote(value):
    """python-hcl2 >= 5 keeps string quotes and quotes block labels; normalise both."""
    if isinstance(value, str):
        return value[1:-1] if len(value) >= 2 and value[0] == value[-1] == '"' else value
    if isinstance(value, list):
        return [_unquote(v) for v in value]
    if isinstance(value, dict):
        return {_unquote(k): _unquote(v) for k, v in value.items()}
    return value


def _main():
    return _unquote(hcl2.load((TF / "main.tf").open()))


def _locals():
    merged = {}
    for block in _main()["locals"]:
        merged.update(block)
    return merged


def test_every_masking_rule_is_a_valid_predefined_expression():
    assert set(_locals()["masking_rules"].values()) <= VALID_MASKS


def test_every_tagged_column_has_a_masking_rule_and_vice_versa():
    rules = set(_locals()["masking_rules"])
    tagged = {c["tag"] for c in _locals()["columns"] if c["tag"] not in (None, "null")}
    assert tagged == rules


def test_free_text_column_is_not_policy_tagged():
    # support_notes is cleaned by DLP before load instead
    notes = next(c for c in _locals()["columns"] if c["name"] == "support_notes")
    assert notes["tag"] in (None, "null")


def test_taxonomy_enforces_fine_grained_access():
    taxonomy = next(r for r in _main()["resource"] if "google_data_catalog_taxonomy" in r)
    body = taxonomy["google_data_catalog_taxonomy"]["pii"]
    assert body["activated_policy_types"] == ["FINE_GRAINED_ACCESS_CONTROL"]
