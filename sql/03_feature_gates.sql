-- Feature gates comparison for 2+ tenants (full list from FEATURE_GATE_RAW).
-- Long format: one row per tenant per gate (FG_NAME, FG_VALUE). Avoids the limited column set in FEATURE_GATE.
-- Replace (123, 456) with your _TENANT_ID list.

SELECT
  r._TENANT_ID,
  t._TENANT_NAME,
  r.FG_NAME,
  r.FG_VALUE,
  r.CATEGORY,
  r.TITLE
FROM tenant_data.FEATURE_GATE.FEATURE_GATE_RAW r
JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = r._TENANT_ID
WHERE r._TENANT_ID IN (123, 456)
  AND (r.OBSOLETE IS NULL OR r.OBSOLETE = FALSE)
ORDER BY r._TENANT_ID, r.CATEGORY, r.FG_NAME
LIMIT 10000;
