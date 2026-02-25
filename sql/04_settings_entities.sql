-- Settings entities: Business Units, Job Types, Tag Types, Forms (legacy + Forms 2.0)
-- Run 4a–4d with same tenant list. Replace (123, 456) with your _TENANT_ID list.

-- 4a Business Units
SELECT _TENANT_ID, _TENANT_NAME, ID, NAME, ACTIVE
FROM tenant_data.DBO.BUSINESSUNIT
WHERE _IS_DELETED = FALSE
  AND _TENANT_ID IN (123, 456)  -- replace with your tenant IDs
ORDER BY _TENANT_ID, NAME;

-- 4b Job Types
SELECT _TENANT_ID, _TENANT_NAME, ID, NAME, ACTIVE
FROM tenant_data.DBO.JOBTYPE
WHERE _IS_DELETED = FALSE
  AND _TENANT_ID IN (123, 456)
ORDER BY _TENANT_ID, NAME;

-- 4c Tag Types
SELECT _TENANT_ID, _TENANT_NAME, ID, NAME, ACTIVE
FROM tenant_data.DBO.TAGTYPE
WHERE _IS_DELETED = FALSE
  AND _TENANT_ID IN (123, 456)
ORDER BY _TENANT_ID, NAME;

-- 4d Forms: legacy (PDF) from DBO + Forms 2.0 from FAM
-- Legacy (PDF forms)
SELECT
  f._TENANT_ID,
  t._TENANT_NAME,
  f.ID AS FORM_ID,
  f.NAME AS FORM_NAME,
  'PDF form' AS FORM_TYPE,
  f.ACTIVE
FROM tenant_data.DBO.FORM f
JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = f._TENANT_ID
WHERE f._IS_DELETED = FALSE
  AND f._TENANT_ID IN (123, 456)
ORDER BY f._TENANT_ID, f.NAME;

-- Forms 2.0 (FAM) -- FAM.FORM may not have _IS_DELETED; filter by tenant only
SELECT
  f._TENANT_ID,
  t._TENANT_NAME,
  f.ID AS FORM_ID,
  f.NAME AS FORM_NAME,
  'Form 2.0' AS FORM_TYPE,
  f.ACTIVE
FROM tenant_data.FAM.FORM f
JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = f._TENANT_ID
WHERE f._TENANT_ID IN (123, 456)
ORDER BY f._TENANT_ID, f.NAME;
