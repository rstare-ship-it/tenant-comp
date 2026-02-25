#!/usr/bin/env python3
"""
Accept paths to MCP result JSON files (or a single combined.json), copy each
result_set into tenant-comparison/data/ with the correct filename, then run
run_mcp_and_generate.py to produce tenant_comparison_report.html.

Usage:
  python3 save_mcp_and_generate.py [--namedvalue path] [--feature-gates path] ...
  python3 save_mcp_and_generate.py --combined path/to/combined.json
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"

# Keys and their data filenames
DATA_KEYS = [
    ("namedvalue", "namedvalue.json"),
    ("feature_gates", "feature_gates.json"),
    ("business_units", "business_units.json"),
    ("job_types", "job_types.json"),
    ("tag_types", "tag_types.json"),
    ("forms", "forms.json"),
]


def extract_result_set(obj):
    """Get the result_set payload from an MCP response (or return obj if already that shape)."""
    if not isinstance(obj, dict):
        return obj
    if "result_set" in obj:
        return obj["result_set"]
    return obj


def save_one(key: str, filename: str, src_path: Path, keep_full_response: bool = True) -> None:
    """Read JSON from src_path, write to data/filename (full response so generator gets result_set)."""
    with open(src_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Keep full MCP response (with result_set) so report generator can convert to list of dicts
    out_path = DATA_DIR / filename
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=0)
    print(f"  {key} -> data/{filename}")


def main():
    parser = argparse.ArgumentParser(
        description="Save MCP result_set JSON into data/ and generate tenant comparison report."
    )
    parser.add_argument("--namedvalue", metavar="PATH", help="Path to namedvalue MCP result JSON")
    parser.add_argument("--feature-gates", metavar="PATH", dest="feature_gates", help="Path to feature_gates MCP result JSON")
    parser.add_argument("--business-units", metavar="PATH", dest="business_units", help="Path to business_units MCP result JSON")
    parser.add_argument("--job-types", metavar="PATH", dest="job_types", help="Path to job_types MCP result JSON")
    parser.add_argument("--tag-types", metavar="PATH", dest="tag_types", help="Path to tag_types MCP result JSON")
    parser.add_argument("--forms", metavar="PATH", help="Path to forms MCP result JSON")
    parser.add_argument("--combined", metavar="PATH", help="Single JSON with keys: namedvalue, feature_gates, business_units, job_types, tag_types, forms")
    args = parser.parse_args()

    if args.combined:
        combined_path = Path(args.combined)
        if not combined_path.is_file():
            print(f"Error: --combined file not found: {combined_path}", file=sys.stderr)
            sys.exit(1)
        with open(combined_path, "r", encoding="utf-8") as f:
            combined = json.load(f)
        if not isinstance(combined, dict):
            print("Error: --combined JSON must be an object with keys: namedvalue, feature_gates, ...", file=sys.stderr)
            sys.exit(1)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for key, filename in DATA_KEYS:
            if key not in combined:
                continue
            # Keep full response (with result_set) so report generator can parse
            out_path = DATA_DIR / filename
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(combined[key], f, indent=0)
            print(f"  {key} -> data/{filename}")
    else:
        # Individual file paths
        path_by_key = {
            "namedvalue": args.namedvalue,
            "feature_gates": args.feature_gates,
            "business_units": args.business_units,
            "job_types": args.job_types,
            "tag_types": args.tag_types,
            "forms": args.forms,
        }
        any_given = any(path_by_key.values())
        if not any_given:
            print("No input files. Provide --namedvalue, --feature-gates, ... or --combined.", file=sys.stderr)
            sys.exit(1)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for key, filename in DATA_KEYS:
            path = path_by_key.get(key)
            if not path:
                continue
            src = Path(path)
            if not src.is_file():
                print(f"Warning: skipping {key}, file not found: {src}", file=sys.stderr)
                continue
            save_one(key, filename, src)

    # Run report generation
    run_script = SCRIPT_DIR / "run_mcp_and_generate.py"
    print("Running run_mcp_and_generate.py ...")
    rc = subprocess.run(
        [sys.executable, str(run_script)],
        cwd=SCRIPT_DIR,
    )
    if rc.returncode != 0:
        sys.exit(rc.returncode)
    print("Done.")


if __name__ == "__main__":
    main()
