variable "project_id" {
  description = "GCP project that holds the dataset, taxonomy and DLP templates."
  type        = string
}

variable "region" {
  description = "Default region for the provider."
  type        = string
  default     = "us-central1"
}

variable "location" {
  description = "BigQuery dataset location. Policy tags and data policies must live in the same location."
  type        = string
  default     = "us"
}

variable "dataset_id" {
  type    = string
  default = "customers_pii"
}

variable "pii_readers" {
  description = "Members who see real values, e.g. [\"group:fraud-ops@example.com\"]."
  type        = list(string)
  default     = []
}

variable "analysts" {
  description = "Members who can query the table but only see masked values."
  type        = list(string)
  default     = []
}
