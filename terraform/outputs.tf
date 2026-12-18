output "table" {
  value = "${var.project_id}.${google_bigquery_dataset.pii.dataset_id}.${google_bigquery_table.customers.table_id}"
}

output "inspect_template" {
  value = google_data_loss_prevention_inspect_template.pii.id
}

output "deidentify_template" {
  value = google_data_loss_prevention_deidentify_template.free_text.id
}

output "policy_tags" {
  value = { for k, t in google_data_catalog_policy_tag.pii : k => t.name }
}
