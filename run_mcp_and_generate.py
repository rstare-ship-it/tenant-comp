#!/usr/bin/env python3
"""
Load tenant comparison data from tenant-comparison/data/ (from MCP) and generate
tenant_comparison_report.html. No input required when data exists.

Expects either:
  - data/combined.json (keys: namedvalue, feature_gates, business_units, job_types, tag_types, forms)
  - or separate data/*.json files for each (MCP result_set format)
"""

import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"
REPORT_PATH = SCRIPT_DIR / "tenant_comparison_report.html"
GENERATOR = SCRIPT_DIR / "report_generator" / "generate_report.py"

def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if (DATA_DIR / "combined.json").exists():
        input_arg = ["--input", str(DATA_DIR / "combined.json")]
    else:
        files = [
            ("namedvalue", "namedvalue.json"),
            ("feature_gates", "feature_gates.json"), ("business_units", "business_units.json"),
            ("job_types", "job_types.json"), ("tag_types", "tag_types.json"), ("forms", "forms.json"),
        ]
        existing = [(k, DATA_DIR / f) for k, f in files if (DATA_DIR / f).exists()]
        if not existing:
            print("No data in tenant-comparison/data/. Add MCP result JSON files or combined.json.")
            sys.exit(1)
        input_arg = []
        for key, path in existing:
            input_arg.extend([f"--{key.replace('_', '-')}", str(path)])
    subprocess.run(
        [sys.executable, str(GENERATOR), "--output", str(REPORT_PATH)] + input_arg,
        check=True,
        cwd=SCRIPT_DIR,
    )
    print(f"Report written to {REPORT_PATH.absolute()}")

if __name__ == "__main__":
    main()
