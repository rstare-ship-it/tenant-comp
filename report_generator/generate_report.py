#!/usr/bin/env python3
"""
Tenant comparison report generator.
Reads JSON data (from Snowflake exports or combined JSON) and produces an HTML report
with NamedValue (UI settings), feature gates, and settings entities
(business units, job types, tag types, forms), plus actionable recommendations.
"""

import argparse
import json
import os
import re
from collections import defaultdict
from datetime import datetime
from html import escape
from pathlib import Path


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    return [data] if data else []


def snowflake_result_to_rows(obj):
    """Convert Snowflake MCP result_set (data = array of arrays, rowType = column names) to list of dicts."""
    if not isinstance(obj, dict):
        return obj
    rs = obj.get("result_set") or obj
    data = rs.get("data")
    if not data or not isinstance(data, list):
        return obj
    meta = rs.get("resultSetMetaData") or rs.get("resultSetMetadata") or {}
    row_type = rs.get("rowType") or meta.get("rowType")
    if not row_type:
        return obj
    cols = [r.get("name") for r in row_type] if isinstance(row_type[0], dict) else row_type
    if not cols:
        return obj
    return [dict(zip(cols, row)) for row in data]


def nv_name_to_area(name):
    """First segment before '.' (Settings area), e.g. EstimateEmail.Settings -> EstimateEmail."""
    if not name or not isinstance(name, str):
        return ""
    idx = name.find(".")
    return name[:idx] if idx > 0 else name


def try_pretty_json(val, max_len=400):
    """If val is JSON string, return pretty-printed snippet; else return str(val) truncated."""
    if val is None:
        return ""
    s = str(val).strip()
    if not s or len(s) > 50000:
        return (s[:max_len] + "…") if len(s) > max_len else s
    try:
        obj = json.loads(s) if isinstance(val, str) else val
        out = json.dumps(obj, indent=2)
        return (out[:max_len] + "…") if len(out) > max_len else out
    except (json.JSONDecodeError, TypeError):
        return (s[:max_len] + "…") if len(s) > max_len else s


def _parse_nv_value(value_str):
    """Parse NamedValue VALUE; return Python object or None. Handles double-quoted JSON."""
    if value_str is None or not isinstance(value_str, str):
        return None
    s = value_str.strip()
    if not s:
        return None
    if s.startswith('"') and s.endswith('"'):
        try:
            s = json.loads(s)
            if isinstance(s, str):
                return json.loads(s)
            return s
        except (json.JSONDecodeError, TypeError):
            pass
    try:
        return json.loads(s)
    except (json.JSONDecodeError, TypeError):
        return None


def _format_nv_cell(v, max_len=120):
    """Format a value for table cell (dict/list -> JSON string, truncate)."""
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        s = json.dumps(v)
    else:
        s = str(v)
    return (s[:max_len] + "…") if len(s) > max_len else s


def expand_nv_value_to_rows(value_str):
    """
    If VALUE is a JSON object, return [(data_point, value_display), ...] for each key.
    Otherwise return [("", value_str)] so we keep one row (like Tenant_Settings_Pull).
    """
    if value_str is None:
        return [("", "")]
    if not isinstance(value_str, str):
        return [("", str(value_str))]
    s = value_str.strip()
    if not s:
        return [("", "")]
    obj = _parse_nv_value(value_str)
    if isinstance(obj, dict):
        return [(k, _format_nv_cell(v)) for k, v in obj.items()]
    return [("", _format_nv_cell(s))]


def normalize_permissions(perm_data):
    """Normalize PERMISSIONSDATA (JSON array string) for comparison."""
    if not perm_data:
        return set()
    try:
        arr = json.loads(perm_data) if isinstance(perm_data, str) else perm_data
        return set(str(x) for x in arr) if arr else set()
    except (json.JSONDecodeError, TypeError):
        return set()


def build_report(
    namedvalue=None,
    feature_gates=None,
    business_units=None,
    job_types=None,
    tag_types=None,
    forms=None,
    feature_gate_exclude=None,
):
    namedvalue = ensure_list(namedvalue or [])
    feature_gates = ensure_list(feature_gates or [])
    business_units = ensure_list(business_units or [])
    job_types = ensure_list(job_types or [])
    tag_types = ensure_list(tag_types or [])
    forms = ensure_list(forms or [])

    # Normalize to list of dicts with string keys (Snowflake may return uppercase)
    def norm_row(r):
        if isinstance(r, dict):
            return {str(k).lower(): v for k, v in r.items()}
        return {}

    def get(d, *keys, default=""):
        for k in keys:
            v = d.get(k) or d.get(k.upper())
            if v is not None:
                return v
        return default

    namedvalue = [norm_row(n) for n in namedvalue]
    feature_gates = [norm_row(f) for f in feature_gates]
    business_units = [norm_row(b) for b in business_units]
    job_types = [norm_row(j) for j in job_types]
    tag_types = [norm_row(t) for t in tag_types]
    forms = [norm_row(f) for f in forms]

    tenant_ids = set()
    tenant_names = {}
    for n in namedvalue:
        tid = get(n, "_tenant_id")
        tname = get(n, "_tenant_name")
        if tid:
            tenant_ids.add(tid)
            if tname:
                tenant_names[tid] = tname
    for f in feature_gates:
        tid = get(f, "_tenant_id")
        tname = get(f, "_tenant_name")
        if tid:
            tenant_ids.add(tid)
            if tname:
                tenant_names[tid] = tname
    if not tenant_ids:
        tenant_ids = {"Tenant A", "Tenant B"}
        tenant_names = {"Tenant A": "Tenant A", "Tenant B": "Tenant B"}

    tenants = sorted(tenant_ids, key=lambda x: tenant_names.get(x, str(x)))

    # --- NamedValue ---
    nv_by_tenant = defaultdict(dict)
    for n in namedvalue:
        tid = get(n, "_tenant_id")
        name = get(n, "name", "NAME")
        value = get(n, "value", "VALUE")
        if tid and name:
            nv_by_tenant[tid][name] = value

    all_nv_keys = set()
    for d in nv_by_tenant.values():
        all_nv_keys |= set(d.keys())

    # --- NamedValue expanded: for each NAME, expand JSON VALUE to (data_point, value) rows per tenant ---
    def nv_setting_name(key, area):
        if area and area != "(no area)" and key.startswith(area + "."):
            return key[len(area) + 1:]
        return key

    nv_expanded_by_area = defaultdict(list)  # area -> list of (setting_name, data_point, values_by_tenant)
    for name in all_nv_keys:
        area = nv_name_to_area(name) or "(no area)"
        setting_name = nv_setting_name(name, area)
        data_points_seen = set()
        per_tenant_dp_values = defaultdict(dict)  # tid -> { data_point: display }
        for tid in tenants:
            value_str = (nv_by_tenant.get(tid) or {}).get(name)
            for dp, display in expand_nv_value_to_rows(value_str):
                data_points_seen.add(dp)
                per_tenant_dp_values[tid][dp] = display
        for dp in sorted(data_points_seen):
            values_by_tenant = {tid: per_tenant_dp_values[tid].get(dp, "—") for tid in tenants}
            nv_expanded_by_area[area].append((setting_name, dp, values_by_tenant))

    # --- Feature gates: support long format (FEATURE_GATE_RAW: fg_name, fg_value) or wide (FEATURE_GATE: one row per tenant, columns = gates) ---
    fg_exclude = set((feature_gate_exclude or {}).get("exclude_patterns", []))
    fg_by_tenant = {}
    fg_columns = set()
    # Normalize: ensure we have list of dicts (Snowflake result_set may have been passed as raw dict)
    _fg_raw = feature_gates
    if isinstance(_fg_raw, dict) and "result_set" in _fg_raw:
        feature_gates = snowflake_result_to_rows(_fg_raw)
    # Long format has FG_NAME/FG_VALUE per row; wide has one row per tenant with columns = gate names. Default "" must not count as "has fg_name".
    fg_long_format = any(get(f, "fg_name") not in (None, "") for f in feature_gates)
    if fg_long_format:
        for f in feature_gates:
            tid = get(f, "_tenant_id")
            gate = get(f, "fg_name")
            if not tid or not gate:
                continue
            gate = str(gate).strip()
            if any(ex in gate for ex in fg_exclude):
                continue
            value = get(f, "fg_value")
            fg_by_tenant.setdefault(tid, {})[gate] = value
            fg_columns.add(gate)
    else:
        for f in feature_gates:
            tid = get(f, "_tenant_id")
            if not tid:
                continue
            fg_by_tenant[tid] = {}
            for k, v in f.items():
                k = str(k)
                if k in ("_tenant_id", "_tenant_name", "tenant_name") or k.startswith("_"):
                    continue
                if any(ex in k for ex in fg_exclude):
                    continue
                fg_columns.add(k)
                fg_by_tenant[tid][k] = v
    for tid in tenants:
        if tid not in fg_by_tenant:
            fg_by_tenant[tid] = {}

    # --- Settings entities ---
    def entity_by_tenant(rows, id_key, name_key):
        by_t = defaultdict(list)
        for r in rows:
            tid = get(r, "_tenant_id")
            if not tid:
                continue
            by_t[tid].append({"id": get(r, id_key, "id"), "name": get(r, name_key, "name"), "active": get(r, "active", "ACTIVE")})
        return dict(by_t)

    bu_by_tenant = entity_by_tenant(business_units, "id", "name")
    jt_by_tenant = entity_by_tenant(job_types, "id", "name")
    tt_by_tenant = entity_by_tenant(tag_types, "id", "name")
    forms_by_tenant = entity_by_tenant(forms, "form_id", "form_name")

    # --- Actionable list ---
    actions = []

    for t in tenants:
        tname = tenant_names.get(t, t)
        for other in tenants:
            if other == t:
                continue
            oname = tenant_names.get(other, other)
            # NamedValue in other but not in t, or different value
            for key in all_nv_keys:
                ov = (nv_by_tenant.get(other) or {}).get(key)
                tv = (nv_by_tenant.get(t) or {}).get(key)
                if ov is not None and tv is None:
                    actions.append({"type": "namedvalue_missing", "tenant": tname, "suggest": f"Set NamedValue «{escape(key)}» (e.g. to match {oname}).", "detail": key})
                elif ov is not None and tv is not None and ov != tv:
                    actions.append({"type": "namedvalue_diff", "tenant": tname, "suggest": f"Review «{escape(key)}»: value differs from {oname}.", "detail": key})
            # Feature gates: on in other, off in t
            for col in fg_columns:
                ov = (fg_by_tenant.get(other) or {}).get(col)
                tv = (fg_by_tenant.get(t) or {}).get(col)
                if ov in (1, "1", True, "true", "True") and tv not in (1, "1", True, "true", "True"):
                    actions.append({"type": "feature_gate_off", "tenant": tname, "suggest": f"Consider enabling «{escape(str(col))}» to match {oname}.", "detail": col})

    # --- HTML ---
    def td(s, cls=""):
        c = f' class="{cls}"' if cls else ""
        return f"<td{c}>{escape(str(s))}</td>"

    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='UTF-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        "<title>Tenant Comparison Report</title>",
        "<style>",
        ":root { --blue:#1F4E79; --light-blue:#D9E1F2; --green:#E2EFDA; --salmon:#FCE4D6; --yellow:#FFF2CC; --lavender:#EAD7FF; --white:#fff; --gray:#f8f9fa; --border:#dee2e6; --text:#212529; --muted:#6c757d; }",
        "*{box-sizing:border-box}",
        "body { font-family: Arial, sans-serif; font-size: 13px; color: var(--text); background: var(--gray); margin: 0; padding: 0; }",
        "header { background: var(--blue); color: #fff; padding: 20px 32px; }",
        "header h1 { font-size: 22px; margin-bottom: 4px; }",
        "header p { opacity: .75; font-size: 12px; }",
        "header a { color: #7EC8E3; }",
        ".tenant-chips { display: flex; gap: 10px; margin-top: 12px; flex-wrap: wrap; }",
        ".chip { background: rgba(255,255,255,.15); border-radius: 20px; padding: 4px 14px; font-size: 12px; border: 1px solid rgba(255,255,255,.3); }",
        ".legend { display: flex; gap: 16px; margin: 16px 32px; flex-wrap: wrap; font-size: 12px; }",
        ".legend-item { display: flex; align-items: center; gap: 6px; }",
        ".legend-box { width: 16px; height: 16px; border-radius: 3px; border: 1px solid var(--border); }",
        "nav { background: white; border-bottom: 1px solid var(--border); padding: 0 32px; position: sticky; top: 0; z-index: 100; display: flex; gap: 4px; overflow-x: auto; }",
        "nav a { padding: 12px 16px; color: var(--muted); text-decoration: none; font-size: 12px; white-space: nowrap; border-bottom: 3px solid transparent; }",
        "nav a:hover { color: var(--blue); border-bottom-color: var(--blue); }",
        "main { padding: 24px 32px; }",
        ".section { background: white; border-radius: 8px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,.08); overflow: hidden; }",
        "details.section { margin-bottom: 0; border: none; border-radius: 0; padding: 0; box-shadow: none; }",
        "details.section summary { padding: 16px 20px; border-bottom: 1px solid var(--border); font-size: 16px; color: var(--blue); background: var(--light-blue); list-style: none; cursor: pointer; }",
        "details.section summary::-webkit-details-marker { display: none; }",
        "details.section summary::before { content: '▶ '; font-size: 10px; margin-right: 6px; }",
        "details.section[open] summary::before { content: '▼ '; }",
        "details.section .section-inner { padding: 0 20px 20px; }",
        "h2 { font-size: 16px; margin: 0; }",
        "table { width: 100%; border-collapse: collapse; margin: 0.5rem 0; }",
        "th { background: var(--blue); color: white; padding: 8px 10px; text-align: left; font-size: 11px; font-weight: 600; white-space: nowrap; position: sticky; top: 48px; }",
        "td { padding: 6px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }",
        "tr:hover td { background: rgba(31,78,121,.03); }",
        ".diff-missing { background: var(--salmon); }",
        ".diff-added { background: var(--green); }",
        ".diff-same { background: var(--white); }",
        ".action-list { list-style: none; padding: 0; margin: 0; }",
        ".action-list li { padding: 0.35rem 0; border-bottom: 1px solid var(--border); }",
        ".action-list .tag { display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 10px; font-weight: bold; margin-right: 0.5rem; }",
        ".tag-nv { background: #c8e6c9; color: #2e7d32; }",
        ".tag-fg { background: #fff9c4; color: #f57f17; }",
        ".meta { color: var(--muted); font-size: 12px; }",
        ".action-summary-table { max-width: 320px; margin-bottom: 1rem; }",
        ".action-summary-table th, .action-summary-table td { padding: 0.35rem 0.6rem; }",
        ".action-summary-table th { position: static; background: var(--blue); }",
        ".action-group { margin: 0.5rem 0; border: 1px solid var(--border); border-radius: 4px; padding: 0 0.5rem; }",
        ".action-group summary { cursor: pointer; list-style: none; padding: 8px 0; }",
        ".action-group summary::-webkit-details-marker { display: none; }",
        ".action-group summary::before { content: '▶ '; font-size: 0.7em; }",
        ".action-group[open] summary::before { content: '▼ '; }",
        ".action-group h3 { font-size: 13px; color: var(--blue); margin: 0; }",
        ".nv-area { margin: 0.5rem 0; border-left: 3px solid var(--blue); padding-left: 0.5rem; }",
        ".nv-area h4 { font-size: 0.95rem; margin: 0.25rem 0; }",
        ".settings-entity { margin: 0.5rem 0; border: 1px solid var(--border); border-radius: 4px; padding: 0 0.5rem; }",
        ".settings-entity summary { cursor: pointer; list-style: none; padding: 8px 0; }",
        ".settings-entity summary::-webkit-details-marker { display: none; }",
        ".settings-entity summary::before { content: '▶ '; font-size: 0.7em; }",
        ".settings-entity[open] summary::before { content: '▼ '; }",
        ".settings-entity h3 { font-size: 13px; margin: 0; color: var(--blue); }",
        ".setting-name, code { font-family: monospace; font-size: 11px; word-break: break-all; }",
        "@media(max-width:768px){ main { padding: 12px 16px; } header { padding: 16px; } nav { padding: 0 16px; } }",
        "</style>",
        "</head>",
        "<body>",
        "<header>",
        "<h1>Tenant Comparison Report</h1>",
        "<p>ServiceTitan Settings &mdash; <a href='https://go.servicetitan.com/#/Settings'>go.servicetitan.com/#/Settings</a></p>",
        "<div class='tenant-chips'>",
        "".join(f"<span class='chip'>{escape(str(tenant_names.get(t, t)))} ({t})</span>" for t in tenants),
        f"<span class='chip' style='background:rgba(255,255,255,.05)'>Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</span>",
        "</div>",
        "</header>",
        "<div class='legend'>",
        "<div class='legend-item'><div class='legend-box' style='background:#E2EFDA'></div>Present / Match</div>",
        "<div class='legend-item'><div class='legend-box' style='background:#FCE4D6'></div>Missing / Diff</div>",
        "<div class='legend-item'><div class='legend-box' style='background:#FFF2CC'></div>Action (setting)</div>",
        "</div>",
        "<nav>",
        "<a href='#actionable-summary'>Actions</a>",
        "<a href='#feature-gates'>Feature Gates</a>",
        "<a href='#settings-data'>Settings Data</a>",
        "</nav>",
        "<main>",
    ]

    # Actionable summary: summary counts at top, then expandable groups (each group collapsible)
    html_parts.append("<div id='actionable-summary' class='section'><details open><summary><h2>Actionable summary</h2></summary><div class='section-inner'>")
    if actions:
        actions_by_type = defaultdict(list)
        for a in actions:
            actions_by_type[a["type"]].append(a)
        type_order = ("namedvalue_missing", "namedvalue_diff", "feature_gate_off")
        type_labels = {"namedvalue_missing": "NamedValue missing", "namedvalue_diff": "NamedValue value differs", "feature_gate_off": "Feature gates to consider enabling"}
        # Summary table at top
        html_parts.append("<table class='action-summary-table'><thead><tr><th>Action type</th><th>Count</th></tr></thead><tbody>")
        total = 0
        for atype in type_order:
            count = len(actions_by_type.get(atype, []))
            if count:
                total += count
                html_parts.append(f"<tr><td>{escape(type_labels.get(atype, atype))}</td><td>{count}</td></tr>")
        for atype, group in actions_by_type.items():
            if atype not in type_order:
                total += len(group)
                html_parts.append(f"<tr><td>{escape(atype)}</td><td>{len(group)}</td></tr>")
        html_parts.append(f"<tr><td><strong>Total</strong></td><td><strong>{total}</strong></td></tr>")
        html_parts.append("</tbody></table>")
        # Collapsible groups
        for atype in type_order:
            group = actions_by_type.get(atype, [])
            if not group:
                continue
            label = type_labels.get(atype, atype)
            html_parts.append(f"<details class='action-group'><summary><h3>{escape(label)} ({len(group)})</h3></summary><ul class='action-list'>")
            for a in group:
                tag = "tag-nv" if "namedvalue" in a["type"] else "tag-fg"
                html_parts.append(f"<li><span class='tag {tag}'>{a['type']}</span> {a['suggest']}</li>")
            html_parts.append("</ul></details>")
        for atype, group in actions_by_type.items():
            if atype not in type_order:
                html_parts.append(f"<details class='action-group'><summary><h3>{escape(atype)} ({len(group)})</h3></summary><ul class='action-list'>")
                for a in group:
                    tag = "tag-nv" if "namedvalue" in a["type"] else "tag-fg"
                    html_parts.append(f"<li><span class='tag {tag}'>{a['type']}</span> {a['suggest']}</li>")
                html_parts.append("</ul></details>")
    else:
        html_parts.append("<p>No differences flagged, or data not provided.</p>")
    html_parts.append("</div></details></div>")

    # Feature gates (expandable)
    html_parts.append("<div id='feature-gates' class='section'><details><summary><h2>Feature gates</h2></summary><div class='section-inner'>")
    if fg_columns:
        html_parts.append("<table><thead><tr><th>Feature gate</th>")
        for t in tenants:
            html_parts.append(f"<th>{escape(str(tenant_names.get(t, t)))}</th>")
        html_parts.append("</tr></thead><tbody>")
        for col in sorted(fg_columns):
            row = [f"<td><code>{escape(col)}</code></td>"]
            for t in tenants:
                v = (fg_by_tenant.get(t) or {}).get(col)
                if v in (1, "1", True, "true", "True"):
                    row.append(td("On", "diff-added"))
                elif v in (0, "0", False, "false", "False", None, ""):
                    row.append(td("Off", "diff-same"))
                else:
                    row.append(td(str(v)[:40], "diff-same"))
            html_parts.append("<tr>" + "".join(row) + "</tr>")
        html_parts.append("</tbody></table>")
    else:
        html_parts.append("<p>No feature gate data provided.</p>")
    html_parts.append("</div></details></div>")

    # Settings data: one expandable section per entity type (sheet-style, like Excel template)
    def active_display(val):
        if val in (True, "true", "True", "TRUE", 1, "1"):
            return "Active"
        if val in (False, "false", "False", "FALSE", 0, "0"):
            return "Inactive"
        return str(val) if val not in (None, "") else "—"

    def entity_table(by_tenant, name_key="name", active_key="active"):
        """All unique names across tenants; for each name, one row with Name | Active | T1 | T2."""
        all_names = set()
        name_to_tenant_info = defaultdict(dict)  # name -> { tid: active }
        for tid, items in by_tenant.items():
            for item in items:
                n = (item.get(name_key) or item.get(name_key.upper()) or "").strip()
                if n:
                    all_names.add(n)
                    act = item.get(active_key) or item.get(active_key.upper())
                    name_to_tenant_info[n][tid] = act
        rows = []
        for name in sorted(all_names):
            info = name_to_tenant_info[name]
            row = [f"<td>{escape(name)}</td>"]
            for t in tenants:
                act = info.get(t)
                if act is None:
                    row.append(td("—", "diff-missing"))
                else:
                    row.append(td(active_display(act), "diff-same"))
            rows.append((name, row))
        return rows

    html_parts.append("<div id='settings-data' class='section'><details open><summary><h2>Settings data</h2></summary><div class='section-inner'>")
    html_parts.append("<p class='meta'>One section per data point (like Excel sheets). Includes NamedValue (UI/tenant settings) and entity tables with per-tenant presence (Active/Inactive/—).</p>")

    # NamedValue (UI / Tenant settings) as first subsection under Settings
    if nv_by_tenant and all_nv_keys:
        html_parts.append("<details class='settings-entity' open><summary><h3>NamedValue (UI / Tenant settings)</h3></summary>")
        html_parts.append("<p class='meta'>Grouped by area. JSON values expanded: one row per key (data point) within each setting.</p>")
        for area in sorted(nv_expanded_by_area.keys(), key=lambda x: (x == "(no area)", x)):
            rows_in_area = sorted(nv_expanded_by_area[area], key=lambda r: (r[0], r[1]))
            html_parts.append(f"<details class='nv-area'><summary><h4>{escape(area)} ({len(rows_in_area)} rows)</h4></summary>")
            html_parts.append("<table><thead><tr><th>Setting name</th><th>Data point</th>")
            for t in tenants:
                html_parts.append(f"<th>{escape(str(tenant_names.get(t, t)))}</th>")
            html_parts.append("</tr></thead><tbody>")
            for setting_name, data_point, values_by_tenant in rows_in_area:
                row = [f"<td><code>{escape(setting_name)}</code></td>", f"<td><code>{escape(data_point)}</code></td>" if data_point else "<td></td>"]
                for t in tenants:
                    v = values_by_tenant.get(t, "—")
                    if v == "—":
                        row.append(td("—", "diff-missing"))
                    else:
                        row.append(td(v, "diff-same"))
                html_parts.append("<tr>" + "".join(row) + "</tr>")
            html_parts.append("</tbody></table>")
            html_parts.append("</details>")
        html_parts.append("<details><summary>Expand full flat table (raw Name → Value, no JSON expansion)</summary><table><thead><tr><th>Name</th>")
        for t in tenants:
            html_parts.append(f"<th>{escape(str(tenant_names.get(t, t)))}</th>")
        html_parts.append("</tr></thead><tbody>")
        for key in sorted(all_nv_keys):
            row = [f"<td><code>{escape(key)}</code></td>"]
            for t in tenants:
                v = (nv_by_tenant.get(t) or {}).get(key)
                if v is None:
                    row.append(td("—", "diff-missing"))
                else:
                    display = (str(v)[:80] + "…") if len(str(v)) > 80 else str(v)
                    row.append(td(display, "diff-same"))
            html_parts.append("<tr>" + "".join(row) + "</tr>")
        html_parts.append("</tbody></table></details>")
        html_parts.append("</details>")

    def count_active(by_tenant, active_key="active"):
        per_t = {}
        for tid, items in by_tenant.items():
            n_active = sum(1 for it in items if it.get(active_key) or it.get(active_key.upper()) in (True, "true", "True", "TRUE", 1, "1"))
            per_t[tid] = (n_active, len(items))
        return per_t

    for label, by_t, name_key, active_key in [
        ("Business Units", bu_by_tenant, "name", "active"),
        ("Job Types", jt_by_tenant, "name", "active"),
        ("Tag Types", tt_by_tenant, "name", "active"),
        ("Forms", forms_by_tenant, "name", "active"),
    ]:
        rows = entity_table(by_t, name_key=name_key, active_key=active_key)
        if not rows:
            continue
        counts = count_active(by_t, active_key=active_key)
        count_str = " | ".join(f"{escape(str(tenant_names.get(t, t)))}: {counts[t][0]} active / {counts[t][1]} total" for t in tenants)
        html_parts.append(f"<details class='settings-entity'><summary><h3>{escape(label)} ({len(rows)} unique names)</h3></summary><div class='section-inner'>")
        html_parts.append(f"<p class='meta'>Active / total by tenant: {count_str}</p>")
        html_parts.append("<table><thead><tr><th>Name</th>")
        for t in tenants:
            html_parts.append(f"<th>{escape(str(tenant_names.get(t, t)))}</th>")
        html_parts.append("</tr></thead><tbody>")
        for _name, row_cells in rows:
            html_parts.append("<tr>" + "".join(row_cells) + "</tr>")
        html_parts.append("</tbody></table></div></details>")
    html_parts.append("</div></details></div>")

    html_parts.append("</main></body></html>")
    return "\n".join(html_parts)


def main():
    ap = argparse.ArgumentParser(description="Generate tenant comparison HTML report from JSON data.")
    ap.add_argument("--input", "-i", help="Single JSON file with keys: namedvalue, feature_gates, business_units, job_types, tag_types, forms")
    ap.add_argument("--namedvalue", help="JSON file for namedvalue")
    ap.add_argument("--feature-gates", help="JSON file for feature_gates")
    ap.add_argument("--business-units", help="JSON file for business_units")
    ap.add_argument("--job-types", help="JSON file for job_types")
    ap.add_argument("--tag-types", help="JSON file for tag_types")
    ap.add_argument("--forms", help="JSON file for forms")
    ap.add_argument("--exclude-fg", default=None, help="JSON file with feature_gate exclude_patterns (optional)")
    ap.add_argument("--output", "-o", default="tenant_comparison_report.html", help="Output HTML path")
    args = ap.parse_args()

    data = {}
    if args.input:
        raw = load_json(args.input)
        for key in ("namedvalue", "feature_gates", "business_units", "job_types", "tag_types", "forms"):
            if key in raw:
                data[key] = snowflake_result_to_rows(raw[key]) if isinstance(raw[key], dict) else raw[key]
    if args.namedvalue:
        raw = load_json(args.namedvalue)
        data["namedvalue"] = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw
    if args.feature_gates:
        raw = load_json(args.feature_gates)
        data["feature_gates"] = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw
    if args.business_units:
        raw = load_json(args.business_units)
        data["business_units"] = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw
    if args.job_types:
        raw = load_json(args.job_types)
        data["job_types"] = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw
    if args.tag_types:
        raw = load_json(args.tag_types)
        data["tag_types"] = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw
    if args.forms:
        raw = load_json(args.forms)
        data["forms"] = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw

    # Fallback: load from data/ when a path was not given (e.g. run from project root without all args)
    # Try script-relative path first, then cwd-relative (e.g. when run from parent dir)
    data_dirs = [
        Path(__file__).resolve().parent.parent / "data",
        Path.cwd() / "data",
        Path.cwd() / "tenant-comparison" / "data",
    ]
    default_files = [
        ("namedvalue", "namedvalue.json"),
        ("feature_gates", "feature_gates.json"),
        ("business_units", "business_units.json"),
        ("job_types", "job_types.json"),
        ("tag_types", "tag_types.json"),
        ("forms", "forms.json"),
    ]
    for key, filename in default_files:
        if key in data:
            continue
        for data_dir in data_dirs:
            path = data_dir / filename
            if path.is_file():
                try:
                    raw = load_json(path)
                    parsed = snowflake_result_to_rows(raw) if isinstance(raw, dict) and "result_set" in raw else raw
                    if isinstance(parsed, list) and len(parsed) > 0:
                        data[key] = parsed
                    elif isinstance(parsed, dict) and parsed.get("result_set", {}).get("data"):
                        data[key] = snowflake_result_to_rows(parsed)
                except Exception:
                    pass
                break

    fg_exclude = load_json(args.exclude_fg) if args.exclude_fg and os.path.isfile(args.exclude_fg) else None
    if not args.exclude_fg:
        config_path = Path(__file__).resolve().parent.parent / "config" / "feature_gate_filter.json"
        if config_path.is_file():
            fg_exclude = load_json(config_path)

    html = build_report(
        namedvalue=data.get("namedvalue"),
        feature_gates=data.get("feature_gates"),
        business_units=data.get("business_units"),
        job_types=data.get("job_types"),
        tag_types=data.get("tag_types"),
        forms=data.get("forms"),
        feature_gate_exclude=fg_exclude,
    )
    out = Path(args.output)
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out.absolute()}")


if __name__ == "__main__":
    main()
