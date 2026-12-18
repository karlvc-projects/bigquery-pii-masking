# Column-level PII protection in BigQuery:
#   policy tag on each sensitive column
#   -> data policy (masking rule) per tag
#   -> fine-grained reader role  = sees real values
#   -> masked reader role        = sees masked values
#   -> neither                   = query on that column is denied

locals {
  # One policy tag per masking behaviour. Columns pick a tag in local.columns.
  masking_rules = {
    email          = "EMAIL_MASK"           # jane.doe@example.com -> XXXXX@example.com
    account_number = "LAST_FOUR_CHARACTERS" # 4111222233334444     -> XXXXXXXXXXXX4444
    date_of_birth  = "DATE_YEAR_MASK"       # 1990-07-14           -> 1990-01-01
    government_id  = "ALWAYS_NULL"          # never shown to analysts
    phone          = "SHA256"               # stable hash: still joinable, not readable
  }

  columns = [
    { name = "customer_id", type = "STRING", mode = "REQUIRED", tag = null },
    { name = "full_name", type = "STRING", mode = "NULLABLE", tag = null },
    { name = "email", type = "STRING", mode = "NULLABLE", tag = "email" },
    { name = "phone", type = "STRING", mode = "NULLABLE", tag = "phone" },
    { name = "date_of_birth", type = "DATE", mode = "NULLABLE", tag = "date_of_birth" },
    { name = "government_id", type = "STRING", mode = "NULLABLE", tag = "government_id" },
    { name = "account_number", type = "STRING", mode = "NULLABLE", tag = "account_number" },
    { name = "state", type = "STRING", mode = "NULLABLE", tag = null },
    { name = "support_notes", type = "STRING", mode = "NULLABLE", tag = null }, # de-identified by DLP before load
    { name = "created_at", type = "TIMESTAMP", mode = "REQUIRED", tag = null },
  ]

  reader_bindings = {
    for pair in setproduct(keys(local.masking_rules), var.pii_readers) :
    "${pair[0]}|${pair[1]}" => { tag = pair[0], member = pair[1] }
  }
  masked_bindings = {
    for pair in setproduct(keys(local.masking_rules), var.analysts) :
    "${pair[0]}|${pair[1]}" => { tag = pair[0], member = pair[1] }
  }
}

# ---------------------------------------------------------------- taxonomy + tags

resource "google_data_catalog_taxonomy" "pii" {
  display_name           = "pii"
  description            = "Column-level PII classification for ${var.dataset_id}"
  region                 = var.location
  activated_policy_types = ["FINE_GRAINED_ACCESS_CONTROL"]
}

resource "google_data_catalog_policy_tag" "pii" {
  for_each     = local.masking_rules
  taxonomy     = google_data_catalog_taxonomy.pii.id
  display_name = each.key
  description  = "Masked with ${each.value} for analysts"
}

resource "google_bigquery_datapolicy_data_policy" "mask" {
  for_each         = local.masking_rules
  location         = var.location
  data_policy_id   = "mask_${each.key}"
  policy_tag       = google_data_catalog_policy_tag.pii[each.key].name
  data_policy_type = "DATA_MASKING_POLICY"

  data_masking_policy {
    predefined_expression = each.value
  }
}

# ---------------------------------------------------------------- who sees what

resource "google_data_catalog_policy_tag_iam_member" "pii_readers" {
  for_each   = local.reader_bindings
  policy_tag = google_data_catalog_policy_tag.pii[each.value.tag].name
  role       = "roles/datacatalog.categoryFineGrainedReader"
  member     = each.value.member
}

resource "google_bigquery_datapolicy_data_policy_iam_member" "masked_readers" {
  for_each       = local.masked_bindings
  project        = var.project_id
  location       = var.location
  data_policy_id = google_bigquery_datapolicy_data_policy.mask[each.value.tag].data_policy_id
  role           = "roles/bigquerydatapolicy.maskedReader"
  member         = each.value.member
}

resource "google_bigquery_dataset_iam_member" "viewers" {
  for_each   = toset(concat(var.pii_readers, var.analysts))
  dataset_id = google_bigquery_dataset.pii.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = each.value
}

# ---------------------------------------------------------------- dataset + table

resource "google_bigquery_dataset" "pii" {
  dataset_id  = var.dataset_id
  location    = var.location
  description = "Customer data with column-level masking (demo)."
}

resource "google_bigquery_table" "customers" {
  dataset_id          = google_bigquery_dataset.pii.dataset_id
  table_id            = "customers"
  deletion_protection = false # demo project; set true for real data

  time_partitioning {
    type  = "DAY"
    field = "created_at"
  }

  schema = jsonencode([
    for c in local.columns : merge(
      { name = c.name, type = c.type, mode = c.mode },
      c.tag == null ? {} : { policyTags = { names = [google_data_catalog_policy_tag.pii[c.tag].name] } }
    )
  ])
}

# ---------------------------------------------------------------- DLP for free text
# Structured columns are masked by policy tags. Free text (support notes) can hide PII
# anywhere in the string, so it is de-identified by Cloud DLP before it is loaded.

resource "google_data_loss_prevention_inspect_template" "pii" {
  parent       = "projects/${var.project_id}/locations/global"
  template_id  = "pii_inspect"
  display_name = "PII inspection"

  inspect_config {
    min_likelihood = "POSSIBLE"
    info_types { name = "EMAIL_ADDRESS" }
    info_types { name = "PHONE_NUMBER" }
    info_types { name = "US_SOCIAL_SECURITY_NUMBER" }
    info_types { name = "CREDIT_CARD_NUMBER" }
    info_types { name = "PERSON_NAME" }
  }
}

resource "google_data_loss_prevention_deidentify_template" "free_text" {
  parent       = "projects/${var.project_id}/locations/global"
  template_id  = "free_text_deid"
  display_name = "Replace PII in free text with its type"

  deidentify_config {
    info_type_transformations {
      transformations {
        primitive_transformation {
          replace_with_info_type_config = true
        }
      }
    }
  }
}
