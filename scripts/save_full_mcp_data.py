#!/usr/bin/env python3
"""
One-off script: load MCP result JSON from files (e.g. saved from Cursor/MCP),
write them into tenant-comparison/data/ and optionally merge DBO + FAM forms.
Usage:
  python3 save_full_mcp_data.py --from-dir /path/to/mcp_results
  (mcp_results should contain: namedvalue.json, feature_gates.json,
   business_units.json, job_types.json, tag_types.json, forms_dbo.json, forms_fam.json)
Or with a combined file:
  python3 save_full_mcp_data.py --combined /path/to/combined.json
"""
import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DATA_DIR = REPO_ROOT / "data"

def extract_result_set(obj):
    if not isinstance(obj, dict):
        return obj
    return obj.get("result_set", obj)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", type=Path, help="Directory containing MCP result JSON files")
    ap.add_argument("--combined", type=Path, help="Single JSON with keys namedvalue, feature_gates, ...")
    args = ap.parse_args()

    if args.combined:
        with open(args.combined, "r", encoding="utf-8") as f:
            combined = json.load(f)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for key, filename in [
            ("namedvalue", "namedvalue.json"),
            ("feature_gates", "feature_gates.json"),
            ("business_units", "business_units.json"),
            ("job_types", "job_types.json"),
            ("tag_types", "tag_types.json"),
            ("forms", "forms.json"),
        ]:
            if key not in combined:
                continue
            out = DATA_DIR / filename
            payload = combined[key]
            # Keep full response (with result_set) so report generator can parse
            with open(out, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=0)
            print(f"  {key} -> data/{filename}")
        return

    if not args.from_dir or not args.from_dir.is_dir():
        print("Use --from-dir DIR or --combined FILE. No data written.", file=sys.stderr)
        sys.exit(1)

    src = args.from_dir
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Single forms from DBO + FAM merge
    forms_dbo_path = src / "forms_dbo.json"
    forms_fam_path = src / "forms_fam.json"
    if forms_dbo_path.exists() and forms_fam_path.exists():
        with open(forms_dbo_path, "r", encoding="utf-8") as f:
            dbo = json.load(f)
        with open(forms_fam_path, "r", encoding="utf-8") as f:
            fam = json.load(f)
        rs_dbo = extract_result_set(dbo)
        rs_fam = extract_result_set(fam)
        merged = {
            "result_set": {
                "data": (rs_dbo.get("data") or []) + (rs_fam.get("data") or []),
                "resultSetMetaData": rs_dbo.get("resultSetMetaData") or rs_fam.get("resultSetMetaData", {}),
            }
        }
        with open(DATA_DIR / "forms.json", "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=0)
        print("  forms (merged DBO+FAM) -> data/forms.json")
    elif (src / "forms.json").exists():
        with open(src / "forms.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        with open(DATA_DIR / "forms.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=0)
        print("  forms -> data/forms.json")

    for key, filename in [
        ("namedvalue", "namedvalue.json"),
        ("feature_gates", "feature_gates.json"),
        ("business_units", "business_units.json"),
        ("job_types", "job_types.json"),
        ("tag_types", "tag_types.json"),
    ]:
        path = src / filename
        if not path.exists():
            continue
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        with open(DATA_DIR / filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=0)
        print(f"  {key} -> data/{filename}")

if __name__ == "__main__":
    main()
