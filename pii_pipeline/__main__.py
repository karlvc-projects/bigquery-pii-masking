"""De-identify the free-text columns of a CSV before loading it to BigQuery.

# offline preview (regex stand-in for DLP)
python -m pii_pipeline sample_data/customers.csv out.csv --preview

# real Cloud DLP, using the templates created by Terraform
python -m pii_pipeline in.csv out.csv --project my-project
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from pii_pipeline.dlp import Templates, deidentify_columns, make_client
from pii_pipeline.preview import PreviewDlpClient

FREE_TEXT_COLUMNS = ["support_notes"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pii_pipeline")
    p.add_argument("src", type=Path)
    p.add_argument("dst", type=Path)
    p.add_argument("--columns", nargs="+", default=FREE_TEXT_COLUMNS)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true", help="offline regex stand-in, no GCP")
    mode.add_argument("--project", help="GCP project with the DLP templates")
    args = p.parse_args(argv)

    with args.src.open(newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    missing = [c for c in args.columns if c not in fieldnames]
    if missing:
        p.error(f"column(s) not in file: {', '.join(missing)}")

    if args.preview:
        client, templates = PreviewDlpClient(), Templates("preview", "preview", "preview")
    else:
        base = f"projects/{args.project}/locations/global"
        client = make_client()
        templates = Templates(
            base, f"{base}/inspectTemplates/pii_inspect", f"{base}/deidentifyTemplates/free_text_deid"
        )

    cleaned = deidentify_columns(rows, args.columns, client, templates)
    with args.dst.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(cleaned)
    print(f"de-identified {len(cleaned)} rows ({', '.join(args.columns)}) -> {args.dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
