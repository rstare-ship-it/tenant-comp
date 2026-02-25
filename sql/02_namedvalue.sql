-- NamedValue (UI/settings) comparison for 2+ tenants
-- Filters out technical/billing keys; focus on Settings-relevant keys.
-- Replace (123, 456) with your _TENANT_ID list.

SELECT
  n._TENANT_ID,
  t._TENANT_NAME,
  n.NAME,
  n.VALUE
FROM tenant_data.DBO.NAMEDVALUE n
JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = n._TENANT_ID
WHERE n._IS_DELETED = FALSE
  AND n._TENANT_ID IN (123, 456)   -- replace with your tenant IDs
  -- Exclude technical/billing
  AND n.NAME NOT LIKE 'IsImportInProgressKey:%'
  AND n.NAME NOT LIKE 'LastImportResultKey:%'
  AND n.NAME NOT LIKE 'Qbo.BatchExport%'
  AND n.NAME NOT LIKE 'PricebookMaxVersionForSupplier%'
  AND n.NAME NOT LIKE 'IdentityTicket_%'
  AND n.NAME NOT LIKE 'PingGpsTask.%'
  AND n.NAME NOT LIKE 'StandaloneDataMigration.%'
  AND n.NAME NOT LIKE 'IbsBookingLastSync.%'
  AND n.NAME NOT LIKE '%BlobStorageAccountName%'
  AND n.NAME NOT LIKE '%BlobStorageContainerName%'
  AND n.NAME NOT LIKE '%DatabaseMirror%'
  AND n.NAME NOT LIKE '%BakBackupDestinationServer%'
  AND n.NAME NOT LIKE '%EntityExportToCsvAzureConnectionString%'
  AND n.NAME NOT LIKE '%PaymentsServiceOrganizationGuid%'
  AND n.NAME NOT LIKE '%CohortId%'
  AND n.NAME NOT LIKE '%AllowOnboardingNamedValueMigration%'
  AND n.NAME NOT LIKE '%AllowOnboardingBlobMigration%'
  -- Settings-related keys (broad list; add more prefixes as needed)
  AND (
    n.NAME LIKE '%.Settings'
    OR n.NAME LIKE 'FormEmail.%'
    OR n.NAME LIKE 'DispatchPro.%'
    OR n.NAME LIKE 'CapacityPlanning.%'
    OR n.NAME LIKE 'Membership%'
    OR n.NAME LIKE 'PayPeriod%'
    OR n.NAME LIKE 'Invoice_Print:%'
    OR n.NAME LIKE 'Mobile:%'
    OR n.NAME LIKE 'Forms:%'
    OR n.NAME LIKE 'Online_Booking:%'
    OR n.NAME LIKE 'Follow_ups:%'
    OR n.NAME LIKE 'Invoicing:%'
    OR n.NAME LIKE 'Dispatching:%'
    OR n.NAME LIKE 'Telecom:%'
    OR n.NAME LIKE 'Settings:%'
    OR n.NAME LIKE 'Reports:%'
    OR n.NAME LIKE 'Dashboard:%'
    OR n.NAME LIKE 'Email:%'
    OR n.NAME LIKE 'Backups:%'
    OR n.NAME LIKE 'Config:%'
    OR n.NAME LIKE 'Inventory.%'
    OR n.NAME LIKE 'Billing.%'
    OR n.NAME LIKE 'Accounting.%'
    OR n.NAME LIKE 'Dispatch.%'
    OR n.NAME LIKE 'AppointmentPlugin.%'
    OR n.NAME LIKE 'BookingJobs.%'
    OR n.NAME LIKE 'BookingConfirmation.%'
    OR n.NAME LIKE 'BusinessHours%'
    OR n.NAME LIKE 'ChatCenter.%'
    OR n.NAME LIKE 'CreditCardOnlinePayments%'
    OR n.NAME LIKE 'AchOnlinePayments%'
    OR n.NAME LIKE 'PayByBankOnlinePayments%'
    OR n.NAME LIKE 'OnlinePaymentsLink%'
    OR n.NAME LIKE 'Marketing.%'
    OR n.NAME LIKE 'Dialpad.%'
    OR n.NAME LIKE 'TimeSlot.%'
    OR n.NAME LIKE 'TaskManagement%'
    OR n.NAME LIKE 'Onboarder%'
    OR n.NAME LIKE 'OnboardingWizard.%'
    OR n.NAME LIKE 'Onboarding.%'
    OR n.NAME IN ('TimeZone', 'DW_TIMEZONE', 'Countries', 'Culture', 'MembershipRenewalMonths', 'PayPeriodLockDelayInDays', 'Configuration', 'InventoryConfiguration', 'DefaultSmsNumber', 'DefaultMmsNumber', 'GpsAppSettings', 'DispatchBiosAppSettings', 'CustomerPortalLegalAgreement', 'ChatCenterLegalAgreement', 'BatchingConfiguration', 'WorkingDays', 'AbsorbSyncEnabled')
  )
ORDER BY t._TENANT_NAME, n.NAME;
