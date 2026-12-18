# BigQuery PII masking

One table and one query, with three different results depending on who runs it.
Column-level masking with **policy tags + data policies** (Terraform), plus **Cloud DLP**
for PII hidden in free text.

> Portfolio demo by Vishul Chauhan. It recreates the layered PII controls I've used on
> banking data, using synthetic customers only.

```mermaid
flowchart LR
    F[customers.csv] --> D[Cloud DLP<br/>support_notes de-identified]
    D --> BQ[(BigQuery<br/>customers)]
    BQ --> R1[PII readers<br/>real values]
    BQ --> R2[Analysts<br/>masked values]
    BQ --> R3[Everyone else<br/>tagged columns denied]
```

## Who sees what

| Column | PII reader | Analyst (masked reader) | Masking rule |
|---|---|---|---|
| email | grace.rao5@example.com | XXXXX@example.com | `EMAIL_MASK` |
| phone | 555-295-2103 | *sha256 hash* (still joinable) | `SHA256` |
| date_of_birth | 1963-02-26 | 1963-01-01 | `DATE_YEAR_MASK` |
| government_id | 936-66-3659 | NULL | `ALWAYS_NULL` |
| account_number | 962459571177 | XXXXXXXX1177 | `LAST_FOUR_CHARACTERS` |
| support_notes | *cleaned before load* | *cleaned before load* | Cloud DLP |

Structured columns are masked **at query time**, so there's one copy of the data and no
masked views to maintain. Free text is different: an email can appear anywhere in a note,
so DLP rewrites it **before** load:

```text
Verified identity with SSN 967-46-2199 on the call.
-> Verified identity with SSN [US_SOCIAL_SECURITY_NUMBER] on the call.
```

## Try it without GCP

```bash
pip install -e ".[dev]"
python scripts/generate_sample_data.py
python -m pii_pipeline sample_data/customers.csv out.csv --preview   # regex stand-in for DLP
pytest -q
```

## Deploy

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # project, groups
terraform init && terraform apply
cd ..
python -m pii_pipeline sample_data/customers.csv customers_deid.csv --project <project>
bq load --source_format=CSV --skip_leading_rows=1 customers_pii.customers customers_deid.csv
```

Then run `sql/what_each_role_sees.sql` as each role.

## What Terraform creates

- Policy-tag taxonomy with fine-grained access control turned on
- One policy tag and one data policy per masking rule
- IAM: `categoryFineGrainedReader` for PII readers, `maskedReader` for analysts
- Partitioned `customers` table with tags applied per column
- DLP inspect and de-identify templates for free text

Adding a sensitive column = one line in `local.columns` with its tag.

**Stack:** BigQuery · Data Catalog policy tags · BigQuery data policies · Cloud DLP · Terraform · Python · GitHub Actions
