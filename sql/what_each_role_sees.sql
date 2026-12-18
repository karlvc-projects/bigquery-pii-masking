-- Same query, three different results, depending on who runs it.
-- Masking happens inside BigQuery at query time; there is one copy of the data.

SELECT customer_id, email, phone, date_of_birth, government_id, account_number
FROM `my-demo-project.customers_pii.customers`
WHERE customer_id = 'C00005';

-- 1) pii_readers (roles/datacatalog.categoryFineGrainedReader): real values
--    C00005 | grace.rao5@example.com | 555-295-2103 | 1963-02-26 | 936-66-3659 | 962459571177
--
-- 2) analysts (roles/bigquerydatapolicy.maskedReader): masked values
--    C00005 | XXXXX@example.com | <sha256 hash> | 1963-01-01 | NULL | XXXXXXXX1177
--    phone is a stable hash, so analysts can still COUNT(DISTINCT phone) or join on it.
--
-- 3) anyone else with dataset access but neither role:
--    Access Denied: ... the user does not have permission to access policy tag ...
--    Querying only untagged columns (customer_id, state, created_at) still works.


-- Load the de-identified file (support_notes already cleaned by DLP):
-- bq load --source_format=CSV --skip_leading_rows=1 \
--   customers_pii.customers ./customers_deid.csv
