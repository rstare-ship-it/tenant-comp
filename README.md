# Tenant Comparison Tool

Compare two or more ServiceTitan tenants across **UI/settings (NamedValue)**, **feature gates**, and **settings entities** (business units, job types, tag types, forms). Output is a single HTML report with side-by-side comparison and **actionable recommendations** (e.g. “Enable feature gate Y in Tenant A”, “Set NamedValue X to match template”).

## What gets compared

| Area | Source | Notes |
|------|--------|--------|
| **NamedValue (UI settings)** | `tenant_data.DBO.NAMEDVALUE` | Settings-relevant keys only; billing/technical keys excluded |
| **Feature gates** | `tenant_data.FEATURE_GATE.FEATURE_GATE_RAW` | Full list: one row per tenant per gate (FG_NAME, FG_VALUE). Internal/billing gates excluded via config |
| **Business units** | `tenant_data.DBO.BUSINESSUNIT` | Counts and names |
| **Job types** | `tenant_data.DBO.JOBTYPE` | Counts and names |
| **Tag types** | `tenant_data.DBO.TAGTYPE` | Counts and names |
| **Forms** | `tenant_data.DBO.FORM` (PDF) + `tenant_data.FAM.FORM` (Forms 2.0) | Counts and types |

Settings URLs in the app align with **https://go.servicetitan.com/#/Settings** and its children (Business Units, Job Types, Tag Types, Forms, etc.); see `app-master/Clients/Web/packages/desktop-legacy/src/Scripts/App/Settings.js` for section names.

## Quick start (MCP – no input)

1. **Ask the agent** (in Cursor): *“Generate the tenant comparison report”* or *“Run tenant comparison via MCP”*.  
   The agent will run the Snowflake MCP queries for two tenants (or ones you specify), write results into `tenant-comparison/data/`, and generate the HTML report.

2. **Open the report** in your browser:  
   **`tenant-comparison/tenant_comparison_report.html`**

To refresh with different tenants or latest data, ask again; the agent will re-run MCP and overwrite the data, then regenerate the report.

---

## Mass pull without running SQL manually

Use **`pull_data.py`** to pull all comparison data from Snowflake in one go (no copy-paste of SQL or results).

1. **Install the Snowflake connector** (if needed):
   ```bash
   pip install -r tenant-comparison/requirements.txt
   ```

2. **Set Snowflake credentials** (env vars):
   - `SNOWFLAKE_ACCOUNT` (required)
   - `SNOWFLAKE_USER` (required)
   - **Password auth:** `SNOWFLAKE_PASSWORD` (required)
   - **Okta SSO:** set `SNOWFLAKE_AUTHENTICATOR=externalbrowser` (no password; a browser will open to log in via Okta)
   - Optional: `SNOWFLAKE_ROLE`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA`

3. **Run with your tenant IDs**:
   ```bash
   cd tenant-comparison
   TENANT_IDS=374480134,483125798 python3 pull_data.py
   ```
   Or: `python3 pull_data.py 374480134 483125798`

   **Okta example:**
   ```bash
   export SNOWFLAKE_ACCOUNT=your_account
   export SNOWFLAKE_USER=your_user
   export SNOWFLAKE_AUTHENTICATOR=externalbrowser
   TENANT_IDS=374480134,483125798 python3 pull_data.py
   ```

The script runs the comparison queries (namedvalue, feature gates, business units, job types, tag types, forms), writes `data/*.json`, merges PDF + Form 2.0 forms, and generates `tenant_comparison_report.html`.

---

## Manual flow (run SQL yourself)

1. **Run SQL in Snowflake** (or via Cursor Snowflake MCP) for the tenants you want to compare.  
   Replace `(123, 456)` in the SQL files with your `_TENANT_ID` list.

   - `sql/02_namedvalue.sql` – NamedValue (filtered for Settings-relevant keys)  
   - `sql/03_feature_gates.sql` – feature gates (FEATURE_GATE_RAW)  
   - Inline in `pull_data.py`: business units, job types, tag types, forms (DBO + FAM)  

2. **Save each MCP result** into `tenant-comparison/data/` as:  
   `namedvalue.json`, `feature_gates.json`, `business_units.json`, `job_types.json`, `tag_types.json`, `forms.json`  
   (each file = full MCP `result_set` JSON), or a single `combined.json` with those keys.

3. **Generate the report:**

   ```bash
   cd tenant-comparison
   python3 run_mcp_and_generate.py
   ```

   Or with the generator directly:

   ```bash
   cd tenant-comparison/report_generator
   python3 generate_report.py --input ../data/combined.json --output ../tenant_comparison_report.html
   ```

4. **Open `tenant_comparison_report.html`** in a browser. Use the **Actionable summary** at the top and the expandable tables for detail.

## Config (what to exclude)

- **`config/namedvalue_filter.json`** – Exclude patterns for NamedValue keys (billing/technical). The SQL in `02_namedvalue.sql` already applies a similar filter; this file documents and extends the logic for the report if you add more keys later.
- **`config/feature_gate_filter.json`** – `exclude_patterns` for feature gate keys that should not appear in the comparison (internal/billing/technical). The report generator uses this to hide those columns.

You can pass a custom exclude list for feature gates:

```bash
python3 generate_report.py --input data.json --exclude-fg path/to/feature_gate_filter.json --output report.html
```

## Optional data to pull

The tool currently compares: roles, NamedValue, feature gates, business units, job types, tag types, and forms. To extend the report, you can add more entity types; a good reference is the **Tenant Comparison** script (e.g. in `Tenant Comparison/tenant_compare.py`), which also pulls:

- Campaign Categories  
- Equipment Types  
- Call Reasons  
- Payment Types / Payment Terms  
- Timesheet Codes  
- Project Labels  
- GL Accounts  

Adding these would require new SQL queries in `pull_data.py`, new JSON outputs under `data/`, and new entity tables in the report generator (same pattern as Business Units / Job Types / Tag Types / Forms).

## SQL notes

- All tenant data is in **`tenant_data`** (see [snowflake-tenant-data](.cursor/skills/snowflake-tenant-data)).  
- **`tenant_data.DBO`** for NAMEDVALUE, USERROLE, BUSINESSUNIT, JOBTYPE, TAGTYPE, FORM.  
- **`tenant_data.FEATURE_GATE.FEATURE_GATE_RAW`** for feature gates (one row per tenant per gate; full list).  
- **`tenant_data.MASTER_DB.TENANTRECORD`** for `_TENANT_ID` ↔ `_TENANT_NAME`.  
- When joining tables, always include **`_TENANT_ID`** in join conditions (see tenant-join skill).

## Report contents

- **Actionable summary** – List of suggested changes (NamedValue missing/diff, feature gates off in one tenant).  
- **NamedValue** – Expandable table of key/value by tenant.  
- **Feature gates** – Expandable table of gate key vs tenant (On/Off or value).  
- **Settings entities** – Counts of business units, job types, tag types, forms per tenant.

The report is self-contained HTML with inline CSS; you can share or archive the single file.

## Using Cursor + Snowflake MCP

If you use Snowflake MCP in Cursor, you can run the SQL directly and paste results:

1. Open the SQL file (e.g. `sql/01_roles.sql`), replace `(123, 456)` with your tenant IDs, and run the query via the MCP `sql_exec_tool`.
2. Save or copy the JSON result.
3. For a **combined input file**, create a JSON object with one key per query, e.g. `{"roles": <paste result>, "namedvalue": <paste result>, ...}`. The report generator accepts Snowflake `result_set` format (array of arrays + `rowType`) and converts it to a list of dicts automatically.
4. Run `python3 generate_report.py --input combined.json -o report.html`.
