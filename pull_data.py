#!/usr/bin/env python3
"""
Mass-pull tenant comparison data from Snowflake and generate the report.
No manual SQL: run this script with tenant IDs and (optionally) Snowflake credentials.

Usage:
  # Password auth (env vars):
  TENANT_IDS=374480134,483125798 python3 pull_data.py

  # Okta SSO (browser opens for login; no password needed):
  export SNOWFLAKE_ACCOUNT=your_account
  export SNOWFLAKE_USER=your_user
  export SNOWFLAKE_AUTHENTICATOR=externalbrowser
  TENANT_IDS=374480134,483125798 python3 pull_data.py

  # Or pass tenant IDs as arguments:
  python3 pull_data.py 374480134 483125798
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SQL_DIR = SCRIPT_DIR / "sql"
DATA_DIR = SCRIPT_DIR / "data"
REPORT_PATH = SCRIPT_DIR / "tenant_comparison_report.html"
GENERATOR = SCRIPT_DIR / "report_generator" / "generate_report.py"

# Placeholder in SQL files to replace with actual tenant ID list
TENANT_PLACEHOLDER = re.compile(r"\(123,\s*456\)", re.IGNORECASE)


def get_tenant_ids():
    """Tenant IDs from TENANT_IDS env (comma-separated) or from sys.argv."""
    env_ids = os.environ.get("TENANT_IDS", "").strip()
    if env_ids:
        return [t.strip() for t in env_ids.split(",") if t.strip()]
    args = [a.strip() for a in sys.argv[1:] if a.strip()]
    if args:
        return args
    print("Provide tenant IDs via TENANT_IDS=id1,id2 or as arguments: python3 pull_data.py id1 id2", file=sys.stderr)
    sys.exit(1)


def connect_snowflake():
    """Build Snowflake connection from env vars. Supports password or Okta SSO (externalbrowser)."""
    try:
        import snowflake.connector
    except ImportError:
        print("Install snowflake-connector-python: pip install snowflake-connector-python", file=sys.stderr)
        sys.exit(1)

    account = os.environ.get("SNOWFLAKE_ACCOUNT")
    user = os.environ.get("SNOWFLAKE_USER")
    password = os.environ.get("SNOWFLAKE_PASSWORD")
    authenticator = (os.environ.get("SNOWFLAKE_AUTHENTICATOR") or "").strip().lower()

    use_okta = authenticator == "externalbrowser" or os.environ.get("SNOWFLAKE_USE_OKTA", "").strip().lower() in ("1", "true", "yes")
    if not account or not user:
        print(
            "Set SNOWFLAKE_ACCOUNT and SNOWFLAKE_USER. For password auth set SNOWFLAKE_PASSWORD; "
            "for Okta SSO set SNOWFLAKE_AUTHENTICATOR=externalbrowser (browser will open for login).",
            file=sys.stderr,
        )
        sys.exit(1)
    if not use_okta and not password:
        print(
            "Set SNOWFLAKE_PASSWORD, or use Okta: SNOWFLAKE_AUTHENTICATOR=externalbrowser",
            file=sys.stderr,
        )
        sys.exit(1)

    connect_kw = dict(
        account=account,
        user=user,
        role=os.environ.get("SNOWFLAKE_ROLE"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE"),
        database=os.environ.get("SNOWFLAKE_DATABASE"),
        schema=os.environ.get("SNOWFLAKE_SCHEMA"),
    )
    region = os.environ.get("SNOWFLAKE_REGION", "").strip()
    if region:
        connect_kw["region"] = region
    if use_okta:
        connect_kw["authenticator"] = "externalbrowser"
        print("Using Okta SSO: a browser window will open for you to log in.")
    else:
        connect_kw["password"] = password

    conn = snowflake.connector.connect(**connect_kw)
    return conn


def row_to_json_serializable(row):
    """Convert a row (tuple/list) to JSON-serializable values."""
    out = []
    for v in row:
        if hasattr(v, "isoformat"):
            out.append(v.isoformat())
        else:
            out.append(v)
    return out


def cursor_to_result_set(cursor):
    """Turn cursor (after execute) into MCP-style result_set dict."""
    desc = cursor.description or []
    row_type = [{"name": d[0]} for d in desc]
    rows = cursor.fetchall()
    data = [row_to_json_serializable(r) for r in rows]
    return {
        "result_set": {
            "data": data,
            "resultSetMetaData": {
                "rowType": row_type,
                "numRows": len(data),
            },
        }
    }


def load_sql(path: Path, tenant_id_list: list) -> str:
    """Load SQL file and substitute tenant placeholder with (id1, id2, ...)."""
    sql = path.read_text(encoding="utf-8")
    tenant_tuple = "(" + ", ".join(tenant_id_list) + ")"
    return TENANT_PLACEHOLDER.sub(tenant_tuple, sql)


def run_queries(conn, tenant_id_list: list) -> dict:
    """Run all comparison queries and return dict of result_sets."""
    out = {}

    # 02_namedvalue.sql
    nv_sql = load_sql(SQL_DIR / "02_namedvalue.sql", tenant_id_list)
    with conn.cursor() as cur:
        cur.execute(nv_sql)
        out["namedvalue"] = cursor_to_result_set(cur)

    # 03_feature_gates.sql
    fg_sql = load_sql(SQL_DIR / "03_feature_gates.sql", tenant_id_list)
    with conn.cursor() as cur:
        cur.execute(fg_sql)
        out["feature_gates"] = cursor_to_result_set(cur)

    # 04: business_units, job_types, tag_types, then forms (DBO + FAM)
    tenant_tuple = "(" + ", ".join(tenant_id_list) + ")"
    blocks = [
        ("business_units", "SELECT _TENANT_ID, _TENANT_NAME, ID, NAME, ACTIVE\nFROM tenant_data.DBO.BUSINESSUNIT"),
        ("job_types", "SELECT _TENANT_ID, _TENANT_NAME, ID, NAME, ACTIVE\nFROM tenant_data.DBO.JOBTYPE"),
        ("tag_types", "SELECT _TENANT_ID, _TENANT_NAME, ID, NAME, ACTIVE\nFROM tenant_data.DBO.TAGTYPE"),
    ]
    for key, base in blocks:
        sql = f"{base}\nWHERE _IS_DELETED = FALSE\n  AND _TENANT_ID IN {tenant_tuple}\nORDER BY _TENANT_ID, NAME;"
        with conn.cursor() as cur:
            cur.execute(sql)
            out[key] = cursor_to_result_set(cur)

    # Forms DBO
    forms_dbo_sql = (
        "SELECT f._TENANT_ID, t._TENANT_NAME, f.ID AS FORM_ID, f.NAME AS FORM_NAME, 'PDF form' AS FORM_TYPE, f.ACTIVE\n"
        "FROM tenant_data.DBO.FORM f\n"
        "JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = f._TENANT_ID\n"
        f"WHERE f._IS_DELETED = FALSE AND f._TENANT_ID IN {tenant_tuple}\n"
        "ORDER BY f._TENANT_ID, f.NAME;"
    )
    with conn.cursor() as cur:
        cur.execute(forms_dbo_sql)
        out["forms_dbo"] = cursor_to_result_set(cur)

    # Forms FAM
    forms_fam_sql = (
        "SELECT f._TENANT_ID, t._TENANT_NAME, f.ID AS FORM_ID, f.NAME AS FORM_NAME, 'Form 2.0' AS FORM_TYPE, f.ACTIVE\n"
        "FROM tenant_data.FAM.FORM f\n"
        "JOIN tenant_data.MASTER_DB.TENANTRECORD t ON t._TENANT_ID = f._TENANT_ID\n"
        f"WHERE f._TENANT_ID IN {tenant_tuple}\n"
        "ORDER BY f._TENANT_ID, f.NAME;"
    )
    with conn.cursor() as cur:
        cur.execute(forms_fam_sql)
        out["forms_fam"] = cursor_to_result_set(cur)

    return out


def merge_forms(results: dict) -> dict:
    """Merge forms_dbo and forms_fam into single forms result_set."""
    dbo = results.get("forms_dbo", {}).get("result_set", {})
    fam = results.get("forms_fam", {}).get("result_set", {})
    merged_data = (dbo.get("data") or []) + (fam.get("data") or [])
    merged_meta = dbo.get("resultSetMetaData") or fam.get("resultSetMetaData") or {}
    return {
        "result_set": {
            "data": merged_data,
            "resultSetMetaData": {**merged_meta, "numRows": len(merged_data)},
        }
    }


def save_results(results: dict) -> None:
    """Write each result to data/*.json (MCP-style with result_set). Merge forms."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    forms_merged = merge_forms(results)
    with open(DATA_DIR / "forms.json", "w", encoding="utf-8") as f:
        json.dump(forms_merged, f, indent=0)
    print("  forms (merged) -> data/forms.json")

    for key, filename in [
        ("namedvalue", "namedvalue.json"),
        ("feature_gates", "feature_gates.json"),
        ("business_units", "business_units.json"),
        ("job_types", "job_types.json"),
        ("tag_types", "tag_types.json"),
    ]:
        if key not in results:
            continue
        path = DATA_DIR / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(results[key], f, indent=0)
        print(f"  {key} -> data/{filename}")


def main():
    tenant_ids = get_tenant_ids()
    print(f"Tenant IDs: {tenant_ids}")

    conn = connect_snowflake()
    try:
        results = run_queries(conn, tenant_ids)
    finally:
        conn.close()

    save_results(results)
    print("Running report generator...")
    subprocess.run(
        [sys.executable, str(GENERATOR), "--output", str(REPORT_PATH)] + [
            "--namedvalue", str(DATA_DIR / "namedvalue.json"),
            "--feature-gates", str(DATA_DIR / "feature_gates.json"),
            "--business-units", str(DATA_DIR / "business_units.json"),
            "--job-types", str(DATA_DIR / "job_types.json"),
            "--tag-types", str(DATA_DIR / "tag_types.json"),
            "--forms", str(DATA_DIR / "forms.json"),
        ],
        check=True,
        cwd=SCRIPT_DIR,
    )
    print(f"Report written to {REPORT_PATH.absolute()}")


if __name__ == "__main__":
    main()
