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
    payload = json.dumps(data)
    if data.get("empty"):
        return "<!doctype html><html><body><p>No tickets found.</p></body></html>"

    ss = data["six_sigma"]
    ct = data["cycle_time"]
    cc = data["control_chart"]
    bn = data["bottleneck_stage"]

    queue_rows = "\n".join(
        f"""<tr>
            <td>{html.escape(str(q['queue_name']))}</td>
            <td>{q['tickets']}</td>
            <td>{q['avg_first_response']}m</td>
            <td>{q['avg_cycle_mins']}m</td>
            <td>{q['sla_target_mins']}m</td>
            <td>{q['breach_pct']}%</td>
            <td>{q['fpy_pct']}%</td>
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
            <td class="mono">{o['cycle_mins']}m</td>
            <td class="mono">{o['sla_target_mins']}m</td>
        </tr>"""
        for o in cc["outliers"]
    ) or '<tr><td colspan="5" class="muted">No points outside 3-sigma control limits.</td></tr>'

    agent_rows = "\n".join(
        f"""<tr>
            <td class="mono">{html.escape(str(a['agent_handle']))}</td>
            <td>{html.escape(str(a['agent_team']))}</td>
            <td>{a['tickets']}</td>
            <td class="mono">{a['avg_cycle_mins']}m</td>
            <td>{a['breaches']}</td>
            <td>{a['reopens']}</td>
            <td>{a['escalations']}</td>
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
      --bg: #121316;
      --surface: #181a1f;
      --border: #262a33;
      --text: #ece9e2;
      --muted: #8f95a3;
      --accent: #a6b99c;
      --accent2: #9ba9c9;
      --warn: #d89a8e;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 32px 20px 64px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.5;
    }}
    .wrap {{ max-width: 1040px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-bottom: 1px solid var(--border);
      padding-bottom: 16px;
      margin-bottom: 24px;
    }}
    h1 {{ margin: 0; font-size: 22px; font-weight: 600; letter-spacing: -0.02em; }}
    .sub {{ color: var(--muted); font-size: 13px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      margin-bottom: 20px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
    }}
    .label {{ color: var(--muted); font-size: 12px; text-transform: lowercase; }}
    .val {{ font-size: 26px; font-weight: 600; margin-top: 6px; letter-spacing: -0.02em; }}
    .note {{ color: var(--muted); font-size: 12px; margin-top: 4px; }}
    .two-col {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }}
    h2 {{ margin: 0 0 14px; font-size: 15px; font-weight: 600; color: var(--text); }}
    .bar-row {{ margin-bottom: 12px; }}
    .bar-meta {{ display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 5px; }}
    .bar-track {{ height: 7px; background: #22252d; border-radius: 99px; overflow: hidden; }}
    .bar-fill {{ height: 100%; background: var(--accent); border-radius: 99px; }}
    .bar-fill.alt {{ background: var(--accent2); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 500; font-size: 12px; }}
    .muted {{ color: var(--muted); }}
    svg {{ width: 100%; height: 190px; display: block; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>queueops</h1>
        <div class="sub">ticketing sla, bottleneck &amp; six sigma process report</div>
      </div>
      <div class="sub mono">{data['ticket_count']} tickets / {data['span_hours']}h window</div>
    </header>

    <section class="grid">
      <div class="card">
        <div class="label">sla compliance</div>
        <div class="val">{data['sla_compliance_pct']}%</div>
        <div class="note">{data['sla_breaches']} breaches</div>
      </div>
      <div class="card">
        <div class="label">six sigma level</div>
        <div class="val">{ss['sigma_level']}σ</div>
        <div class="note">{ss['dpmo']} dpmo / {ss['yield_pct']}% yield</div>
      </div>
      <div class="card">
        <div class="label">avg cycle time</div>
        <div class="val">{ct['mean']}m</div>
        <div class="note">median {ct['median']}m / p90 {ct['p90']}m</div>
      </div>
      <div class="card">
        <div class="label">first-pass yield</div>
        <div class="val">{data['first_pass_yield_pct']}%</div>
        <div class="note">wip {data['littles_law_wip']} (little's law)</div>
      </div>
    </section>

    <section class="card" style="margin-bottom: 20px;">
      <h2>cycle time I-MR control chart (CL {cc['center_line']}m, UCL {cc['ucl']}m)</h2>
      <svg id="chart" viewBox="0 0 960 190" preserveAspectRatio="none"></svg>
    </section>

    <section class="two-col">
      <div class="card">
        <h2>stage bottlenecks (top: {html.escape(str(bn['stage']))})</h2>
        {stage_rows}
      </div>
      <div class="card">
        <h2>defect pareto by category</h2>
        {pareto_rows}
      </div>
    </section>

    <section class="card" style="margin-bottom: 20px;">
      <h2>queue performance</h2>
      <table>
        <thead>
          <tr><th>queue</th><th>tickets</th><th>first reply</th><th>avg cycle</th><th>sla</th><th>breach</th><th>fpy</th></tr>
        </thead>
        <tbody>{queue_rows}</tbody>
      </table>
    </section>

    <section class="card" style="margin-bottom: 20px;">
      <h2>agent workload</h2>
      <table>
        <thead>
          <tr><th>agent</th><th>team</th><th>tickets</th><th>avg cycle</th><th>breaches</th><th>reopens</th><th>escalations</th></tr>
        </thead>
        <tbody>{agent_rows}</tbody>
      </table>
    </section>

    <section class="card">
      <h2>out-of-control spikes (&gt; {cc['ucl']}m UCL)</h2>
      <table>
        <thead>
          <tr><th>ticket</th><th>queue</th><th>category</th><th>cycle</th><th>sla</th></tr>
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
      return `<circle cx="${{x(i).toFixed(1)}}" cy="${{y(p.cycle_mins).toFixed(1)}}" r="${{isOut ? 4 : 2.3}}" fill="${{isOut ? '#d89a8e' : '#a6b99c'}}" />`;
    }}).join('');

    svg.innerHTML =
      line(ucl, '#d89a8e', '4 4') +
      line(cl, '#9ba9c9', '2 4') +
      `<polyline fill="none" stroke="#9ba9c9" stroke-width="1.6" points="${{poly}}" />` +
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
