How to get a COMPLETE tenant comparison report
==============================================

The report is built from JSON in tenant-comparison/data/. If you see only a few
roles, NamedValue rows, job types, or tag types, the data is partial (sample).

To get full data:

1. Run the 7 SQL queries (in sql/) via Snowflake MCP with your tenant IDs:
   - 01_roles.sql
   - 02_namedvalue.sql
   - 03_feature_gates.sql
   - 04_settings_entities.sql (run 4a, 4b, 4c, 4d, and both form queries)
     - For Forms 2.0 use the FAM query without _IS_DELETED (see sql file).

2. Save each MCP result to a file. You can save the full MCP response
   (with "result_set") as-is.

3. For forms: either merge DBO + FAM result sets into one forms.json, or
   put forms_dbo.json and forms_fam.json in a folder and run:
     python3 scripts/save_full_mcp_data.py --from-dir /path/to/folder
   (That script merges DBO+FAM and writes data/forms.json.)

4. Copy the result files into data/ with names:
   roles.json, namedvalue.json, feature_gates.json, business_units.json,
   job_types.json, tag_types.json, forms.json
   Then run:
     python3 run_mcp_and_generate.py

   Or use save_mcp_and_generate.py to copy from another directory and generate:
     python3 save_mcp_and_generate.py --roles path/to/roles.json --namedvalue path/to/namedvalue.json ...

   Or with a single combined JSON (keys: roles, namedvalue, feature_gates,
   business_units, job_types, tag_types, forms):
     python3 save_mcp_and_generate.py --combined path/to/combined.json

Note: The roles query can return 300+ rows; MCP may return the first partition
(75 rows) only. For full roles you may need to run the query in chunks or
ensure the full result is saved.
