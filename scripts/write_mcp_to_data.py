#!/usr/bin/env python3
"""Read MCP result JSON from stdin (one per line: key then json) or from --dir, write to data/ and merge forms."""
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parent
DATA = REPO / "data"

def main():
    DATA.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) >= 2 and sys.argv[1] == "--dir":
        # Read from directory of JSON files: namedvalue.json, feature_gates.json, ...
        src = Path(sys.argv[2])
        for key, fname in [
            ("namedvalue", "namedvalue.json"),
            ("feature_gates", "feature_gates.json"), ("business_units", "business_units.json"),
            ("job_types", "job_types.json"), ("tag_types", "tag_types.json"),
            ("forms_dbo", "forms_dbo.json"), ("forms_fam", "forms_fam.json"),
        ]:
            p = src / fname
            if not p.exists():
                continue
            with open(p, "r", encoding="utf-8") as f:
                obj = json.load(f)
            if key == "forms_dbo" or key == "forms_fam":
                # keep for merge
                with open(DATA / fname, "w", encoding="utf-8") as f:
                    json.dump(obj, f, indent=0)
            else:
                out = obj.get("result_set") or obj
                with open(DATA / fname, "w", encoding="utf-8") as f:
                    json.dump({"result_set": out} if "result_set" not in obj else obj, f, indent=0)
            print(f"  {key} -> data/{fname}")
        # Merge forms
        dbo = json.loads((DATA / "forms_dbo.json").read_text(encoding="utf-8"))
        fam = json.loads((DATA / "forms_fam.json").read_text(encoding="utf-8"))
        rs_dbo = dbo.get("result_set") or dbo
        rs_fam = fam.get("result_set") or fam
        merged = {
            "result_set": {
                "data": (rs_dbo.get("data") or []) + (rs_fam.get("data") or []),
                "resultSetMetaData": rs_dbo.get("resultSetMetaData") or rs_fam.get("resultSetMetaData", {}),
            }
        }
        (DATA / "forms.json").write_text(json.dumps(merged, indent=0), encoding="utf-8")
        print("  forms (merged) -> data/forms.json")
        return

    # Read from stdin: key\njson\n key\njson\n ...
    lines = sys.stdin.read().split("\n")
    i = 0
    forms_dbo = forms_fam = None
    while i < len(lines):
        key = lines[i].strip()
        i += 1
        if i >= len(lines):
            break
        try:
            obj = json.loads(lines[i])
        except json.JSONDecodeError:
            i += 1
            continue
        i += 1
        if key == "forms_dbo":
            forms_dbo = obj
        elif key == "forms_fam":
            forms_fam = obj
        else:
            fname = key + ".json" if key != "namedvalue" else "namedvalue.json"
            out = obj.get("result_set") or obj
            (DATA / fname).write_text(
                json.dumps({"result_set": out} if "result_set" not in obj else obj, indent=0),
                encoding="utf-8",
            )
            print(f"  {key} -> data/{fname}")
    if forms_dbo is not None and forms_fam is not None:
        rs_dbo = forms_dbo.get("result_set") or forms_dbo
        rs_fam = forms_fam.get("result_set") or forms_fam
        merged = {
            "result_set": {
                "data": (rs_dbo.get("data") or []) + (rs_fam.get("data") or []),
                "resultSetMetaData": rs_dbo.get("resultSetMetaData") or rs_fam.get("resultSetMetaData", {}),
            }
        }
        (DATA / "forms.json").write_text(json.dumps(merged, indent=0), encoding="utf-8")
        print("  forms (merged) -> data/forms.json")

if __name__ == "__main__":
    main()
