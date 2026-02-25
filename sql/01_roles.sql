-- Role permissions comparison for 2+ tenants
-- Replace (123, 456) with your _TENANT_ID list, or use tenant names in the second query.

SELECT
  r._TENANT_ID,
  t._TENANT_NAME,
  r.ID AS ROLE_ID,
  r.NAME AS ROLE_NAME,
  r.BUILTINROLE,
  r.ACTIVE,
  r.PERMISSIONSDATA
FROM tenant_data.DBO.USERROLE r
JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = r._TENANT_ID
WHERE r._IS_DELETED = FALSE
  AND r._TENANT_ID IN (123, 456)   -- replace with your tenant IDs
ORDER BY t._TENANT_NAME, r.NAME;
