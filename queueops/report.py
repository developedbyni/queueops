from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any


def format_terminal_report(data: dict[str, Any]) -> str:
    if data.get("empty"):
        return "No tickets found in database."

    ss = data["six_sigma"]
    ct = data["cycle_time"]
    cc = data["control_chart"]
    bn = data["bottleneck_stage"]

    lines = [
        "queueops summary",
        "-" * 52,
        f"Tickets analyzed   : {data['ticket_count']} ({data['span_hours']}h window)",
        f"SLA compliance     : {data['sla_compliance_pct']}% ({data['sla_breaches']} breaches)",
        f"First-pass yield   : {data['first_pass_yield_pct']}% ({data['reopens']} reopens, {data['escalations']} escalations)",
        f"Cycle time (mins)  : mean {ct['mean']} | median {ct['median']} | p90 {ct['p90']} | p95 {ct['p95']}",
        f"Little's Law WIP   : {data['littles_law_wip']} tickets ({data['arrival_rate_per_hour']}/hr arrival rate)",
        f"Six Sigma quality  : {ss['sigma_level']} sigma | {ss['dpmo']} DPMO | {ss['yield_pct']}% yield",
        f"I-MR control band  : LCL {cc['lcl']} | CL {cc['center_line']} | UCL {cc['ucl']} ({len(cc['outliers'])} outliers)",
        f"Main bottleneck    : {bn['stage']} ({bn['avg_mins']}m avg, {bn['share_pct']}% of cycle)",
        "",
        "Queue breakdown:",
    ]

    for q in data["queues"]:
        lines.append(
            f"  {q['queue_name']:<16} {q['tickets']:>3} tickets | "
            f"avg {q['avg_cycle_mins']:>5}m (SLA {q['sla_target_mins']}m) | "
            f"breach {q['breach_pct']:>4}% | FPY {q['fpy_pct']:>5}%"
        )

    if data["pareto_defects"]:
        lines.append("")
        lines.append("Defect Pareto (top categories):")
        for item in data["pareto_defects"][:5]:
            lines.append(
                f"  {item['category']:<20} {item['defects']:>3} defects | "
                f"{item['share_pct']:>4}% (cum {item['cumulative_pct']:>5}%)"
            )

    if cc["outliers"]:
        lines.append("")
        lines.append("Out-of-control spikes (> UCL):")
        for o in cc["outliers"]:
            lines.append(
                f"  {o['ticket_id']} [{o['queue']} / {o['category']}] "
                f"{o['cycle_mins']}m vs {o['sla_target_mins']}m SLA"
            )

    return "\n".join(lines)


def render_html_report(data: dict[str, Any]) -> str:
    payload = json.dumps(data).replace("</", "<\\/")
    if data.get("empty"):
        return "<!doctype html><html><body><p>No tickets found.</p></body></html>"

    ss = data["six_sigma"]
    ct = data["cycle_time"]
    cc = data["control_chart"]
    bn = data["bottleneck_stage"]

    queue_rows = "\n".join(
        f"""<tr>
            <td>{html.escape(str(q['queue_name']))}</td>
            <td class="mono">{q['tickets']}</td>
            <td class="mono">{q['avg_first_response']}m</td>
            <td class="mono">{q['avg_cycle_mins']}m</td>
            <td class="mono">{q['sla_target_mins']}m</td>
            <td class="mono">{q['breach_pct']}%</td>
            <td class="mono">{q['fpy_pct']}%</td>
        </tr>"""
        for q in data["queues"]
    )

    pareto_rows = "\n".join(
        f"""<div class="bar-row">
            <div class="bar-meta">
                <span>{html.escape(str(p['category']))}</span>
                <span class="mono">{p['defects']} ({p['share_pct']}% / cum {p['cumulative_pct']}%)</span>
            </div>
            <div class="bar-track"><div class="bar-fill" style="width: {min(100, p['share_pct'])}%"></div></div>
        </div>"""
        for p in data["pareto_defects"]
    )

    stage_rows = "\n".join(
        f"""<div class="bar-row">
            <div class="bar-meta">
                <span>{html.escape(str(s['stage']))}</span>
                <span class="mono">{s['avg_mins']}m ({s['share_pct']}%)</span>
            </div>
            <div class="bar-track"><div class="bar-fill alt" style="width: {min(100, s['share_pct'])}%"></div></div>
        </div>"""
        for s in data["stages"]
    )

    outlier_rows = "\n".join(
        f"""<tr>
            <td class="mono">{html.escape(str(o['ticket_id']))}</td>
            <td>{html.escape(str(o['queue']))}</td>
            <td>{html.escape(str(o['category']))}</td>
            <td class="mono warn">{o['cycle_mins']}m</td>
            <td class="mono">{o['sla_target_mins']}m</td>
        </tr>"""
        for o in cc["outliers"]
    ) or '<tr><td colspan="5" class="muted">No points outside 3-sigma control limits.</td></tr>'

    agent_rows = "\n".join(
        f"""<tr>
            <td class="mono">{html.escape(str(a['agent_handle']))}</td>
            <td>{html.escape(str(a['agent_team']))}</td>
            <td class="mono">{a['tickets']}</td>
            <td class="mono">{a['avg_cycle_mins']}m</td>
            <td class="mono">{a['breaches']}</td>
            <td class="mono">{a['reopens']}</td>
            <td class="mono">{a['escalations']}</td>
        </tr>"""
        for a in data.get("agents", [])
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>queueops report</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --text: #0f172a;
      --muted: #64748b;
      --accent: #0f766e;
      --accent2: #2563eb;
      --warn: #b91c1c;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 28px 20px 56px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-feature-settings: "tnum" 1;
      line-height: 1.5;
    }}
    .wrap {{ max-width: 1020px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 8px;
      border-bottom: 2px solid var(--text);
      padding-bottom: 12px;
      margin-bottom: 22px;
    }}
    h1 {{ margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; }}
    .sub {{ color: var(--muted); font-size: 13px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    .warn {{ color: var(--warn); font-weight: 600; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 15px 18px;
    }}
    .label {{
      color: var(--muted);
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    .val {{ font-size: 25px; font-weight: 700; margin-top: 5px; letter-spacing: -0.02em; }}
    .note {{ color: var(--muted); font-size: 12px; margin-top: 3px; }}
    .two-col {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }}
    h2 {{ margin: 0 0 12px; font-size: 14px; font-weight: 600; color: var(--text); }}
    .bar-row {{ margin-bottom: 11px; }}
    .bar-meta {{ display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 4px; }}
    .bar-track {{ height: 7px; background: #e2e8f0; border-radius: 4px; overflow: hidden; }}
    .bar-fill {{ height: 100%; background: var(--accent); border-radius: 4px; }}
    .bar-fill.alt {{ background: var(--accent2); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
    th {{
      color: var(--muted);
      font-weight: 600;
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      border-bottom-color: var(--border-strong);
    }}
    tbody tr:last-child td {{ border-bottom: none; }}
    .muted {{ color: var(--muted); }}
    svg {{ width: 100%; height: 190px; display: block; }}
    @media print {{
      body {{ background: #ffffff; padding: 0; }}
      .card {{ break-inside: avoid; border-color: #cbd5e1; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>queueops</h1>
        <div class="sub">Ticketing SLA, bottleneck, and Six Sigma process report</div>
      </div>
      <div class="sub mono">{data['ticket_count']} tickets · {data['span_hours']}h window</div>
    </header>

    <section class="grid">
      <div class="card">
        <div class="label">SLA compliance</div>
        <div class="val">{data['sla_compliance_pct']}%</div>
        <div class="note">{data['sla_breaches']} breaches</div>
      </div>
      <div class="card">
        <div class="label">Six Sigma level</div>
        <div class="val">{ss['sigma_level']}σ</div>
        <div class="note">{ss['dpmo']} DPMO · {ss['yield_pct']}% yield</div>
      </div>
      <div class="card">
        <div class="label">Avg cycle time</div>
        <div class="val">{ct['mean']}m</div>
        <div class="note">Median {ct['median']}m · p90 {ct['p90']}m</div>
      </div>
      <div class="card">
        <div class="label">First-pass yield</div>
        <div class="val">{data['first_pass_yield_pct']}%</div>
        <div class="note">WIP {data['littles_law_wip']} (Little's Law)</div>
      </div>
    </section>

    <section class="card" style="margin-bottom: 18px;">
      <h2>Cycle time I-MR control chart (CL {cc['center_line']}m, UCL {cc['ucl']}m)</h2>
      <svg id="chart" viewBox="0 0 960 190" preserveAspectRatio="none"></svg>
    </section>

    <section class="two-col">
      <div class="card">
        <h2>Stage bottlenecks (top: {html.escape(str(bn['stage']))})</h2>
        {stage_rows}
      </div>
      <div class="card">
        <h2>Defect Pareto by category</h2>
        {pareto_rows}
      </div>
    </section>

    <section class="card" style="margin-bottom: 18px;">
      <h2>Queue performance</h2>
      <table>
        <thead>
          <tr><th>Queue</th><th>Tickets</th><th>First reply</th><th>Avg cycle</th><th>SLA</th><th>Breach</th><th>FPY</th></tr>
        </thead>
        <tbody>{queue_rows}</tbody>
      </table>
    </section>

    <section class="card" style="margin-bottom: 18px;">
      <h2>Agent workload</h2>
      <table>
        <thead>
          <tr><th>Agent</th><th>Team</th><th>Tickets</th><th>Avg cycle</th><th>Breaches</th><th>Reopens</th><th>Escalations</th></tr>
        </thead>
        <tbody>{agent_rows}</tbody>
      </table>
    </section>

    <section class="card">
      <h2>Out-of-control spikes (&gt; {cc['ucl']}m UCL)</h2>
      <table>
        <thead>
          <tr><th>Ticket</th><th>Queue</th><th>Category</th><th>Cycle</th><th>SLA</th></tr>
        </thead>
        <tbody>{outlier_rows}</tbody>
      </table>
    </section>
  </div>

  <script>
    const data = {payload};
    const pts = data.control_chart.points || [];
    const ucl = data.control_chart.ucl;
    const cl = data.control_chart.center_line;
    const maxY = Math.max(ucl * 1.15, ...pts.map(p => p.cycle_mins), 10);
    const svg = document.getElementById('chart');
    const W = 960, H = 190, pad = 16;
    const x = i => pad + (pts.length <= 1 ? 0 : (i / (pts.length - 1)) * (W - pad * 2));
    const y = v => H - pad - (v / maxY) * (H - pad * 2);

    const line = (yVal, color, dash) =>
      `<line x1="${{pad}}" y1="${{y(yVal).toFixed(1)}}" x2="${{W - pad}}" y2="${{y(yVal).toFixed(1)}}" stroke="${{color}}" stroke-width="1" stroke-dasharray="${{dash}}" />`;

    const poly = pts.map((p, i) => `${{x(i).toFixed(1)}},${{y(p.cycle_mins).toFixed(1)}}`).join(' ');
    const dots = pts.map((p, i) => {{
      const isOut = p.cycle_mins > ucl;
      return `<circle cx="${{x(i).toFixed(1)}}" cy="${{y(p.cycle_mins).toFixed(1)}}" r="${{isOut ? 4 : 2.5}}" fill="${{isOut ? '#b91c1c' : '#0f766e'}}" />`;
    }}).join('');

    svg.innerHTML =
      line(ucl, '#b91c1c', '4 4') +
      line(cl, '#64748b', '2 4') +
      `<polyline fill="none" stroke="#2563eb" stroke-width="1.6" points="${{poly}}" />` +
      dots;
  </script>
</body>
</html>
"""


def write_html_report(data: dict[str, Any], out_path: str | Path) -> Path:
    dest = Path(out_path)
    dest.write_text(render_html_report(data), encoding="utf-8")
    return dest


def write_queue_csv(data: dict[str, Any], out_path: str | Path) -> Path:
    dest = Path(out_path)
    fieldnames = [
        "queue_name",
        "sla_target_mins",
        "tickets",
        "avg_first_response",
        "avg_cycle_mins",
        "breaches",
        "breach_pct",
        "fpy_pct",
    ]
    with open(dest, mode="w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in data.get("queues", []):
            writer.writerow({k: row[k] for k in fieldnames})
    return dest
